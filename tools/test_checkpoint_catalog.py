"""Confere os pontos de retorno do seletor com o disco local e as provas de jogo.

Sem --play a ferramenta não inicia o jogo. Cada --play usa uma pasta nova,
um cartão de teste por entrada e um único processo oculto por vez.
"""
import argparse
import ast
from collections import Counter
import csv
import json
import math
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess

from campaign_start import ROOT, sha256
from test_camera_bees import PROFILE, input_log
from test_stages import CARD, WARP

HOST = ROOT / "native/platform/nativeee/host"
CATALOG = HOST / "checkpoint_catalog.h"
REFERENCE = ROOT / "analysis/rc07/arte43/stderr.log"
KINDS = {266: "CHECKPOINTCRATE", 268: "LEVELCRATE", 1082: "INVISIBLE_CHECKPOINT_CRATE"}
STOP = 3360
AFTER_SCENE = 6400
AFTER_FALL = 4050


def check(condition, message):
    if not condition:
        raise ValueError(message)


def sections(blob, start):
    version, count, _ = struct.unpack_from("<3I", blob, start)
    check(version == 0x10001 and count < 10000, f"Seção RM2 inválida em {start}")
    items = blob[start+12:start+12+12*count]
    result = {index: (start+offset, size) for offset, size, index in struct.iter_unpack("<3I", items)}
    check(len(result) == count and all(at+size <= len(blob) for at, size in result.values()),
          f"Índice RM2 inconsistente em {start}")
    return result


def placements(blob):
    # InstanceSectionItem::QueueKind and ObjectInstance::Read. Only agents
    # with InstanceState.persistentFlag take an ID via NextFlagSlot().
    root = sections(blob, 0)
    resources = sections(blob, root[10][0]) if root.get(10, (0, 0))[1] else {}
    objects = sections(blob, resources[0][0]) if resources.get(0, (0, 0))[1] else {}
    slot = 0
    for layer in range(8):
        if not root.get(layer, (0, 0))[1]:
            continue
        layout = sections(blob, root[layer][0])
        if not layout.get(6, (0, 0))[1]:
            continue
        for _, (start, size) in sections(blob, layout[6][0]).items():
            at = start + 28  # Position and three angles.
            for _ in range(3):
                length, capacity, _ = struct.unpack_from("<3I", blob, at)
                check(length <= capacity, "Lista de referências inválida")
                at += 12 + 2*length
            check(at+14 <= start+size, "Instância incompleta")
            kind, _, _, _, state = struct.unpack_from("<3H2I", blob, at)
            if kind in KINDS:
                check(state & 64, "Caixa sem identificador persistente")
                if kind in objects:
                    entry = objects[kind][0]
                    length, = struct.unpack_from("<I", blob, entry+12)
                    name = blob[entry+16:entry+16+length].decode("latin1")
                    check(KINDS[kind] in name.upper(), f"Objeto inesperado {name}")
                yield slot, dict(kind=KINDS[kind], layer=layer, store="saved" if state & 128 else "unsaved",
                                 position=struct.unpack_from("<3f", blob, start))
            slot += bool(state & 64)


def archive():
    found, menu, chunks = {}, [], set()
    with (ROOT / "analysis/archive.tsv").open(encoding="utf-8-sig") as index, \
            (ROOT / "original/CRASH6/CRASH.BD").open("rb") as disc:
        for row in csv.DictReader(index, delimiter="\t"):
            name = row["nome"].lower()
            if not (name.endswith(".rm2") or name == r"startup\levelselect.txt"):
                continue
            disc.seek(int(row["offset"]))
            blob = disc.read(int(row["bytes"]))
            if name.endswith(".txt"):
                menu = re.findall(r'"(levels\\[^"]+)"', blob.decode("latin1").lower())
                continue
            chunk = name[:-4]
            chunks.add(chunk)
            for slot, record in placements(blob):
                check((chunk, slot) not in found, f"Slot duplicado em {chunk}")
                found[chunk, slot] = record
    return found, menu, chunks


def history(path, locations):
    routes = set()
    with path.open(encoding="utf8", errors="replace") as stream:
        for line in stream:
            if not line.startswith("[cs.state] {"):
                continue
            state = json.loads(line[11:])
            if state["gs"] == 12 and state["player"]:
                routes.add((state["player"]["chunk"], state["play"] & 0x7ffffff0))
            for chunk in state["chunks"]:
                for obj in chunk["i"]:
                    point = locations.get((chunk["c"], obj["a"]))
                    if point is None or point["kind"] not in obj["n"]:
                        continue
                    if "seen" not in point:
                        check(point["kind"] in obj["n"] and math.dist(obj["p"], point["position"]) < .001,
                              f"Instância divergente em {chunk['c']}:{obj['a']}")
                        point["seen"] = state["b"]
                    if chunk[point["store"]][obj["a"]//32] & (1 << (obj["a"] % 32)):
                        point.setdefault("active", state["b"])
    return routes


def points():
    block = CATALOG.read_text(encoding="ascii").split("Point points[] = {")[1].split("};")[0]
    rows = []
    for line in block.splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        row, en, pt, chunk, place, *flags = ast.literal_eval("(" + line[1:line.index("}")] + ")")
        check(len(flags) == 6, "Ficha incompleta")
        play = sum(v << bit for v, bit in zip(flags, (8, 12, 4, 16, 21, 26)))
        rows.append(dict(index=len(rows), row=row, en=en, pt=pt, chunk=chunk, place=place,
                         flags=flags, play=play))
    return rows


def pad():
    return input_log(2020, False) + "3110 4000 128 128 128 128\n3114 0000 128 128 128 128\n"


def play(folder, point, exe, iso, stop=STOP, controls=None):
    folder.mkdir(parents=True, exist_ok=False)
    for sub in ("mc", "mods"):
        (folder / sub).mkdir()
    copy = folder / "mc-SLUS-20909"
    shutil.copytree(CARD, copy)
    bank = copy / "mc0/BESLES-52568/Bank0.bin"
    character, second, pairing, area, story, opened = point["flags"]
    bank.write_bytes(WARP["warp"](bank.read_bytes(), point["chunk"], point["place"], character,
                                  dict(area=area, story=story, open=opened), second, pairing))
    (folder / "video.ini").write_text(PROFILE.replace("video.scale = 4", "video.scale = 1"), encoding="ascii")
    (folder / "qa.padlog").write_text(pad() if controls is None else controls, encoding="ascii")
    cmd = [str(exe), "--deterministic", "--config", "video.ini", "--mc-dir", "mc", "--mods-dir", "mods",
           "--play-pad", "qa.padlog", "--disc-speed", "console", "--text-language", "portuguese",
           "--speech-language", "english", "--no-kbm", "--no-sdl-input", "--no-audio", "--skip-movies",
           "--trace-player", "1", "--trace-state", "--stop-at", str(stop)]
    if iso:
        cmd.extend(["--iso", str(iso.resolve(strict=True))])
    env = {k: v for k, v in os.environ.items() if not k.startswith("TE_")}
    env.update(TE_GFX_HEADLESS="1", TE_GFX_NO_DRAW="1", TE_CUTSCENE_STATE="90",
               TE_CUTSCENE_STARTS="1", SDL_AUDIODRIVER="dummy")
    si = subprocess.STARTUPINFO()
    si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    si.wShowWindow = subprocess.SW_HIDE
    with (folder / "game.log").open("wb") as log:
        child = subprocess.run(cmd, cwd=folder, env=env, stdout=log, stderr=subprocess.STDOUT,
                               startupinfo=si, creationflags=subprocess.CREATE_NO_WINDOW, timeout=90)
    (folder / "result.json").write_text(json.dumps(dict(exit=child.returncode, command=cmd)))


def verify_load(folder, point, stop=STOP):
    log = (folder / "game.log").read_text(encoding="utf8", errors="replace")
    meta = json.loads((folder / "result.json").read_text(encoding="utf8"))
    states = [json.loads(line[11:]) for line in log.splitlines() if line.startswith("[cs.state] {")]
    entry = next((s for s in states if s["gs"] == 11 and s["player"]), None)
    if not entry:
        return dict(ok=False, checks={"entry": False})
    chunk = next((c for c in entry["chunks"] if c["c"] == point["chunk"]), {})
    # Paired Cortex can also have agent id 0. Identify the crate by type and id.
    objects = [o for o in chunk.get("i", []) if o["a"] == point["place"] and point["kind"] in o["n"]]
    slot = point["place"]
    # The player can be lifted by collision or paired movement on the first
    # Playing tick. Check the saved checkpoint in StartingPlay, before physics.
    distance = math.dist(point["position"], entry["player"]["p"])
    status = re.findall(r"^\[probe\] @(\d+) pos .*? dead (\d+) .*?gstate (\d+) chunk (\S+) .*?lives (\d+)", log, re.M)
    playing = [v for v in status if v[2] == "12" and v[3] == point["chunk"]]
    # After a death the game reports Restarting on the tick immediately
    # preceding StartingPlay. Movies can also enter StartingPlay directly.
    resets = {int(b)+1: int(lives) for b, _, gs, _, lives in status if gs == "22"}
    returns = []
    for state in states:
        if state["gs"] != 11 or state["b"] not in resets or not state["player"]:
            continue
        tick = state["b"]
        valid = (state["player"]["chunk"] == point["chunk"]
                 and math.dist(state["player"]["p"], point["position"]) < .001
                 and state["play"] & 0x7ffffff0 == point["play"])
        returns.append(dict(tick=tick, lives=resets[tick], match=valid,
                            resumed=any(int(v[0]) > tick and v[1] == "0" for v in playing)))
    checks = dict(exit=meta["exit"] == 0 and f"--stop-at {stop} reached" in log and "site; 0 traps)" in log,
                  pad=(folder / "qa.padlog").read_text(encoding="ascii") == pad(),
                  chunk=entry["player"]["chunk"] == point["chunk"],
                  flags=entry["play"] & 0x7ffffff0 == point["play"], position=distance < .001,
                  object=len(objects) == 1 and math.dist(point["position"], objects[0]["p"]) < .001,
                  persistent=bool(chunk and chunk[point["store"]][slot//32] & (1 << (slot % 32))),
                  playing=bool(playing), resumed=any(int(v[0]) >= 3130 and v[1] == "0" for v in playing))
    return dict(ok=all(checks.values()), checks=checks, entry=entry["b"], play=entry["play"], stop=stop,
                distance=round(distance, 6), ticks=len(playing), last=status[-1] if status else None,
                dead_ticks=sum(v[1] == "1" for v in playing), restarts=returns)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--reference", type=Path, default=REFERENCE)
    parser.add_argument("--exe", type=Path)
    parser.add_argument("--iso", type=Path)
    parser.add_argument("--play", action="store_true", help="Executa os cartões de teste em série")
    parser.add_argument("--verify-only", action="store_true", help="Relê os cartões de teste já executados")
    parser.add_argument("--restarts", action="store_true", help="Confere também o retorno após morte sem comandos")
    args = parser.parse_args()
    if args.play and (args.verify_only or not args.exe):
        parser.error("Use --play com --exe e sem --verify-only.")
    if args.restarts and not (args.play or args.verify_only):
        parser.error("Use --restarts com --play ou --verify-only.")
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    if args.play and (out / "cards").exists():
        parser.error("Escolha uma pasta sem cartões de teste anteriores.")
    exe = args.exe.resolve(strict=True) if args.exe else None
    rows = points()
    locations, menu, chunks = archive()
    routes = history(args.reference, locations)
    source = (HOST / "mod_level_select.cpp").read_text(encoding="utf8")
    chapters = [ast.literal_eval(s) for s in re.findall(r'^\s*\{"[^"]+", ("[^"]*"), k\w+, Action\w+\}', source, re.M)]
    counts = Counter(p["kind"] for p in locations.values())
    checks = dict(regions=len(chapters) == 33 and len(menu) == 24 and set(menu) <= set(chapters)
                  and set(chapters) - {""} <= chunks,
                  complete=len(rows) == len(locations) and {(p["chunk"], p["place"]) for p in rows} == locations.keys(),
                  sources=counts == {"CHECKPOINTCRATE": 117, "LEVELCRATE": 29, "INVISIBLE_CHECKPOINT_CRATE": 5},
                  seen=all("seen" in p for p in locations.values()),
                  labels=all(len({(p["row"], p[key]) for p in rows}) == len(rows) for key in ("pt", "en")))
    for p in rows:
        area = p["chunk"]
        p.update(locations[area, p["place"]], route_state=(area, p["play"]) in routes)
    checks["flags"] = all(p["route_state"] or p["chunk"] == r"levels\ice\hub\shipent" for p in rows)
    if args.play or args.verify_only:
        for p in rows:
            folder = out / "cards" / f"{p['index']:03}"
            if args.play:
                play(folder, p, exe, args.iso)
            p["load"] = verify_load(folder, p)
            # Some checkpoints launch a cutscene on the very first Playing tick.
            # Require player control after the scene in a second, longer run.
            last = p["load"].get("last")
            if last and last[2] == "13" and not p["load"]["checks"]["resumed"]:
                folder = out / "after-scene" / folder.name
                if args.play:
                    play(folder, p, exe, args.iso, AFTER_SCENE)
                if (folder / "result.json").exists():
                    p["initial"] = p["load"]
                    p["load"] = verify_load(folder, p, AFTER_SCENE)
                    initial = p["initial"]["checks"]
                    if not all(value for key, value in initial.items() if key != "resumed"):
                        p["load"]["checks"]["initial"] = p["load"]["ok"] = False
            if args.play or not p["load"]["ok"]:
                print(p["index"], p["chunk"], p["place"], p["load"]["checks"], flush=True)
        checks["load"] = all(p["load"]["ok"] for p in rows)
        if args.restarts:
            fallen = [p for p in rows if p["load"].get("dead_ticks")]
            for p in fallen:
                result = p["load"]
                if result["stop"] == STOP:
                    folder = out / "restart" / f"{p['index']:03}"
                    if args.play:
                        play(folder, p, exe, args.iso, AFTER_FALL)
                    result = verify_load(folder, p, AFTER_FALL)
                respawns = result.get("restarts", [])
                ok = (result["ok"] and bool(respawns) and all(t["match"] for t in respawns)
                      and any(t["resumed"] for t in respawns))
                p["restart"] = dict(ok=ok, stop=result.get("stop"), positions=respawns)
                print("restart", p["index"], ok, respawns, flush=True)
            checks["restarts"] = bool(fallen) and all(p["restart"]["ok"] for p in fallen)
    report = dict(ok=all(checks.values()), checks=checks, catalog_sha256=sha256(CATALOG),
                  exe_sha256=sha256(exe) if exe else None, chapters=len(chapters),
                  sources=counts, points=len(rows), rooms=len({r["chunk"] for r in rows}),
                  campaign_flags=sum("active" in p for p in rows), by_row=Counter(r["row"] for r in rows),
                  campaign_profiles=sum(r["route_state"] for r in rows),
                  restarted=sum(r.get("restart", {}).get("ok", False) for r in rows),
                  loaded=sum(r.get("load", {}).get("ok", False) for r in rows), entries=rows)
    path = out / ("report.json" if args.play or args.verify_only else "catalog.json")
    path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf8")
    print(checks, report["loaded"], report["campaign_flags"])
    return int(not report["ok"])


if __name__ == "__main__":
    raise SystemExit(main())
