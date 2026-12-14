"""Short deterministic runs into, along and away from the school walls."""
import argparse
import json
import math
from pathlib import Path
import re

from campaign_start import sha256
import test_remaster_stages as stages
from test_rc09_scenes import inspect
from test_camera_remaster import measure_axes

# Keep the same approach as the two art comparisons. After a rest, leave
# tangentially in both directions, or pull away from the door.
EXITS = {"corredor_lado": (255, 128), "batente_lado": (0, 128),
         "corredor_recuo": (128, 255), "batente_recuo": (128, 255)}
KEYS = (3245, 3303, 3305, 3310, 3335, 3367, 3395, 3460)


def excursion(lines):
    """Unwrap the actual yaw through each correction, including its first free frame."""
    history = []
    previous = None
    turn = peak = low = high = span = short = 0.0
    first = last = None
    for line in lines:
        if line.startswith(b"[camera.link]") and previous:
            tick, xx, xz, zx, zz, *_ = map(float, re.findall(rb"-?\d+(?:\.\d+)?", line))
            f, enabled, a, b = previous
            if tick == f+1:
                previous = (f, enabled, a*xx+b*zx, a*xz+b*zz)
        if line.startswith(b"[camera.side]"):
            stamp, _, _, x, z = map(float, re.findall(rb"-?\d+(?:\.\d+)?", line))
        if not line.startswith(b"[camera.draw]"):
            continue
        frame, _, active, *_ = map(float, re.findall(rb"-?\d+(?:\.\d+)?", line))
        if frame != stamp or not math.isfinite(x + z):
            raise ValueError("Incomplete camera samples")
        if previous and previous[0]+1 == frame and (active or previous[1]):
            _, _, a, b = previous
            turn += math.degrees(math.atan2(x*b-z*a, x*a+z*b))
            if abs(turn) > peak:
                peak, first, last = abs(turn), start, int(frame)
            low, high = min(low, turn), max(high, turn)
            span = max(span, high-low)
            short = max(short, max(abs(turn-v) for v in history))
            history = history[-29:] + [turn]
        else:
            start = int(frame)
            history = [0.0]
            low = high = turn = 0.0
        previous = frame, active, x, z
    return dict(from_entry_deg=round(peak, 3), total_span_deg=round(span, 3),
                half_second_deg=round(short, 3), start=first, end=last)


def check_walk(lines):
    """Check the axes actually consumed by CharacterControls when walking."""
    basis = {}
    samples = []
    for line in lines:
        if line.startswith(b"[camera.basis]"):
            frame, active, sx, sz, ax, az = map(float, re.findall(rb"-?\d+(?:\.\d+)?", line))
            if active:
                basis[frame] = (sx, sz)
        if line.startswith(b"[camera.walk]"):
            frame, sx, sz, x, z, ax, az = map(float, re.findall(rb"-?\d+(?:\.\d+)?", line))
            valid = any(basis.get(i) == (sx, sz) for i in (frame, frame-1))
            # Forward must point to the correct side of the lateral axis
            # even when the raw camera basis has a negative determinant.
            valid &= abs(math.hypot(sx, sz)-1.0) < 0.001 and sx*az-sz*ax > 0
            valid &= abs(sx*ax+sz*az) < 0.00005
            valid &= abs(math.hypot(ax, az)-max(0.02, math.hypot(x,z))) < 0.00005
            samples.append((int(frame), valid))
    return dict(applied=len(samples), invalid=[k for k, ok in samples if not ok])


def inspect_exit(folder, name, preview):
    records = {}
    for mode in (("normal",) if preview else ("normal", "anterior", "controle")):
        path = folder / name / mode
        data, _, _ = inspect(path, KEYS[-1]+2, "stage.padlog")
        lines = (path / "game.log").read_bytes().splitlines()
        records[mode] = dict(data=data, axes=measure_axes(lines), walk=check_walk(lines), turn=excursion(lines))
    checks = dict(render=all(all(r["data"]["checks"].values()) for r in records.values()))
    if not preview:
        current, old, live = (records[k]["data"] for k in ("normal","anterior","controle"))
        checks["commands"] = current["pad"] == old["pad"] == live["pad"]
        checks["simulation"] = all(current[k] == old[k] for k in ("state","audio","trace","profile"))
        checks["isolation"] = all(not records[k]["walk"]["applied"] for k in ("normal","anterior"))
        checks["movement"] = (not records["controle"]["walk"]["invalid"] and
                              records["controle"]["walk"]["applied"] > 0)
        if name == "corredor_lado":
            checks["connected_room"] = bool(records["controle"]["axes"]["room_changes"])
        checks["flags"] = all(r["data"]["camera_host"] == [f"mode=1 deterministic=1 speedrun=0 flags={flag}"]
                              for r, flag in zip(records.values(), (40, 65576, 131112)))
    for mode in records:
        if mode != "anterior":
            a = records[mode]["axes"]
            checks[mode] = (a["samples"] >= 900 and a["at_least_90_deg"] == 0 and
                            a["max_view_step_deg"] < 15 and a["max_optical_elevation_deg"] < 70)
    return dict(ok=all(checks.values()), checks=checks, runs=records)


def play(exe, out, iso, compare):
    out.mkdir(parents=True)
    report = dict(ok=False, embedded=not iso, exe_sha256=sha256(exe), preview=not compare, routes={})
    target = out / "report.json"
    for name, (lx, ly) in EXITS.items():
        route = name.split("_")[0]
        index, actor, room, path, _ = stages.CASES[route]
        steps = path + [(3305, lx, ly), (3395, 128, 128)]
        stages.CASES[name] = (index, actor, room, steps, KEYS)
        try:
            for mode, flags in (("normal", "1"), ("anterior", "10"), ("controle", "1")):
                if mode != "normal" and not compare:
                    continue
                print(name, mode, flush=True)
                stages.play(exe, out / name / mode, name,
                            dict(TE_CAMERA_TRACE="1", TE_CAMERA_REMASTER="1", TE_CAMERA_CORNERS=flags,
                                 TE_CAMERA_VERTICAL_QA=str(int(mode == "controle"))), iso=iso,
                            linked=(3367, stages.CASES["cortex"][2])
                            if name == "corredor_lado" and mode == "controle" else None)
        finally:
            del stages.CASES[name]
        route = report["routes"][name] = inspect_exit(out, name, not compare)
        print(route["checks"], flush=True)
        target.write_text(json.dumps(report, indent=2), encoding="utf8")
    report["ok"] = sha256(exe) == report["exe_sha256"] and all(r["ok"] for r in report["routes"].values())
    target.write_text(json.dumps(report, indent=2), encoding="utf8")
    return report["ok"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--iso", type=Path)
    parser.add_argument("--preview", action="store_true")
    args = parser.parse_args()
    if not play(args.exe.resolve(strict=True), args.out.resolve(), args.iso, not args.preview):
        raise SystemExit(1)
