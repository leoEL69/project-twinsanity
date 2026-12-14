"""Correlate TE_VERTEX_TRACE events in game.log with bench_live.py pacing.csv.

Usage: python tools/check_vertex_trace.py RUN [RUN ...] --slow-ms 20 --warmup 2
JSON is written to stdout. No files are changed. Times are measured render-thread
wall times, not GPU active time. An upload covers only the first write after a
ring switch. Correlation uses absolute start times without fitting a clock offset.
"""
import argparse
from bisect import bisect_right
from collections import Counter, defaultdict
import csv
import json
import math
from pathlib import Path
import re

TRACE = re.compile(
    r"\[vertex-ring\]\s+(\S+) generation (\d+) start_us (\d+) "
    r"sync_us (\d+) buffer_us (\d+) upload_us (\d+)"
)
PHASES = ("sync", "buffer", "first_upload")


def stats(values):
    v = sorted(values)
    if not v:
        return {"count": 0}

    def pct(q):
        rank = (len(v) - 1) * q
        i = int(rank)
        return round(v[i] + (v[math.ceil(rank)] - v[i]) * (rank - i), 5)

    return dict(count=len(v), total=round(math.fsum(v), 5), median=pct(.5),
                p95=pct(.95), p99=pct(.99), maximum=pct(1))


def read_events(path):
    events, invalid = [], 0
    if path.is_file():
        with path.open(encoding="utf-8", errors="replace") as log:
            for line in log:
                if "[vertex-ring]" not in line:
                    continue
                match = TRACE.search(line)
                if not match:
                    invalid += 1
                    continue
                mode, gen, start, *times = match.groups()
                events.append((int(start), mode, int(gen), tuple(map(int, times))))
    return events, invalid


def read_windows(path):
    windows, invalid = [], 0
    if not path.is_file():
        return windows, invalid
    with path.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            try:
                picture, begin, end, sleep = (int(row[key]) for key in
                                                ("picture", "begin_ns", "finish_ns", "sleep_ns"))
            except (ValueError, TypeError, KeyError):
                invalid += 1
                continue
            if not (0 <= sleep <= end - begin) or (windows and begin < windows[-1][1]):
                invalid += 1
                continue
            windows.append((begin, end, picture, (end - begin - sleep) / 1e6))
    return windows, invalid


def phases(events):
    return {name: stats(t[i] / 1000 for _, _, _, t in events) for i, name in enumerate(PHASES)}


def analyze(root, slow_ms=20, warmup=0, endtrim=0, top=6):
    events, bad_log = read_events(root / "game.log")
    windows, bad_csv = read_windows(root / "pacing.csv")
    result = dict(run=root.name, events=len(events), windows=len(windows), malformed_trace=bad_log,
                  malformed_pacing=bad_csv, modes=dict(Counter(e[1] for e in events)),
                  all_events_ms=phases(events))
    report = root / "report.json"
    if report.is_file():
        with report.open(encoding="utf-8-sig") as f:
            meta = json.load(f)
        result["benchmark"] = {key: meta.get(key) for key in ("status", "complete", "valid", "begin", "frames")}
    if not windows or not events:
        result["matching"] = "no_timings" if not events and not windows else (
            "no_vertex_trace" if not events else "no_pacing")
        return result

    starts = [w[0] for w in windows]
    by_row = defaultdict(list)
    outside = 0
    for event in events:
        start, _, _, times = event
        # start_us is truncated. The three durations are individually truncated
        # too, so their sum is a lower bound on elapsed time.
        ns = start * 1000
        i = bisect_right(starts, ns + 999) - 1
        if ns + 999 < starts[0] or ns > windows[-1][1]:
            outside += 1
        elif i >= 0 and ns + sum(times) * 1000 <= windows[i][1]:
            by_row[i].append(event)
    matched = sum(map(len, by_row.values()))
    result.update(matched=matched, outside_pacing_range=outside,
                  between_or_crossing_windows=len(events) - matched - outside)
    if not matched:
        result["matching"] = "disjoint_clocks_or_runs" if outside == len(events) else "no_matching_windows"
        return result
    result["matching"] = "full" if matched == len(events) else "partial"
    lo, hi = starts[0] + round(warmup * 1e9), windows[-1][1] - round(endtrim * 1e9)
    selected = [i for i, (begin, end, _, _) in enumerate(windows) if lo <= begin and end <= hi]
    if not selected:
        result["selection"] = "empty_after_trim"
        return result

    slow = [i for i in selected if windows[i][3] >= slow_ms]
    traced = [i for i in selected if i in by_row]
    coincident = [i for i in slow if i in by_row]
    local_events = [e for i in traced for e in by_row[i]]
    slow_events = [e for i in coincident for e in by_row[i]]

    def traced_ms(i):
        return sum(sum(e[3]) for e in by_row.get(i, ())) / 1000

    def detail(i):
        total = [sum(e[3][j] for e in by_row.get(i, ())) / 1000 for j in range(3)]
        return dict(row=i, picture=windows[i][2], busy_ms=round(windows[i][3], 5),
                    generations=[e[2] for e in by_row.get(i, ())], **dict(zip(PHASES, total)))

    slow_total = math.fsum(windows[i][3] for i in slow)
    result["selection"] = dict(
        windows=len(selected), traced_windows=len(traced), slow_windows=len(slow),
        slow_with_event=len(coincident), slow_without_event=len(slow) - len(coincident),
        traced_ge_threshold=sum(traced_ms(i) >= slow_ms for i in traced),
        slow_traced_pct=round(100 * sum(traced_ms(i) for i in slow) / slow_total, 3) if slow_total else None,
        busy_ms=stats(windows[i][3] for i in selected),
        busy_with_event_ms=stats(windows[i][3] for i in traced),
        busy_without_event_ms=stats(windows[i][3] for i in selected if i not in by_row),
        matched_events_ms=phases(local_events), slow_events_ms=phases(slow_events),
        slowest_ms=[detail(i) for i in sorted(selected, key=lambda i: windows[i][3], reverse=True)[:top]])
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("runs", nargs="+", type=Path, help="bench_live.py output folders")
    parser.add_argument("--slow-ms", type=float, default=20, help="Threshold on finish - begin - sleep (default 20)")
    parser.add_argument("--warmup", type=float, default=0, help="Seconds to exclude at the beginning")
    parser.add_argument("--endtrim", type=float, default=0, help="Seconds to exclude at the end")
    parser.add_argument("--top", type=int, default=6, help="Maximum number of slowest windows per run")
    args = parser.parse_args()
    if args.slow_ms <= 0 or args.top < 0 or not all(math.isfinite(v) and v >= 0 for v in
                                                     (args.slow_ms, args.warmup, args.endtrim)):
        parser.error("Use positive --slow-ms and nonnegative --warmup, --endtrim and --top.")
    runs = []
    for root in args.runs:
        try:
            runs.append(analyze(root, args.slow_ms, args.warmup, args.endtrim, args.top))
        except (OSError, ValueError, csv.Error) as exc:
            runs.append(dict(run=root.name, matching="read_error", error=type(exc).__name__))
    print(json.dumps(dict(slow_ms=args.slow_ms, warmup_s=args.warmup, endtrim_s=args.endtrim,
                          runs=runs), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
