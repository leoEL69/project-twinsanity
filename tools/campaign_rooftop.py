"""Reproduzir a rota contínua desde Dingodile até os telhados ou a décima dimensão.

A rota começa em LOAD GAME com cartão sintético do capítulo 15. Todos os
comandos durante a reprodução vêm de um único padlog. Os trechos foram
treinados com estados salvos. Os filmes PSS são pulados. A verificação da
primeira parte usa como referência o controle de campaign_dingodile.py --dorm.
"""
import argparse
import hashlib
import json
import re
import time

import campaign_drive as cd
from campaign_dingodile import OUT, DORM, START, observe

ROOF = DORM + ["roof02", "roof03", "roof04"]
BUS = ROOF + ["roof05", "roofcor1", "buschase"]
TOWER = BUS + ["roofcor2", "amberly"]
HOME = TOWER + ["ambercor", "schship", "labext", "ptcorr", "psycho", "ptexit", "l10start"]
HOME_PATH = [
    r"levels\school\madame\amberly", r"levels\school\madame\ambercor",
    r"levels\school\sch_hub\sch_hub", r"levels\school\sch_hub\schship",
    r"levels\ice\hub\labext", r"levels\ice\hub\ptcorr", r"levels\ice\hub\psycho",
    r"levels\altearth\lab\psycho", r"levels\altearth\lab\ptexit",
    r"levels\altearth\lab\labext", r"levels\altearth\rockslid\l10start",
]


def require(ok, msg):
    if not ok:
        raise ValueError("Rooftop Rampage / " + msg)


def verify(folder, name, stop, maps):
    case = folder / name
    meta = json.loads((case / "result.json").read_text(encoding="utf8"))
    log = (case / "err.log").read_text(encoding="utf8", errors="replace")
    pad = (case / "route.padlog").read_bytes()
    require(pad == (OUT / "routes" / (name + ".padlog")).read_bytes(), "controle divergente")
    reference = cd.readpad(OUT / "routes/dingodile-dorm.padlog")
    keys = cd.readpad(case / "route.padlog")
    require({b: v for b, v in keys.items() if b <= 57900} == reference,
            "controles da luta e de Classroom Chaos")
    require(meta["complete"] and meta["rc"] == 0 and meta["initial"] == START
            and f"--stop-at {stop} reached" in log, "execução incompleta")
    require("--play-pad" in meta["cmd"] and not {"--load-state", "--autopilot"}.intersection(meta["cmd"])
            and "[te.test]" not in log, "execução assistida")
    chunks = {}
    for k, b in meta["visited"].items():
        chunks.setdefault(k.rsplit("\\", 1)[-1], b)
    require(list(chunks) == maps and meta["end"][0] == stop and meta["end"][2] == maps[-1],
            "sequência de salas ou fim da partida")
    require(not meta["dead"] and not re.search(r"runs (4975|4895|6945|6949|1621) |: Restarting \(", log),
            "dano, morte ou retomada")
    observations, story = observe(log)
    events = [(int(b), obj.split("|")[-1], int(g), src.split("|")[-1])
              for b, obj, g, src in re.findall(
                  r"^\[cs\.starts\] b (\d+): \S+ (\S+) r0 runs (\d+) <- (\S+)", log, re.M)]

    def hits(actor, graph, cause=None, low=0, high=stop):
        return [b for b, obj, g, src in events
                if low <= b <= high and g == graph and obj.startswith(actor)
                and (cause is None or cause == src)]

    def lives(b):
        result = re.search(rf"^\[probe\] @{b} .* lives (\d+)$", log, re.M)
        require(result, "amostra de vidas ausente")
        return int(result[1])

    nina = chunks["roof01"]
    room = chunks["roof04"]
    ceilings = hits("act_NINA", 1491)
    walls = hits("act_NINA", 1477)
    spinners = hits("ROOFTOP_WEATHER_VANE_SPINNER", 3301, "act_NINA")
    gargoyles = hits("act_ROOFTOP_GARGOYLE", 3209, "ROOFTOP_WEATHER_VANE_SPINNER")
    bells = hits("act_ROOFTOP_BELL", 3147, "NINAHAND")
    drones = hits("act_DRONE_", 4167, "act_NINA", nina)
    zombies = hits("act_SCHOOL_ZOMBOT", 3153, "act_NINA", nina)
    blue = hits("GEM_BLUE", 4691, "act_NINA")
    clear = hits("GEM_CLEAR", 4691, "act_NINA")
    saved = hits("CHECKPOINTCRATE", 1055, "act_NINA")
    levels = hits("LEVELCRATE", 1193, "act_NINA")

    require(len(observations["boss_damage"]) == 4 and [stage for _, stage in story[:3]] == [15, 16, 17]
            and lives(57900) == 9, "Dingodile e progresso na escola")
    require(len(blue) == len(clear) == 1 and nina < blue[0] < chunks["roof02"] < chunks["roof03"]
            < clear[0] < room and lives(71140) == 10, "gemas azul e transparente")
    require(sum(nina <= b < room for b in ceilings) == 17 and sum(nina <= b < room for b in walls) == 14,
            "ganchos dos três primeiros segmentos")
    require(sum(nina <= b < room for b in zombies) == 5 and len(drones) >= 14,
            "inimigos nos telhados")
    require(len(spinners) >= 2 and len(gargoyles) >= 2 and len(bells) >= 2 and spinners[0] < gargoyles[0]
            < blue[0] < bells[0] < clear[0] < bells[1] < spinners[1] < gargoyles[1] < room,
            "cataventos, gárgulas e sinos")
    observations.update(wall_grapples=walls, overhead_grapples=ceilings, weather_vanes=spinners,
                        gargoyles=gargoyles, bells=bells, drones=drones, zombots=zombies,
                        checkpoints=saved, level_crates=levels, blue_gem=blue, clear_gem=clear)
    scope = ("Desde Dingodile até a entrada de roof04, passando por Classroom Chaos e pelos três "
             "primeiros setores de Rooftop Rampage com Nina.")
    if "roof05" in chunks:
        high = chunks["roofcor1"]
        low = chunks["roof05"]
        purple = hits("GEM_PURPLE", 4691, "act_NINA")
        rats = hits("GLOBAL_RAT", 1785, "act_NINA", low, high)
        iron = hits("IRONSWITCHCRATE", 77, "act_NINA", low, high)
        require(sum(low <= b < high for b in walls) == 13 and sum(low <= b < high for b in ceilings) == 10,
                "ganchos e segunda torre de roof05")
        require(len(iron) == len(purple) == 1 and sum(low <= b < high for b in saved) == 3
                and len(bells) >= 4 and low < iron[0] < purple[0] < bells[2] < bells[3] < high,
                "caixas, gema roxa e sinos de roof05")
        require(len(rats) >= 7 and sum(high <= b < chunks["buschase"] for b in zombies) >= 2,
                "ratos e zumbis no fim dos telhados")
        observations.update(iron_switch=iron, rooftop_purple=purple, rats=rats)
        scope = ("Desde Dingodile até a entrada de buschase, cobrindo Classroom Chaos, cinco setores "
                 "de Rooftop Rampage e o corredor da escola. A perseguição do ônibus ainda não começou.")
    if "roofcor2" in chunks:
        low = chunks["buschase"]
        high = chunks["roofcor2"]
        chase = hits("act_BUSCHASE_CUTSCENE_DIRECTOR", 6527, "act_NINA")
        start = hits("act_ROOFTOP_BUS", 4703, "act_BUSCHASE_CUTSCENE_DIRECTOR")
        fallen = hits("act_ROOFTOP_GROUNDBLOCK", 4713, "act_ROOFTOP_BUS")
        bridge = hits("IRONSWITCHCRATE", 77, "act_NINA", low, high)
        red = hits("GEM_RED", 4691, "act_NINA")
        after_bus = hits("act_ROOFTOP_CUTSCENE_DIRECTOR", 6375, "act_NINA", high)
        require(len(chase) == len(start) == len(bridge) == len(red) == len(after_bus) == 1
                and len(fallen) >= 15 and low < chase[0] < start[0] < fallen[0] < bridge[0]
                < red[0] < high < after_bus[0] < chunks["amberly"], "ônibus, ponte e gema vermelha")
        require(sum(low <= b < high for b in ceilings) == 4 and sum(low <= b < high for b in saved) == 2
                and sum(high <= b < chunks["amberly"] for b in zombies) == 2,
                "ganchos, checkpoints e saída da perseguição")
        observations.update(bus_director=chase, bus_start=start, bus_ground_blocks=fallen,
                            bus_bridge=bridge, red_gem=red, switch_to_cortex=after_bus)
        scope = ("Desde Dingodile até a entrada da torre de Madame Amberly, incluindo Classroom Chaos "
                 "e Rooftop Rampage, com a perseguição completa do ônibus e a entrega do controle a Cortex.")
    if "amberly" in chunks:
        intro = hits("act_BELL_TOWER_CUTSCENE_DIRECTOR", 6185, "act_CORTEX")
        start = hits("act_MAMBERLY", 6233, "act_MAMBERLY")
        ropes = hits("MAM_ROPE", 2427, "act_MAMBERLY")
        objects = hits("act_MAM_OBJECT", 2481, "CORTEXLASER")
        counts = [sum(a < b < z for b in objects) for a, z in zip([0] + ropes, ropes)]
        states = [(int(b), status) for b, status in
                  re.findall(r"game state @ boundary (\d+): (\w+) \(", log) if int(b) >= chunks["amberly"]]
        require(len(intro) == len(start) == 1 and len(ropes) == 3 and len(objects) == 36
                and chunks["amberly"] < intro[0] < start[0] < objects[0] < ropes[0]
                and counts == [6, 12, 18], "combate e três cordas de Madame Amberly")
        require([stage for _, stage in story[:5]] == [15, 16, 17, 18, 19] and story[4][0] > ropes[2],
                "avanço para o capítulo 19")
        require(any(b > ropes[2] and status == "Playing" for b, status in states),
                "retomada após a vitória")
        require(lives(97080) == 11, "vidas ao vencer Madame Amberly")
        xyz = {int(b): list(map(float, pos.split())) for b, pos, *_ in cd.PROBE.findall(log)
               if b in ("96874", "97080")}
        require(len(xyz) == 2 and sum((a - b) ** 2 for a, b in zip(*xyz.values())) > 1,
                "movimento de Cortex após a cena")
        observations.update(amberly_intro=intro, amberly_start=start, amberly_ropes=ropes,
                            objects_per_rope=counts, amberly_hits=objects, tower_states=states)
        scope = ("Desde Dingodile até o fim da luta contra Madame Amberly. Inclui Classroom Chaos, "
                 "Rooftop Rampage, a perseguição do ônibus e a retomada após a cena da torre.")
    if "l10start" in chunks:
        # A sala do Psicotrão e a parte externa dos dois laboratórios usam o
        # mesmo nome curto. Conferir cada troca pelo caminho completo do setor.
        route = []
        for b, pos, dead, game, area in cd.PROBE.findall(log):
            if int(b) >= 97080 and (not route or route[-1][1] != area):
                route.append([int(b), area])
        require([path for _, path in route] == HOME_PATH, "volta da Academia e dimensão alternativa")
        checkpoints = hits("LEVELCRATE", 1193, "act_CRASH", 97080)
        flight = hits("act_CORTEX_AIRSHIP", 6767, "act_CRASH", 97080)
        transfer = hits("act_CRASH", 5259, "act_HUB2_TO_HUB3_CUTSCENE_DIRECTOR", 97080)
        machine = hits("act_PSYCHETRON_ROOM_CUTSCENE_H02J_DIRECTOR", 6347, "act_CRASH", 97080)
        evil = hits("act_ALTEARTH_EVILCRASH_CUDDLE_CUTSCENE_DIRECTOR", 6419, "act_CRASH", 97080)
        tnt = hits("TNTCRATE", 61, "act_CRASH", 108684)
        slide = hits("act_ALTEARTH_ROCKSLIDE_CUTSCENE_DIRECTOR", 5975, "act_CRASH", 108684)
        move = hits("act_CRASH", 2901, "act_CRASH", 111568)
        cortex = hits("act_CORTEX", 2923, "act_CORTEX", 111568)
        chase = hits("act_EVIL_CRASH_SKATER", 5881, "act_ALTEARTH_ROCKSLIDE_CUTSCENE_DIRECTOR", 111568)
        require(flight == [100014] and transfer == [100710, 101590] and machine == [103200]
                and evil == [104256], "dirigível, Psicotrão e Evil Crash")
        require(tnt == [110728, 111222] and slide == [111740] and move[:1] == cortex[:1] == [113540]
                and chase == [113542], "passagem das caixas de TNT e começo da descida")
        require([99386, 101639, 108685, 113539] == checkpoints and lives(stop) == 12,
                "caixas de nível e vida extra")
        samples = [list(map(float, pos.split())) for b, pos, dead, state, area in cd.PROBE.findall(log)
                   if int(b) in (113541, stop) and state == "12" and area == HOME_PATH[-1]]
        require(story[-1][1] == 19 and (113541, "Playing") in states and len(samples) == 2
                and sum((a - b) ** 2 for a, b in zip(*samples)) > 100,
                "retomada no início de Rockslide Rumble")
        observations.update(return_path=route, airship=flight, transfers=transfer, psychotron=machine,
                            evil_crash=evil, alternate_tnt=tnt, level_crates_return=checkpoints,
                            rockslide_intro=slide, crash_skating=move, cortex_skating=cortex,
                            evil_skater=chase, control_return=113541)
        scope = ("Desde Dingodile até o começo controlável de Rockslide Rumble. Inclui Classroom Chaos, "
                 "Rooftop Rampage, o ônibus, a vitória sobre Amberly, o dirigível até o laboratório, "
                 "a travessia do Psicotrão e a chegada à décima dimensão. A descida completa tem "
                 "uma gravação separada, iniciada por outro cartão de testes.")
    return dict(scope=scope, chunks=chunks, story=story, events=observations,
                lives=lives(stop), end=meta["end"], exe_sha256=meta["exe_sha256"],
                pad_sha256=hashlib.sha256(pad).hexdigest())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", default=time.strftime("rooftop-%Y%m%d-%H%M%S"))
    parser.add_argument("--report-only", action="store_true")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--bus", action="store_true", help="seguir dos telhados à entrada de buschase")
    mode.add_argument("--amberly", action="store_true", help="vencer a perseguição do ônibus e Madame Amberly")
    mode.add_argument("--rockslide", action="store_true", help="chegar de dirigível e atravessar o Psicotrão")
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9_-]+", args.run):
        parser.error("Nome de execução inválido")
    folder = OUT / args.run
    name, stop, maps = "dingodile-rooftop", 71140, ROOF
    if args.bus:
        name, stop, maps = "dingodile-buschase", 81519, BUS
    if args.amberly:
        name, stop, maps = "dingodile-amberly", 97080, TOWER
    if args.rockslide:
        name, stop, maps = "dingodile-rockslide", 113930, HOME
    if not args.report_only:
        folder.mkdir(exist_ok=False)
        cd.QA = folder
        cd.drive(name, stop, cd.readpad(OUT / "routes" / (name + ".padlog")), chunk=START,
                 cs_interval=10, story=dict(story=15, area=15, open=15))
    report = dict(scope="Reprodução contínua por controle com cartão sintético, sem filmes PSS.",
                  cases={name: verify(folder, name, stop, maps)})
    path = folder / "summary.json"
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    print("OK", path)


if __name__ == "__main__":
    main()

