"""Compara imagens do jogo portátil com os mesmos comandos e a escala 2×."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

import numpy as np
from PIL import Image
from campaign_start import ROOT, read_pad, sha256
from test_sharp_scale import SIZE, compare_arrays, inputs, require


FRAMES = {1388: "menu", 2668: "praia", 2864: "corrida", 3031: "trilha",
          3272: "retomada", 3783: "ilha"}


def render(exe, folder, pad, flags):
    folder.mkdir()
    for name in ("harness", "mc", "mods"):
        (folder / name).mkdir()
    (folder / "video.ini").write_text(inputs("portuguese", 2)[1], encoding="ascii")
    (folder / "route.padlog").write_text(pad, encoding="ascii")
    cmd = [str(exe), "--config", "video.ini", "--play-pad", "route.padlog", "--deterministic",
           "--skip-movies", "--trace-player", "1", "--trace-state", "--mc-dir", "mc", "--mods-dir", "mods",
           "--no-sdl-input", "--no-kbm", "--no-audio", "--stop-at", "3830", "--harness-out", "harness"]
    env = {k: v for k, v in os.environ.items() if not k.startswith("TE_")}
    env.update(TE_GFX_HEADLESS="1", TE_GFX_QA_HD="1",
               TE_HARNESS_KEYS=",".join(map(str, FRAMES)), TE_HARNESS_SAVE="1", TE_TEXTURE_TRACE="1", **flags)
    with (folder / "game.log").open("wb") as stream:
        subprocess.run(cmd, cwd=folder, env=env, stdout=stream, stderr=subprocess.STDOUT,
                       check=True, timeout=180, creationflags=subprocess.CREATE_NO_WINDOW)
    text = (folder / "game.log").read_text(encoding="utf8", errors="replace")
    trajectory = re.findall(r"^\[probe\] @\d+ pos .*", text, re.M)
    require(len(trajectory) > 2000 and "-> text portuguese by " in text
            and "--stop-at 3830 reached" in text and "gstate 12 " in trajectory[-1], "Rota incompleta")
    degree = "off" if flags.get("TE_GFX_JOINT_LIGHT") == "0" else "on"
    require(f"[te.gfx] joint lighting {degree}," in text, "Iluminação divergente")
    counters = re.findall(r"\[te.texture\].*?Total (\d+),.*?retained (\d+) B, fallback (\d+),", text)
    if flags.get("TE_TEXTURE_2X") == "0":
        require(not counters and "texture reconstruction: 2x" not in text, "Texturas ativas na referência")
    else:
        require("texture reconstruction: 2x" in text and counters
                and all(int(f) == 0 and int(b) <= 24 * 1024**2 for _, b, f in counters),
                "Reconstrução de textura ou limite do cache")
    return dict(poses=len(trajectory), trace=hashlib.sha256("\n".join(trajectory).encode()).hexdigest(),
                states=sha256(folder / "harness/state.trace"), reconstructions=max((int(c[0]) for c in counters), default=0))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, default=ROOT / "PC/Crash Twinsanity.exe")
    parser.add_argument("--pad", type=Path, default=ROOT / "analysis/campaign-start/new-game.padlog")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    pad = ("# twinsanityevolved padlog v1\n# text-language=portuguese\n# speech-language=english\n"
           + "".join(f"{k} {v}\n" for k, v in read_pad(args.pad).items() if k <= 3830))
    exe = args.exe.resolve()
    report = dict(exe_sha256=sha256(exe), pad_sha256=sha256(args.pad), runs={}, images={})
    for mode, flags in (("base", dict(TE_TEXTURE_2X="0", TE_GFX_JOINT_LIGHT="0")),
                        ("textures", dict(TE_GFX_JOINT_LIGHT="0")), ("auto", {})):
        result = render(exe, args.out / mode, pad, flags)
        print(mode, result, flush=True)
        report["runs"][mode] = result
    for tick, label in FRAMES.items():
        arrays = {}
        for mode in report["runs"]:
            file = args.out / mode / "harness" / f"frame_{tick:06d}.ppm"
            with Image.open(file) as img:
                require(img.size == SIZE and img.mode == "RGB", str(file))
                arrays[mode] = np.asarray(img)
                if mode != "textures":
                    img.save(args.out / f"{label}-{mode}.png")
        textures = compare_arrays(arrays["base"], arrays["textures"])
        lights = compare_arrays(arrays["textures"], arrays["auto"])
        report["images"][label] = dict(tick=tick, textures=textures, lighting=lights)
        print(label, textures["changed_pixels"], lights["changed_pixels"], flush=True)
    report["ok"] = (len({(r["trace"], r["states"]) for r in report["runs"].values()}) == 1
                    and all(i["textures"]["changed_pixels"] for i in report["images"].values())
                    and any(i["lighting"]["changed_pixels"] for i in report["images"].values())
                    and sha256(exe) == report["exe_sha256"])
    (args.out / "report.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf8")
    return int(not report["ok"])


if __name__ == "__main__":
    raise SystemExit(main())
