"""Testes de áudio com saída SDL dummy e amostras do próprio mixer. Requer NumPy."""
import argparse
from datetime import datetime
import json
import os
from pathlib import Path
import re
import subprocess

import numpy as np
import campaign_start as cs

BASE = cs.OUT / "audio"
JOURNEY = cs.OUT / "journey22"
DRIVE = cs.OUT.parent / "campaign-drive"
FINALE = cs.OUT.parent / "campaign-final/controller/main"
FRAME = 800  # 48 kHz, 60 ciclos/s, dois canais por quadro de áudio


def cases():
    first = JOURNEY / "at115799.ps2st"
    neutral = "0000 128 128 128 128"
    jump = "4000 128 128 128 128"
    spin = "8000 128 128 128 128"
    idle = {115800: neutral}
    for tag, controls in (
        ("idle", idle),
        ("repeat", idle),
        ("jump", {**idle, 115840: jump, 115853: neutral}),
        ("spin", {**idle, 115840: spin, 115848: neutral}),
        ("paced", {**idle, 115840: jump, 115853: neutral, 115925: spin, 115933: neutral}),
    ):
        yield tag, first, 116040, controls
    yield "in-game", first, 119000, JOURNEY / "campaign.padlog"
    yield ("late", DRIVE / "ice-explore/ac238/61549.ps2st", 65000,
           DRIVE / "ice-proof/ant-agony-to-credits/route.padlog")
    yield "movies", FINALE / "s16861.ps2st", 39240, FINALE / "final.padlog"


def read_slice(source, start, stop):
    data = {}
    for line in source.read_text(encoding="ascii").splitlines():
        if line and line[0].isdigit():
            time, cmd = line.split(maxsplit=1)
            if int(time) <= stop:
                data[max(start, int(time))] = cmd
    if start not in data:
        raise ValueError(f"Sem entrada inicial em {source}")
    return data


def play(root, case, exe, iso):
    tag, state, stop, controls = case
    if not state.is_file():
        raise FileNotFoundError(state)
    start = int(re.search(r"\d+$", state.stem)[0]) + 1
    if isinstance(controls, Path):
        controls = read_slice(controls, start, stop)
    out = root / tag
    out.mkdir()
    for name in ("mods", "mc"):
        (out / name).mkdir()
    (out / "campaign.padlog").write_text(
        "# twinsanityevolved padlog v1\n# language-bank=0\n"
        + "".join(f"{k} {cmd}\n" for k, cmd in controls.items()), encoding="ascii")
    env = {k: v for k, v in os.environ.items() if not k.startswith("TE_")}
    env.update(QA_ISO=str(iso), QA_EXE=str(exe), QA_OUT=str(out), QA_INPUT="--play-pad campaign.padlog",
               QA_EXTRA=f'--load-state "{state}"', QA_STOP=str(stop), SDL_AUDIODRIVER="dummy",
               TE_GFX_NO_DRAW="1", TE_GFX_HEADLESS="1", TE_AUDIO_LOG_EVERY="60",
               TE_AUDIO_CENSUS_EVERY="60", TE_AUDIO_TAP="sdl.f32", TE_AUDIO_PCM="mix.f32",
               TE_CUTSCENE_STARTS="1")
    launch = cs.LAUNCH.replace("--no-audio ", "")
    if tag == "paced":
        launch = launch.replace("--deterministic ", "--disc-speed console ")
    if tag == "movies":
        launch = launch.replace("--skip-movies ", "")
    status = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", launch],
                            env=env, creationflags=subprocess.CREATE_NO_WINDOW).returncode
    meta = dict(start=start, stop=stop, state=str(state.relative_to(cs.OUT.parent)), tag=tag, exit=status,
                state_sha256=cs.sha256(state), exe_sha256=cs.sha256(exe), driver="dummy",
                pad_sha256=cs.sha256(out / "campaign.padlog"), paced=tag == "paced", movies=tag == "movies")
    (out / "meta.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    print(tag, status, flush=True)


def signal(path):
    return np.memmap(path, mode="r", dtype="<f4").reshape(-1, 2)


def stats(x):
    peak = np.abs(x).max(axis=1)
    idx = np.flatnonzero(peak > 1e-5)
    gap = np.diff(np.r_[-1, idx, len(x)]) - 1
    return dict(stereo_frames=len(x), peak=float(peak.max()), rms=float(np.sqrt(np.mean(x*x, dtype=np.float64))),
                finite=bool(np.isfinite(x).all()), full_scale_frames=int(np.sum(peak >= 1)),
                near_silent_frames=int(len(x) - len(idx)), max_quiet_s=round(float(gap.max()) / 48000, 5))


def numbers(line):
    return {k: int(v) for k, v in re.findall(r"(\w+)=(\d+)(?=[;\s]|$)", line)}


def inspect(out):
    meta = json.loads((out / "meta.json").read_text(encoding="utf-8"))
    log = (out / "stderr.log").read_text(errors="replace")
    mixed, played = (signal(out / x) for x in ("mix.f32", "sdl.f32"))
    mix, device = stats(mixed), stats(played)
    audio = [s for s in log.splitlines() if s.startswith("[twinsanityevolved] audio: ")]
    movie = [s for s in log.splitlines() if s.startswith("[twinsanityevolved] movie: ")]
    tally = [numbers(s) for s in audio if "device=" in s or "producer=" in s]
    info = {k: v for row in tally for k, v in row.items()}
    for s in audio:
        if m := re.search(r"banks stored=(\d+) refused=(\d+) bytes=\d+; plays=(\d+) refused=(\d+);", s):
            info.update(dict(zip(("banks", "banks_refused", "plays", "plays_refused"), map(int, m.groups()))))
    checks = {
        "exit": meta["exit"] == 0 and "--stop-at: exit 0" in log,
        "device_open": "device open (48000 Hz, 2 ch," in log and info.get("device") == 1,
        "mixed": mix["finite"] and mix["rms"] > 1e-5,
        "output": device["finite"] and device["rms"] > 1e-5,
        "device_errors": all(info.get(k) == 0 for k in ("dropped", "underruns", "overruns")),
        "music": any("music plays=" in s and "errors=0 " in s for s in audio),
        "survived": " dead 1 " not in log and " Restarting (" not in log,
    }
    sections = []
    if not meta["paced"]:
        start, stop = meta["start"], meta["stop"]
        states = [(int(t), g) for t, g in re.findall(r"game state @ boundary (\d+): (\w+)", log)]
        checks["sample_count"] = len(mixed) == (stop - start + 1) * FRAME
        for (left, state), (end, _) in zip(states, states[1:] + [(stop + 1, "")]):
            if end - left >= 60 and left >= start and (end - start) * FRAME <= len(mixed):
                sections.append(dict(first=left, last=end - 1, state=state,
                                     **stats(mixed[(left-start)*FRAME:(end-start)*FRAME])))
    tag = meta["tag"]
    if tag == "movies":
        checks["decoded"] = (any("H04_DA.PSS" in s for s in movie) and any("H04_DB.PSS" in s for s in movie)
                             and any("failed=0" in s and "silence=0" in s for s in movie))
    required = {"in-game": ("Watching",), "late": ("Watching", "Credits"),
                "movies": ("Watching", "Movie", "Credits")}.get(tag, ())
    for g in required:
        spans = [s for s in sections if s["state"] == g]
        checks[g] = bool(spans) and all(s["rms"] > 1e-5 for s in spans)
    if tag == "jump":
        checks["airborne"] = any(" standing 0 " in s for s in log.splitlines() if s.startswith("[probe] @"))
    if tag == "spin":
        checks["spin_graph"] = "act_CRASH r0 runs 37 " in log
    return dict(meta=meta, checks=checks, mix=mix, sdl=device, audio=audio, movie=movie,
                mix_sha256=cs.sha256(out / "mix.f32"), counters=info, sections=sections)


def compare(root, tag):
    x, y = (signal(root / t / "mix.f32") for t in ("idle", tag))
    diff = y - x
    active = np.flatnonzero(np.any(diff != 0, axis=1))
    first = int(active[0]) if len(active) else None
    return dict(changed_stereo_frames=len(active), first_changed_sample=first,
                first_changed_boundary=115800 + first // FRAME if first is not None else None,
                before_input_equal=bool(np.array_equal(x[:40*FRAME], y[:40*FRAME])),
                first_half_second=stats(diff[40*FRAME:70*FRAME]))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, default=BASE / datetime.now().strftime("run-%Y%m%d-%H%M%S"))
    ap.add_argument("--inspect", action="store_true", help="Recalcular usando arquivos já gravados")
    ap.add_argument("--exe", type=Path, default=cs.EXE)
    ap.add_argument("--iso", type=Path, default=cs.ISO)
    args = ap.parse_args()
    out = args.out.resolve()
    if not args.inspect:
        out.mkdir(parents=True, exist_ok=False)
        for case in cases():
            play(out, case, args.exe.resolve(), args.iso.resolve())
    results = {tag: inspect(out / tag) for tag, *_ in cases()}
    extra = {tag: compare(out, tag) for tag in ("repeat", "jump", "spin")}
    valid = (all(all(r["checks"].values()) for r in results.values())
             and extra["repeat"]["changed_stereo_frames"] == 0
             and all(extra[tag]["before_input_equal"] and extra[tag]["first_half_second"]["rms"] > 1e-5
                     for tag in ("jump", "spin")))
    for tag, delta in extra.items():
        for key in ["plays", "plays_refused"]:
            delta[key] = results[tag]["counters"][key] - results["idle"]["counters"][key]
    valid = valid and all(extra[tag]["plays"] > 0 and not extra[tag]["plays_refused"] for tag in ("jump", "spin"))
    report = dict(ok=valid, actions=extra, runs=results)
    dst = out / "report.json"
    dst.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(dst, valid)
    return int(not valid)


if __name__ == "__main__":
    raise SystemExit(main())

