"""Troque entre EN e PT-BR nas Opções do executável NTSC-U com o controle em três partidas.

Requer Windows, Python 3.11+ e Pillow. O jogo usa só o INI e o cartão de teste.
Exemplo: python tools/test_languages.py --exe "PC/Crash Twinsanity.exe"
"""
import argparse
from datetime import datetime
import json
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess

from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
INI = """game.text_language = english
game.speech_language = english
video.scale = 1
video.frame_rate = 60
video.interp = off
video.vsync = off
"""
KEYS = dict(START=8, UP=16, RIGHT=32, DOWN=64, LEFT=128, TRIANGLE=4096, CROSS=16384)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def padlog(direction, pages=False):
    # Não fixar idioma nem banco nos metadados do padlog.
    route = [(1300, "START")]
    if direction:
        route += [(1450, "DOWN"), (1470, "DOWN"), (1495, "CROSS"),
                  (1600, "DOWN"), (1620, "DOWN"), (1645, "CROSS"),
                  (1750, "DOWN"), (1850, direction),
                  (1980, "TRIANGLE")]
        if pages:
            # Ao voltar, o item selecionado ainda é Opções de jogo. Visite
            # vídeo e mods sem mudar valores nem abrir o seletor de fases.
            route += [(2120, "UP"), (2140, "UP"), (2170, "CROSS")]
            route += [(2320 + i * 20, "DOWN") for i in range(9)]
            route += [(2620, "TRIANGLE"), (2690, "DOWN"), (2710, "DOWN"),
                      (2730, "DOWN"), (2770, "CROSS"), (2910, "TRIANGLE"), (3030, "TRIANGLE")]
        else:
            route.append((2090, "TRIANGLE"))
    lines = ["# twinsanityevolved padlog v1", "1 0000 128 128 128 128"]
    for at, key in route:
        lines += [f"{at} {KEYS[key]:04X} 128 128 128 128 # {key}",
                  f"{at+4} 0000 128 128 128 128"]
    return "\n".join(lines) + "\n"


def stop_at(changed, pages):
    return "1450" if not changed else "3200" if pages else "2220"


def launch(exe, iso, out, name, direction, pages=False):
    run = out / name
    for subdir in ("frames", "harness"):
        (run / subdir).mkdir(parents=True)
    (run / "commands.padlog").write_text(padlog(direction, pages), encoding="ascii")
    shutil.copyfile(out / "settings.ini", run / "before.ini")
    env = {k: v for k, v in os.environ.items() if not k.startswith("TE_")}
    env.update(TE_GFX_HEADLESS="1", SDL_AUDIODRIVER="dummy", TE_GFX_DIAG_TEXT="1",
               TE_GFX_DUMP_DIR=f"{name}/frames", TE_GFX_DUMP_EVERY="40",
               TE_GFX_DUMP_FROM="1100", TE_GFX_DUMP_TO=stop_at(direction, pages))
    cmd = [str(exe)] + (["--iso", str(iso)] if iso else [])
    cmd += ["--deterministic", "--skip-movies", "--config", "settings.ini",
            "--no-sdl-input", "--no-kbm", "--no-audio", "--frame-rate", "60",
            "--trace-state", "--mc-dir", "mc", "--mods-dir", "mods",
            "--play-pad", f"{name}/commands.padlog", "--stop-at", stop_at(direction, pages),
            "--harness-out", f"{name}/harness"]
    print(name, flush=True)
    startup = subprocess.STARTUPINFO()
    startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startup.wShowWindow = subprocess.SW_HIDE
    with (run / "stdout.log").open("wb") as stdout, (run / "stderr.log").open("wb") as stderr:
        subprocess.run(cmd, cwd=out, env=env, stdout=stdout, stderr=stderr, check=True,
                       startupinfo=startup, creationflags=subprocess.CREATE_NO_WINDOW, timeout=180)
    shutil.copyfile(out / "settings.ini", run / "after.ini")
    return run


SCREENS = {
    "english": {
        "main": ["new game", "load game", "options"],
        "options": ["options", "graphic options", "sound options", "game options", "back"],
        "language": ["game options", "vibration : yes", "text language : en", "back"],
        "video": ["graphic options", "center screen", "resolution : 1x", "vsync : off", "frame rate : 60"],
        "video-scroll": ["graphic options", "fps overlay : off", "game rate : 60 hz", "back"],
        "mods": ["mods", "level select", "infinite lives : off", "speedrun mode : off", "back"],
    },
    "portuguese": {
        "main": ["novo jogo", "carregar", "opções"],
        "options": ["opções", "opções de vídeo", "opções de som", "opções de jogo", "voltar"],
        "language": ["opções de jogo", "vibração : sim", "idioma do texto : pt-br", "voltar"],
        "video": ["opções de vídeo", "centralizar tela", "resolução : 1x", "vsync : não", "limite de fps : 60"],
        "video-scroll": ["opções de vídeo", "mostrar fps : não", "ritmo do jogo : 60 hz", "voltar"],
        "mods": ["mods", "escolher fase", "vidas infinitas : não", "contra o tempo : não", "voltar"],
    },
}


def verify(run, before, after, extended=False):
    changed = before != after
    for phase, language in [("before", before), ("after", after)]:
        data = (run / f"{phase}.ini").read_text(encoding="utf8")
        for key, value in [("text", language), ("speech", "english")]:
            actual = re.findall(rf"^game\.{key}_language\s*=\s*(\w+)", data, re.M)
            require(actual == [value], f"{run.name}/{phase}.ini: {key} {actual}, esperado {value}")

    harness = run / "harness"
    meta = dict(line.split("=", 1) for line in (harness / "run.meta").read_text(
        encoding="utf8", errors="replace").splitlines() if "=" in line)
    for key, value in {"elf": "SLUS_209.09", "profile": "deterministic", "finalized": "1",
                       "language_rows_request": f"text={before},speech=english",
                       "boundaries": stop_at(changed, extended), "load_state": "",
                       "play_pad": f"{run.name}/commands.padlog"}.items():
        require(meta.get(key) == value, f"{key} inesperado em {run.name}")
    states = [row.split(",")[-1] for row in (harness / "state.trace").read_text().splitlines()]
    require(states[-2:] == ["Title", "MainMenu"] and "NewGame" not in states,
            f"O teste saiu do menu em {run.name}")
    source = "options menu" if changed else "name"
    require(f"-> text {after} by {source}:" in meta["language"]
            and "speech english by name: voice slot 0" in meta["language"],
            f"Idioma incorreto em {run.name}")
    # A fonte do jogo usa bytes de um único octeto para ç, ã e õ.
    log = (run / "stderr.log").read_text(encoding="latin1")
    if extended:
        require("54 menu labels" in log and "2 port rows" in log, "Banco de menus da RC06 ausente")
    writes = re.findall(r"language: game.text_language = (\w+), game.speech_language = english "
                        r"written to settings.ini", log)
    require(writes == ([after] if changed else []), f"Gravação inesperada em {run.name}")
    labels = {}
    for frame, label in re.findall(r"^\[te\.gfx\.diag\] present (\d+) text .* string '(.*)'$", log, re.M):
        labels.setdefault(int(frame), set()).add(label.lower())
    glyphs = {}
    for frame, missing, details in re.findall(
            r"^\[te\.text\.shape\] present (\d+) .* missing (\d+) (.*)$", log, re.M):
        require(missing == "0", f"Glifos ausentes em {run.name}, quadro {frame}")
        glyphs.setdefault(int(frame), set()).update(re.findall(r"a\d+:([0-9A-F]+)@", details))

    # frames.fhash mapeia o número de apresentação (base 1) para o ciclo do controle.
    cycles = [int(row.split(",")[0]) for row in (harness / "frames.fhash").read_text().splitlines()]
    frames = {int(p.stem.split("_")[-1]): p for p in (run / "frames").glob("frame_*.ppm")}
    pages = [(1420, "main", before)]
    if changed:
        pages += [(1580, "options", before), (1820, "language", before),
                  (1940, "language", after), (2060, "options", after)]
        if extended:
            pages += [(2260, "video", after), (2560, "video-scroll", after),
                      (2860, "mods", after), (3150, "main", after)]
        else:
            pages.append((2180, "main", after))
    shots = []
    for i, (target, page, language) in enumerate(pages, 1):
        frame = min(frames, key=lambda f: abs(cycles[f - 1] - target))
        at = cycles[frame - 1]
        seen = labels.get(frame, set())
        require(abs(at - target) <= 24 and set(SCREENS[language][page]) <= seen,
                f"{run.name} em b{at}: esperado {page}/{language}, encontrado {seen}")
        if page == "video":
            titles = (["proporção", "texturas", "tela"] if language == "portuguese"
                      else ["aspect ratio", "texture filter", "display mode"])
            for title in titles:
                require(any(item.startswith(title + " : ") for item in seen),
                        f"{run.name} em b{at}: falta a opção {title}")
        if page == "language":
            require(not any("speech language" in s or "idioma das vozes" in s for s in seen),
                    "O menu NTSC-U deve oferecer apenas o idioma do texto")
            if language == "portuguese":
                require({"00E7", "00E3", "00F5"} <= glyphs.get(frame, set()),
                        f"Faltam ç, ã ou õ no atlas de {run.name}")
        file = f"{i:02d}-{page}-{language}.png"
        with Image.open(frames[frame]) as img:
            require(img.size == (512, 448) and img.convert("L").getextrema()[1] > 100,
                    f"Captura inesperada em {run.name} b{at}")
            img.save(run / file)
        shots.append(dict(boundary=at, present=frame, file=file, labels=sorted(seen),
                          accents=sorted(glyphs.get(frame, set()))))
    return dict(run=run.name, build=meta["build_id"], text_before=before, text_after=after,
                speech="english", writes=writes, states=states, screens=shots)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, default=ROOT / "PC" / "Crash Twinsanity.exe")
    parser.add_argument("--iso", type=Path, help="ISO para testar uma versão sem disco embutido")
    parser.add_argument("--out", type=Path, help="Pasta nova para o relatório e as capturas")
    parser.add_argument("--pages", action="store_true", help="RC06. Conferir vídeo e mods após cada troca")
    args = parser.parse_args()
    exe = args.exe.resolve(strict=True)
    iso = args.iso.resolve(strict=True) if args.iso else None
    if not iso:
        with exe.open("rb") as src:
            src.seek(-32, 2)
            require(src.read(16) == b"TWINSANITYISO_01", "Versão sem ISO embutida. Informe --iso.")
    out = (args.out or ROOT / "analysis" / "rc06" / ("lang-test-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f"))).resolve()
    with exe.open("rb") as src:
        exe_hash = hashlib.file_digest(src, "sha256").hexdigest()
    print(out, flush=True)
    out.mkdir(parents=True)
    for name in ("mc", "mods"):
        (out / name).mkdir()
    (out / "settings.ini").write_text(INI, encoding="ascii")
    report = []
    for name, direction, before, after in [
        ("en-pt", "RIGHT", "english", "portuguese"),
        ("pt-en", "LEFT", "portuguese", "english"),
        ("en-reopen", None, "english", "english"),
    ]:
        run = launch(exe, iso, out, name, direction, args.pages)
        report.append(dict(verify(run, before, after, args.pages), exe_sha256=exe_hash))
    with exe.open("rb") as src:
        require(hashlib.file_digest(src, "sha256").hexdigest() == exe_hash, "Executável alterado durante o teste")
    (out / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                                     encoding="utf8")
    print("OK. EN -> PT-BR -> EN pelo controle. Idiomas mantidos ao reabrir.")


if __name__ == "__main__":
    main()
