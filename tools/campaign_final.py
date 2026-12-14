"""Verifica a sala do trono, os filmes finais, os créditos e o retorno ao laboratório.

O teste começa em LOAD GAME com um cartão sintético no capítulo 23. O percurso
do trono ao pós-créditos usa apenas as entradas de controle. As repetições
de morte, Cortex, Mecha e pós-créditos partem de estados da execução principal.
Python 3.10+, Windows. Não lê a pasta de cartões do jogador.
"""
import argparse
import hashlib
import json
import math
import os
import re
import runpy
import shutil
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXE = Path(os.environ["TE_QA_EXE"]).resolve() if os.environ.get("TE_QA_EXE") else ROOT / "PC/Crash Twinsanity.exe"
ISO = Path(os.environ.get("TWINSANITY_ISO", ROOT / "original" / "Crash Twinsanity (USA).iso"))
NATIVE = ROOT / "native"
ENTRY = NATIVE / "fixtures/padlogs/cutscenes/19_5721.padlog"
CARD = ROOT / "analysis/native-baseline/mc-SLUS-20909"
OUT = ROOT / "analysis/campaign-final"
THRONE = r"levels\altearth\core\throne"
LAB = r"levels\ice\hub\labext"
MOVIES = ["VIVENDI", "TTIDENT", "B04_A", "H04_DA", "H04_DB"]
GRAPHS = [6515, 5725, 6517, 5727, 6519, 5729, 6521]
STOP = 39600
SAVES = dict(death=8860, cortex=13920, mecha=16861, post=39240)
PROBE = re.compile(r"^\[probe\] @(\d+) pos \(([^)]+)\).*? dead (\d+) .*? gstate (\d+) "
                   r"chunk (\S+) clock \d+ frame_time \d+ lives (\d+)$", re.M)


def check(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    digest = hashlib.sha256()
    with path.open("rb") as src:
        while block := src.read(1 << 20):
            digest.update(block)
    return digest.hexdigest()


JUMP, HAND, SHOT = 0x4000, 0x2000, 0x8000
RIGHT, LEFT, UP = (255, 128), (1, 128), (128, 1)
DIAGONAL, FORWARD, CENTER = (255, 255), (255, 1), (128, 128)


def nina_route():
    """Três subidas de Nina com salto e mão mecânica. O último par fica do outro lado."""
    moves = []

    def add(at, button=0, stick=CENTER):
        moves.append((at, button, *stick))

    def climb(t, direction, count):
        add(t, JUMP, direction)
        add(t + 10, 0, direction)
        add(t + 13, HAND, direction)
        add(t + 21)
        for i in range(count):
            b = t + 55 + 75 * i
            add(b, JUMP)
            add(b + 15)
            add(b + 23, HAND)
            add(b + 38)

    def cross(t, outward=RIGHT, inward=LEFT):
        add(t, 0, outward)
        add(t + 16, 0, inward)
        add(t + 30, JUMP, inward)
        add(t + 35, JUMP | HAND, inward)
        add(t + 50, 0, inward)
        add(t + 89, HAND, inward)
        add(t + 101)
        add(t + 109, SHOT)
        add(t + 118)
        add(t + 140, HAND)
        add(t + 156)

    add(8950, 0, RIGHT)
    climb(9190, DIAGONAL, 4)
    cross(9565)
    add(9750, 0, RIGHT)
    add(10091)
    add(10100, 0, FORWARD)
    add(10182, 0, RIGHT)
    climb(10260, RIGHT, 4)
    add(10651, HAND)
    add(10663)
    cross(10715)
    add(10900, 0, RIGHT)
    add(11161)
    add(11200, 0, FORWARD)
    add(11286, 0, RIGHT)
    climb(11440, DIAGONAL, 5)
    cross(11890, LEFT, RIGHT)
    add(12078, 0, RIGHT)
    add(12138, JUMP, RIGHT)
    add(12161, 0, RIGHT)
    add(12530, 0, FORWARD)
    add(12650, 0, RIGHT)
    add(13390)
    return moves


def cortex_route():
    """Cortex circula o primeiro braço e, contra o segundo, desvia a cada 192 ciclos."""
    turns = {13921: UP, 13981: CENTER, 14160: RIGHT, 14450: UP, 14460: CENTER,
             14612: RIGHT, 14902: UP, 14912: CENTER}
    for t in range(15050, 16010, 192):
        turns.update({t: RIGHT, t + 85: (60, 1), t + 95: CENTER})
    moves = []
    stick = CENTER
    for b in range(13921, 16010):
        stick = turns.get(b, stick)
        button = SHOT if (b - 13921) % 4 < 2 else 0
        if not moves or moves[-1][1:] != (button, *stick):
            moves.append((b, button, *stick))
    return moves + [(16010, 0)]


def padlog(mode):
    # O roteiro original é PAL, com vídeos pulados. Aqui os filmes rodam inteiros.
    src = ENTRY.read_text(encoding="utf8").split("# end at")[0]
    src = re.sub(r"^(\d{3,}) ", lambda m: f"{int(m[1])+1146} ", src, flags=re.M)
    events = []
    if mode == "death":
        events.extend([(9850, 0, *UP), (9980, 0)])
    else:
        if mode == "main":
            events.extend(nina_route())
        if mode in ("main", "cortex"):
            events.extend(cortex_route())
        if mode != "post":
            # Mecha Bandicoot dispara em pulsos de sete ciclos do motor.
            for i, b in enumerate(range(16862, 17352, 7)):
                events.append((b, SHOT if i % 2 == 0 else 0))
            events.append((17352, 0))
        events.extend([(39400, 0, *UP), (39416, 0)])
    for b, buttons, *axes in events:
        src += f"{b} {buttons:04x} " + " ".join(map(str, (axes+[128]*4)[:4])) + "\n"
    return src



def launch(root, mode, iso, start=None):
    directory = root / mode
    directory.mkdir()
    (directory / "mods").mkdir()
    mc = directory / "mc-SLUS-20909"
    shutil.copytree(CARD, mc)
    bank = mc / "mc0/BESLES-52568/Bank0.bin"
    warp = runpy.run_path(str(NATIVE / "tools/warp_save.py"))["warp"]
    bank.write_bytes(warp(bank.read_bytes(), THRONE, 0xffff, 0, dict(story=23, area=23, open=23)))
    (directory / "final.padlog").write_text(padlog(mode), encoding="utf8")
    env = {k: v for k, v in os.environ.items() if not k.startswith("TE_")}
    env.update(TE_GFX_HEADLESS="1", TE_GFX_NO_DRAW="1", TE_CUTSCENE_STARTS="1", TE_CUTSCENE_STATE="10")
    stop = 10100 if mode == "death" else STOP
    disc = ["--iso", str(iso)] if iso is not None else []
    args = [str(EXE), *disc, "--deterministic", "--config", "none", "--no-audio",
            "--no-sdl-input", "--no-kbm", "--trace-state", "--trace-player", "1",
            "--mc-dir", "mc", "--mods-dir", "mods", "--play-pad", "final.padlog", "--stop-at", str(stop)]
    if start is not None:
        args += ["--load-state", str(root / "main" / f"s{start}.ps2st")]
    else:
        for b in SAVES.values():
            args += ["--save-state", f"s{b}.ps2st@{b}"]
    si = subprocess.STARTUPINFO()
    si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    si.wShowWindow = subprocess.SW_HIDE
    with (directory/"stderr.log").open("wb") as err, (directory/"stdout.log").open("wb") as out:
        result = subprocess.run(args, cwd=directory, env=env, startupinfo=si, stdout=out, stderr=err,
                                timeout=300, creationflags=subprocess.CREATE_NO_WINDOW)
    (directory/"exit.txt").write_text(str(result.returncode))
    check(result.returncode == 0, f"{mode} terminou com código {result.returncode}")
    print(f"{mode} executado", flush=True)


def inspect(directory, mode):
    text = (directory / "stderr.log").read_text(encoding="utf8", errors="replace")
    stop = 10100 if mode == "death" else STOP
    check((directory / "exit.txt").read_text().strip() == "0", f"{mode} sem saída limpa")
    check(f"clock: {stop} boundaries" in text and "0 timeouts" in text and
          not re.search(r"wasm trap|invalid call_indirect|[1-9]\d* traps|GameOver", text), f"Erro em {mode}")
    calls = re.findall(r"^\[te.test\] b (\d+): ([^\r\n]+)", text, re.M)
    check(not calls, f"Intervenções inesperadas em {mode}")
    states = [(int(b), name) for b, name in re.findall(r"game state @ boundary (\d+): (\w+) \(", text)]
    probes = {int(b): (list(map(float, xyz.split())), int(d), int(gs), chunk, int(lives))
              for b, xyz, d, gs, chunk, lives in PROBE.findall(text)}
    graphs = {}
    story = []
    stage2 = []
    stage3 = []
    for data in re.findall(r"^\[cs.state\] (\{.*\})$", text, re.M):
        s = json.loads(data)
        # native/game/include/game/progress.h, union PlayState
        area = (s["play"] >> 21) & 31
        if not story or area != story[-1][1]:
            story.append((s["b"], area))
        for c in s["chunks"]:
            if c["c"] != THRONE:
                continue
            for actor in c["i"]:
                if not actor["n"].endswith("|act_FINAL_BOSS"):
                    continue
                for graph, node, _ in actor["r"][0] or []:
                    if graph in GRAPHS:
                        graphs.setdefault(graph, s["b"])
                    if graph == 5727 and node not in stage2:
                        stage2.append(node)
                    if graph == 5729 and node not in stage3:
                        stage3.append(node)
    movies = re.findall(r"movie: \\FMV\\(\w+)\.PSS;1 opened:", text)
    result = dict(states=states, story=story, graphs=graphs, movies=movies,
                  stage2_states=stage2, stage3_states=stage3, generators=text.count("runs 5813 "),
                  cortex_hits=text.count("runs 6055 <- CORTEXLASER"), mecha_fire=text.count("runs 5561 "),
                  pad_sha256=digest(directory/"final.padlog"), tests=[f"{s}@{b}" for b, s in calls])
    if mode == "death":
        check(5725 in graphs and any(name == "Restarting" for _, name in states)
              and probes[9702][3:] == (THRONE, 4) and probes[9000][-1] == 5
              and movies == ["B04_A"] and states[-1][1] == "Movie", "Não confirmou morte e reentrada")
        return result
    if mode != "post":
        check([s for s in story if s[1] in (23, 24)][-1][1] == 24
              and 23 in [v for _, v in story], "A história não avançou de 23 a 24")
        expected_graphs = {"main": GRAPHS, "cortex": GRAPHS[3:], "mecha": GRAPHS[-2:]}
        check(list(graphs) == expected_graphs[mode], f"Grafos inesperados {graphs}")
        if mode == "main":
            check(result["generators"] == 6, "Nina não destruiu os seis geradores")
        if mode in ("main", "cortex"):
            check(result["cortex_hits"] == 129 and 18 in stage2 and 14 in stage2,
                  "Cortex não completou as duas sequências de disparos")
        check(all(i in stage3 for i in (1, 5, 2, 6, 4, 7, 3)) and result["mecha_fire"] == 31,
              "Faltaram impactos da terceira fase")
        expected = MOVIES if mode == "main" else MOVIES[-2:]
        stats = re.search(r"opens=(\d+) failed=0 skipped=0 closes=(\d+) unknown=0; pictures decoded=(\d+)", text)
        check(movies == expected and stats and int(stats[1]) == int(stats[2]) == len(expected)
              and int(stats[3]) >= 3400, "Filmes finais incompletos")
        credits = next(b for b, name in states if name == "Credits")
        lab = next(b for b, name in states if b > credits and name == "Playing")
        check(lab - credits > 14000 and not any(n == "Restarting" for _,n in states), "Créditos incompletos")
        result.update(credits_start=credits, playing_again=lab, movie_frames=int(stats[3]))
    check(probes[STOP][1:] == (0,12,LAB,5) and story[-1][1] == 24, "Não retornou vivo ao laboratório")
    distance = math.dist(probes[39390][0], probes[STOP][0])
    check(distance > 1., "O jogador não se moveu após os créditos")
    result.update(post_chunk=LAB, movement=distance, final_xyz=probes[STOP][0])
    return result


def report(root):
    outputs = {mode: inspect(root / mode, mode) for mode in ("main", *SAVES)}
    for mode in ("cortex", "mecha", "post"):
        check(outputs["main"]["final_xyz"] == outputs[mode]["final_xyz"], "Posições finais divergentes")
        if mode != "post":
            check(outputs["main"]["credits_start"] == outputs[mode]["credits_start"], "Créditos divergentes")
    data = json.loads((root/"build.json").read_text(encoding="utf8"))
    data["scope"] = ("LOAD GAME de um cartão sintético no capítulo 23, três fases do chefe apenas com "
                     "controle, filmes, créditos e movimento no laboratório. Retomadas de estados em "
                     "testes separados. Sem percurso desde a praia, saída de som ou avaliação visual.")
    data["tests"] = outputs
    (root/"summary.json").write_text(json.dumps(data, indent=2, ensure_ascii=False)+"\n", encoding="utf8")
    print("OK", root/"summary.json")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    disc = parser.add_mutually_exclusive_group()
    disc.add_argument("--iso", type=Path, default=ISO)
    disc.add_argument("--embedded", action="store_true", help="Ler o disco do próprio executável")
    parser.add_argument("--run", help="Nome da subpasta em analysis/campaign-final")
    parser.add_argument("--report-only", action="store_true")
    args = parser.parse_args()
    name = args.run or time.strftime("run-%Y%m%d-%H%M%S")
    check(re.fullmatch(r"[A-Za-z0-9_-]+", name), "Nome de execução inválido")
    root = OUT / name
    if not args.report_only:
        iso = None if args.embedded else args.iso.resolve(strict=True)
        root.mkdir(parents=True, exist_ok=False)
        (root/"build.json").write_text(json.dumps(dict(exe=str(EXE), sha256=digest(EXE), iso=str(iso) if iso else None),
                                               indent=2), encoding="utf8")
        launch(root, "main", iso)
        for mode, b in SAVES.items():
            launch(root, mode, iso, b)
    report(root)


if __name__ == "__main__":
    main()
