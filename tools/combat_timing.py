"""Audit 60 Hz combat replays from bench_beach.py with TE_CUTSCENE_STARTS=1.

Usage: python -B tools/combat_timing.py analysis/rc18/prev/ants ants

native/platform/nativeee/host/graphics.cpp hands a picture to the renderer
with harness_key = BoundaryCount() + 1 and picture = ++pictures_handed.
The counter in frames.csv is that picture ordinal, restored from the save.
In host/time.cpp Clock::Boundary increments the boundary before calling the
hook in native/runner/te_cutscenes.cpp (InstallStarts). A save at B resumes
with a picture for B+1. Earlier loading screens can give the counters very
different values. Never treat an absolute picture number as a game tick.

For these uninterrupted single-picture ticks, pair each hook with the
picture preceding its boundary. The log does not timestamp when the actor
became visible. The +/-3 neighborhood tests proximity, not causation or
exact scanout time. Each sample is the interval ending at that picture's
swap_begin_ns, before SDL_GL_SwapWindow. It excludes the later PPM export
from that timestamp. Overlapping windows count each interval only once.
The main result covers the whole fight. 'trimmed' requires both endpoints
inside bench_beach's [120:-10] slice. P99 uses nearest rank to stay within
the observed range even for small samples. 'ok' means the audit was valid.
"""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path
import re
import sys

# The command-line preparation scripts import their siblings by module name.
if __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import prepare_boss
import prepare_mobs
if __package__:
    sys.path.pop(0)


SCENES = (*prepare_mobs.SCENES, *prepare_boss.MARKERS)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def markers(scene, text):
    """Validate the same actors, rooms and behavior IDs as the preparation.

    In live play, collision triggers may shift a few ticks relative to the
    deterministic setup. Require the same ordered group sizes for the crowds
    and report those shifts instead of sampling the old timestamps.
    """
    shifts = []
    if scene in prepare_mobs.SCENES:
        s = prepare_mobs.SCENES[scene]
        area, start, stop = s.area, s.start, s.stop
        suffix, graph, expected = s.actor, s.behavior, sum(s.events.values())
        matches = filter(None, map(prepare_mobs.EVENT.match, text.splitlines()))
        events = Counter(int(m[1]) for m in matches if m[2].replace("\\\\", "\\") == area
                         and m[3].split("|")[-1] == suffix and int(m[4]) == graph and start < int(m[1]) <= stop)
        require(list(events.values()) == list(s.events.values()), f"Unexpected waves of {suffix}: {dict(events)}")
        shifts = [actual - reference for actual, reference in zip(events, s.events)]
    else:
        require(scene in prepare_boss.MARKERS, f"Unknown scene {scene}")
        area, _, phases = next(level for level in prepare_boss.LEVELS.values() if scene in level[2])
        _, start, stop = phases[scene]
        suffix, graph, expected = prepare_boss.MARKERS[scene]
        events = Counter(int(t) for t, actor, g, _ in prepare_boss.EVENT.findall(text)
                         if actor.endswith(suffix) and int(g) == graph and start < int(t) <= stop)
    require(sum(events.values()) == expected, f"Expected {expected} activations of {suffix} graph {graph}")
    # The ant arena begins with a directed shot before control returns.
    states = ("12", "13") if scene == "ants" else ("12",)
    probes = [m for m in prepare_boss.final.PROBE.finditer(text) if start < int(m[1]) <= stop]
    require(probes and int(probes[0][1]) <= start + 10 and int(probes[-1][1]) >= stop - 10
            and probes[-1][4] == "12" and all(m[3] == "0" and m[4] in states and m[5] == area for m in probes),
            f"Incomplete or interrupted fight in {area}")
    return start, stop, events, suffix, graph, shifts


def alignment(text, rows, start, stop):
    # The restored clock has no previous release time on its first tick.
    # TE_TICK_LOG_MS=0 therefore begins at start+2, not start+1.
    loads = re.findall(r"savestate: loaded .*? \(boundary (\d+),", text)
    require(loads == [str(start)] and f"--stop-at {stop} reached" in text, "Unexpected save or stop")
    ticks = [int(n) for n in re.findall(r"tick: boundary (\d+) took ", text)]
    require(ticks == list(range(start + 2, stop + 1)), "Missing or repeated game ticks")
    require(len(rows) == stop - start, "Expected exactly one picture per game boundary")
    require(all(int(row["target_hz"]) == 60 and not int(row["interpolated"]) and not int(row["repeated"])
                for row in rows), "Expected 60 Hz with no interpolated or repeated pictures")
    first = int(rows[0]["picture"])
    require(all(int(row["picture"]) == first + i for i, row in enumerate(rows)), "Nonconsecutive pictures")
    last = int(rows[-1]["picture"])
    require(f"(pictures {last}, presents {last}, re-presented 0," in text, "Final presenter counters disagree")
    offset = start + 1 - first
    # Optional TE_GFX_INTERP_DIAG logs the boundary *before* harness_key.
    anchors = re.findall(r"hand-over: picture (\d+) boundary (\d+) field ", text)
    require(all(int(p) + offset == int(b) + 1 for p, b in anchors), "Picture anchor disagrees with tick mapping")
    return offset


def summarize(intervals, ticks):
    require(ticks, "No intervals near the verified events")
    values = sorted(intervals[t] for t in ticks)
    peak = min(t for t in ticks if intervals[t] == values[-1])
    late = sorted(t for t in ticks if intervals[t] > 25_000_000)
    return dict(samples=len(values), p99_ms=values[(99 * len(values) - 1) // 100] / 1e6,
                peak_ms=values[-1] / 1e6, peak_boundary=peak, over_25_ms=len(late), over_25_ticks=late)


def analyze(path: Path, scene: str) -> dict:
    """Return a JSON-compatible audit. Incomplete runs are reported as ok=False."""
    try:
        text = (path / "game.log").read_text(encoding="latin1")
        start, stop, events, actor, graph, shifts = markers(scene, text)
        with (path / "frames.csv").open(newline="", encoding="utf-8-sig") as file:
            rows = list(csv.DictReader(file))
        offset = alignment(text, rows, start, stop)
        swaps = [int(row["swap_begin_ns"]) for row in rows]
        require(swaps[0] > 0 and all(b > a for a, b in zip(swaps, swaps[1:])), "Invalid swap stamps")
        intervals = {int(row["picture"]) + offset: b - a
                     for row, a, b in zip(rows[1:], swaps, swaps[1:])}
        nearby = {t for event in events for t in range(event - 3, event + 4)}
        require(nearby <= intervals.keys(), "Incomplete event windows")
        trimmed = {t for t in nearby if start + 122 <= t <= stop - 10}
        trimmed_events = sum(n for t, n in events.items() if t in trimmed)
        return dict(ok=True, scene=scene, start=start, stop=stop, metric="swap_begin_ns",
                    actor=actor, graph=graph, wave_shift_ticks=shifts,
                    activations=sum(events.values()), boundary_minus_picture=offset,
                    events=[dict(boundary=t, picture=t - offset, count=n) for t, n in sorted(events.items())],
                    trimmed=dict(activations=trimmed_events, **summarize(intervals, trimmed)),
                    **summarize(intervals, nearby))
    except (OSError, ValueError, TypeError, KeyError, csv.Error) as exc:
        return dict(ok=False, scene=scene, error=str(exc))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    parser.add_argument("scene", choices=SCENES)
    args = parser.parse_args()
    result = analyze(args.path, args.scene)
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result["ok"] else 1)
