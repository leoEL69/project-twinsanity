"""Reproduz o salto da mola e a fenda do cais, e observa o piso no Laboratório Glacial.

Use --against com a pasta de uma execução anterior para comparar os mesmos controles.
As medidas de câmera usam a lente desenhada. No gelo separam-se o piso e a lâmpada
animada em quadros da simulação, sem interpolação.
"""
import argparse
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image

from campaign_start import ROOT, sha256
from test_camera_bees import fields
from test_remaster_stages import CASES, PROBE, graphics, play, require, sheet


PIER = r"earth\hub\pier"
BOX = [(3005, 1, 233, 0x4000), (3013, 1, 233), (3028, 128, 128)]
ROUTES = {
    "mola": (28, 0, PIER, BOX + [
        (3046, 1, 218), (3060, 1, 218, 0x4000), (3068, 1, 218), (3081, 128, 128),
        (3130, 128, 128, 0x4000), (3138, 128, 128)],
        [3000, 3037, 3050, 3060, 3070, 3080, 3090, 3110, 3130, 3150, 3170, 3200]),
    "fenda": (28, 0, PIER, BOX + [
        (3115, 1, 117), (3220, 128, 128), (3260, 255, 129), (3340, 128, 128),
        (3370, 128, 1), (3470, 128, 128), (3530, 128, 255), (3620, 128, 128)],
        [3110, 3150, 3230, 3286, 3300, 3328, 3329, 3338, 3355, 3356, 3360, 3400,
         3480, 3550, 3600, 3650]),
    "gelo": (7, 0, r"ice\hub\labext", [
        (2790, 0, 128), (2801, 128, 128), (2850, 128, 255), (2858, 128, 128),
        (2872, 0, 128), (2874, 128, 128)], [2780, 2830, 2860, 2900, *range(3010, 3370, 10)]),
}


def camera(folder, start, stop):
    samples = {}
    lens = None
    for line in (folder / "game.log").read_text(encoding="latin1").splitlines():
        if line.startswith("[camera.draw] frame="):
            lens = fields(line)
        hit = PROBE.match(line)
        if hit:
            tick = int(hit[1])
            if start <= tick <= stop:
                require(lens is not None, f"Sem diagnóstico da câmera em {tick}")
                samples[tick] = lens
            lens = None
    require(len(samples) == stop-start+1, f"Percurso incompleto em {folder}")
    pitch = {}
    distance = {}
    for tick, lens in samples.items():
        # The trace stores horizontal components only. Absolute elevation
        # avoids guessing the sign when the player passes above the camera.
        pitch[tick] = math.degrees(math.acos(min(1., math.hypot(*lens["view"]))))
        distance[tick] = math.dist(lens["eye"], lens["new"])

    def peak(fn):
        value, tick = max((fn(t), t) for t in range(start+1, stop+1))
        return {"value": round(value, 4), "tick": tick}

    return dict(start=start, stop=stop, distance_min=round(min(distance.values()), 4),
                pitch_step_deg=peak(lambda t: abs(pitch[t]-pitch[t-1])),
                lens_step=peak(lambda t: math.dist(samples[t]["new"], samples[t-1]["new"])),
                height_step=peak(lambda t: abs(samples[t]["new"][1]-samples[t-1]["new"][1])),
                distance_step=peak(lambda t: abs(distance[t]-distance[t-1])))


def brightness(folder, frames):
    images = []
    stationary = [rec for tick, rec in frames.items() if int(tick) >= 3010]
    require(len({(f["pos"], f["camera"]) for f in stationary}) == 1, "O personagem ou câmera se moveu")
    for rec in stationary:
        with Image.open(folder / "harness" / rec["file"]) as im:
            images.append(np.asarray(im.convert("L").resize((320, 180)), dtype=np.int16))
    stack = np.stack(images)

    def stats(rect):
        x, y, right, bottom = rect
        patch = stack[:, y:bottom, x:right]
        delta = np.abs(np.diff(patch, axis=0))
        return dict(roi=rect, max_average_delta=round(float(delta.mean((1, 2)).max()), 4),
                    max_fraction_over_25=round(float((delta > 25).mean((1, 2)).max()), 5),
                    mean_luma=round(float(patch.mean()), 3))

    return dict(count=len(images), floor=stats((110, 140, 240, 170)), lamp=stats((40, 28, 96, 91)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--exe", type=Path, default=ROOT / "PC/Crash Twinsanity.exe")
    parser.add_argument("--iso", type=Path)
    parser.add_argument("--against", type=Path)
    parser.add_argument("--env", action="append", default=[])
    parser.add_argument("--only", nargs="+", choices=tuple(ROUTES), default=list(ROUTES))
    args = parser.parse_args()
    args.exe = args.exe.resolve(strict=True)
    args.out = args.out.resolve()
    reference = json.loads((args.against / "report.json").read_text(encoding="utf8")) if args.against else None
    args.out.mkdir(parents=True)
    report = dict(exe_sha256=sha256(args.exe), stages={})
    settings = dict(TE_CAMERA_TRACE="1", TE_CAMERA_REMASTER="1")
    settings.update(graphics(args.env))
    boards = []
    for name in dict.fromkeys(args.only):
        print("Gravando", name, flush=True)
        folder = args.out / name
        CASES[name] = ROUTES[name]
        try:
            rec = play(args.exe, folder, name, settings, iso=args.iso)
        finally:
            del CASES[name]
        if name == "gelo":
            metrics = brightness(folder, rec["frames"])
        elif name == "mola":
            metrics = dict(spring=camera(folder, 3000, 3120), jump=camera(folder, 3125, 3200))
        else:
            metrics = dict(gap=camera(folder, 3260, 3380), exit=camera(folder, 3380, 3650))
        rec["metrics"] = metrics
        if reference:
            old = reference["stages"][name]
            for key in ("pad_sha256", "trace"):
                require(old[key] == rec[key], f"{name}: {key} divergiu da referência")
            rec["previous"] = old["metrics"]
            print("Antes", old["metrics"], flush=True)
        print("Atual", metrics, flush=True)
        report["stages"][name] = rec
        keys = list(rec["frames"])
        if name == "gelo":
            keys = keys[4::3]
        for i in range(0, len(keys), 4):
            group = {k: rec["frames"][k] for k in keys[i:i+4]}
            if reference:
                boards.append((name+" antes", args.against / name, group))
            boards.append((name, folder, group))
        (args.out / "report.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    sheet(args.out / "prancha.jpg", boards)


if __name__ == "__main__":
    main()
