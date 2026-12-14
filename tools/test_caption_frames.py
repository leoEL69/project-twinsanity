"""Compara a mesma abertura PT-BR com e sem legendas no executável portátil."""
import argparse
import json
import os
from pathlib import Path
import subprocess

from PIL import Image, ImageChops

from campaign_start import ROOT, sha256
from test_audio_sync import controls
from test_sharp_scale import inputs


# O contador de vídeo é de 30 Hz. O comando de pulo começa em b5650.
SHOTS = {3890: "antes", 4080: "primeira", 4900: "intervalo",
         4976: "segunda", 5382: "chamado", 5620: "acentos",
         5686: "duas-linhas", 5980: "retorno"}
SILENT = {"antes", "intervalo", "retorno"}


def run(exe, out, enabled):
    out.mkdir()
    for directory in ("mc", "mods", "harness"):
        (out / directory).mkdir()
    pad, _ = controls("movies", None, None)
    pad += "5650 0008 128 128 128 128\n5735 0000 128 128 128 128\n"
    (out / "input.padlog").write_text(pad, encoding="ascii")
    (out / "settings.ini").write_text(inputs("portuguese", 2)[1], encoding="ascii")
    env = {k: v for k, v in os.environ.items() if not k.startswith("TE_")}
    env.update(TE_GFX_HEADLESS="1", TE_GFX_QA_HD="1",
               TE_HARNESS_KEYS=",".join(map(str, SHOTS)), TE_HARNESS_SAVE="1",
               TE_CAPTION_TRACE="1", TE_CAPTIONS=str(int(enabled)), TE_SKIP_TRACE="1",
               SDL_AUDIODRIVER="dummy")
    cmd = [str(exe), "--deterministic", "--config", "settings.ini", "--no-sdl-input",
           "--no-kbm", "--mc-dir", "mc", "--mods-dir", "mods", "--play-pad", "input.padlog",
           "--stop-at", "6100", "--harness-out", "harness", "--text-language", "portuguese",
           "--speech-language", "english", "--trace-state"]
    with (out / "game.log").open("wb") as log:
        subprocess.run(cmd, cwd=out, env=env, stdout=log, stderr=subprocess.STDOUT, timeout=240,
                       creationflags=subprocess.CREATE_NO_WINDOW, check=True)
    text = (out / "game.log").read_text(encoding="utf8", errors="replace")
    if (text.count("progress=1000 ") != 1 or ("[caption]" in text) != enabled
            or "Playing (12) <- StartingPlay" not in text or "--stop-at 6100 reached" not in text):
        raise ValueError(f"Reprodução incompleta em {out}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, default=ROOT / "PC/Crash Twinsanity.exe")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    exe = args.exe.resolve()
    folder = args.out.resolve()
    folder.mkdir(parents=True, exist_ok=False)
    report = dict(exe_sha256=sha256(exe), frames={})
    for mode in ("off", "on"):
        run(exe, folder / mode, mode == "on")
    for tick, name in SHOTS.items():
        path = Path("harness") / f"frame_{tick:06d}.ppm"
        with Image.open(folder / "on" / path) as on, Image.open(folder / "off" / path) as off:
            if on.size != (1920, 1080) or on.size != off.size:
                raise ValueError(f"Resolução inesperada em {tick}")
            box = ImageChops.difference(on, off).getbbox()
            # O indicador de pulo no canto superior deve ser idêntico.
            ok = box is None if name in SILENT else bool(
                box and box[0] >= 40 and box[2] <= 1880 and box[1] >= 800 and box[3] <= 1050
                and box[2]-box[0] > 70 and box[3]-box[1] >= (50 if name == "duas-linhas" else 15))
            report["frames"][name] = dict(tick=tick, box=box, ok=ok)
            print(name, box, ok, flush=True)
            on.save(folder / f"{name}.png")
    report["ok"] = all(f["ok"] for f in report["frames"].values()) and sha256(exe) == report["exe_sha256"]
    (folder / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
    return int(not report["ok"])


if __name__ == "__main__":
    raise SystemExit(main())
