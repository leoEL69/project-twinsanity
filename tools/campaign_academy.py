"""Academia do Mal na edição americana, em cenários independentes.

Cada teste parte de LOAD GAME em um cartão de teste separado. Os padlogs
resultam de treinos com estados salvos e foram verificados de uma vez só
por cenário. Nenhum estado salvo, teleporte ou evento artificial durante
estas reproduções. Os vídeos PSS são pulados e a saída de som fica desligada.
"""
import argparse
import hashlib
import json
import math
import re
import time
from concurrent.futures import ThreadPoolExecutor

import campaign_drive as cd

OUT = cd.ROOT / "analysis/campaign-final"
ROUTES = OUT / "routes"
CASES = {
    "tower": (18, r"rooftop\roofcor2", "nina", 13600, [6375, 6185, 6233, 2427, 2427, 2427],
              "De Nina no telhado a Cortex na torre, vitória sobre Madame Amberly e volta ao controle."),
    "boiler": (15, r"boiler\boiler_1", "crash", 4950, [6309],
               "Crash joga Cortex na máquina do Boiler Room. A cena termina e a partida continua."),
    "dingodile": (16, r"boiler\boiler_6", "crash", 6170, [5229, 6855, 4895, 5229],
                  "Entrada na luta, morte por projétil de Dingodile e retorno ao checkpoint do chefe."),
    "classroom": (17, r"crash\crashent", "crash", 4620, [1055, 4791, 57],
                  "Classroom Chaos, passagem por três setores, checkpoint e detonação da barreira de nitro."),
    "buschase": (18, r"rooftop\buschase", "nina", 4930, [6527, 1055, 6527],
                 "Começo da perseguição de ônibus, perda de uma vida e retomada como Nina."),
}


def play(name):
    chapter, level, character, stop, _, _ = CASES[name]
    return cd.drive(name, stop, cd.readpad(ROUTES / (name + ".padlog")),
                    chunk="levels\\school\\" + level, character=character,
                    second="cortex" if name == "boiler" else None, cs_interval=15,
                    story=dict(story=chapter, area=chapter, open=chapter))


def verify(folder, name):
    chapter, level, character, stop, events, description = CASES[name]
    d = folder / name
    meta = json.loads((d / "result.json").read_text(encoding="utf8"))
    log = (d / "err.log").read_text(encoding="utf8", errors="replace")
    pad = (d / "route.padlog").read_bytes()

    def require(ok, why):
        if not ok:
            raise ValueError(f"{name} / {why}")

    require(pad == (ROUTES / f"{name}.padlog").read_bytes(), "controles diferentes")
    require(meta["complete"] and meta["rc"] == 0 and f"--stop-at {stop} reached" in log
            and "[te.test]" not in log and "--load-state" not in meta["cmd"], "execução interrompida ou assistida")
    maps = [p.rsplit("\\", 1)[-1] for p in meta["visited"]]
    require(maps[0] == level.rsplit("\\", 1)[-1], "mapa de entrada")
    require(meta["end"][0] == stop and not meta["end"][3], "sem controle no final")
    hits = [(int(b), int(g), src) for b, g, src in
            re.findall(r"^\[cs.starts\] b (\d+): .*? r0 runs (\d+) <- (\S+)", log, re.M)
            if src != "-" and int(b) > 2400]
    cursor = iter(hits)
    seen = []
    for graph in events:
        event = next((hit for hit in cursor if hit[1] == graph), None)
        require(event, f"evento ausente {graph}")
        seen.append(event)
    life = int(re.search(rf"^\[probe\] @{stop} .* lives (\d+)$", log, re.M)[1])
    states = [(int(b), label) for b, label in re.findall(r"game state @ boundary (\d+): (\w+) \(", log)
              if int(b) > 2400]
    resets = sum(label == "Restarting" for _, label in states)
    expected = int(name in ("dingodile", "buschase"))
    require(resets == expected and life == 5 - expected, "vidas ou reinícios inesperados")
    story = []
    for data in re.findall(r"^\[cs.state\] (\{.*\})$", log, re.M):
        state = json.loads(data)
        # PlayState.story em native/game/include/game/progress.h
        value = (state["play"] >> 21) & 31
        if state["b"] > 2500 and (not story or story[-1][1] != value):
            story.append((state["b"], value))
    result = dict(scope=description, chapter=chapter, character=character, maps=maps, states=states, story=story,
                  events=seen, lives=life, end=meta["end"], exe_sha256=meta["exe_sha256"],
                  pad_sha256=hashlib.sha256(pad).hexdigest())
    if name == "tower":
        require(maps == ["roofcor2", "amberly"], "passagem para a torre")
        require("NINA" in seen[0][2] and "CORTEX" in seen[1][2], "troca de personagem")
        phases = [b for b, event, _ in seen if event == 2427]
        contacts = [b for b, g, src in hits if g == 2481 and src == "CORTEXLASER"]
        counts = [sum(a < b < z for b in contacts) for a, z in zip([0] + phases, phases)]
        require(counts == [6, 12, 18] and len(contacts) == 36, "objetos da luta")
        require(any(a == 18 for _, a in story) and story[-1][1] == 19, "história não avançou")
        require(any(b > phases[-2] and s == "Watching" for b, s in states)
                and any(b > phases[-1] and s == "Playing" for b, s in states), "desfecho não confirmado")
        xyz = {int(b): list(map(float, p.split())) for b, p, _, _, _ in cd.PROBE.findall(log)}
        distance = math.dist(xyz[13390], xyz[stop])
        require(distance > 1, "sem movimento após vencer")
        result.update(objects_per_rope=counts, movement_after_fight=distance)
    elif name == "classroom":
        require(maps == ["crashent", "crgpa01", "crgpa02"] and "runs 57 <- DETONATOR_CRATE" in log,
                "passagem por Classroom Chaos")
    elif name == "dingodile":
        require(seen[-2][2] == "DINGODILE_PROJECTILE" and "INVISIBLE_CHECKPOINT" in seen[-1][2],
                "origem da morte ou da retomada")
    elif name == "boiler":
        require("BALL_MACHINE" in seen[0][2] and any(b > 4500 and s == "Playing" for b, s in states),
                "cena da máquina")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", default=time.strftime("academy-%Y%m%d-%H%M%S"))
    parser.add_argument("--report-only", action="store_true")
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9_-]+", args.run):
        parser.error("Nome de execução inválido")
    folder = OUT / args.run
    if not args.report_only:
        folder.mkdir(exist_ok=False)
        cd.QA = folder
        with ThreadPoolExecutor(max_workers=2) as pool:
            list(pool.map(play, CASES))
    data = dict(scope="Testes separados com controles gravados, cartão sintético e filmes pulados.",
                cases={name: verify(folder, name) for name in CASES})
    path = folder / "summary.json"
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    print("OK", path)


if __name__ == "__main__":
    main()
