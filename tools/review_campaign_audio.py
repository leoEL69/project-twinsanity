"""Measure the recorded stereo mix for every visit and movie in an art review run."""
import argparse
import json
from pathlib import Path

import numpy as np
from campaign_movies import remap
from campaign_start import ROOT, sha256

RATE = 48000
BLOCK = RATE // 60


def scan(buffer, start, stop):
    # Caller uses inclusive 1-based boundary numbers. Each block ends at its boundary.
    size = stop - start + 1
    if size <= 0:
        raise ValueError("Empty interval")
    squares = np.zeros(2, dtype=np.float64)
    peak = np.zeros(2)
    silent, clipped = [], 0
    for tick in range(start - 1, stop, 600):
        data = buffer[tick * BLOCK:min(tick + 600, stop) * BLOCK]
        if not np.isfinite(data).all():
            raise ValueError(f"Nonfinite stereo PCM at {tick}")
        values = np.abs(data)
        maxima = values.reshape(-1, BLOCK, 2).max(axis=1)
        silent.extend(np.all(maxima == 0, axis=1))
        np.maximum(peak, maxima.max(axis=0), out=peak)
        squares += np.einsum("ij,ij->j", data, data, dtype=np.float64)
        clipped += int(np.count_nonzero(values > 1.0))
    edges = np.flatnonzero(np.diff(np.array([False, *silent, False], dtype=np.int8)))
    runs = (edges[1::2] - edges[::2])
    rms = np.sqrt(squares / (size * BLOCK))
    return dict(first=start, last=stop, frames=size * BLOCK, peak=peak.tolist(),
                rms=rms.tolist(), above_one=clipped, silent_ticks=int(sum(silent)),
                longest_silence_ticks=int(runs.max(initial=0)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("--plan", type=Path, default=ROOT / "analysis/rc07/arte/roteiro.json")
    parser.add_argument("--schedule", type=Path, default=ROOT / "analysis/rc07/filmes/replay/schedule.json")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    meta = json.loads((args.run / "meta.json").read_text(encoding="utf8"))
    plan = json.loads(args.plan.read_text(encoding="utf8"))
    timed = json.loads(args.schedule.read_text(encoding="utf8"))
    pcm = args.run / "mix.f32"
    if not (meta.get("exit") == 0 and meta.get("same_exe") and meta["stop"] == timed["stop"]
            and timed["pad_sha256"] == meta["pad_sha256"] == sha256(args.run / "campaign.padlog")
            and pcm.stat().st_size == timed["stop"] * 8 * BLOCK):
        raise ValueError("Incomplete mix or inconsistent input timeline")
    movies = timed["movies"]
    visits = plan["visits"]
    data = np.memmap(pcm, mode="r", dtype="<f4").reshape(-1, 2)
    # Visits include any movies shown within them. The opening precedes the first visit.
    intervals = [dict(visit=0, path="title", **scan(data, 1, remap(visits[0]["start"], movies) - 1))]
    for visit in visits:
        start = remap(visit["start"], movies)
        end = remap(visit["end"], movies)
        if start != intervals[-1]["last"] + 1:
            raise ValueError(f"Visit discontinuity at {start}")
        intervals.append(dict(visit=visit["visit"], path=visit["path"], **scan(data, start, end - 1)))
    if intervals[-1]["last"] != timed["stop"]:
        raise ValueError("The final visit does not reach the end")
    films = {s["name"]: scan(data, s["start"] + 1, s["end"]) for s in movies}
    results = dict(exe_sha256=meta["exe_sha256"], pcm_sha256=sha256(pcm), rate=RATE,
                   frames=len(data), channels=2, visits=intervals, movies=films,
                   silent_visits=[s["visit"] for s in intervals if not max(s["peak"])],
                   above_one=sum(s["above_one"] for s in intervals),
                   peak=np.max([s["peak"] for s in intervals], axis=0).tolist())
    results["ok"] = (all(results["peak"]) and len(films) == 14 and len(visits) == 139
                     and all(min(s["rms"]) > 0 for s in films.values()))
    args.out.write_text(json.dumps(results, indent=2) + "\n", encoding="utf8")
    print(results["ok"], results["frames"], results["peak"], results["above_one"], results["silent_visits"])
    return int(not results["ok"])


if __name__ == "__main__":
    raise SystemExit(main())
