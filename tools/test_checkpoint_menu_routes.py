"""Select actual chapters and checkpoints via the menus of an isolated QA game.

The first run records a state with the chapter menu open. All runs use fresh
copies of the same QA card and select their destinations via pad events only.
Use --verify-only to check an existing run without launching the game.
"""
import argparse
import ast
import collections
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import time

from campaign_start import sha256
from test_mod_checkpoints import BUTTONS, CARD, PROFILE, SELECT, hashes
from test_checkpoint_catalog import CATALOG, HOST, archive, points


def routes():
    locations, _, _ = archive()
    chapters = collections.defaultdict(list)
    for p in points():
        p.update(locations[p["chunk"], p["place"]])
        chapters[p["row"]].append(p)
    starts = {6: chapters[6][1]}
    special = CATALOG.read_text(encoding="ascii").split("Point starts[] = {")[1].split("};")[0]
    for line in special.splitlines():
        if line.strip().startswith("{"):
            row, en, pt, chunk, place, *flags = ast.literal_eval("(" + line.split("{")[1].split("}")[0] + ")")
            starts[row] = dict(chunk=chunk, place=place, flags=flags, pt=pt)
    source = (HOST / "mod_level_select.cpp").read_text(encoding="utf8")
    rows = re.findall(r'^\s*\{"[^"]+", ("[^"]*"), (k\w+), (Action\w+)\}', source, re.M)
    if len(rows) != 33 or len(chapters) != 27:
        raise ValueError("Unexpected chapter layout")
    cases = [(row, len(items), items[-1]) for row, items in chapters.items()]
    # Additional pairings, including a tied pair, the brawl ball and the board.
    for row, index in [(3, 1), (9, 3), (11, 1), (14, 2)]:
        cases.append((row, index, chapters[row][index-1]))
    for row in (4, 6, 11, 12, 17, 23, 24, 29, 30, 32):
        chunk, hero, action = rows[row]
        if action != "ActionWarp":
            raise ValueError(f"Not playable: chapter {row}")
        actor = {"kCrash": 0, "kCortex": 1, "kNoCharacter": 6}[hero]
        default = dict(chunk=ast.literal_eval(chunk), place=65535, flags=[actor, 6, 1, 0, 0, 0], pt="início")
        cases.append((row, 0, starts.get(row, dict(default, scripted=True))))
    return cases


def padlog(row, number):
    enter = 1890 + 20 * row + 20
    confirm = enter + 130 + 20 * number + 40
    events = SELECT + [(1890+20*i, "down") for i in range(row)] + [(enter, "x")]
    events += [(enter+130+20*i, "down") for i in range(number)] + [(confirm, "x")]
    lines = ["# twinsanityevolved padlog v1", "1 0000 128 128 128 128"]
    for t, k in events:
        lines.extend([f"{t} {BUTTONS[k]:04X} 128 128 128 128", f"{t+4} 0000 128 128 128 128"])
    return "\n".join(lines)+"\n", confirm+1300


def play(a, folder, row, number, state, first):
    folder.mkdir(parents=True)
    card = folder / "mc-SLUS-20909"
    shutil.copytree(CARD, card)
    (card / "local-test.slot").write_text("Bank0.bin\n")
    before = hashes(card)
    (folder / "mods").mkdir()
    (folder / "settings.ini").write_text(PROFILE.replace("video.scale = 4", "video.scale = 1"))
    pad, stop = padlog(row, number)
    (folder / "menu.padlog").write_text(pad)
    cmd = [str(a.exe), "--deterministic", "--config", "settings.ini", "--mc-dir", "mc",
           "--mods-dir", "mods", "--skip-movies", "--no-kbm", "--no-sdl-input", "--no-audio",
           "--trace-state", "--trace-player", "1", "--play-pad", "menu.padlog", "--stop-at", str(stop)]
    if a.iso:
        cmd += ["--iso", str(a.iso)]
    if first:
        cmd += ["--save-state", f"{state}@1870"]
    else:
        cmd += ["--load-state", str(state)]
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("TE_")}
    env.update(TE_GFX_HEADLESS="1", TE_GFX_NO_DRAW="1", TE_CUTSCENE_STATE="90", SDL_AUDIODRIVER="dummy")
    si = subprocess.STARTUPINFO()
    si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    si.wShowWindow = subprocess.SW_HIDE
    start = time.perf_counter()
    with (folder / "game.log").open("wb") as log:
        result = subprocess.run(cmd, cwd=folder, env=env, stdout=log, stderr=subprocess.STDOUT,
                                timeout=90, startupinfo=si, creationflags=subprocess.CREATE_NO_WINDOW)
    meta = dict(exit=result.returncode, seconds=round(time.perf_counter()-start, 3), stop=stop,
                state="--load-state" in cmd, unchanged=before == hashes(card),
                separate=(folder / "mc-SLUS-20909-mods").exists())
    (folder / "run.json").write_text(json.dumps(meta, indent=2))
    log = (folder / "game.log").read_text(encoding="latin1")
    print(folder.name, meta["seconds"], re.findall(r"^\[practice\].*", log, re.M), flush=True)
    if first and not state.is_file():
        raise RuntimeError(f"Chapter list state missing at {state}")


def inspect(folder, row, number, point):
    log = (folder / "game.log").read_text(encoding="latin1")
    meta = json.loads((folder / "run.json").read_text())
    player, second, pairing, area, story, opened = point["flags"]
    chunk, place = point["chunk"], point["place"]
    # The ice Psychotron's ptexit.rm2 contains the exit door and sound
    # objects only. Its player is act_CRASH in the linked psycho.rm2, layer 0
    # instance 1. Check both rooms and the spawn coordinates from the disc.
    exit_door = row == 23 and number == 0 and chunk == r"levels\ice\hub\ptexit"
    actor_room = r"levels\ice\hub\psycho" if exit_door else chunk
    command = (f"[practice] chapter={row} checkpoint={number} chunk={chunk} place={place} "
               f"player={player} second={second} pairing={pairing} area={area} story={story} open={opened}")
    pad, stop = padlog(row, number)
    labels = re.findall(r"^\[practice\].*$", log, re.M)
    states = [json.loads(line[11:]) for line in log.splitlines() if line.startswith("[cs.state] {")]
    entry = next((v for v in states if v["gs"] == 11), None)
    actor = (entry or {}).get("player")
    players = [v for v in states if v["gs"] in (11, 12) and v.get("player")]
    probes = re.findall(r"^\[probe\] @(\d+) pos .*? dead (\d+) .*?gstate (\d+) chunk (\S+)", log, re.M)
    live = [int(b) for b, dead, mode, room in probes if dead == "0" and mode == "12" and room == actor_room]
    ok = dict(clean=(meta["exit"] == 0 and f"--stop-at {stop} reached" in log
                     and "--stop-at: exit 0" in log and "site; 0 traps)" in log),
              protected=meta["unchanged"] and not meta["separate"],
              access="[campaign] clear=0 local-slot=0 mods=1" in log,
              state=bool(re.search(r"savestate: loaded .*chapters\.ps2st \(boundary 1870," if meta["state"]
                                   else r"savestate: saved .*chapters\.ps2st at boundary 1870 ", log)),
              pad=(folder / "menu.padlog").read_text() == pad,
              selected=labels == [command],
              entered=entry is not None and any(x["c"] == chunk for x in entry["chunks"]),
              player=any(v["player"]["chunk"] == actor_room for v in players), live=bool(live))
    # Both unassigned boss entrances (Dingodile and Uka Uka) assign Crash
    # on load. The menu must pass NoCharacter, while StartingPlay must have
    # a live character and the original default progress.
    expected_fields = list(point["flags"])
    if player == 6 and row in (11, 12) and number == 0:
        expected_fields[0] = 0
    expected_play = sum(v << bit for v, bit in zip(expected_fields, (8, 12, 4, 16, 21, 26)))
    initial_play = entry["play"] & 0x7ffffff0 if entry else None
    ok["flags"] = initial_play == expected_play
    distance = None
    if exit_door:
        rooms = {r["c"]: r["i"] for r in (entry or {}).get("chunks", [])}
        spawn = (51.05467224, .06985553, .65659308)
        distance = math.dist(spawn, actor["p"]) if actor else None
        ok.update(position=distance is not None and distance < .001 and actor["chunk"] == actor_room,
                  door=any(o["n"] == "|PTexit|act_DOOR_CORTEX_LAB_BIG" for o in rooms.get(chunk, [])),
                  object=any(o["n"].endswith("|act_CRASH") and math.dist(spawn, o["p"]) < .001
                             for o in rooms.get(actor_room, [])))
    if place != 65535:
        region = next((c for c in entry["chunks"] if c["c"] == chunk), None) if entry else None
        objects = [v for v in (region or {}).get("i", []) if v["a"] == place and point["kind"] in v["n"]]
        distance = math.dist(point["position"], actor["p"]) if actor else None
        ok.update(position=distance is not None and distance < .001 and actor["chunk"] == chunk,
                  object=len(objects) == 1 and math.dist(objects[0]["p"], point["position"]) < .001,
                  active=bool(region and region[point["store"]][place//32] & (1 << (place % 32))))
    return dict(ok=all(ok.values()), checks=ok, row=row, checkpoint=number, chunk=chunk, actor_room=actor_room, place=place,
                expected=command, received=labels, fields=point["flags"], scripted=bool(point.get("scripted")),
                starting=entry["b"] if entry else None, expected_play=expected_play, actual_play=initial_play,
                first_live=live[0] if live else None,
                live_ticks=len(live), distance=distance, last=probes[-1] if probes else None, **meta)


def verify(a, cases, folders):
    runs = [inspect(folder, *case) for folder, case in zip(folders, cases)]
    for run in runs:
        if not run["ok"]:
            print(run["row"], run["checkpoint"], [k for k, passed in run["checks"].items() if not passed],
                  run["received"], run["last"], flush=True)
    def all_checks(*keys):
        return all(run["checks"].get(k, True) for run in runs for k in keys)
    counts = collections.Counter(p["row"] for p in points())
    selected = {(r["row"], r["checkpoint"]) for r in runs if r["checks"]["selected"]}
    starts = {row for row, number in selected if number == 0}
    chapters = {row for row, number in selected}
    actors = sorted({r["fields"][0] for r in runs if r["checkpoint"] and r["ok"]})
    pairings = sorted({r["fields"][2] for r in runs if r["checkpoint"] and r["ok"]})
    checks = dict(clean=all_checks("clean", "state", "access", "pad"), protected=all_checks("protected"),
                  shared_menu=not runs[0]["state"] and all(r["state"] for r in runs[1:]),
                  selected=all_checks("selected"), loaded=all_checks("entered", "player", "live"),
                  progress=all_checks("flags", "active"), positions=all_checks("position", "object", "door"),
                  chapters=len(chapters) == 31 and {0, 25}.isdisjoint(chapters),
                  last=len(counts) == 27 and all((r, n) in selected for r, n in counts.items()),
                  starts=starts == {4, 6, 11, 12, 17, 23, 24, 29, 30, 32},
                  actors=actors == [0, 1, 3], pairings=pairings == [1, 2, 3, 4, 5])
    report = dict(ok=all(checks.values()), checks=checks, exe_sha256=sha256(a.exe), embedded=not a.iso,
                  catalog_sha256=sha256(CATALOG), chapters=len(chapters),
                  last=sum((r, n) in selected for r, n in counts.items()), starts=sorted(starts),
                  actors=actors, pairings=pairings, passed=sum(r["ok"] for r in runs), total=len(runs), runs=runs)
    (a.out / "report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False)+"\n", encoding="utf8")
    print(report["passed"], report["total"], checks)
    return int(not report["ok"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--iso", type=Path)
    parser.add_argument("--verify-only", action="store_true")
    a = parser.parse_args()
    a.exe = a.exe.resolve(strict=True)
    a.out = a.out.resolve()
    a.out.mkdir(parents=True, exist_ok=True)
    if a.iso:
        a.iso = a.iso.resolve(strict=True)
    cases = routes()
    state = a.out / "chapters.ps2st"
    folders = [a.out / f"{row:02}-{number:02}" for row, number, _ in cases]
    if not a.verify_only:
        if state.exists() or any(folder.exists() for folder in folders):
            parser.error("Choose a fresh directory for --out, or pass --verify-only.")
        for i, ((row, number, _), folder) in enumerate(zip(cases, folders)):
            if (a.out / "stop").exists():
                return 2
            play(a, folder, row, number, state, i == 0)
    return verify(a, cases, folders)


if __name__ == "__main__":
    raise SystemExit(main())
