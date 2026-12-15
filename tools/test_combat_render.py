"""Compare combat pictures on PC using version-specific states, matching ticks and pad events."""
import argparse
import concurrent.futures
import json
import os
from pathlib import Path
import re
import shutil
import subprocess

from campaign_start import ROOT, sha256
from test_remaster_stages import require

SCENES = {
    "ants": ("mobs/ants", [48954, 48989, 49024, 49072, 49079, 49101, 49433, 50100]),
    "chase": ("mobs/chase", [94379, 94566, 94772, 94826, 95095, 95464, 95723, 95990]),
    "dingodile": ("boss/dingodile", [5490, 5805, 5812, 6120, 6539, 7400, 7730, 7990]),
    "cortex": ("boss/throne", [14010, 14150, 14525, 14986, 15136, 15520, 15800, 16030]),
    "nina": ("boss/throne", [9100, 9518, 10100, 11000, 11400, 12120, 12900, 13290]),
    "mecha": ("boss/throne", [16880, 16911, 16992, 17084, 17140, 17191, 17280, 17311]),
}


def run(root, version, exe_hash, scene, out, release, save_images, *, diagnostics=None, ticks=None):
    sub, keys = SCENES[scene]
    if ticks is not None:
        keys = ticks
    source = root / sub
    data = json.loads((source / "state.json").read_text())
    window = data["phases"][scene] if "phases" in data else data
    state = source / window.get("file", "start.ps2st")
    require(data["exe_sha256"] == exe_hash and sha256(state) == window["save_sha256"], f"Wrong state {state}")
    folder = out / scene / version
    folder.mkdir(parents=True)
    for name in ("harness", "mc", "mods"):
        (folder / name).mkdir()
    shutil.copytree(source / "mc-SLUS-20909", folder / "mc-SLUS-20909")
    shutil.copyfile(source / "stage.padlog", folder / "pad")
    require(sha256(folder / "pad") == data["pad_sha256"], "Pad log changed")
    (folder / "settings.ini").write_text(
        "video.aspect = 16:9\nvideo.scale = 1\nvideo.texture_filter = bilinear\nvideo.texture_scale = 1x\n"
        "video.vsync = off\nvideo.interp = off\nvideo.frame_rate = 60\n", encoding="ascii")
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("TE_")}
    env.update(TE_GFX_HEADLESS="1", TE_HARNESS_KEYS=",".join(map(str, keys)), SDL_AUDIODRIVER="dummy")
    if save_images:
        env["TE_HARNESS_SAVE"] = "1"
    if release in ("rc20", "rc21", "rc22", "rc23", "rc24"):
        env["TE_GFX_QA_HD"] = "1"
    if version in ("sse2", "explicit"):
        env.update(TE_GFX_MESH_SIMD="1", TE_CULLING_SSE2="1",
                   TE_VERTEX_RING="dynamic" if version == "sse2" else "dynamic-explicit")
    elif version == release:
        env.update(TE_GFX_MESH_SIMD="2")
    if diagnostics:
        env.update(diagnostics)
    cmd = [str((root / "pacote/Crash Twinsanity.exe").resolve()), "--config", "settings.ini",
           "--load-state", str(state.resolve()), "--mc-dir", "mc", "--mods-dir", "mods",
           "--deterministic", "--no-audio", "--no-kbm", "--no-sdl-input", "--disc-speed", "console",
           "--skip-movies", "--play-pad", "pad", "--trace-player", "10", "--harness-out", "harness",
           "--stop-at", str(window["stop"])]
    si = subprocess.STARTUPINFO()
    si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    si.wShowWindow = subprocess.SW_HIDE
    with (folder / "game.log").open("wb") as log:
        subprocess.run(cmd, cwd=folder, env=env, startupinfo=si, creationflags=subprocess.CREATE_NO_WINDOW,
                       stdout=log, stderr=subprocess.STDOUT, check=True, timeout=240)
    log = (folder / "game.log").read_text(encoding="latin1")
    require(f"--stop-at {window['stop']} reached" in log and data["area"] in log
            and "display: aspect 16:9" in log, f"Incomplete {scene}/{version}")
    if release in ("rc20", "rc21", "rc22", "rc23", "rc24") and version != "rc19":
        require("hidden drawable: 1920x1080" in log, "Missing full-size output")
    if version in ("sse2", "explicit"):
        require("prepared transforms: SSE2" in log and "vertex stream: dynamic" in log, "Missing fallback")
    text = (folder / "harness/frames.fhash").read_text()
    hashes = {int(k): v for k, v in re.findall(r"^(\d+),(\w+)", text, re.M) if int(v, 16)}
    require(set(hashes) == set(keys) and len(set(hashes.values())) > 1, f"Missing images {scene}/{version}")
    probes = [s for s in log.splitlines() if s.startswith("[probe] @") and " pos " in s]
    require(len(probes) >= (window["stop"] - window["start"]) // 10, "Missing probes")
    return dict(hashes=hashes, pad=data["pad_sha256"], samples=len(probes),
                transforms="SSE2" if "prepared transforms: SSE2" in log else
                           "FMA" if "prepared transforms: AVX2/FMA" in log else "auto"), probes


def compare(args):
    # RC22 failed the Nina replay and was never installed.
    previous = "rc21" if args.release == "rc23" else f"rc{int(args.release[2:]) - 1}"
    roots = {ver: (args.root / ver / "final").resolve() for ver in (previous, args.release)}
    paths = ("sse2", "explicit") if args.release in ("rc20", "rc21", "rc22", "rc23", "rc24") else ("sse2",)
    hashes = {ver: sha256(d / "pacote/Crash Twinsanity.exe") for ver, d in roots.items()}
    results = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as pool:
        tasks = {}
        for name in args.scene or SCENES:
            tasks[name] = {}
            for mode in (*roots, *paths):
                ver = args.release if mode in paths else mode
                tasks[name][mode] = pool.submit(run, roots[ver], mode, hashes[ver], name, args.out, args.release, args.save_images)
        for name, modes in tasks.items():
            data, probes = {}, {}
            for mode, task in modes.items():
                data[mode], probes[mode] = task.result()
            same = all(probes[k] == probes[previous] and data[k]["hashes"] == data[previous]["hashes"]
                       and data[k]["pad"] == data[previous]["pad"] for k in modes)
            results[name] = dict(runs=data, equal=same)
            print(name, len(data[previous]["hashes"]), "pictures", data[previous]["samples"], "probes", same, flush=True)
    ok = all(item["equal"] for item in results.values())
    result = dict(executables=hashes, scenes=results, ok=ok)
    (args.out / "report.json").write_text(json.dumps(result, indent=2))
    return ok


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, default=ROOT / "analysis")
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--release", choices=("rc19", "rc20", "rc21", "rc22", "rc23", "rc24"), default="rc24")
    p.add_argument("--scene", choices=tuple(SCENES), action="append")
    p.add_argument("--save-images", action="store_true")
    p.add_argument("--jobs", type=int, choices=range(1, 7), default=3)
    raise SystemExit(int(not compare(p.parse_args())))
