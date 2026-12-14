"""Teste A/B da apresentação OpenGL em Windows com Python 3.10+, NumPy e Pillow.

python tools/test_sharp_scale.py --exe "PC/Crash Twinsanity.exe" --out analysis/sharp-en
python tools/test_sharp_scale.py --text-language portuguese --out analysis/sharp-pt
python tools/test_sharp_scale.py --inspect --out analysis/sharp-pt

A janela borderless usa o desktop de 1920x1080. O teste não muda a resolução.
Captura a imagem apresentada antes de cada boundary pedida, sem redimensionar.
As métricas de borda descrevem os dois quadros, sem estimar FPS ou preferência visual.
"""
import argparse
import csv
import hashlib
import json
import os
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
ISO = Path(os.environ.get("TWINSANITY_ISO", ROOT / "original/Crash Twinsanity (USA).iso"))
ENTRY = ROOT / "native/fixtures/padlogs/hub_entry_ntsc.padlog"
SIZE = (1920, 1080)
FRAMES = {"menu": 1388, "beach": 2668}
STOP = 2672


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def digest(path):
    with path.open("rb") as f:
        h = hashlib.sha256()
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
        return h.hexdigest()


def inputs(language, scale):
    pad = ENTRY.read_text(encoding="ascii")
    if language == "portuguese":
        pad, count = re.subn(r"(?m)^# language-bank=0.*$",
                             "# text-language=portuguese\n# speech-language=english", pad)
        require(count == 1, "Cabeçalho inesperado na gravação NTSC-U")
    ini = (f"video.aspect = 16:9\nvideo.fullscreen = borderless\nvideo.fit_mode = fit\n"
           f"video.scale = {scale}\nvideo.texture_filter = bilinear\nvideo.frame_rate = 60\n"
           f"video.vsync = off\nvideo.interp = off\ngame.text_language = {language}\n"
           "game.speech_language = english\ngame.slide_steering = retail\n")
    return pad, ini


def replay(args, out):
    require(os.name == "nt", "A captura exige Windows")
    exe, iso = args.exe.resolve(), args.iso.resolve()
    require(exe.is_file(), f"Executável ausente em {exe}")
    require(iso.is_file(), f"ISO ausente em {iso}")
    pad, ini = inputs(args.text_language, args.scale)
    command = [str(exe), "--iso", str(iso), "--deterministic", "--config", "settings.ini",
               "--no-audio", "--skip-movies", "--no-sdl-input", "--no-kbm",
               "--trace-state", "--trace-player", "1", "--mc-dir", "mc", "--mods-dir", "mods",
               "--play-pad", "entry.padlog", "--stop-at", str(STOP), "--harness-out", "harness"]
    if args.text_language == "portuguese":
        command.extend(["--text-language", "portuguese", "--speech-language", "english"])
    out.mkdir(parents=True, exist_ok=True)
    require(not any(out.iterdir()), f"Escolha uma pasta vazia ou use --inspect em {out}")
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("TE_")}
    env.update(TE_HARNESS_KEYS=",".join(map(str, FRAMES.values())), TE_HARNESS_SAVE="1")
    if args.offscreen:
        env.update(TE_GFX_HEADLESS="1", TE_GFX_QA_HD="1")
    manifest = dict(command=command, exe_sha256=digest(exe), text_language=args.text_language,
                    scale=args.scale, keys=env["TE_HARNESS_KEYS"], offscreen=args.offscreen)
    (out / "capture.json").write_text(json.dumps(manifest, indent=2), encoding="utf8")
    for mode, toggle in (("off", "0"), ("on", "1")):
        run = out / mode
        run.mkdir()
        for sub in ("mc", "mods", "harness"):
            (run / sub).mkdir()
        (run / "entry.padlog").write_text(pad, encoding="ascii")
        (run / "settings.ini").write_text(ini, encoding="ascii")
        print(f"Capturando {mode} em {run}", flush=True)
        with (run / "game.log").open("wb") as log:
            proc = subprocess.run(command, cwd=run, env=dict(env, TE_SHARP_SCALE=toggle),
                                  stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                                  creationflags=subprocess.CREATE_NO_WINDOW, timeout=args.timeout)
        require(proc.returncode == 0, f"Saída {proc.returncode}, veja {run / 'game.log'}")
        require(digest(exe) == manifest["exe_sha256"], "O executável mudou durante o teste")
        check_run(run, args.text_language)


def check_run(run, language):
    harness = run / "harness"
    meta = dict(line.split("=", 1) for line in (harness / "run.meta").read_text(
        encoding="utf8", errors="replace").splitlines() if "=" in line)
    for key, expected in dict(profile="deterministic", elf="SLUS_209.09", field_hz="60",
                              finalized="1", exit_status="0", boundaries=str(STOP)).items():
        require(meta.get(key) == expected, f"{run.name} requer {key}={expected}, obteve {meta.get(key)}")
    selected = meta.get("language", "")
    require(f"-> text {language} by " in selected and "; speech english by " in selected,
            f"{run.name} não selecionou o idioma pedido. Confira o pacote de idioma embutido ou a pasta de mods. {selected}")
    log = (run / "game.log").read_text(encoding="utf8", errors="replace")
    marker = re.search(r"\[gl\] sharp scale: .*", log)
    require(bool(marker) == (run.name == "on") and "sharp scanout unavailable" not in log,
            f"{run.name} sem confirmação do modo esperado. Confira o shader e a escala em {run / 'game.log'}")
    states = [(int(k), name) for k, _, name in csv.reader(
        (harness / "state.trace").read_text(encoding="ascii").splitlines())]
    for scene, expected in (("menu", "MainMenu"), ("beach", "Playing")):
        tick = FRAMES[scene]
        actual = next((name for k, name in reversed(states) if k <= tick), None)
        require(actual == expected, f"{run.name} b{tick} requer {expected}, obteve {actual}")
    probe = next((line for line in log.splitlines() if line.startswith("[probe] @2668 pos ")), "")
    require(" dead 0 " in probe and r" gstate 12 chunk levels\earth\hub\beach " in probe,
            f"{run.name} sem prova da praia em b2668. {probe}")
    hashes = [(int(k), h) for k, h in csv.reader(
        (harness / "frames.fhash").read_text(encoding="ascii").splitlines()) if int(h, 16)]
    require([k for k, h in hashes] == list(FRAMES.values()), f"Capturas inesperadas em {harness}")
    return dict(states=states, beach_probe=probe, settings=digest(run / "settings.ini"),
                padlog=digest(run / "entry.padlog"), sharp_log=marker[0] if marker else None,
                hashes=dict(hashes))


def stats(rgb):
    # Luma Rec. 709 em códigos de 8 bits, diferenças entre vizinhos, sem filtros.
    y = rgb[:, :, 0] * 0.2126 + rgb[:, :, 1] * 0.7152 + rgb[:, :, 2] * 0.0722
    dx, dy = np.diff(y, axis=1), np.diff(y, axis=0)
    return dict(mean_y=float(y.mean()), gradient_x_rms=float(np.sqrt(np.mean(dx ** 2))),
                gradient_y_rms=float(np.sqrt(np.mean(dy ** 2))),
                gradient_rms=float(np.sqrt(((dx ** 2).sum() + (dy ** 2).sum()) / (dx.size + dy.size))),
                rgb_sha256=hashlib.sha256(rgb.tobytes()).hexdigest())


def compare_arrays(off, on):
    a, b = stats(off), stats(on)
    delta = np.abs(on.astype(np.int16) - off)
    peak = delta.max(axis=2)
    changed = int(np.count_nonzero(peak))
    grad = a["gradient_rms"]
    return dict(off=a, on=b, changed_pixels=changed, changed_pct=100 * changed / peak.size,
                mae_rgb=float(delta.mean()), rmse_rgb=float(np.sqrt(np.mean(delta.astype(float) ** 2))),
                max_channel_delta=int(peak.max()), p95_pixel_max_delta=float(np.percentile(peak, 95)),
                mean_y_delta=b["mean_y"] - a["mean_y"],
                gradient_rms_change_pct=100 * (b["gradient_rms"] / grad - 1) if grad else None)


def read_frame(out, mode, scene, png):
    path = out / mode / "harness" / f"frame_{FRAMES[scene]:06d}.ppm"
    with Image.open(path) as image:
        require(image.size == SIZE and image.mode == "RGB",
                f"{path} tem {image.size} {image.mode}. O desktop deve apresentar 1920x1080 RGB.")
        if png:
            image.save(out / f"{scene}-{mode}.png")
        return np.asarray(image)


def inspect(out, png):
    manifest = json.loads((out / "capture.json").read_text(encoding="utf8"))
    runs = {mode: check_run(out / mode, manifest["text_language"]) for mode in ("off", "on")}
    for key in ("states", "beach_probe", "settings", "padlog"):
        require(runs["off"][key] == runs["on"][key], f"Divergência em {key} entre as duas execuções")
    comparisons = {}
    for scene, tick in FRAMES.items():
        stats_ab = compare_arrays(*(read_frame(out, mode, scene, png) for mode in ("off", "on")))
        comparisons[scene] = dict(boundary=tick, **stats_ab)
        print(f"{scene} b{tick} | {stats_ab['changed_pct']:.2f}% dos pixels mudaram | "
              f"MAE RGB {stats_ab['mae_rgb']:.3f} | maior diferença {stats_ab['max_channel_delta']} | "
              f"RMS do gradiente {stats_ab['off']['gradient_rms']:.4f} -> {stats_ab['on']['gradient_rms']:.4f}")
    ok = all(c["changed_pixels"] and c["off"]["gradient_rms"] and c["on"]["gradient_rms"]
             for c in comparisons.values())
    report = dict(ok=ok, resolution=SIZE, capture=manifest, runs=runs, scenes=comparisons)
    dest = out / "report.json"
    dest.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf8")
    print(dest)
    require(ok, "Quadro uniforme ou sem diferença entre os modos. Consulte report.json")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--exe", type=Path, default=ROOT / "PC/Crash Twinsanity.exe")
    parser.add_argument("--iso", type=Path, default=ISO)
    parser.add_argument("--out", type=Path, help="Pasta vazia para uma captura ou existente para --inspect")
    parser.add_argument("--text-language", choices=("english", "portuguese"), default="english")
    parser.add_argument("--scale", type=int, choices=(1, 2), default=2, help="Escala interna do jogo")
    parser.add_argument("--offscreen", action="store_true", help="Renderizar em 1920×1080 sem exibir a janela (RC07)")
    parser.add_argument("--timeout", type=int, default=180, help="Segundos por execução")
    parser.add_argument("--inspect", action="store_true", help="Recalcula o relatório sem iniciar o jogo")
    parser.add_argument("--no-png", action="store_true", help="Mantém só as capturas PPM originais")
    args = parser.parse_args()
    if args.inspect and not args.out:
        parser.error("--inspect requer --out")
    out = (args.out or ROOT / "analysis/sharp-scale" / datetime.now().strftime("%Y%m%d-%H%M%S")).resolve()
    if not args.inspect:
        replay(args, out)
    inspect(out, not args.no_png)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.TimeoutExpired) as exc:
        sys.exit(f"Falha no teste de escala. {exc}")
