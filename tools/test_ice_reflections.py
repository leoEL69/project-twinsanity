"""Verifica o reflexo no chão de Iceberg Lab durante um passo e a parada.

Cada amostra inclui as duas imagens originais e a imagem intermediária.
O teste mede escurecimentos passageiros na faixa de gelo abaixo dos pés.
"""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess

import numpy as np
from PIL import Image

from campaign_start import sha256
from test_remaster_stages import PROFILE, controls, require


START, END = 2582, 2627
STEPS = [(2754, 128, 0), (2773, 128, 128)]
AREA = r"levels\ice\hub\labext"
STOP = END + 209


def capture(exe, folder, iso):
    folder.mkdir(parents=True)
    for name in ("mc", "mc-SLUS-20909", "mods", "frames"):
        (folder / name).mkdir()
    (folder / "mc-SLUS-20909/campaign.clear").write_text("Twinsanity 24\n", encoding="ascii")
    profile = PROFILE.replace("frame_rate = 60", "frame_rate = 180").replace("interp = off", "interp = on")
    (folder / "video.ini").write_text(profile.replace("bilinear", "sharp") + "video.texture_scale = 16x\n", encoding="ascii")
    (folder / "input.padlog").write_text(controls(7, STEPS, STOP), encoding="ascii")
    cmd = [str(exe.resolve(strict=True)), "--config", "video.ini", "--mc-dir", "mc", "--mods-dir", "mods",
           "--play-pad", "input.padlog", "--trace-player", "1", "--trace-state", "--disc-speed", "console",
           "--text-language", "portuguese", "--speech-language", "english", "--no-kbm", "--no-sdl-input",
           "--no-audio", "--skip-movies", "--stop-at", str(STOP), "--deterministic", "--frame-rate", "180"]
    if iso:
        cmd += ["--iso", str(iso.resolve(strict=True))]
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("TE_")}
    env.update(TE_GFX_HEADLESS="1", TE_GFX_QA_HD="1", TE_GFX_RENDER_THREAD="1",
               TE_GFX_INTERP="1", TE_GFX_INTERP_PROBE="1", TE_GFX_INTERP_DIAG="1",
               TE_GFX_DUMP_DIR="frames", TE_GFX_DUMP_EVERY="1",
               TE_GFX_DUMP_FROM=str(START), TE_GFX_DUMP_TO=str(END),
               TE_CAMERA_REMASTER="1", TE_CAMERA_VERTICAL_QA="1", SDL_AUDIODRIVER="dummy")
    with (folder / "game.log").open("wb") as log:
        subprocess.run(cmd, cwd=folder, env=env, stdout=log, stderr=subprocess.STDOUT,
                       creationflags=subprocess.CREATE_NO_WINDOW, timeout=240, check=True)


def floor(path):
    with Image.open(path) as image:
        require(image.size == (1920, 1080) and image.mode == "RGB", f"Formato inesperado em {path}")
        # Average small blocks to suppress subpixel changes as the camera settles.
        strip = image.crop((0, 870, 1920, 1080)).convert("L")
        return np.asarray(strip.resize((480, 52), Image.Resampling.BOX), dtype=np.int16)


def measure(folder):
    log = (folder / "game.log").read_text(encoding="utf8", errors="replace")
    for marker in (f"[practice] chapter=7 checkpoint=0 chunk={AREA}", "headless, render thread on",
                   "frame rate 180 (the frames between two pictures interpolated)",
                   f"--stop-at {STOP} reached", "site; 0 traps)"):
        require(marker in log, f"Falta {marker!r} em {folder}")
    probes = {int(n) for n, count in re.findall(r"\[te.gfx.interp\] probe (\d+): (\d+) projected vertices", log)
              if int(count) > 0}
    frames = folder / "frames"
    previous = floor(frames / f"frame_{START:06d}.ppm")
    dark, levels, base = [], [], []
    for n in range(START + 1, END + 1):
        require(n in probes, f"Sem interpolação na imagem {n}")
        current = floor(frames / f"frame_{n:06d}.ppm")
        half = floor(frames / f"frame_{n:06d}_i500.ppm")
        dark.append(float((np.minimum(previous, current) - half > 15).mean() * 100))
        levels.append(float(half.mean()))
        base.append(float(current.mean()))
        previous = current
    # Reject disabling the reflection entirely, even if every image is stable.
    return dict(pairs=len(dark), mean_dark_percent=float(np.mean(dark)), max_dark_percent=max(dark),
                min_half_luma=min(levels), mean_base_luma=float(np.mean(base)),
                worst_picture=START + 1 + int(np.argmax(dark)),
                ok=max(dark) < 2 and np.mean(dark) < .25 and min(levels) > 205 and min(base) > 205)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, required=True)
    parser.add_argument("--iso", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    capture(args.exe, args.out, args.iso)
    result = measure(args.out)
    result["exe_sha256"] = sha256(args.exe)
    (args.out / "report.json").write_text(json.dumps(result, indent=2), encoding="utf8")
    print(result)
    return int(not result["ok"])


if __name__ == "__main__":
    raise SystemExit(main())
