"""Retime a complete NTSC-U pad recording for uninterrupted movie playback.

The reference has one world update in each pre-rendered video. Keep all
original controller samples and insert only the fields shown by the player.
Use with TE_QA_MOVIE_REPLAY=1, --deterministic and --play-pad. No game state,
save or story commands are generated.
"""
import argparse
import bisect
import hashlib
import json
from pathlib import Path
import re
import struct

from campaign_start import ROOT, read_pad, sha256

BASE = ROOT / "analysis"
ORDER = ("VIVENDI", "TTIDENT", "H01_A", "H01_F", "B01_A", "B01_B", "H02_A",
         "H02_B", "H02_KA", "H03_F", "H02_N", "B04_A", "H04_DA", "H04_DB")
STOP = 518300
# The five interactive scenes advanced by this recording have separate
# natural-playthrough evidence in campaign_scenes_av.py. These are the
# original input boundaries, before the extra fields of the movies.
SCENE_ADVANCES = (3152, 18501, 34601, 61650, 174452)


def check(value, message):
    if not value:
        raise ValueError(message)


def schedule(reference, catalog):
    videos = {v["name"]: v["video"] for v in json.loads(catalog.read_text())["videos"]}
    movies, offset, pending = [], 0, None
    with reference.open(encoding="utf8", errors="replace") as stream:
        for line in stream:
            opened = re.search(r"movie: .*?([A-Z0-9_]+)\.PSS;1 skipped \(skip movies\)", line)
            if opened:
                check(not pending, "Unclosed reference movie")
                pending = opened[1]
            if not pending:
                continue
            end = re.search(r"game state @ boundary (\d+): (?:VivendiLogo|TravellersTalesLogo|Movie) .*?, next (?!NoState)", line)
            if not end:
                continue
            name = pending
            entry = int(end[1]) - 4  # 4 fields between returning the screen and requesting the next state
            video = videos[name + ".PSS"]
            check(video["r_frame_rate"] == "30/1", f"Unexpected frame rate for {name}")
            count = int(video["nb_read_frames"])
            first = entry + offset
            keys = [first + 2 * round(count * p / 100) for p in (6, 16, 28, 40, 50, 65, 78, 92)]
            offset += 2 * count
            movies.append(dict(name=name, after=entry, frames=count, start=first, end=entry + offset,
                               offset=offset, keys=keys))
            pending = None
    check(not pending and tuple(m["name"] for m in movies) == ORDER, "Incomplete or unexpected movie itinerary")
    return movies


def remap(tick, movies):
    for movie in reversed(movies):
        if tick > movie["after"]:
            return tick + movie["offset"]
    return tick


def build(args):
    movies = schedule(args.reference, args.catalog)
    pad = read_pad(args.pad)
    ticks = sorted(pad)
    for m in movies:
        prev = ticks[bisect.bisect_right(ticks, m["after"]) - 1]
        check(pad[prev].partition("#")[0].split() == ["0000", "128", "128", "128", "128"],
              "Controller was not neutral before " + m["name"])
    keys = [int(x) for x in args.frames.read_text(encoding="utf-8-sig").split(",") if x.strip()]
    check(keys and keys == sorted(set(keys)) and 1 <= keys[0] <= keys[-1] <= STOP, "Invalid reference captures")
    retimed = {k: remap(k, movies) for k in keys}
    all_keys = sorted(set(retimed.values()).union(*(m["keys"] for m in movies)))
    target = args.out
    target.mkdir(parents=True, exist_ok=False)
    output = target / "campaign.padlog"
    with output.open("x", encoding="ascii", newline="\n") as stream:
        stream.write("# twinsanityevolved padlog v1\n# text-language=portuguese\n# speech-language=english\n")
        for tick in ticks:
            stream.write(f"{remap(tick, movies)} {pad[tick]}\n")
    check(read_pad(output) == {remap(t, movies): pad[t] for t in ticks}, "Controller sequence changed")
    (target / "frames.txt").write_text(",".join(map(str, all_keys)), encoding="ascii")
    result = dict(stop=remap(STOP, movies), inputs=len(ticks), frames=len(all_keys), source_sha256=sha256(args.pad),
                  pad_sha256=sha256(output), movies=movies, gameplay=retimed)
    (target / "schedule.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf8")
    print("stop", result["stop"], "inputs", len(ticks), "captures", len(all_keys), "movies", len(movies))


def probes(file):
    # Avoid reading a pair of large campaign logs into memory at once.
    with file.open("rb") as stream:
        for line in stream:
            if line.startswith(b"[probe] @") and b" pos (" in line and line.endswith(b"\n"):
                tick, _, row = line[9:].partition(b" pos ")
                yield int(tick), row.rstrip()


def movement(reference, actual, movies, limit):
    """Compare every position, velocity, state, camera, time and life count.

    Inserted movie fields have no counterparts in the no-movie recording.
    Their indices must still be contiguous and their game state must be Movie.
    """
    old = probes(reference)
    row = next(old, None)
    first = remap(1280, movies)
    last = first - 1
    matched = inserted = 0
    different, timing = [], []
    difference_count = trajectory_count = timing_count = outside_count = 0
    last_base = None
    digest = hashlib.sha256()
    baseline = hashlib.sha256()
    for tick, values in probes(actual):
        if tick > limit:
            break
        check(tick == last + 1, f"Missing or repeated player sample at {last + 1}, got {tick}")
        last = tick
        check(row is not None, f"Unexpected sample {tick}")
        base, expected = row
        target = remap(base, movies)
        if tick < target:
            check(b" gstate 14 " in values and b" dead 0 " in values, f"Unexpected extra field at {tick}")
            inserted += 1
            continue
        check(tick == target, f"Missing player sample at {target}")
        check(base == 1280 + matched, f"Invalid reference at {base}")
        last_base = base
        if expected != values:
            # Retain the unmodified samples and hashes even when only a
            # movie's transient delta differs. World clock is part of the
            # trajectory and must match on every comparable sample.
            difference_count += 1
            if len(different) < 32:
                different.append(dict(reference=base, actual=tick, expected=expected.decode(), observed=values.decode()))
            before = re.search(rb" frame_time (-?\d+) lives ", expected)
            after = re.search(rb" frame_time (-?\d+) lives ", values)
            check(before and after, f"Invalid timing sample at {tick}")
            if expected[:before.start(1)] + expected[before.end(1):] != values[:after.start(1)] + values[after.end(1):]:
                trajectory_count += 1
            if before[1] != after[1]:
                timing_count += 1
                in_movie = b" gstate 14 " in expected and b" gstate 14 " in values
                outside_count += int(not in_movie)
                if len(timing) < 32:
                    name = next((m["name"] for m in movies if m["after"] < base <= m["after"] + 5), None)
                    state = re.search(rb" gstate (\d+) ", values)
                    timing.append(dict(reference=base, actual=tick, state=int(state[1]), movie=name if in_movie else None,
                                       expected=int(before[1]), observed=int(after[1])))
        baseline.update(str(base).encode() + b" " + expected + b"\n")
        digest.update(str(base).encode() + b" " + values + b"\n")
        matched += 1
        row = next(old, None)
    return dict(first=first, last=last, base=last_base, samples=matched,
                inserted=inserted, differences=different, difference_count=difference_count,
                trajectory_mismatches=trajectory_count, frame_time_differences=timing,
                frame_time_mismatches=timing_count, frame_time_outside_movies_mismatches=outside_count,
                sha256=digest.hexdigest(), reference_sha256=baseline.hexdigest())


def movie_records(log, movies):
    opened, closed, log_summary, skipped = [], [], [], []
    frames = []
    with log.open(encoding="utf8", errors="replace") as stream:
        prior = 0
        for line in stream:
            if not line.endswith("\n"):
                break
            if line.startswith("[probe] @"):
                prior = int(line[9:].partition(" ")[0])
            elif line.startswith("[movie] present "):
                match = re.match(r"\[movie\] present (\d+) at field (\d+)", line)
                check(match and len(opened) == len(closed) + 1 and int(match[1]) == len(frames)
                      and int(match[2]) == len(frames) * 2 + 1,
                      "Movie frame missing or repeated")
                frames.append(int(match[1]))
            elif line.startswith("[movie] ") and " closed: " in line:
                match = re.search(r"([A-Z0-9_]+)\.PSS;1 closed: .*? (\d+) uploads .*? (\d+) presents in (\d+) fields", line)
                check(match and len(closed) < len(movies), "Invalid movie close record")
                name, uploaded, presented, fields = match.groups()
                item = movies[len(closed)]
                check(name == item["name"] and int(presented) == int(uploaded) == item["frames"] == len(frames)
                      and int(fields) == item["frames"] * 2, f"Incomplete playback of {name}")
                check(len(opened) == len(closed) + 1 and opened[-1] == name, f"Unpaired close for {name}")
                check(not prior or prior == item["end"], f"Unexpected end of {name} at {prior}")
                closed.append(name)
                frames.clear()
            elif line.startswith("[twinsanityevolved] movie: "):
                if " constructs=" in line:
                    log_summary.append(line.strip())
                else:
                    match = re.search(r"([A-Z0-9_]+)\.PSS;1 opened: .*? @ 30\.000 fps, sound track 0 \(PCM 48 kHz\)", line)
                    check(match and len(opened) == len(closed) < len(movies), f"Unexpected movie event: {line.strip()}")
                    item = movies[len(opened)]
                    check(match[1] == item["name"] and (not prior or prior == item["start"]),
                          f"Unexpected opening of {match[1]} at {prior}")
                    opened.append(match[1])
            elif line.startswith("[te.cutscene] skipped:"):
                skipped.append(prior)
    return dict(opened=opened, closed=closed, current_pictures=len(frames), cutscene_skips=skipped,
                summary=log_summary)


def movie_samples(folder, source, catalog, movies):
    """Compare the stereo mix during each presentation to the original PCM.

    Read individual PSS sectors from the same image embedded at the end of
    the game package. No second copy of the image is needed.
    """
    import numpy as np
    from test_audio_movie import reference
    videos = {v["name"]: v for v in json.loads(catalog.read_text())["videos"]}
    from bundle_pc import MAGIC, SIZE
    path = folder / "mix.f32"
    mix = np.memmap(path, mode="r", dtype="<f4", shape=(path.stat().st_size // 8, 2))
    result = {}
    with source.open("rb") as f:
        size = f.seek(0, 2)
        offset = 0
        if size != SIZE:
            f.seek(-32, 2)
            signature, offset, length = struct.unpack("<16sQQ", f.read(32))
            check(signature == MAGIC and length == SIZE and offset + length + 32 == size,
                  "Invalid or missing USA disc image")
        for movie in movies:
            name = movie["name"]
            item = videos[name + ".PSS"]
            f.seek(offset + item["sector"] * 2048)
            pss = f.read(item["size"])
            check(hashlib.sha256(pss).hexdigest() == item["sha256"], f"Disc mismatch for {name}")
            pcm = reference(pss)
            length = min(len(pcm), movie["frames"] * 1600)
            start = movie["start"] * 800
            actual = mix[start:start + length]
            check(len(actual) == length, f"Missing movie audio for {name}")
            same = np.all(actual * 32768 == pcm[:length], axis=1)
            result[name] = dict(start=start, stereo_frames=length, identical=int(same.sum()),
                                tail_after_video=len(pcm) - length, sha256=hashlib.sha256(actual).hexdigest())
    return result


def pictures(folder, movies):
    result = {}
    for m in movies:
        images = {}
        for tick in m["keys"]:
            image = folder / "harness" / f"frame_{tick:06d}.ppm"
            with image.open("rb") as f:
                check(f.readline() == b"P6\n" and f.readline() == b"1920 1080\n" and f.readline() == b"255\n",
                      f"Unexpected capture format at {tick}")
                rgb = f.read()
            check(len(rgb) == 1920 * 1080 * 3, f"Incomplete capture at {tick}")
            images[str(tick)] = hashlib.sha256(rgb).hexdigest()
        check(len(set(images.values())) > 1, "Static captures for " + m["name"])
        result[m["name"]] = images
    return result


def inspect(args):
    folder = args.inspect
    meta = json.loads((folder / "meta.json").read_text(encoding="utf8"))
    log = folder / "stderr.log"
    command = meta["command"]
    game = args.exe or Path(command[0])
    source = args.iso or game
    movies = schedule(args.reference, args.catalog)
    stop = remap(STOP, movies)
    check(meta["stop"] == stop and command[command.index("--stop-at") + 1] == str(stop), "Unexpected run length")
    check(set(("--play-pad", "--deterministic", "--trace-state", "--trace-player")) <= set(command)
          and not set(("--skip-movies", "--no-audio", "--load-state", "--autopilot")) & set(command),
          "This run was not a full presentation from the beginning")
    settings = meta["settings"]
    check(all(settings.get(k) == "1" for k in ("TE_QA_MOVIE_REPLAY", "TE_MOVIE_TRACE", "TE_HARNESS_SAVE"))
          and not settings.get("TE_GFX_NO_DRAW"), "Invalid capture settings")
    check(meta["config_sha256"] == sha256(folder / "video.ini"), "Configuration changed")
    pad = read_pad(args.pad)
    check({remap(k, movies): v for k, v in pad.items()} == read_pad(folder / "campaign.padlog")
          and meta["pad_sha256"] == sha256(folder / "campaign.padlog"), "Input sequence differs")
    if not args.partial:
        check(sha256(game) == meta["exe_sha256"] and meta["same_exe"] and meta["exit"] == 0,
              "Binary changed or test still running")
    with log.open(encoding="utf8", errors="replace") as f:
        head = f.read(100000)
    check("[te.qa] movie replay: full playback" in head and "-> text portuguese by " in head, "Wrong mode or language")
    result = dict(exe_sha256=meta["exe_sha256"], pad_sha256=meta["pad_sha256"], partial=args.partial)
    stats = result["movies"] = movie_records(log, movies)
    trace = result["trajectory"] = movement(args.reference, log, movies, stop)
    ready = [m for m in movies if m["name"] in stats["closed"] and m["end"] < trace["last"] - 60]
    pcm = result["sound"] = movie_samples(folder, source, args.catalog, ready)
    result["images"] = pictures(folder, ready)
    tests = result["checks"] = dict(
        trajectory=trace["trajectory_mismatches"] == 0, frame_time=trace["frame_time_mismatches"] == 0,
        frame_time_outside_movies=trace["frame_time_outside_movies_mismatches"] == 0,
        sound=all(t["identical"] == t["stereo_frames"] for t in pcm.values()))
    if not args.partial:
        count = sum(m["frames"] for m in movies)
        expected = sum(x["stereo_frames"] for x in pcm.values())
        tests.update(
            playback=len(ready) == len(ORDER) and stats["opened"] == stats["closed"] == list(ORDER),
            scene_advances=stats["cutscene_skips"] == [remap(tick, movies) for tick in SCENE_ADVANCES],
            timeline=trace["samples"] == 517021 and trace["base"] == STOP and trace["last"] == stop,
            audio_length=(folder / "mix.f32").stat().st_size == stop * 800 * 8,
            audio_video_totals=len(stats["summary"]) == 1 and all(s in stats["summary"][0] for s in (
                "opens=14 failed=0 skipped=0 closes=14 unknown=0",
                f"decoded={count} queued={count} uploaded={count} presents={count} ",
                # Draw() waits for the first two texture uploads of each movie.
                f"draws={count - 2 * len(movies)} ",
                f"fields={count * 2} ", f"pcm frames={expected} silence=0")))
    # A complete run and an exact replay are two separate claims.
    result["complete"] = not args.partial and tests["timeline"] and tests["playback"] and tests["audio_length"]
    result["strict_match"] = result["complete"] and all(tests.values())
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x", encoding="utf8") as f:
        json.dump(result, f, indent=2)
        f.write("\n")
    print("movies", len(ready), "reference", trace["base"], "observed", trace["last"], tests)
    check(all(tests.values()), "Playback differences recorded")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--reference", type=Path, default=BASE / "rc06b/campanha-pt/stderr.log")
    p.add_argument("--catalog", type=Path, default=BASE / "fmv.json")
    p.add_argument("--pad", type=Path, default=BASE / "campaign-start/new-game.padlog")
    p.add_argument("--frames", type=Path, default=BASE / "rc07/arte/frames.txt")
    p.add_argument("--inspect", type=Path, help="Verify this run and write a JSON report instead of generating inputs")
    p.add_argument("--partial", action="store_true", help="Only compare samples seen so far, never report completion")
    p.add_argument("--exe", type=Path, help="Same executable at a new location")
    p.add_argument("--iso", type=Path, help="Source image if testing a development executable")
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    if args.inspect:
        inspect(args)
    else:
        build(args)


if __name__ == "__main__":
    main()
