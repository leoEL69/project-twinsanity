"""Compile camera units in a private directory and run the native headless tests."""
import argparse
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
NATIVE = ROOT / "native"
PLATFORM = NATIVE / "platform/nativeee"


def read_draws(lines):
    samples = []
    for line in lines:
        if not line.startswith(b"[camera.draw]"):
            continue
        frame, _, recovered, changed, *xyz = map(float, re.findall(rb"-?\d+(?:\.\d+)?", line))
        if len(xyz) not in (9, 13) or not all(map(math.isfinite, xyz)):
            raise ValueError("Coordenadas inválidas no diagnóstico da câmera")
        samples.append((frame, recovered, changed, xyz[:9]))
    return samples


def measure_axes(lines):
    """Measure the actual view, including the controls' lateral basis near vertical."""
    def angle(a, b):
        return abs(math.degrees(math.atan2(a[0]*b[1] - a[1]*b[0], a[0]*b[0] + a[1]*b[1])))

    maximum = sideways = forward = raw_forward = raw_side = step = transition = elevation = 0.0
    over_90 = over_80 = raw_over_90 = raw_side_90 = count = poles = entries = exits = 0
    last = pair = basis = None
    applied = []
    shown_forward = None
    links = []
    intervals = []
    for line in lines:
        if line.startswith(b"[camera.walk]"):
            values = list(map(float, re.findall(rb"-?\d+(?:\.\d+)?", line)))
            if len(values) != 7 or not last or values[0] - last[0] not in (0, 1):
                raise ValueError("Comando de caminhada sem uma imagem correspondente")
            applied.append(max(angle(last[2], values[1:3]), angle(shown_forward, values[5:7])))
            continue
        if line.startswith(b"[camera.link]"):
            data = list(map(float, re.findall(rb"-?\d+(?:\.\d+)?", line)))
            if len(data) != 8 or not all(map(math.isfinite, data)):
                raise ValueError("Transformação de sala inválida")
            frame, xx, xz, zx, zz = data[:5]
            if abs(xx*zz - xz*zx - 1.0) > 0.001:
                raise ValueError("Transformação de sala incompatível")
            if last and last[0] + 1 == frame:
                x, z = last[2]
                last = last[0], last[1], (x*xx + z*zx, x*xz + z*zz)
            links.append(int(frame))
            continue
        if line.startswith(b"[camera.basis]"):
            basis = list(map(float, re.findall(rb"-?\d+(?:\.\d+)?", line)))
            continue
        if line.startswith(b"[camera.side]"):
            pair = list(map(float, re.findall(rb"-?\d+(?:\.\d+)?", line)))
            continue
        if not line.startswith(b"[camera.draw]"):
            continue
        values = list(map(float, re.findall(rb"-?\d+(?:\.\d+)?", line)))
        if len(values) != 17 or not pair or len(pair) != 5 or pair[0] != values[0]:
            raise ValueError("Faltam eixos da câmera no registro")
        frame, active = values[0], bool(values[2])
        before, after = pair[1:3], pair[3:5]
        axis, view = values[-4:-2], values[-2:]
        if min(math.hypot(*before), math.hypot(*after)) < 0.5:
            raise ValueError("Eixo lateral indefinido")
        # Keep both the deterministic rig and the live walking reference.
        # The latter is published for this character and room for one tick.
        raw = angle(before, after)
        raw_side = max(raw_side, raw)
        raw_side_90 += raw >= 90
        if min(math.hypot(*axis), math.hypot(*view)) > 0.0001:
            raw = angle(axis, view)
            raw_forward = max(raw_forward, raw)
            raw_over_90 += raw >= 90
        if math.hypot(*axis) < 0.02:
            poles += 1
        if basis is not None:
            if len(basis) != 6 or basis[0] != frame or not all(map(math.isfinite, basis)):
                raise ValueError("Referência de caminhada inválida")
            if basis[1]:
                if not active or min(math.hypot(*basis[2:4]), math.hypot(*basis[4:])) < 0.99:
                    raise ValueError("Referência de caminhada fora da correção de câmera")
                if intervals and frame == intervals[-1][1] + 1:
                    intervals[-1][1] = int(frame)
                else:
                    intervals.append([int(frame), int(frame)])
                before, axis = basis[2:4], basis[4:]
            basis = None
        side_angle = angle(before, after)
        forward_angle = angle(axis, view) if min(math.hypot(*axis), math.hypot(*view)) > 0.0001 else side_angle
        if active:
            elevation = max(elevation, math.degrees(math.acos(min(1.0, math.hypot(*view)))))
        error = max(side_angle, forward_angle)
        sideways = max(sideways, side_angle)
        forward = max(forward, forward_angle)
        maximum = max(maximum, error)
        over_80 += error > 80
        over_90 += error >= 90
        count += 1
        if last and frame == last[0] + 1 and (active or last[1]):
            delta = angle(last[2], after)
            step = max(step, delta)
            if active != last[1]:
                entries += active
                exits += not active
                transition = max(transition, delta)
        last = frame, active, after
        shown_forward = view
        pair = None
    return dict(samples=count, near_vertical=poles, entries=entries, exits=exits, room_changes=links,
                stabilized_intervals=intervals, stabilized_samples=sum(b-a+1 for a, b in intervals),
                walk_samples=len(applied), max_walk_error_deg=round(max(applied), 3) if applied else None,
                max_control_error_deg=round(maximum, 3), max_side_error_deg=round(sideways, 3),
                max_forward_error_deg=round(forward, 3), above_80_deg=over_80, at_least_90_deg=over_90,
                max_raw_side_error_deg=round(raw_side, 3), raw_side_at_least_90_deg=raw_side_90,
                max_raw_forward_error_deg=round(raw_forward, 3), raw_forward_at_least_90_deg=raw_over_90,
                max_optical_elevation_deg=round(elevation, 3),
                max_view_step_deg=round(step, 3), max_transition_deg=round(transition, 3))


def measure_captures(folder):
    """Read existing A/B logs. The displayed eye and the gameplay probes are independent."""
    source = json.loads((folder / "report.json").read_text(encoding="utf-8"))
    motion = "routes" in source
    if not (source.get("ok") if motion else source.get("complete")):
        raise ValueError("As capturas ainda não terminaram")
    report = {"exe_sha256": source["exe_sha256"], "stages": {}}
    for name in ("corredor", "batente"):
        if motion:
            route = source["routes"][name]
            old, new = (route["runs"][version] for version in ("antes", "depois"))
            changed = {t: dict(changed=v["sha256"] != old["capture"][t]["sha256"])
                       for t, v in new["capture"].items()}
            stage = dict(settings=new["options"], comparison=dict(settings=old["options"], frames=changed,
                                                                   same_trace=route["checks"]["trace"]))
            versions = ("depois", "antes")
        else:
            stage = source["stages"][name]
            versions = ("normal", "anterior")
        comparison = stage["comparison"]
        baseline = {"0": "RC08", "9": "RC09", "10": "RC10"}.get(comparison["settings"].get("TE_CAMERA_CORNERS"))
        legacy = (baseline and
                  comparison["settings"].get("TE_CAMERA_REMASTER") == "1" and
                  stage["settings"].get("TE_CAMERA_CORNERS") not in {"0", "9", "10"})
        if stage["settings"].get("TE_CAMERA_REMASTER") != "1" or (
                not legacy and comparison["settings"].get("TE_CAMERA_REMASTER") != "0"):
            raise ValueError(f"{name} precisa dos dois perfis de câmera")
        logs = [(folder / name / version / "game.log").read_bytes().splitlines() for version in versions]
        traces = [[line for line in lines if line.startswith(b"[probe]") and b" pos " in line]
                  for lines in logs]
        if not traces[0] or traces[0] != traces[1] or not comparison["same_trace"]:
            raise ValueError(f"Trajetória ausente ou divergente em {name}")
        samples = corrected = tilted = 0
        peaks = [0.0, 0.0]
        lens_steps = [0.0, 0.0]
        edge_steps = [0.0, 0.0]
        yaw_acceleration = [0.0, 0.0]
        previous_turn = [None, None]
        overhead = [0, 0]
        steep = [0, 0]
        maxima = [-90.0, -90.0]
        radial_steps = [0.0, 0.0]
        reference = read_draws(logs[1]) if legacy else []
        current = read_draws(logs[0])
        if legacy and [row[0] for row in current] != [row[0] for row in reference]:
            raise ValueError(f"Amostras de desenho divergentes em {name}")
        previous_frame = None
        for frame, recovered, changed, xyz in current:
            if legacy:
                original = reference[samples][3]
                if original[:6] != xyz[:6]:
                    raise ValueError(f"A câmera da simulação mudou em {name} no quadro {int(frame)}")
                xyz = xyz[:3] + original[6:] + xyz[6:]
            # Elevation of the segment to the player, independent of the lens
            # rotation. Compare only consecutive samples from the follow rig.
            angles = []
            bearings = []
            distances = []
            for offset in (3, 6):
                dx, dy, dz = (xyz[offset + k] - xyz[k] for k in range(3))
                angles.append(math.degrees(math.atan2(dy, math.hypot(dx, dz))))
                length = math.hypot(dx, dy, dz)
                distances.append(length)
                bearings.append((dx / length, dy / length, dz / length) if length else None)
            overhead = [count + int(angle > 70) for count, angle in zip(overhead, angles)]
            steep = [count + int(angle > 55) for count, angle in zip(steep, angles)]
            maxima = [max(peak, angle) for peak, angle in zip(maxima, angles)]
            if previous_frame is not None and frame == previous_frame + 1:
                peaks = [max(peak, abs(old - new)) for peak, old, new in zip(peaks, previous, angles)]
                if recovered or previous_recovered:
                    steps = edge_steps
                    if recovered and previous_recovered:
                        steps = lens_steps
                        radial_steps = [max(peak, abs(old - new)) for peak, old, new in
                                        zip(radial_steps, previous_distances, distances)]
                    for k, (before, after) in enumerate(zip(previous_bearings, bearings)):
                        if not before or not after:
                            previous_turn[k] = None
                            continue
                        dot = sum(x * y for x, y in zip(before, after))
                        turn = math.degrees(math.acos(max(-1, min(1, dot))))
                        steps[k] = max(steps[k], turn)
                        # A near-vertical line has an ill-conditioned yaw.
                        if max(abs(previous[k]), abs(angles[k])) > 70:
                            previous_turn[k] = None
                            continue
                        x, _, z = before
                        a, _, b = after
                        yaw = math.degrees(math.atan2(z*a - x*b, x*a + z*b))
                        if previous_turn[k] is not None:
                            change = abs(math.remainder(yaw - previous_turn[k], 360))
                            yaw_acceleration[k] = max(yaw_acceleration[k], change)
                        previous_turn[k] = yaw
                else:
                    previous_turn = [None, None]
            else:
                previous_turn = [None, None]
            previous_frame, previous = frame, angles
            previous_bearings, previous_recovered = bearings, recovered
            previous_distances = distances
            samples += 1
            corrected += int(changed)
            tilted += int(recovered)
        if not tilted or not any(item["changed"] for item in comparison["frames"].values()):
            raise ValueError(f"Sem evidência de ajuste visual em {name}. Verifique TE_CAMERA_TRACE")
        report["stages"][name] = dict(identical_probes=len(traces[0]), draw_samples=samples,
                                      corrected=corrected, tilted=tilted,
                                      reference=baseline if legacy else "original",
                                      reference_above_70_deg=overhead[0], adjusted_above_70_deg=overhead[1],
                                      reference_above_55_deg=steep[0], adjusted_above_55_deg=steep[1],
                                      reference_max_elevation_deg=round(maxima[0], 3),
                                      adjusted_max_elevation_deg=round(maxima[1], 3),
                                      reference_max_distance_step=round(radial_steps[0], 3),
                                      adjusted_max_distance_step=round(radial_steps[1], 3),
                                      reference_max_direction_step_deg=round(lens_steps[0], 3),
                                      adjusted_max_direction_step_deg=round(lens_steps[1], 3),
                                      reference_max_transition_step_deg=round(edge_steps[0], 3),
                                      adjusted_max_transition_step_deg=round(edge_steps[1], 3),
                                      reference_max_yaw_accel_deg_per_frame2=round(yaw_acceleration[0], 3),
                                      adjusted_max_yaw_accel_deg_per_frame2=round(yaw_acceleration[1], 3),
                                      original_max_elevation_step_deg=round(peaks[0], 3),
                                      adjusted_max_elevation_step_deg=round(peaks[1], 3))
        if baseline == "RC10" or any(line.startswith(b"[camera.side]") for line in logs[0]):
            stage_report = report["stages"][name]
            stage_report["adjusted_axes"] = measure_axes(logs[0])
            if legacy:
                stage_report["reference_axes"] = measure_axes(logs[1])
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path, help="Nova pasta de evidências")
    parser.add_argument("--build", type=Path, default=NATIVE / "build-pc",
                        help="Build existente, só para ler os cabeçalhos gerados")
    parser.add_argument("--captures", type=Path, help="Analisa também a comparação de corredor e batente")
    args = parser.parse_args()
    seam = args.build.resolve() / "gen/seam"
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    env = {k: v for k, v in os.environ.items()
           if k.upper() not in {"TE_CAMERA_REMASTER", "TE_CAMERA_TRACE", "TE_CAMERA_CORNERS"}}
    report = {"objects": [], "tests": {}}
    with tempfile.TemporaryDirectory(dir=out) as temp:
        env.update(TMP=temp, TEMP=temp, PYTHONDONTWRITEBYTECODE="1")
        for unit in ("followrig.cpp", "renderer.cpp"):
            log = out / (unit + ".json")
            cmd = [sys.executable, "-B", NATIVE / "tools/te_cxx.py",
                   "--wasi-sdk", NATIVE / "tools/toolchain/wasi-sdk",
                   "--game", NATIVE / "game", "--shim", PLATFORM / "sdk_shim",
                   "-I", seam, "-I", PLATFORM, "--report", log,
                   "-o", Path(temp) / (unit + ".o"), NATIVE / "game/src/game" / unit]
            subprocess.run(cmd, cwd=temp, env=env, check=True)
            if not json.loads(log.read_text(encoding="utf-8"))["ok"]:
                raise RuntimeError(unit)
            report["objects"].append(unit)

        cmd = [NATIVE / "build-tools/llvm/bin/clang-cl.exe", "/nologo", "/std:c++17", "/O2",
               "/EHsc", "/MD", "/Gy", "/W3", "/DNOMINMAX", "/DTE_HAVE_SDL_INPUT=1",
               "/DWIN32_LEAN_AND_MEAN", "/D_CRT_SECURE_NO_WARNINGS", "/D_USE_MATH_DEFINES"]
        for folder in (PLATFORM / "host", PLATFORM, seam, NATIVE / "engine",
                       NATIVE / "build-tools/SDL2-2.32.10/include", NATIVE / "game/include"):
            cmd.append("/I" + str(folder))
        cmd.extend([Path(__file__).resolve().with_suffix(".cpp"), PLATFORM / "host/game_rules.cpp",
                    "/Fe:camera_test.exe", "/link", "/OPT:REF"])
        subprocess.run(cmd, cwd=temp, env=env, check=True)
        for raw, expected in ((None, -1), ("0", 0), ("1", 1), ("invalid", 0)):
            child = dict(env)
            if raw is not None:
                child["TE_CAMERA_REMASTER"] = raw
            for trace, legacy in ((False, None), (True, None), (True, "0"), (True, "9"), (True, "10")):
                if trace:
                    child["TE_CAMERA_TRACE"] = "1"
                if legacy is not None:
                    child["TE_CAMERA_CORNERS"] = legacy
                result = subprocess.run([Path(temp) / "camera_test.exe", str(expected), str(int(trace)), legacy or "-1"],
                                        cwd=temp, env=child, check=False, capture_output=True,
                                        text=True, timeout=30)
                if result.returncode:
                    raise RuntimeError(result.stderr.strip())
                key = (raw or "default") + ("+trace" if trace else "") + {"0": "+legacy", "9": "+rc09", "10": "+rc10"}.get(legacy, "")
                if ("[camera.host]" in result.stderr) != trace:
                    raise RuntimeError("Unexpected camera diagnostics for " + key)
                report["tests"][key] = result.stdout.strip()
    if args.captures:
        report["captures"] = measure_captures(args.captures.resolve())
    (out / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
