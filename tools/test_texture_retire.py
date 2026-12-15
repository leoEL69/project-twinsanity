"""Compare the chase texture unload at 16:9 in RC22 and an optional fixed build.

Each root contains pacote/Crash Twinsanity.exe and its own mobs/chase state.
Keep the logs, frames.fhash and sampled PPMs in a fresh output directory.
"""
import argparse
import json
from pathlib import Path
import re

import numpy as np

from campaign_start import ROOT, sha256
from test_combat_render import SCENES, run
from test_remaster_stages import require


def inspect_run(folder, threaded, start, stop):
    log = (folder / "game.log").read_text(encoding="latin1")
    require(re.search(r"renderer started: .*render thread " + ("on" if threaded else "off") + r"\b", log),
            f"Wrong renderer mode in {folder}")
    require("deterministic 60 Hz" in log and "hidden drawable: 1920x1080" in log, f"Wrong clock or size in {folder}")
    summary = re.findall(r"summary: presents (\d+) \(with draws (\d+)\).*?submitted (\d+), dropped (\d+)\)"
                         r".*?render thread (on|off) \(frames (\d+),", log)
    census = re.findall(r"\(pictures (\d+), presents (\d+), re-presented (\d+),", log)
    require(summary and census, f"No final graphics counters in {folder}")
    presents, drawn, submitted, drops, mode, frames = summary[-1]
    last_picture, shown, repeats = map(int, census[-1])
    require(last_picture == shown == int(presents) and repeats == 0, f"Picture count mismatch in {folder}")
    require(int(drawn) == stop - start and mode == ("on" if threaded else "off")
            and int(frames) == (stop - start if threaded else 0), f"Incomplete renderer run in {folder}")

    # RenderFrame increments g.pictures BEFORE its dropped-draw diagnostic.
    # PresentFrame records BoundaryCount()+1. te_harness emits one index row
    # even for unselected captures (hash zero). Reconstruct picture -> tick
    # from that ordered index and the final census, never a hardcoded offset.
    rows = (folder / "harness/frames.fhash").read_text().splitlines()
    ticks = [int(line.split(",", 1)[0]) for line in rows]
    require(ticks == list(range(start + 1, stop + 1)), f"Nonconsecutive frame index in {folder}")
    first = last_picture - len(ticks) + 1
    events = []
    for picture, count in re.findall(r"\[te\.gfx\.interp\] picture (\d+) dropped (\d+) draws", log):
        picture = int(picture)
        require(first <= picture <= last_picture, f"Picture {picture} outside index in {folder}")
        events.append(dict(picture=picture, tick=ticks[picture - first], dropped=int(count)))
    require(sum(e["dropped"] for e in events) == int(drops), f"Missing drop diagnostics in {folder}")
    return dict(mode=mode, first_picture=first, last_picture=last_picture, first_tick=ticks[0],
                last_tick=ticks[-1], tick_minus_picture=ticks[0] - first, submitted=int(submitted),
                dropped=int(drops), events=events)


def pixels(folder, tick):
    path = folder / "harness" / f"frame_{tick:06d}.ppm"
    with path.open("rb") as stream:
        require(stream.read(17) == b"P6\n1920 1080\n255\n", f"Unexpected PPM in {path}")
        return np.fromfile(stream, dtype=np.uint8).reshape(1080, 1920, 3)


def compare(args, result):
    scene = "chase"
    sub, original_keys = SCENES[scene]
    metadata = json.loads((args.baseline / sub / "state.json").read_text())
    start, stop = metadata["start"], metadata["stop"]
    runs = result["runs"]
    samples = {}
    hashes = {}

    def measure(name, root, threaded, keys, save):
        if root not in hashes:
            hashes[root] = sha256(root / "pacote/Crash Twinsanity.exe")
        settings = dict(TE_GFX_INTERP_DIAG="1", TE_GFX_RENDER_THREAD=str(int(threaded)),
                        TE_GFX_MESH_SIMD="2", TE_GFX_QA_HD="1")
        SCENES[scene] = (sub, keys)
        try:
            data, samples[name] = run(root, name, hashes[root], scene, args.out, "rc22", save,
                                      diagnostics=settings)
        finally:
            SCENES[scene] = (sub, original_keys)
        data.update(inspect_run(args.out / scene / name, threaded, start, stop))
        data.update(exe_sha256=hashes[root], root=str(root), settings=settings)
        runs[name] = data
        print(name, "dropped", data["dropped"], "tick - picture", data["tick_minus_picture"],
              data["events"], flush=True)
        if name != "probe":
            require(data["pad"] == runs["probe"]["pad"] and samples[name] == samples["probe"],
                    f"Different controls or player/camera trajectory in {name}")
            require(data["tick_minus_picture"] == runs["probe"]["tick_minus_picture"],
                    f"Changed picture alignment in {name}")
        return data

    probe = measure("probe", args.baseline, False, original_keys, False)
    require(probe["dropped"] == 15, "Expected 15 dropped draws in synchronous RC22")
    affected = {event["tick"] for event in probe["events"]}
    keys = sorted({tick + offset for tick in affected for offset in range(-args.radius, args.radius + 1)
                   if start < tick + offset <= stop})
    require(len(set(keys) - affected) >= 2, "Missing unaffected frames around the drop")
    result.update(affected_ticks=sorted(affected), sampled_ticks=keys)
    sync = measure("sync", args.baseline, False, keys, not args.hash_only)
    require(sync["events"] == probe["events"], "Different drops on RC22 replay")
    reference = measure("threaded", args.baseline, True, keys, not args.hash_only)
    require(reference["dropped"] == 0, "RC22 threaded reference dropped draws")
    candidate = None
    if args.candidate:
        candidate = measure("candidate", args.candidate, False, keys, not args.hash_only)

    rows = result["comparisons"] = []
    for tick in keys:
        signature = reference["hashes"][tick]
        row = dict(tick=tick, picture=tick - sync["tick_minus_picture"], affected=tick in affected,
                   sync_differs=sync["hashes"][tick] != signature)
        rows.append(row)
        if candidate:
            row["candidate_differs"] = candidate["hashes"][tick] != signature
        if not args.hash_only:
            expected = pixels(args.out / scene / "threaded", tick)
            for name in (("sync", "candidate") if candidate else ("sync",)):
                delta = pixels(args.out / scene / name, tick) != expected
                count = int(np.count_nonzero(np.any(delta, axis=2)))
                row[name + "_different_pixels"] = count
                require(bool(count) == row[name + "_differs"], f"RGB/hash mismatch for {name} at {tick}")
    changed = result["changed_ticks"] = [r["tick"] for r in rows if r["sync_differs"]]
    result["unaffected_differences"] = sorted(set(changed) - affected)
    result["unchanged_drop_ticks"] = sorted(affected - set(changed))
    print("RC22 changed ticks", changed, "of", len(keys), "sampled", flush=True)
    # A discarded primitive can be completely occluded. Record that outcome
    # separately from a change on a frame that had no failed submissions.
    require(not result["unaffected_differences"], "Unexpected difference on a neighboring frame")
    if candidate:
        require(candidate["dropped"] == 0, "Synchronous candidate still drops draws")
        require(not any(r["candidate_differs"] for r in rows), "Candidate differs from threaded RC22")
    result["ok"] = True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="Fresh directory for all artifacts")
    parser.add_argument("--baseline", type=Path, default=ROOT / "analysis/rc22/final")
    parser.add_argument("--candidate", type=Path, nargs="?", const=ROOT / "analysis/rc24/final")
    parser.add_argument("--radius", type=int, default=3, choices=range(1, 11))
    parser.add_argument("--hash-only", action="store_true", help="Keep hashes and logs without the PPMs")
    opts = parser.parse_args()
    opts.out.mkdir(parents=True, exist_ok=False)
    report = dict(ok=False, runs={})
    try:
        compare(opts, report)
    except Exception as error:
        report["error"] = str(error)
        raise
    finally:
        (opts.out / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("OK", opts.out / "report.json")
