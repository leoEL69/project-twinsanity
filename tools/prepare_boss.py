"""Cria estados NTSC-U para bench_beach.py pela opção Carregar Jogo.

Use uma pasta nova. A preparação reproduz o controle desde o menu, verifica as
lutas e salva os estados no próprio executável informado. Não lê cartões do jogador.
Com --inspect ARQUIVO, apenas lista eventos de um log com TE_CUTSCENE_STARTS=1.
"""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess

import campaign_final as final
from campaign_start import ROOT, sha256
from test_stages import CARD, WARP


# Os intervalos terminam antes da câmera dirigida seguinte. Os três estados do
# trono usam a mesma tomada, sem restaurar um estado produzido por outra versão.
LEVELS = {
    "throne": (final.THRONE, 23, {
        "nina": ("nina.ps2st", 8860, 13305),
        "cortex": ("start.ps2st", 13920, 16056),
        "mecha": ("mecha.ps2st", 16861, 17317),
    }),
    "dingodile": (r"levels\school\boiler\boiler_6", 15, {
        "dingodile": ("start.ps2st", 5300, 8100),
    }),
}
DINGO_PAD = ROOT / "analysis/campaign-final/routes/dingodile-win.padlog"
MARKERS = {
    "nina": ("FINAL_BOSS_GENERATOR", 5813, 6),
    "cortex": ("FINAL_BOSS_TARGETABLE", 6055, 129),
    "mecha": ("act_MECHABANDICOOT", 5561, 31),
    "dingodile": ("act_CRASH", 297, 2),
}
EVENT = re.compile(r"^\[cs\.starts\] b (\d+): \S+ (\S+) r\d+ runs (\d+) <- (\S+)", re.M)


def events(text):
    result = {}
    for match in EVENT.finditer(text):
        tick, actor, graph, source = match.groups()
        if any(part in actor for part in ("FINAL_BOSS", "MECHABANDICOOT", "DINGODILE")) or (
                actor.endswith("act_CRASH") and graph == "297"):
            result.setdefault((actor, int(graph), source), []).append(int(tick))
    return result


def inspect(text):
    starts = events(text)
    if not starts:
        print("Nenhum evento do chefe no registro. Use TE_CUTSCENE_STARTS=1 durante a reprodução.")
    for (actor, graph, source), ticks in starts.items():
        print(f"{ticks[0]}–{ticks[-1]}  {len(ticks)}x  {actor}  {graph}  <- {source}")


def setup(folder, name):
    area, chapter, _ = LEVELS[name]
    folder.mkdir(parents=True, exist_ok=False)
    for child in ("mc", "mods"):
        (folder / child).mkdir()
    card = folder / "mc-SLUS-20909"
    shutil.copytree(CARD, card)
    # O port preserva o nome interno BESLES no diretório do cartão americano.
    slot = card / "mc0/BESLES-52568"
    final.check((slot / "BASLUS-20909").is_file(), "Cartão sintético americano ausente")
    bank = slot / "Bank0.bin"
    bank.write_bytes(WARP["warp"](bank.read_bytes(), area, 0xffff, WARP["CHARACTERS"]["crash"],
                                  dict(story=chapter, area=chapter, open=chapter)))
    pad = folder / "stage.padlog"
    if name == "throne":
        pad.write_text(final.padlog("main"), encoding="ascii")
    else:
        shutil.copyfile(DINGO_PAD, pad)
    (folder / "settings.ini").write_text(
        "game.text_language = english\ngame.speech_language = english\ngame.slide_steering = retail\n"
        "video.aspect = 4:3\nvideo.scale = 1\nvideo.texture_scale = 1x\n"
        "video.texture_filter = title\nvideo.vsync = off\nvideo.frame_rate = 60\n", encoding="ascii")


def verify(text, name):
    area, _, windows = LEVELS[name]
    final.check("region: NTSC-U SLUS-20909" in text and "memory card: mc-SLUS-20909" in text
                and "LoadingLevel (9) <- MainMenu (8)" in text, "Região, cartão ou carregamento incorretos")
    probes = {int(m[1]): (m[3], m[4], m[5]) for m in final.PROBE.finditer(text)}
    starts = events(text)
    verified = {}
    for phase, (file, start, stop) in windows.items():
        for tick in range(start, stop + 1):
            final.check(probes.get(tick) == ("0", "12", area),
                        f"{phase} fora de combate em {tick}, registro {probes.get(tick)}")
        suffix, graph, count = MARKERS[phase]
        hits = sorted(t for (actor, g, _), seq in starts.items() if actor.endswith(suffix) and g == graph
                      for t in seq if start < t <= stop)
        final.check(len(hits) == count, f"{phase} esperava {count} eventos {graph}, encontrou {len(hits)}")
        verified[phase] = dict(file=file, start=start, stop=stop, actor=suffix, graph=graph, events=hits)
    return verified


def prepare(exe, digest, folder, name):
    setup(folder, name)
    area, _, windows = LEVELS[name]
    stop = max(end for _, _, end in windows.values())
    cmd = [str(exe), "--config", "settings.ini", "--mc-dir", "mc", "--mods-dir", "mods",
           "--disc-speed", "console", "--deterministic", "--play-pad", "stage.padlog",
           "--no-kbm", "--no-sdl-input", "--no-audio", "--trace-player", "1", "--trace-state",
           "--stop-at", str(stop)]
    if name == "dingodile":
        cmd.append("--skip-movies")  # O trono depende da duração dos filmes de abertura e B04_A.
    for file, start, _ in windows.values():
        cmd += ["--save-state", f"{file}@{start}"]
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("TE_")}
    env.update(TE_GFX_HEADLESS="1", TE_CUTSCENE_STARTS="1", SDL_AUDIODRIVER="dummy")
    startup = subprocess.STARTUPINFO()
    startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startup.wShowWindow = subprocess.SW_HIDE
    log = folder / "game.log"
    with log.open("wb") as f:
        subprocess.run(cmd, cwd=folder, stdout=f, stderr=subprocess.STDOUT, check=True, timeout=480,
                       startupinfo=startup, creationflags=subprocess.CREATE_NO_WINDOW, env=env)
    text = log.read_text(encoding="latin1")
    final.check(f"--stop-at {stop} reached" in text, f"Fim inesperado em {log}")
    phases = verify(text, name)
    for phase, item in phases.items():
        file, start = item["file"], item["start"]
        final.check(f"saved {file} at boundary {start} " in text, f"Falha ao salvar {file}")
        item["save_sha256"] = sha256(folder / file)
        print(f"{phase}  --save {folder / file} --padlog {folder / 'stage.padlog'} --stop {item['stop']}", flush=True)
    main = next(item for item in phases.values() if item["file"] == "start.ps2st")
    result = dict(exe_sha256=digest, pad_sha256=sha256(folder / "stage.padlog"),
                  area=area, region="SLUS-20909", phases=phases, **main)
    (folder / "state.json").write_text(json.dumps(result, indent=2), encoding="utf8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--boss", choices=LEVELS, help="Por padrão prepara os dois chefes")
    parser.add_argument("--inspect", type=Path, metavar="LOG")
    args = parser.parse_args()
    if args.inspect:
        inspect(args.inspect.read_text(encoding="latin1"))
    else:
        if not args.exe or not args.out:
            parser.error("Informe --exe e --out ou use --inspect LOG")
        exe = args.exe.resolve(strict=True)
        digest = sha256(exe)
        for name in ([args.boss] if args.boss else LEVELS):
            prepare(exe, digest, args.out / name, name)
