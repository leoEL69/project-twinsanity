"""Dingodile até Classroom Chaos no executável americano.

A gravação começa em LOAD GAME, com cartão de testes na sala do chefe e
história 15. Na reprodução, os únicos comandos durante o jogo vêm do
controle gravado. A rota foi treinada em segmentos com estados salvos.
Os filmes PSS são pulados. O teste termina na entrada de crgpa02.
Com --library, continua pelos seis primeiros setores até a caixa de nível da biblioteca.
Com --cortex, sobe a biblioteca, pega a gema verde e o cristal e passa a controlar Cortex.
Com --chase, inclui a primeira perseguição de Cortex e a sala de tiro até cogpa03.
Com --magnets, pega a gema roxa, atravessa as plataformas e segue até cogpa06.
Com --dorm, conclui Classroom Chaos e chega ao telhado no controle de Nina.
"""
import argparse
import hashlib
import json
import re
import time

import campaign_drive as cd

OUT = cd.ROOT / "analysis/campaign-final"
START = r"levels\school\boiler\boiler_6"
SHORT = ["boiler_6", "boil2lck", "sch_hub", "crashent", "crgpa01", "crgpa02"]
LONG = SHORT + ["crgpa03", "crgpa04", "crgpa05", "crgpa06", "crlib"]
CORTEX = LONG + ["crgpa07", "crgpa08", "cogpa01"]
CHASE = CORTEX + ["cogpa02", "cogpa03"]
MAGNETS = CHASE + ["cogpa04", "cogpa05", "cogpa06"]
DORM = MAGNETS + ["cogpa07", "cogpa08", "roof01"]


def require(condition, description):
    if not condition:
        raise ValueError(f"Dingodile / {description}")


def observe(log):
    # O executável emite cs.state a cada dez limites e nas mudanças de cena.
    # Contar a entrada no grafo evita contar o mesmo golpe mais de uma vez.
    result = {"slam_switch": [], "boss_damage": [], "end_scene": []}
    previous = set()
    story = []
    for row in re.findall(r"^\[cs\.state\] (\{.*\})$", log, re.M):
        state = json.loads(row)
        b = state["b"]
        if b < 2500:
            continue
        progress = (state["play"] >> 21) & 31
        if not story or story[-1][1] != progress:
            story.append([b, progress])
        current = set()
        for chunk in state["chunks"]:
            if not chunk["c"].endswith("boiler_6"):
                continue
            for actor in chunk["i"]:
                name = actor["n"]
                stack = actor["r"][0] or []
                for graph, node, *_ in stack:
                    if graph == 6835 and node == 4 and "DINGODILE_SLAM_SWITCH" in name:
                        current.add("slam_switch")
                    if graph == 5219 and name.endswith("act_BOSS_DINGODILE"):
                        current.add("boss_damage")
                    if graph == 5233 and name.endswith("act_DINGODILE_BOSSFIGHT_DIRECTOR"):
                        current.add("end_scene")
        for event in current - previous:
            result[event].append(b)
        previous = current
    return result, story


def verify(folder, name, route, stop, maps):
    case = folder / name
    meta = json.loads((case / "result.json").read_text(encoding="utf8"))
    log = (case / "err.log").read_text(encoding="utf8", errors="replace")
    pad = (case / "route.padlog").read_bytes()
    require(pad == route.read_bytes(), "gravação de controle diferente")
    require(meta["complete"] and meta["rc"] == 0 and meta["initial"] == START
            and f"--stop-at {stop} reached" in log, "execução incompleta")
    require("--play-pad" in meta["cmd"] and not {"--load-state", "--autopilot"}.intersection(meta["cmd"])
            and "[te.test]" not in log, "execução assistida")
    chunks = {k.rsplit("\\", 1)[-1]: b for k, b in meta["visited"].items()}
    require(list(chunks) == maps and meta["end"][0] == stop and meta["end"][2] == maps[-1],
            "sequência de salas ou fim da partida")
    require(not meta["dead"] and not re.search(r"runs (4975|4895|6945|6949|1621) |: Restarting \(", log),
            "dano, morte ou retomada")
    lives = re.search(rf"^\[probe\] @{stop} .* lives (\d+)$", log, re.M)
    expected_lives = {SHORT[-1]: 5, LONG[-1]: 5, CORTEX[-1]: 6, CHASE[-1]: 7, MAGNETS[-1]: 8, DORM[-1]: 9}
    require(lives and int(lives[1]) == expected_lives[maps[-1]], "vidas no fim do teste")

    events = [(int(b), actor, int(g), source) for b, actor, g, source in re.findall(
        r"^\[cs\.starts\] b (\d+): \S+ (\S+) r0 runs (\d+) <- (\S+)", log, re.M)]
    intro = [b for b, actor, g, src in events if g == 5229 and "DIRECTOR" in actor and "act_CRASH" in src]
    slams = [b for b, actor, g, _ in events if g == 297 and actor.endswith("act_CRASH")]
    spins = [b for b, actor, g, _ in events if g == 37 and actor.endswith("act_CRASH")]
    checkpoints = [b for b, obj, g, src in events if g == 1055 and obj == "CHECKPOINTCRATE" and "act_CRASH" in src]
    nitro = [b for b, obj, g, src in events if g == 57 and obj == "NITROCRATE" and src == "DETONATOR_CRATE"]
    observed, story = observe(log)
    hits = observed["boss_damage"]
    switches = observed["slam_switch"]
    finale = observed["end_scene"]
    require(len(intro) == len(finale) == 1, "abertura ou cena final do chefe")
    require(len(slams) == len(switches) == len(hits) == 4, "quatro ciclos de ataque")
    for slam, switch, hit in zip(slams, switches, hits):
        require(slam <= switch < hit and any(switch < spin <= hit for spin in spins),
                "ordem do salto, interruptor, giro e golpe")
    require(intro[0] < slams[0] and hits[-1] <= finale[0] < chunks["boil2lck"], "saída da arena")
    progress = [15, 16, 17] if "roof01" in chunks else [15, 16]
    require([value for _, value in story] == progress and story[1][0] >= hits[-1], "avanço da história")
    require(len(checkpoints) >= 2 and chunks["boil2lck"] < checkpoints[0] < chunks["sch_hub"]
            and chunks["crgpa01"] < checkpoints[1] < chunks["crgpa02"], "dois checkpoints após a luta")
    require(nitro and checkpoints[1] < nitro[0] < chunks["crgpa02"], "detonação em Classroom Chaos")
    if maps != SHORT:
        monitors = [b for b, obj, g, _ in events if g == 5511 and obj.endswith("act_SCHOOL_MONITOR")]
        level = [b for b, obj, g, src in events if b >= chunks["crlib"] and g == 1193 and obj == "LEVELCRATE" and "act_CRASH" in src]
        require(len(monitors) == 3 and not any(g == 1185 for _, _, g, _ in events),
                "monitores ou captura no corredor")
        require(len(checkpoints) == 6 + int(maps != LONG) and len(nitro) == 2 + int(maps != LONG)
                and nitro[1] > checkpoints[5],
                "checkpoints e detonação nos seis corredores")
        require(len(level) == 1 and chunks["crlib"] < level[0], "caixa de nível da biblioteca")
        observed.update(monitors=monitors, level_crate=level, detonations=nitro)
        scope = "Luta completa contra Dingodile e passagem pelos seis corredores até a caixa de nível da biblioteca."
    else:
        require(len(checkpoints) == 2 and len(nitro) == 1, "contagem de eventos")
        scope = "Luta completa contra Dingodile e passagem ao segundo setor crgpa de Classroom Chaos."
    if "cogpa01" in chunks:
        life_boxes = [b for b, obj, g, src in events if obj == "EXTRALIFECRATE" and g == 117 and "act_CRASH" in src]
        switches = [b for b, obj, g, src in events if obj == "IRONSWITCHCRATE" and g == 77 and "act_CRASH" in src]
        gems = [b for b, obj, g, src in events if obj == "GEM_GREEN" and g == 4691 and "act_CRASH" in src]
        crystals = [b for b, obj, g, src in events if obj == "CRYSTAL" and g == 5197 and "act_CRASH" in src]
        ending = [b for b, obj, g, src in events if g == 6107 and "CLASSROOM_CHAOS" in obj and "act_CRASH" in src]
        cortex = [b for b, obj, g, _ in events if g == 717 and obj.endswith("act_CORTEX")]
        require(len(life_boxes) == 1 and len(switches) == 2 and len(gems) == 1
                and chunks["crlib"] < life_boxes[0] < switches[0] < switches[1] < gems[0] < chunks["crgpa07"],
                "vida, interruptores e gema verde da biblioteca")
        require(len(crystals) == 1 and len(ending) == 1 and chunks["crgpa07"] < checkpoints[6] < chunks["crgpa08"]
                and chunks["crgpa08"] < crystals[0] < ending[0] < chunks["cogpa01"],
                "cristal ou cena de Classroom Chaos")
        require(any(ending[0] < b < chunks["cogpa01"] for b in cortex), "Cortex sem movimento após a cena")
        observed.update(extra_life=life_boxes, iron_switches=switches, green_gem=gems,
                        crystal=crystals, classroom_scene=ending, cortex_moving=cortex)
        scope = ("Da luta contra Dingodile à passagem de Crash para Cortex, com oito corredores, "
                 "a subida da biblioteca e a entrada em cogpa01.")
    if "cogpa03" in chunks:
        first_chase = [event for event in events if chunks["cogpa01"] <= event[0] < chunks["cogpa03"]]
        zombots = [b for b, obj, g, src in first_chase if g == 3153 and "SCHOOL_ZOMBOT" in obj and src == "CORTEXLASER"]
        lives_cortex = [b for b, obj, g, src in first_chase if obj == "EXTRALIFECRATECORTEX"
                        and g == 6883 and src == "CORTEXLASER"]
        saved = [b for b, obj, g, src in first_chase if obj == "CHECKPOINTCRATE" and g == 1055 and "act_CORTEX" in src]
        spawned = [b for b, obj, g, src in first_chase if g == 5589 and "CORTEX_GAME_SPAWNER" in obj and "act_CORTEX" in src]
        targets = ("CORTEX_GAME_MOUSE", "CORTEX_GAME_ACTOR")
        shots = [b for b, obj, g, src in first_chase if obj in targets and g == 5583 and src == "CORTEXLASER"]
        cleared = [b for b, obj, g, src in first_chase if obj in targets and g == 4091 and "CORTEX_GAME_SPAWNER" in src]
        require(len(zombots) == 6 and len(lives_cortex) == 1
                and chunks["cogpa01"] < zombots[0] < zombots[-1] < lives_cortex[0] < chunks["cogpa02"],
                "robôs ou caixa de vida da perseguição")
        require(len(saved) == len(spawned) == 1 and len(shots) == 10 and len(cleared) == 4
                and chunks["cogpa02"] < saved[0] < spawned[0] < shots[0]
                and shots[-2] < cleared[0] <= cleared[-1] < shots[-1] < chunks["cogpa03"],
                "checkpoint, alvos ou saída da sala de tiro")
        observed.update(zombots=zombots, cortex_extra_life=lives_cortex, cortex_checkpoints=saved,
                        minigame=spawned, laser_hits=shots, minigame_cleanup=cleared)
        scope = ("Da luta contra Dingodile à terceira sala de Cortex, passando pela biblioteca, "
                 "pela primeira perseguição e pela sala de tiro.")
    if "cogpa06" in chunks:
        corridors = [event for event in events if chunks["cogpa03"] <= event[0] < chunks["cogpa05"]]
        second_room = [event for event in events if chunks["cogpa05"] <= event[0] < chunks["cogpa06"]]
        saved = [b for b, obj, g, src in corridors if obj == "CHECKPOINTCRATE" and g == 1055 and "act_CORTEX" in src]
        magnets = [b for b, obj, g, src in corridors if "SCHOOL_MAGNET" in obj and g == 4925 and src == "CORTEXLASER"]
        purple = [b for b, obj, g, src in corridors if obj == "GEM_PURPLE" and g == 4691 and "act_CORTEX" in src]
        bell = [b for b, obj, g, src in corridors if "CORRIDOR_BELL" in obj and g == 2961 and src == "CORTEXLASER"]
        lift = [b for b, obj, g, src in corridors if obj == "SCHOOL_STEAM_LIFT" and g == 2585 and "act_CORTEX" in src]
        spawned = [b for b, obj, g, src in second_room if g == 5589 and "GAME_SPAWNER" in obj and "act_CORTEX" in src]
        hits2 = [b for b, obj, g, src in second_room if obj in targets and g == 5583 and src == "CORTEXLASER"]
        cleared2 = [b for b, obj, g, src in second_room if obj in targets and g == 4091 and "GAME_SPAWNER" in src]
        exit_hits = [b for b, obj, g, src in second_room if g == 3153 and "SCHOOL_ZOMBOT" in obj and src == "CORTEXLASER"]
        require(len(saved) == 2 and len(magnets) >= 7 and len(purple) == 1 and len(bell) == 5 and len(lift) == 1
                and saved[0] < magnets[0] < purple[0] < bell[0] < bell[-1] < lift[0] < chunks["cogpa04"]
                and chunks["cogpa04"] < saved[1] < magnets[-1] < chunks["cogpa05"], "plataformas, gema roxa ou elevador")
        require(len(spawned) == 1 and len(hits2) == 16 and len(cleared2) == 4 and len(exit_hits) == 2
                and spawned[0] < hits2[0] < hits2[-1] < cleared2[0] <= cleared2[-1] < exit_hits[0]
                and exit_hits[-1] < chunks["cogpa06"], "segunda sala de tiro")
        observed["cortex_checkpoints"] += saved
        observed.update(magnets=magnets, purple_gem=purple, bells=bell, steam_lift=lift,
                        second_minigame=spawned, second_laser_hits=hits2, second_cleanup=cleared2,
                        exit_zombots=exit_hits)
        scope = ("Da luta contra Dingodile à entrada de cogpa06, com a biblioteca, as gemas verde e roxa, "
                 "o cristal, as plataformas magnéticas e as duas salas de tiro.")
    if "roof01" in chunks:
        second_chase = [event for event in events if chunks["cogpa06"] <= event[0] < chunks["cogpa07"]]
        third_room = [event for event in events if chunks["cogpa07"] <= event[0] < chunks["cogpa08"]]
        dorm = [event for event in events if chunks["cogpa08"] <= event[0] < chunks["roof01"]]
        life = [b for b, obj, g, src in second_chase if obj == "EXTRALIFECRATECORTEX" and g == 6883 and src == "CORTEXLASER"]
        saved = [b for b, obj, g, src in second_chase if obj == "CHECKPOINTCRATE" and g == 1055 and "act_CORTEX" in src]
        bots = [b for b, obj, g, src in second_chase if g == 3153 and "SCHOOL_ZOMBOT" in obj and src == "CORTEXLASER"]
        spawned = [b for b, obj, g, src in third_room if g == 5589 and "GAME_SPAWNER" in obj and "act_CORTEX" in src]
        hits3 = [b for b, obj, g, src in third_room if obj in targets and g == 5583 and src == "CORTEXLASER"]
        cleared3 = [b for b, obj, g, src in third_room if obj in targets and g == 4091 and "GAME_SPAWNER" in src]
        bells = [b for b, obj, g, src in third_room if g == 2961 and "CORRIDOR_BELL" in obj and src == "CORTEXLASER"]
        yellow = [b for b, obj, g, src in third_room if g == 4691 and obj == "GEM_YELLOW" and "act_CORTEX" in src]
        crystal = [b for b, obj, g, src in third_room if g == 5197 and obj == "CRYSTAL" and "act_CORTEX" in src]
        director = [b for b, obj, g, src in dorm if g == 5655 and "DORM_ROOM_CUTSCENE" in obj and "act_CORTEX" in src]
        nina = [b for b, obj, g, _ in dorm if g == 1223 and obj.endswith("act_NINA")]
        hit = [b for b, obj, g, src in dorm if g == 3153 and "SCHOOL_ZOMBOT" in obj and src.endswith("act_NINA")]
        require(len(life) == len(saved) == 1 and len(bots) >= 7 and bots[0] < life[0] < bots[-1] < saved[0],
                "segunda perseguição de Cortex")
        require(len(spawned) == 1 and len(hits3) == 24 and len(cleared3) == 6
                and len(bells) >= 3 and len(yellow) == len(crystal) == 1
                and spawned[0] < hits3[0] < hits3[-1] < cleared3[0] <= cleared3[-1]
                and cleared3[-1] < bells[0] < bells[-1] < yellow[0] < crystal[0],
                "terceira sala de tiro, gema amarela ou segundo cristal")
        require(len(director) == len(nina) == len(hit) == 1
                and director[0] < story[2][0] < nina[0] < hit[0] < chunks["roof01"],
                "cena do dormitório e passagem para Nina")
        observed["cortex_checkpoints"] += saved
        observed["cortex_extra_life"] += life
        observed["bells"] += bells
        observed["crystal"] += crystal
        observed.update(second_chase_zombots=bots, third_minigame=spawned, third_laser_hits=hits3,
                        third_cleanup=cleared3, yellow_gem=yellow, dorm_room=director,
                        nina_attack=nina, nina_zombot=hit)
        scope = ("Da luta contra Dingodile à entrada de Rooftop Rampage com Nina. "
                 "Classroom Chaos completo, com duas perseguições, três salas de tiro, "
                 "dois cristais e as gemas verde, roxa e amarela.")
    return dict(scope=scope,
                chunks=chunks, story=story, intro=intro[0], slam_landings=slams, sampled=observed,
                checkpoints=checkpoints, detonation=nitro[0], lives=int(lives[1]), end=meta["end"],
                exe_sha256=meta["exe_sha256"], pad_sha256=hashlib.sha256(pad).hexdigest())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", default=time.strftime("dingodile-%Y%m%d-%H%M%S"))
    parser.add_argument("--report-only", action="store_true")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--library", action="store_true", help="continuar até a entrada da biblioteca")
    mode.add_argument("--cortex", action="store_true", help="subir a biblioteca e continuar até controlar Cortex")
    mode.add_argument("--chase", action="store_true", help="seguir pela sala de tiro até o terceiro setor de Cortex")
    mode.add_argument("--magnets", action="store_true", help="atravessar as plataformas e a segunda sala de tiro")
    mode.add_argument("--dorm", action="store_true", help="concluir Classroom Chaos e chegar a roof01 com Nina")
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9_-]+", args.run):
        parser.error("Nome de execução inválido")
    folder = OUT / args.run
    name, stop, maps = ("dingodile-library", 24090, LONG) if args.library else ("dingodile-win", 16500, SHORT)
    if args.cortex:
        name, stop, maps = "dingodile-cortex", 32250, CORTEX
    if args.chase:
        name, stop, maps = "dingodile-chase", 36450, CHASE
    if args.magnets:
        name, stop, maps = "dingodile-magnets", 46960, MAGNETS
    if args.dorm:
        name, stop, maps = "dingodile-dorm", 57900, DORM
    route = OUT / "routes" / (name + ".padlog")
    if not args.report_only:
        folder.mkdir(exist_ok=False)
        cd.QA = folder
        cd.drive(name, stop, cd.readpad(route), chunk=START, cs_interval=10,
                 story=dict(story=15, area=15, open=15))
    report = dict(scope="Reprodução contínua por controle com cartão sintético, sem filmes PSS.",
                  cases={name: verify(folder, name, route, stop, maps)})
    path = folder / "summary.json"
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    print("OK", path)


if __name__ == "__main__":
    main()

