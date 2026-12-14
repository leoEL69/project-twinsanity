"""Confere os rótulos PT-BR do primeiro espaço em cópias de um cartão de QA NTSC-U.

Sem --state, abre um cartão já salvo no Laboratório Glacial. Com --state, começa
na amostra b115800 da campanha em português, sobrescreve só a cópia e relê
o resultado pelo menu em outro processo. As capturas PPM ficam em harness.
"""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess

import numpy as np

from campaign_start import ROOT, inspect_run, read_pad, sha256

CARD = "mc-SLUS-20909"
SAVE = (116084, 116440, 116564, 117040, 117145)
LOAD = (1410, 1800, 1910, 2020, 2900)
ICE = r"levels\ice\hub\labext"


def bank(card):
    first, = card.rglob("Bank0.bin")
    return sha256(first)


def title_bounds(path):
    # A captura sem janela tem a imagem 16:9 no centro de um quadro 512x448.
    # Meça a tinta laranja do primeiro título, sem o contorno nem os ícones.
    # A margem acima identifica a antiga terceira linha sobre a pergunta.
    magic, size, depth, pixels = path.read_bytes().split(b"\n", 3)
    if (magic, size, depth) != (b"P6", b"512 448", b"255"):
        raise ValueError(f"Resolução de referência diferente em {path}")
    rgb = np.frombuffer(pixels, dtype=np.uint8).reshape(448, 512, 3)
    red, green, blue = rgb[117:155, 110:210].transpose(2, 0, 1)
    y, x = np.where((red > 130) & (green < red * .83) & (blue < green * .70))
    if not len(x):
        return None
    return [int(x.min()) + 110, int(y.min()) + 117, int(x.max()) + 110, int(y.max()) + 117]


def fits(box):
    # Área livre entre os ícones e abaixo da borda inferior da pergunta.
    return bool(box and 111 <= box[0] < 153 < box[2] <= 204 and 126 <= box[1] < box[3] <= 154)


def play(args, card, save):
    tag = "cardsave" if save else "cardload"
    out = args.out / tag
    out.mkdir()
    for name in ("harness", "mc", "mods"):
        (out / name).mkdir()
    target = out / CARD
    shutil.copytree(card, target)
    before = bank(target)
    pad = read_pad(args.pad_dir / ("save.padlog" if save else "load.padlog"))
    header = "# twinsanityevolved padlog v1\n# text-language=portuguese\n# speech-language=english\n"
    (out / "campaign.padlog").write_text(header + "".join(f"{k} {v}\n" for k, v in pad.items()), encoding="ascii")
    keys = SAVE if save else LOAD
    stop = 117830 if save else 3700
    cmd = [str(args.exe), "--deterministic", "--config", "none", "--no-audio", "--skip-movies",
           "--no-sdl-input", "--no-kbm", "--trace-state", "--trace-player", "1", "--mc-dir", "mc",
           "--mods-dir", "mods", "--play-pad", "campaign.padlog", "--stop-at", str(stop),
           "--text-language", "portuguese", "--speech-language", "english",
           "--harness-out", "harness", "--aspect", "16:9"]
    if save:
        cmd += ["--load-state", str(args.state)]
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("TE_")}
    env.update(TE_GFX_HEADLESS="1", TE_HARNESS_SAVE="1", TE_HARNESS_KEYS=",".join(map(str, keys)),
               TE_GFX_DIAG_TEXT="1")
    with (out / "stderr.log").open("wb") as log:
        proc = subprocess.run(cmd, cwd=out, env=env, stdin=subprocess.DEVNULL, stdout=log,
                              stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW, timeout=240)
    (out / "exit.txt").write_text(str(proc.returncode))
    run = inspect_run(out, stop)
    text = (out / "stderr.log").read_text(encoding="latin1")
    run.update(bank_before=before, bank_after=bank(target), frames=list(keys), title_boxes={})
    checks = run["checks"]
    checks["portuguese"] = "-> text portuguese by name:" in text
    checks["at_lab"] = ICE in run["last"] and run["last"].endswith("lives 15")
    checks["slot"] = (before != run["bank_after"]) if save else (before == run["bank_after"])
    checks["captures"] = all((out / "harness" / f"frame_{k:06d}.ppm").is_file() for k in keys)
    for tick in ((116440, 116564) if save else (1800, 1910)):
        image = out / "harness" / f"frame_{tick:06d}.ppm"
        run["title_boxes"][tick] = title_bounds(image) if image.is_file() else None
    checks["title_fit"] = all(fits(box) for box in run["title_boxes"].values())
    if save:
        checks["paused"] = [115838, "Paused"] in run["states"] and "gstate 15 " in run["last"]
    else:
        checks["cold_load"] = "savestate: loaded " not in text and [2618, ICE] in run["chunks"]
        checks["playing"] = [3070, "Playing"] in run["states"] and "gstate 12 " in run["last"]
        checks["full_title"] = "string 'laboratório~glacial'" in text
        checks["glyphs"] = not re.search(r"\[te\.text\.shape\].*?missing [1-9]", text)
    print(tag, run["title_boxes"], [k for k, v in checks.items() if not v] or "OK", flush=True)
    return run


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--exe", type=Path, default=ROOT / "PC/Crash Twinsanity.exe", help="Pacote com disco embutido")
    p.add_argument("--state", type=Path, help="Estado de teste at115800.ps2st da mesma versão")
    p.add_argument("--card", type=Path, help="Pasta mc-SLUS-20909 do cartão de teste a copiar")
    p.add_argument("--pad-dir", type=Path, default=ROOT / "analysis/campaign-start")
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    args.exe = args.exe.resolve()
    if args.state:
        args.state = args.state.resolve()
        args.card = args.card or args.state.parent / CARD
    if not args.card or not args.card.is_dir() or not args.exe.is_file() or (args.state and not args.state.is_file()):
        p.error("Confira o cartão de teste, o pacote e o estado de campanha")
    if args.out.exists() or args.out.resolve().is_relative_to(args.card.resolve()):
        p.error("Use uma pasta nova fora do cartão para guardar as capturas")
    args.out.mkdir(parents=True)
    # A campanha ainda pode estar avançando em paralelo. Congele uma cópia
    # e só entregue outra cópia ao jogo, inclusive na leitura a frio.
    source = args.out / "origem" / CARD
    shutil.copytree(args.card, source)
    report = dict(exe_sha256=sha256(args.exe), original_bank=bank(source))
    if args.state:
        report["save"] = play(args, source, True)
    saved = args.out / "cardsave" / CARD if args.state else source
    report["load"] = play(args, saved, False)
    report["checks"] = dict(original_unchanged=bank(source) == report["original_bank"],
                            slot_preserved=bank(saved) == report["load"]["bank_after"],
                            load=all(report["load"]["checks"].values()))
    if args.state:
        report["checks"]["save"] = all(report["save"]["checks"].values())
    report["ok"] = all(report["checks"].values())
    (args.out / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
    return int(not report["ok"])


if __name__ == "__main__":
    raise SystemExit(main())
