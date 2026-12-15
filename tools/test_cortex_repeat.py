"""Repeat the throne replay sequentially and compare all 32 frames around tick 14986.

python -B tools/test_cortex_repeat.py --root analysis/rc24/final --release rc24 --out analysis/rc24/cortex-repeat
"""
import argparse
import hashlib
import json
from pathlib import Path
import re

from campaign_start import ROOT, sha256
import test_combat_render as combat
from test_remaster_stages import require


TICKS = list(range(14976, 15008))
MIN_RUNS = 5
SCENE = "cortex"


def inspect(folder, phase, result, probes):
    log = (folder / "game.log").read_text(encoding="latin1")
    start, stop = phase["start"], phase["stop"]
    workers = re.search(r"geometry builds: (\d+) worker thread", log)
    require(workers and int(workers[1]) > 0, "Expected the normal geometry worker pool")
    require(f"(boundary {start}," in log and "deterministic 60 Hz" in log
            and "hidden drawable: 1920x1080" in log, "Unexpected state, clock or drawable")

    # Check the original index as well as the selected hashes. A dictionary
    # alone would conceal a duplicate frame number or a reordered record.
    index = folder / "harness/frames.fhash"
    rows = index.read_text(encoding="ascii").splitlines()
    require([int(row.split(",", 1)[0]) for row in rows] == list(range(start + 1, stop + 1)),
            "Incomplete or reordered picture index")
    require(list(result["hashes"]) == TICKS, "Wrong picture selection")
    require(not any(index.parent.glob("*.ppm")), "Expected hashes only")
    samples = [int(line.split("@", 1)[1].split()[0]) for line in probes]
    require(samples == list(range(start + 1, stop + 1, 10)), "Missing or reordered player probes")
    result.update(workers=int(workers[1]), index_sha256=sha256(index),
                  probes_sha256=hashlib.sha256("\n".join(probes).encode("latin1")).hexdigest())
    return dict(zip(samples, probes))


def compare(args, report):
    root = args.root.resolve()
    sub = combat.SCENES[SCENE][0]
    metadata = json.loads((root / sub / "state.json").read_text(encoding="utf-8"))
    phase = metadata["phases"][SCENE]
    digest = sha256(root / "pacote/Crash Twinsanity.exe")
    require(metadata["exe_sha256"] == digest, "The throne state belongs to a different executable")
    report.update(exe_sha256=digest, save_sha256=phase["save_sha256"], pad_sha256=metadata["pad_sha256"],
                  start=phase["start"], stop=phase["stop"], area=metadata["area"])
    print(args.release, SCENE, digest, f"{args.runs} sequential runs, ticks {TICKS[0]}..{TICKS[-1]}", flush=True)

    # Keep the independent eight-frame suite unchanged. Only the harness
    # selection changes here. Use its ordinary release mode and no overrides.
    for number in range(1, args.runs + 1):
        out = args.out / f"run-{number:02d}"
        data, probes = combat.run(root, args.release, digest, SCENE, out, args.release, False, ticks=TICKS)
        trace = inspect(out / SCENE / args.release, phase, data, probes)
        report["runs"].append(data)
        if number == 1:
            reference = data
            original = trace
        different = [t for t in TICKS if data["hashes"][t] != reference["hashes"][t]]
        moved = [t for t in original if trace[t] != original[t]]
        settings = [key for key in ("workers", "transforms", "pad") if data[key] != reference[key]]
        if different or moved or settings:
            report["drifts"].append(dict(run=number, ticks=different, probe_ticks=moved, settings=settings))
        print(f"run {number}: {data['workers']} workers, 14986={data['hashes'][14986]}, "
              f"{len(different)} frame differences, {len(moved)} probe differences", flush=True)
    report["ok"] = not report["drifts"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release", choices=("rc23", "rc24"), default="rc24")
    parser.add_argument("--root", type=Path, help="Default: analysis/<release>/final")
    parser.add_argument("--out", type=Path, required=True, help="New directory for logs, hashes and report.json")
    parser.add_argument("--runs", type=int, default=MIN_RUNS, help="Use at least 5 for validation, 2–4 for diagnostics")
    parser.add_argument("--cpus", type=int, nargs="+", help="Optional inherited CPU set, requires psutil")
    args = parser.parse_args()
    if args.runs < 2:
        parser.error("--runs must be at least 2")
    args.root = args.root or ROOT / "analysis" / args.release / "final"
    args.out.mkdir(parents=True, exist_ok=False)
    report = dict(ok=False, release=args.release, scene=SCENE, sampled_ticks=TICKS, requested_runs=args.runs,
                  diagnostic_only=args.runs < MIN_RUNS, cpus=args.cpus, runs=[], drifts=[])
    old_cpus = None
    try:
        if args.cpus:
            import psutil
            proc = psutil.Process()
            old_cpus = proc.cpu_affinity()
            require(set(args.cpus) <= set(old_cpus), "Requested CPUs unavailable")
            proc.cpu_affinity(args.cpus)
            require(set(proc.cpu_affinity()) == set(args.cpus), "Could not apply CPU affinity")
        compare(args, report)
    except Exception as exc:
        report["error"] = str(exc)
        raise
    finally:
        if old_cpus is not None:
            proc.cpu_affinity(old_cpus)
        (args.out / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report["ok"]


if __name__ == "__main__":
    raise SystemExit(int(not main()))
