"""Compare the original title logo with RC12 and RC13 reconstruction at equal resolution."""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from campaign_start import ROOT, sha256
import test_camera_bees as bees
from test_pause_art import RUNS, UI, roughness, edge_energy
from test_rc09_scenes import inspect

KEYS = (1460, 1530, 1600)
STOP = 1603
LOGO = "51c98b99b3c2b105"
REGIONS = {"logo": (535, 65, 1385, 665), "crash": (570, 122, 1340, 348),
           "twinsanity": (684, 345, 1320, 528), "menu": (648, 695, 1272, 934)}


def collect(folder, after, exe):
    harness = folder / "harness"
    meta = json.loads((folder / "run.json").read_text(encoding="utf8"))
    log = (folder / "game.log").read_text(encoding="utf8", errors="replace")
    settings = meta["settings"]
    data, _, hashes = inspect(folder, STOP, "route.padlog")
    keys = {k: v for k, v in hashes.items() if int(v, 16)}
    rows = {row for row in UI.findall(log) if row[0] == LOGO}
    data["checks"].update(
        exe=Path(meta["command"][0]).resolve() == exe and meta["exit"] == 0
            and exe.stat().st_mtime_ns <= (folder / "game.log").stat().st_mtime_ns,
        settings=meta["title"] and meta["contours"] and meta["keys"] == list(KEYS) and meta["stop"] == STOP
                 and settings.get("TE_GFX_HEADLESS") == settings.get("TE_UI_DETAIL") == "1"
                 and settings.get("TE_UI_SMOOTH") == str(int(after))
                 and settings.get("TE_SURFACE_DETAIL") == settings.get("TE_ACTOR_MATERIALS") == "0"
                 and settings.get("TE_TEXTURE_DETAIL") == "16" and "texture filter title" in log
                 and "video.texture_filter = title" in (folder / "video.ini").read_text()
                 and ("UI contours on" if after else "UI contours off") in log,
        route=meta["pad"] == data["pad"] and (folder / "route.padlog").read_text() == bees.input_log(1300, False),
        menu=(harness / "state.trace").read_text().splitlines()[-1].endswith(",8,MainMenu"),
        captured=sorted(map(int, keys)) == list(KEYS),
        original=rows == {(LOGO, "title", "128", "256", "1024", "2048")},
        audio=(harness / "audio.ahash").stat().st_size > 0)
    data.update(keys=keys, logo=sorted(rows))
    return data


def compare(root, key, output):
    paths = {name: root / name / "harness" / f"frame_{key:06d}.ppm" for name in RUNS}
    frames = []
    for path in paths.values():
        with Image.open(path) as frame:
            if frame.size != (1920, 1080) or frame.mode != "RGB":
                raise ValueError(path)
            frames.append(np.asarray(frame, dtype=np.int16))
    delta = np.abs(frames[0] - frames[1])
    regions = {}
    for name, (x, y, right, bottom) in REGIONS.items():
        box = np.s_[y:bottom, x:right]
        regions[name] = dict(changed=int(np.any(delta[box], axis=2).sum()), pixels=int(delta[box].shape[0]*delta[box].shape[1]),
                             mean=round(float(delta[box].mean()), 4), maximum=int(delta[box].max()),
                             roughness=[roughness(frame[box]) for frame in frames],
                             energy=[round(float(edge_energy(frame[box])), 4) for frame in frames])
    if key == KEYS[1]:
        board = Image.new("RGB", (1730, 650), "#121921")
        draw = ImageDraw.Draw(board)
        font = ImageFont.truetype("segoeui.ttf", 20)
        for column, frame in enumerate(frames):
            x = column * 860 + 10
            draw.text((x, 6), f"RC{12+column} · 8×", fill="#ffdb93", font=font)
            board.paste(Image.fromarray(frame.astype("uint8")).crop(REGIONS["logo"]), (x, 40))
        board.save(output)
    return dict(images={k: sha256(v) for k, v in paths.items()}, regions=regions,
                margins_identical=not delta[:, :440].any() and not delta[:, 1500:].any())


def verify(out, exe):
    root = out / "titulo"
    runs = {name: collect(root/name, name == "depois", exe) for name in RUNS}
    old, new = (runs[name] for name in RUNS)
    frames = {str(k): compare(root, k, out/"titulo.png") for k in KEYS}
    checks = {key: old[key] == new[key] for key in ("trace", "camera_position", "camera_direction", "render_camera",
                                                    "state", "audio", "profile", "pad", "logo")}
    checks.update({name: all(run["checks"].values()) for name, run in runs.items()})
    checks.update(
        margins=all(row["margins_identical"] for row in frames.values()),
        menu=all(row["regions"]["menu"]["changed"] == 0 for row in frames.values()),
        distinct=all(old["keys"].get(k) != new["keys"].get(k) for k in frames))
    for region in ("logo", "crash", "twinsanity"):
        samples = [row["regions"][region] for row in frames.values()]
        checks[region] = all(s["changed"] > .01*s["pixels"] and s["roughness"][1] < s["roughness"][0]
                             and s["energy"][1] > .45*s["energy"][0] for s in samples)
    return dict(ok=all(checks.values()), checks=checks, comparison="RC12/RC13", exe_sha256=sha256(exe),
                runs=runs, regions=REGIONS, frames=frames, stop=STOP)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--exe", type=Path)
    parser.add_argument("--iso", type=Path)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    out = args.out.resolve()
    if args.verify_only and not args.exe:
        command = json.loads((out / "titulo/antes/run.json").read_text(encoding="utf8"))["command"]
        args.exe = Path(command[0])
    args.exe = (args.exe or ROOT / "PC/Crash Twinsanity.exe").resolve(strict=True)
    if not args.verify_only:
        out.mkdir(parents=True, exist_ok=False)
        args.keys, args.stop, args.stick, args.inverted, args.camera = KEYS, STOP, False, False, 1
        for name in RUNS:
            bees.run(args, out/"titulo"/name, title=True, pause_art=True, pause_resolution=16, contours=name=="depois")
    report = verify(out, args.exe)
    (out / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
    print(report["checks"])
    return int(not report["ok"])


if __name__ == "__main__":
    raise SystemExit(main())
