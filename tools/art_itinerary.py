"""Plano de capturas da campanha. Intervalos [início, fim), em ciclos da simulação.

As chaves são lidas por TE_HARNESS_KEYS e exigem TE_HARNESS_SAVE=1 e --harness-out.
A referência pula os filmes. Os estados Movie são marcadores para outro ensaio.
Em visual.changes, area é a área atual, story é o avanço do enredo e open é a
área liberada. Cada mudança ocorreu entre earliest e observed, inclusive. O
intervalo observado liga as visitas às imagens e às pranchas, sem preencher
os números que o registro pulou.
Atualização durante a execução com TE_CUTSCENE_STATE=240
    python -B tools/art_itinerary.py --log analysis/rc07/arte43/stderr.log
Acrescente --require-finished ao término para exigir cobertura integral do percurso.
"""
import argparse
import bisect
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import struct

from campaign_order import itinerary, ordered
from campaign_start import ROOT
from ptbr_menu import LEVELS

BASE = ROOT / "analysis/rc06b/campanha-pt"
DEST = ROOT / "analysis/rc07/arte"
EARLY = [1388, 2550, 2668, 2864, 3031, 3272, 3783]
NAMES = ("Crash", "Cortex", "TallCrash", "Nina", "None", "Mecha", "NoCharacter")
POSE = re.compile(r"\[probe\] @(\d+) pos \(([^)]*)\) vel \(([^)]*)\).*? ground (\d+) dead (\d+) cam \(([^)]*)\) "
                  r"look \(([^)]*)\) gstate (\d+) chunk (\S+) clock .*? lives (-?\d+)")
STATE = re.compile(r"\[twinsanityevolved\] game state @ boundary (\d+): (\w+) \((\d+)\)")
CHUNK = re.compile(r"\[probe\] @(\d+) chunk 0x[0-9A-Fa-f]+ '([^']+)'")
MOVIE = re.compile(r"\\FMV\\([A-Z0-9_]+\.PSS);1 (?:skipped|opened)")
GRAPH = re.compile(r"\[cs.starts\] b (\d+): \S+ (.+?) r\d+ runs (\d+) <- ")


def area_table():
    """Reproduce g_AreaLevels and g_StoryDone through the port's data mapping."""
    from elftools.elf.elffile import ELFFile
    source = ROOT / "original/SLUS_209.09"
    region = json.loads((ROOT / "native/launcher/discs/region_map_SLUS-20909.json").read_text(encoding="utf8"))
    if hashlib.sha256(source.read_bytes()).hexdigest() != region["elf"]["sha256"]:
        raise ValueError("Executável da edição americana incompatível")
    with source.open("rb") as stream:
        segment, = [s for s in ELFFile(stream).iter_segments() if s["p_type"] == "PT_LOAD"]
        payload, base = segment.data(), segment["p_vaddr"]

    def at(pal, fmt):
        # Addresses defined by the RETAIL declarations in native/game/include/game/oleg.h.
        mapping, = [m for m in region["segments"]
                    if 0 <= pal - int(m["pal"], 16) <= m["bytes"] - struct.calcsize(fmt)]
        usa = int(mapping["other"], 16) + pal - int(mapping["pal"], 16)
        return struct.unpack_from(fmt, payload, usa - base)

    levels, shares = at(0x2E6FD8, "<25i"), at(0x2E7040, "<25B")
    if set(levels) != {-1, *range(len(LEVELS))}:
        raise ValueError("Tabela de títulos incompatível")
    return [dict(id=i, level=l, title_pt=LEVELS[l] if l >= 0 else None, story_percent=shares[i])
            for i, l in enumerate(levels)]


def sample_cs(line):
    # PlayState in native/game/include/game/progress.h. Only the prefix of each
    # diagnostic line is needed, without deserializing every instance of every chunk.
    prefix = line[11:].partition(',"chunks":')[0]
    raw = json.loads(prefix if prefix == line[11:] else prefix + "}")
    word = raw["play"]
    return dict(tick=raw["b"], state=raw["gs"], path=(raw.get("player") or {}).get("chunk"),
                play=word, area=(word >> 16) & 31, story=(word >> 21) & 31, open=(word >> 26) & 31,
                character=(word >> 8) & 15, partner=(word >> 12) & 15, pairing=(word >> 4) & 15)


def difference(expected, actual):
    pair = next(((e, a) for e, a in zip(expected, actual) if e != a), None)
    if pair is None and len(actual) > len(expected):
        pair = (None, actual[len(expected)])
    return dict(expected=pair[0], actual=pair[1]) if pair else None


def scan(path, keys, stop, reference=False):
    """Read only complete lines, so a live log can be checked while it grows."""
    chunks, states, movies, samples = [], [], [], []
    probes, hashes, scripts = {}, {}, defaultdict(list)
    cues, caption_frames, active_caption = [], {}, None
    raw, block = hashlib.sha256(), hashlib.sha256()
    first = last = dead = finished = interval = None
    size = count = gaps = 0
    with path.open("rb") as stream:
        limit = path.stat().st_size
        for line in stream:
            if size + len(line) > limit or not line.endswith(b"\n"):
                break
            raw.update(line)
            size += len(line)
            if line.startswith(b"[probe] @") and b" pos (" in line:
                tick = int(line[9:line.index(b" ", 9)])
                if first is None:
                    first = tick
                elif tick != last + 1:
                    gaps += 1
                if dead is None and b" dead 0 " not in line:
                    dead = tick
                count += 1
                last = tick
                block.update(line.replace(b"\r\n", b"\n"))
                if tick % 1000 == 0 or tick == stop:
                    hashes[str(tick)] = block.hexdigest()
                    block = hashlib.sha256()
                if tick not in keys:
                    continue
                if active_caption:
                    caption_frames[tick] = active_caption
                pose = POSE.match(line.decode("utf8"))
                if not pose:
                    raise ValueError(f"Amostra ilegível no ciclo {tick}")
                pos, velocity, camera, look = ([float(x) for x in pose[k].split()] for k in (2, 3, 6, 7))
                probes[tick] = dict(pos=pos, velocity=velocity, grounded=pose[4] == "1", dead=pose[5] == "1",
                                    camera=camera, look=look, state=int(pose[8]), path=pose[9], lives=int(pose[10]))
            elif line.startswith(b"[cs.state] {"):
                samples.append(sample_cs(line.decode("utf8", errors="replace").strip()))
            elif line.startswith(b"[cs.state] on:"):
                interval = int(re.search(rb"every (\d+) boundaries", line)[1])
            elif line.startswith(b"[caption] "):
                # The caption log is between probes. Keys refer to the picture
                # preceding a boundary. Confirm overlays visually in the PPM.
                stamp, text = line[10:].decode("utf8").rstrip().split(" ms ", 1)
                active_caption = None if text == "off" else text
                cues.append(dict(after=last, elapsed_ms=int(stamp), text=active_caption))
            elif line.startswith(b"[probe] @"):
                if m := CHUNK.match(line.decode("utf8", errors="replace")):
                    if not chunks or chunks[-1][1] != m[2]:
                        chunks.append([int(m[1]), m[2]])
            elif line.startswith(b"[twinsanityevolved] game state"):
                m = STATE.match(line.decode("utf8"))
                if m and (not states or states[-1][1] != m[2]):
                    states.append([int(m[1]), m[2]])
            elif line.startswith(b"[twinsanityevolved] movie:"):
                if m := MOVIE.search(line.decode("utf8", errors="replace")):
                    movies.append(m[1])
            elif reference and line.startswith(b"[cs.starts]"):
                if m := GRAPH.match(line.decode("utf8", errors="replace")):
                    actor = m[2].split("|")[-1]
                    if "DIRECTOR" in actor or "CUTSCENE" in actor:
                        scripts[int(m[1])].append(dict(graph=int(m[3]), actor=actor))
            elif b"--stop-at: exit " in line:
                finished = b"--stop-at: exit 0" in line
    return dict(log=str(path), bytes=size, sha256=raw.hexdigest(), first=first, last=last, samples=count, gaps=gaps,
                first_death=dead, clean_exit=finished, chunks=chunks, states=states, movies=movies, probes=probes,
                hashes=hashes, snapshots=samples, scripts=scripts, interval=interval,
                cues=cues, caption_frames=caption_frames)


def keys(start, end, state):
    n = end - start
    if state == "Credits":
        return [start + n * i // 12 for i in (1, 3, 6, 9, 11)]
    if state in ("MainMenu", "Paused"):
        return [b for b in EARLY if start <= b < end]
    if state not in ("Playing", "Watching") or n < 9:
        return []
    if state == "Watching":
        count = 1 if n < 100 else min(5, 2 + n // 700)
    else:
        count = 1 if n < 145 else min(8, 2 + n // 1250)
    margin = min(84, n // 7)
    if count == 1:
        ticks = {start + n // 2}
    else:
        ticks = {start + margin + i * (n - 2 * margin - 1) // (count - 1) for i in range(count)}
    return sorted(ticks.union(b for b in EARLY if start <= b < end))


def segments(data):
    chunks, states, stop = data["chunks"], data["states"], data["boundaries"] + 1
    edges = sorted({t for t, _ in chunks + states if t >= chunks[0][0]} | {stop})
    result = []
    for lo, hi in zip(edges, edges[1:]):
        visit = bisect.bisect_right(chunks, [lo, "\uffff"]) - 1
        si = bisect.bisect_right(states, [lo, "\uffff"]) - 1
        state, path = states[si][1], chunks[visit][1]
        result.append(dict(start=lo, end=hi, visit=visit+1, path=path, state=state,
                           state_id=si+1, frames=keys(lo, hi, state)))
    return result


def visits(data, rows):
    stages = data["chunks"]
    result = []
    for index, (t, name) in enumerate(stages, 1):
        group = [r for r in rows if r["visit"] == index]
        focus = [b for r in group if r["state"] == "Playing" for b in r["frames"]]
        result.append(dict(visit=index, start=t, end=group[-1]["end"], path=name,
                           frames=[b for r in group for b in r["frames"]], playing=focus,
                           scenes=[r["state_id"] for r in group if r["state"] == "Watching"]))
    return result


def timeline(ref, rows):
    scenes, movie = [], iter(ref["movies"])
    for i, (tick, state) in enumerate(ref["states"], 1):
        if state not in ("Watching", "Movie", "VivendiLogo", "TravellersTalesLogo"):
            continue
        group = [r for r in rows if r["state_id"] == i]
        entry = dict(state_id=i, start=tick, end=ref["states"][i][0], state=state,
                     visits=[r["visit"] for r in group], frames=[b for r in group for b in r["frames"]])
        if state == "Watching":
            entry["nearby_scripts"] = [
                dict(tick=t, **script) for t in range(tick-4, tick+1) for script in ref["scripts"].get(t, ())]
        else:
            entry["movie_skipped"] = next(movie)
        scenes.append(entry)
    if next(movie, None) is not None or any(not r["frames"] for r in scenes if r["state"] == "Watching"):
        raise ValueError("Alguma cena do roteiro não foi associada à sua fonte")
    return scenes


def progress(samples, visits, frame_list):
    """Keep the two bounding observations. No interpolation across a story change."""
    paths = [v["start"] for v in visits]
    ticks = [p["tick"] for p in samples]
    fields = ("area", "story", "open")
    changes = {k: [] for k in fields}
    if any(a >= b for a, b in zip(ticks, ticks[1:])):
        raise ValueError("Amostras do progresso fora de ordem")
    for i, p in enumerate(samples):
        visit = bisect.bisect_right(paths, p["tick"])
        p["visit"] = visit
        p["character_name"] = NAMES[p["character"]] if p["character"] < len(NAMES) else None
        prev = samples[i-1] if i else None
        for field in fields:
            if prev and p[field] == prev[field]:
                continue
            earliest = prev["tick"] + 1 if prev else None
            changes[field].append(dict(previous=prev[field] if prev else None, value=p[field],
                                       earliest=earliest, observed=p["tick"], visit=visit, path=p["path"],
                                       same_visit=bool(prev and visit == prev["visit"])))
    groups = []
    for v in visits:
        points = samples[bisect.bisect_left(ticks, v["start"]):bisect.bisect_left(ticks, v["end"])]
        groups.append(dict(visit=v["visit"], path=v["path"], snapshots=len(points),
                           **{k: list(dict.fromkeys(p[k] for p in points)) for k in fields}))
    # Frames carry only observations bounded on both sides. A change inside the
    # bracket stays unresolved, even if the nearest sample is just one tick away.
    at_frames = {}
    for b in frame_list:
        i = bisect.bisect_left(ticks, b)
        if i == len(samples) or (not i and ticks[i] != b):
            continue
        lo, hi = samples[i if b == ticks[i] else i-1], samples[i]
        at_frames[b] = dict(bracket=[lo["tick"], hi["tick"]],
                            **{k: lo[k] if lo[k] == hi[k] else None for k in (*fields, "character", "pairing")})
    # Link each continuous observed run to its pages. A return to the same area
    # later in the game is a separate run, even if its name hasn't changed.
    for field, runs in changes.items():
        for i, run in enumerate(runs):
            start = run["observed"]
            after = runs[i+1]["observed"] if i+1 < len(runs) else ticks[-1] + 1
            window = samples[bisect.bisect_left(ticks, start):bisect.bisect_left(ticks, after)]
            last = window[-1]["tick"]
            first_index = bisect.bisect_left(frame_list, start)
            stop_index = bisect.bisect_right(frame_list, last)
            images = frame_list[first_index:stop_index]
            assert all(at_frames[b][field] == run["value"] for b in images)
            run.update(last_observed=last, snapshots=len(window),
                       visits=list(dict.fromkeys(p["visit"] for p in window)), frames=images,
                       pages=sorted({n // 16 + 1 for n in range(first_index, stop_index)}))
    return dict(changes=changes, visits=groups, multi_story_visits=[v for v in groups if len(v["story"]) > 1],
                unknown_visits=[v["visit"] for v in groups if not v["snapshots"]],
                frames=at_frames, snapshots=samples)


def snapshot_check(actual):
    # Same sample boundaries as native/runner/te_cutscenes.cpp, InstallState.
    # Ignore an incomplete last boundary when the log is still being written.
    period, last = actual["interval"], actual["last"]
    if not period or last is None:
        return {"reason": "Falta TE_CUTSCENE_STATE ou --trace-player 1"}
    end = last + int(bool(actual["clean_exit"]))
    expected = []
    was_watched = False
    states = actual["states"]
    for (b, name), (after, _) in zip(states, states[1:] + [[end, None]]):
        if b >= end:
            break
        watched = name in {"Watching", "StartingPlay", "Playing"}
        if watched:
            expected.extend(range(b, min(end, after), period))
        elif was_watched:
            expected.append(b)
        was_watched = watched
    observed = [p["tick"] for p in actual["snapshots"] if p["tick"] < end]
    if expected != observed:
        left, right = set(expected), set(observed)
        return dict(missing=sorted(left-right), extra=sorted(right-left),
                    expected=len(expected), observed=len(observed))
    return None


def sync(plan, ref, path, stop):
    keys = set(plan["frames"])
    actual = scan(path, keys, stop)
    last = actual["last"] or 0
    expected = [b for b in plan["frames"] if b <= last]
    wrong = [b for b in expected if actual["probes"].get(b) != ref["probes"][b]]
    block_errors = [int(b) for b, h in actual["hashes"].items() if ref["hashes"].get(b) != h]
    problems = dict(state=difference(ref["states"], actual["states"]), visit=difference(ref["chunks"], actual["chunks"]),
                    movie=difference(ref["movies"], actual["movies"]), blocks=block_errors, probes=wrong,
                    gaps=actual["gaps"], death=actual["first_death"], snapshots=snapshot_check(actual))
    full = (actual["first"] == ref["first"] and last == stop and actual["clean_exit"]
            and all(actual[k] == ref[k] for k in ("samples", "hashes", "states", "chunks", "movies"))
            and not any(problems.values()))
    snapshots = actual["snapshots"]
    guard = [b for b in expected if b+1 < last or full]
    frames_dir = path.parent / "harness"
    missing = []
    for b in guard:
        image = frames_dir / f"frame_{b:06d}.ppm"
        if not image.is_file() or image.stat().st_size != 6220817:
            missing.append(b)
    info = {k: actual[k] for k in ("log", "bytes", "sha256", "first", "last", "clean_exit", "samples", "interval",
                                  "cues", "caption_frames")}
    info.update(status="divergent" if any(problems.values()) else "complete" if full else "partial",
                matching_probes=len(expected)-len(wrong), mismatches=problems, missing_ppm=missing)
    info.update(progress(snapshots, plan["visits"], expected))
    for visit, observed in zip(plan["visits"], info["visits"]):
        visit["observed"] = {k: observed[k] for k in ("area", "story", "open")}
    for row in plan["segments"]:
        row["observed_story"] = list(dict.fromkeys(p["story"] for p in snapshots if row["start"] <= p["tick"] < row["end"]))
    info["synchronized"] = bool(full and snapshots and not missing)
    return info


def build(data, log):
    chunks = data["chunks"]
    if not (data["ok"] and data["boundaries"] == 518300 and len(chunks) == 139
            and len({path for _, path in chunks}) == 123 and not ordered(chunks, itinerary())["missing"]):
        raise ValueError("Campanha de referência incompleta")
    rows = segments(data)
    frames = [b for row in rows for b in row["frames"]]
    if (frames != sorted(set(frames)) or len({r["visit"] for r in rows if r["frames"]}) != len(chunks)):
        raise ValueError("Há visitas sem imagem ou chaves duplicadas")
    ref = scan(log, set(frames), data["boundaries"], True)
    if not (ref["clean_exit"] and ref["first"] == 1280 and ref["last"] == data["boundaries"]
            and ref["hashes"] == data["player_blocks_sha256"] and not ref["gaps"]
            and not ref["first_death"] and ref["states"] == data["states"] and ref["chunks"] == chunks
            and ref["samples"] == data["samples"] and sorted(ref["probes"]) == frames):
        raise ValueError("As amostras ou transições divergem do relatório de referência")
    groups = visits(data, rows)
    scenes = timeline(ref, rows)
    pages = {tick: i // 16 + 1 for i, tick in enumerate(frames)}
    for item in [*groups, *scenes]:
        item["pages"] = sorted({pages[t] for t in item["frames"]})
    result = dict(reference={k: ref[k] for k in ("log", "bytes", "sha256", "first", "last", "samples")},
                  frames=frames, segments=rows, skipped_movies=True, visits=groups, scenes=scenes,
                  area_titles=area_table(), reference_poses=ref["probes"],
                  counts=dict(frames=len(frames), visits=len(groups), unique_paths=len(set(v["path"] for v in groups)),
                              scenes=sum(c["state"] == "Watching" for c in scenes), skipped_movies=len(ref["movies"]),
                              by_state=Counter(r["state"] for r in rows for _ in r["frames"])))
    return result, ref


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", type=Path, default=BASE)
    parser.add_argument("--out", type=Path, default=DEST)
    parser.add_argument("--log", type=Path, help="Registro da execução visual com TE_CUTSCENE_STATE e --trace-player 1")
    parser.add_argument("--require-finished", action="store_true", help="Exigir a campanha inteira, os estados e os PPM")
    args = parser.parse_args()
    if args.require_finished and not args.log:
        parser.error("--require-finished requer --log")
    data = json.loads((args.reference / "report.json").read_text(encoding="utf8"))
    result, ref = build(data, args.reference / "stderr.log")
    print(result["counts"])
    if args.log:
        visual = result["visual"] = sync(result, ref, args.log, data["boundaries"])
        print(visual["status"], "até", visual["last"], "amostras do progresso", len(visual["snapshots"]),
              "enredo", [c["value"] for c in visual["changes"]["story"]],
              "áreas", sorted({c["value"] for c in visual["changes"]["area"]}))
    args.out.mkdir(parents=True, exist_ok=True)
    keys_file = args.out / "frames.txt"
    payload = ",".join(map(str, result["frames"])).encode("ascii")
    if keys_file.exists():
        if keys_file.read_bytes() != payload:
            raise ValueError("As chaves mudaram. Use uma pasta nova e preserve a referência anterior.")
    else:
        keys_file.write_bytes(payload)
    temp = args.out / "roteiro.json.tmp"
    temp.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    temp.replace(args.out / "roteiro.json")
    if args.log and (visual["status"] == "divergent" or (args.require_finished and not visual["synchronized"])):
        raise SystemExit("Campanha divergente ou incompleta. Consulte visual no relatório.")


if __name__ == "__main__":
    main()
