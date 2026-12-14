"""Compare short, matched shots at the same camera position on an embedded PC build."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from campaign_start import ROOT, EXE, sha256


SHOTS = {
    "praia": (0, [1388, 2550, 2668, 2864, 3031, 3272, 3783]),
    "trilha": (8940, [9280, 9364, 9400]),
    "gruta": (35450, [36296, 36465, 37263]),
    "minas": (46600, [47145, 47265, 47325, 47355, 47385, 47445, 47505]),
    "fazenda": (100900, [101490, 101590, 101690]),
    "portal": (164940, [165288, 165408, 165458, 165488, 165508, 165528, 165558, 165588, 165648, 165748, 165986]),
    "navio": (193700, [193833, 193903, 193933, 193953, 193973, 194003, 194073]),
    "dirigivel": (238380, [238530, 238575, 238615, 238635]),
}


def render(exe, seeds, out, start, shots, scale, shadows, wide, *, iso=None, **options):
    out.mkdir(parents=True)
    for name in ("mc", "mods", "harness"):
        (out / name).mkdir()
    source = seeds / "campaign.padlog"
    shutil.copyfile(source, out / "campaign.padlog")
    profile = "16:9" if wide else "4:3"
    (out / "video.ini").write_text(
        f"video.aspect = {profile}\nvideo.scale = {scale}\nvideo.fullscreen = borderless\n"
        "video.fit_mode = fit\nvideo.texture_filter = bilinear\nvideo.frame_rate = 60\n"
        "video.vsync = off\nvideo.interp = off\ngame.camera_invert_x = on\ngame.camera_invert_y = on\n"
        "game.camera_precision = off\ngame.slide_steering = fixed\n"
        "game.text_language = portuguese\ngame.speech_language = english\n", encoding="ascii")
    cmd = [str(exe), "--config", "video.ini", "--mc-dir", "mc", "--mods-dir", "mods",
           "--trace-player", "1", "--trace-state", "--no-sdl-input", "--no-kbm", "--no-audio",
           "--play-pad", "campaign.padlog", "--deterministic", "--skip-movies", "--disc-speed", "console",
           "--harness-out", "harness", "--stop-at", str(max(shots) + 2),
           "--text-language", "portuguese", "--speech-language", "english"]
    if iso:
        cmd.extend(["--iso", str(iso.resolve(strict=True))])
    if start:
        state = seeds / f"at{start}.ps2st"
        cmd += ["--load-state", str(state.resolve(strict=True))]
        shutil.copytree(seeds / "mc-SLUS-20909", out / "mc-SLUS-20909")
    env = {k: v for k, v in os.environ.items() if not k.startswith("TE_")}
    env.update(TE_GFX_HEADLESS="1", TE_GFX_QA_HD="1", TE_HARNESS_SAVE="1",
               TE_HARNESS_KEYS=",".join(map(str, shots)), TE_GFX_SHADOW_DETAIL=str(int(shadows)),
               SDL_AUDIODRIVER="dummy", **options)
    with (out / "game.log").open("wb") as log:
        subprocess.run(cmd, cwd=out, env=env, stdout=log, stderr=subprocess.STDOUT,
                       check=True, timeout=300, creationflags=subprocess.CREATE_NO_WINDOW)
    log = (out / "game.log").read_bytes()
    poses = re.findall(rb"^\[probe\] @\d+ pos [^\r\n]+", log, re.M)
    if (not poses or f"--stop-at {max(shots)+2} reached".encode() not in log
            or f"at {scale}x = ".encode() not in log
            or b"skin shadow detail " + (b"on" if shadows else b"off") not in log):
        raise RuntimeError(f"Unexpected presentation settings or incomplete route in {out}")
    return dict(poses=len(poses), trace=hashlib.sha256(b"\n".join(poses)).hexdigest(),
                scale=scale, shadow_detail=shadows, aspect=profile)


def inspect(out, shots, wide):
    changes = {}
    w, h = (512, 288) if wide else (384, 288)
    sheet = Image.new("RGB", (w * 3, (h + 28) * len(shots)), "#10141b")
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.truetype("consola.ttf", 16)
    labels = ("Luz anterior 2x", "Luz nova 2x", "Luz nova 4x")
    for i, t in enumerate(shots):
        src = []
        for j, key in enumerate(("before", "normal", "hd")):
            with Image.open(out / key / "harness" / f"frame_{t:06d}.ppm") as shot:
                if shot.size != (1920, 1080):
                    raise RuntimeError("Capture size changed")
                im = shot.copy() if wide else shot.crop((240, 0, 1680, 1080))
            src.append(np.array(im, dtype=np.int16))
            x, y = j * w, i * (h + 28)
            draw.text((x + 8, y + 4), f"{t:06d}   {labels[j]}", fill="#e5ecfe", font=font)
            sheet.paste(im.resize((w, h), Image.Resampling.LANCZOS), (x, y + 28))
        delta = src[1] - src[0]
        yy, xx = np.where(np.any(delta != 0, axis=2))
        changes[t] = dict(pixels=len(xx), mean_delta=round(float(delta[yy, xx].mean()), 3) if len(xx) else 0,
                          max_delta=int(delta.max()), min_delta=int(delta.min()),
                          bounds=list(map(int, (xx.min(), yy.min(), xx.max(), yy.max()))) if len(xx) else None,
                          resolution_changes=int(np.any(src[2] != src[1], axis=2).sum()))
    sheet.save(out / "compare.jpg", quality=95, subsampling=0)
    return changes


def check_shadow(rc):
    """Check the known vertical shadow against the same frame without a shadow pass."""
    runs = [rc / "sombra" / k for k in ("0", "1", "none")]
    records = {}
    traces = []
    for folder in runs:
        log = (folder / "game.log").read_bytes()
        points = re.findall(rb"^\[probe\] @\d+ pos [^\r\n]+", log, re.M)
        if len(points) != 375 or b"[gl] area resolve: 2048x1792" not in log:
            raise ValueError("Incomplete or low-resolution ship capture")
        traces.append(hashlib.sha256(b"\n".join(points)).hexdigest())
    for tick in SHOTS["navio"][1]:
        rgb = []
        for folder in runs:
            with Image.open(folder / "harness" / f"frame_{tick:06d}.ppm") as shot:
                rgb.append(np.array(shot))
        before, after, off = rgb
        existing = np.any(before != off, axis=2)
        remainder = np.any(after != off, axis=2)
        changed = np.any(before != after, axis=2)
        records[tick] = dict(before=int(existing.sum()), after=int(remainder.sum()),
                             changed=int(changed.sum()), outside=int((changed & ~existing).sum()))
        if tick == 193953:
            face = np.s_[838:964, 936:1000]
            floor = np.s_[1040:1079, 650:1250]
            records[tick].update(wall_before=int(existing[face].sum()), wall_after=int(remainder[face].sum()),
                                 floor_before=int(existing[floor].sum()), floor_after=int(remainder[floor].sum()),
                                 floor_changed=int(changed[floor].sum()))
    jump = records[193953]
    checks = dict(trace=len(set(traces)) == 1, visible_before=jump["wall_before"] >= 7000,
                  wall_clear=jump["wall_after"] == 0,
                  floor_preserved=jump["floor_before"] > 1000 and jump["floor_changed"] == 0,
                  localized=not any(r["outside"] for r in records.values()))
    result = dict(ok=all(checks.values()), checks=checks, frames=records, trace=traces[0])
    (rc / "parede.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf8")
    print(checks, jump)
    if not result["ok"]:
        raise ValueError("Review the flagged parts of the ship image")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--exe", type=Path, default=EXE)
    p.add_argument("--seeds", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--shots", nargs="+", choices=SHOTS, required=True)
    args = p.parse_args()
    exe = args.exe.resolve(strict=True)
    game_hash = sha256(exe)
    for scene in args.shots:
        start, shots = SHOTS[scene]
        if scene == "minas" and not (args.seeds / "at46600.ps2st").exists():
            start = 46000
        out = args.out / scene
        wide = scene == "praia"
        runs = {}
        for label, scale, light in (("before", 2, False), ("normal", 2, True), ("hd", 4, True)):
            print(scene, label, flush=True)
            runs[label] = render(exe, args.seeds, out / label, start, shots, scale, light, wide)
        changes = inspect(out, shots, wide)
        ok = (len({v["trace"] for v in runs.values()}) == 1 and sha256(exe) == game_hash
              and any(row["resolution_changes"] for row in changes.values()))
        result = dict(ok=ok, exe_sha256=game_hash, runs=runs, changes=changes)
        (out / "report.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf8")
        if not ok:
            raise RuntimeError(f"Camera, rendering or trajectory differs in {scene}")


if __name__ == "__main__":
    main()
