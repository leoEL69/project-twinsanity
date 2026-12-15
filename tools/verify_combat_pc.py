"""Extra PC checks for the full-size output, startup and hardware encoder runs."""
import csv
import math
import re
import statistics
from pathlib import Path

from combat_timing import analyze
from test_combat_render import SCENES
from verify_release import read


def intervals(folder, report):
    # Read every swap timestamp, including the initial and final pictures.
    with (folder / "frames.csv").open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    stamps = [int(f["swap_begin_ns"]) for f in rows]
    gaps = [(b-a)/1e6 for a, b in zip(stamps, stamps[1:])]
    trimmed = gaps[120:-10]
    valid = (len(stamps) == report["frames"] + 130 and min(gaps) > 0
             and math.isclose(statistics.quantiles(trimmed, n=100)[98], report["swap_interval_ms"]["p99"])
             and max(trimmed) == report["swap_interval_ms"]["peak"]
             and sum(g > 25 for g in trimmed) == report["swap_over_25_ms"]
             and math.isclose(1000/statistics.mean(trimmed), report["swap_fps"]))
    if "all_swaps" in report:
        whole = report["all_swaps"]
        valid &= (all(int(f["picture"]) == int(rows[0]["picture"]) + i for i, f in enumerate(rows))
                  and all(int(f["target_hz"]) == 60 and int(f["repeated"]) == 0 for f in rows)
                  and whole["first_ms"] == gaps[0] and whole["peak_ms"] == max(gaps)
                  and whole["over_25_ms"] == sum(g > 25 for g in gaps)
                  and math.isclose(whole["fps"], 1000/statistics.mean(gaps)))
    return dict(valid=valid, first_ms=gaps[0], peak_ms=max(gaps), over_25_ms=sum(g > 25 for g in gaps),
                over_33_ms=sum(g > 100/3 for g in gaps), first_120_over_25_ms=sum(g > 25 for g in gaps[:120]))


def encode_speed(folder, report):
    # ffmpeg counts the time spent decoding and encoding the external clip.
    # Frame count alone also includes the game's load time and encoder drain.
    progress = (folder / "encoder.log").read_text().strip().splitlines()
    result = dict(line.split("=", 1) for line in progress if "=" in line)
    if (result.get("progress") != "end" or int(result["frame"]) != report["encoder"]["frames"]
            or int(result["drop_frames"]) or int(result["dup_frames"])):
        raise ValueError(f"Codificação interrompida ou com perda de quadros em {folder}")
    speed = float(result["speed"].strip().removesuffix("x"))
    if not math.isfinite(speed) or speed <= 0:
        raise ValueError(f"Velocidade de codificação inválida em {folder}")
    return speed


def check_images(audit, root, baseline):
    builds = {"rc19": read(baseline / "pc-link.json")["sha256"], "rc20": audit["exe"]}
    checks = audit["checks"]
    audit["image_comparisons"] = {}
    # Check both shipping paths in the first run and the repeat. The old
    # explicit flush is a control. Preserve all mismatches in the audit.
    reference = {}
    for test in ("pictures", "isolated", "repeat"):
        report = read(root / test / "report.json")
        expected = {"cortex"} if test == "isolated" else set(SCENES)
        valid = report["executables"] == builds and set(report["scenes"]) == expected
        differences = {}
        for scene in expected:
            entry = report["scenes"][scene]
            runs = entry["runs"]
            events = audit["combat"][scene]["rc20"]["events"]
            pad = read(root / "combat" / scene / "report.json")["pad_sha256"]
            valid &= set(runs) == {"rc19", "rc20", "sse2", "explicit"}
            valid &= runs["rc20"]["transforms"] == "FMA"
            valid &= all(runs[v]["transforms"] == "SSE2" for v in ("sse2", "explicit"))
            hashes = reference.setdefault(scene, runs["rc19"]["hashes"])
            for mode in ("rc19", "rc20", "sse2", "explicit"):
                data = runs[mode]
                valid &= (set(data["hashes"]) == set(map(str, SCENES[scene][1])) and data["pad"] == pad
                          and data["samples"] == runs["rc19"]["samples"]
                          and data["samples"] >= (events["stop"] - events["start"]) // 10)
                log = (root / test / scene / mode / "game.log").read_text(encoding="latin1")
                if mode != "rc19":
                    valid &= "hidden drawable: 1920x1080" in log
                # Compare the full probe lines in addition to the hashes.
                track = [s for s in log.splitlines() if s.startswith("[probe] @") and " pos " in s]
                if mode == "rc19":
                    probes = track
                valid &= track == probes and len(track) == data["samples"]
                different = [k for k, v in data["hashes"].items() if v != hashes.get(k)]
                if different:
                    differences[scene + "/" + mode] = different
                    # A discrepancy in the opt-in control must pass both a
                    # separate single-scene reproduction and a full repeat.
                    valid &= test == "pictures" and mode == "explicit" and scene in read(
                        root / "isolated/report.json")["scenes"]
        if test != "pictures":
            valid &= report["ok"] and not differences
        checks["imagens_" + test] = bool(valid)
        audit["image_comparisons"][test] = dict(all_equal=report["ok"], differences=differences)


def check_capture_sequence(audit, root, original, original_valid):
    """Keep the first observation and independently require three consecutive confirmations."""
    from verify_rc18 import MATCH, METRICS, capture, measure
    runs = audit["captures_720p"] = {}
    checks = audit["checks"]
    def trajectory(folder):
        lines = (folder / "game.log").read_text(encoding="latin1")
        track = [s for s in lines.splitlines() if re.match(r"^\[probe\] @\d+ pos ", s)]
        clock = re.search(r"clock: (\d+) boundaries, (\d+) fields,", lines)
        return track, tuple(map(int, clock.groups())) if clock else ()

    # The capture being diagnosed cannot serve as its own movement reference.
    # Both the run without recording and the external encode must agree.
    control = root / "low/two"
    reference, control_ok = measure(control, audit["exe"], [0, 2])
    track, clock = trajectory(control)
    bench = read(root / "final/bench/report.json")
    checks["controle_720p"] = bool(
        control_ok and len(track) == 164 and clock == (reference["stop"], reference["stop"])
        and trajectory(root / "final/bench") == (track, clock)
        and all(reference[k] == bench[k] for k in (*MATCH, "end", "env", "pictures"))
        and reference["end"] == [track[-1]])
    # The first test remains in audit["tempo"]["capture"], including any
    # outlier. A sweep uses two more runs on the project disk bracketing
    # one on the separate system drive. All three must pass on their own.
    for name in ("first", "same1", "temp", "same2"):
        if name == "first":
            folder, data, valid = root / "final/capture", original, original_valid
        else:
            folder = root / "repeatCapture" / name
            data, valid = measure(folder, audit["exe"], [0, 2])
            valid &= capture(data, "1280x720")
            valid &= all(original["encoder"][k] == data["encoder"][k] for k in (
                "codec", "preset", "threads", "rate", "input", "output", "first", "last", "frames"))
        valid &= all(reference[k] == data[k] for k in (*MATCH, "env", "pictures"))
        route, fields = trajectory(folder)
        matches = sum(a == b for a, b in zip(track, route))
        same_route = (checks["controle_720p"] and route == track and fields == clock
                      and data["end"] == reference["end"])
        disk = data["encoder"].get("scratch_drive", folder.resolve().drive)
        valid &= (disk.lower() == root.resolve().drive.lower()) == (name != "temp")
        timing = intervals(folder, data)
        valid &= timing["valid"]
        performance = abs(data["swap_fps"] - 60) < .1 and data["swap_interval_ms"]["p99"] < 20
        with (folder / "frames.csv").open(newline="") as f:
            frames = list(csv.DictReader(f))[120:-10]
        # Diagnose long submission versus export stalls. There is no
        # per-file timer, so this interval must not be attributed to IO alone.
        tail = [(int(row["finish_ns"])-int(row["swap_begin_ns"])-int(row["swap_ns"])) / 1e6 for row in frames]
        runs[name] = {**{k: data[k] for k in METRICS}, "all_frames": timing, "volume": disk,
                      "integrity": bool(valid), "performance_pass": performance,
                      "trajectory_pass": same_route, "matching_probes": matches, "probes": len(route),
                      "boundaries_and_fields": fields,
                      "after_swap_p99_ms": statistics.quantiles(tail, n=100)[98],
                      "after_swap_over_25_ms": sum(x > 25 for x in tail)}
        checks["sequencia_720p_" + name] = bool(valid)
        checks["trajeto_720p_" + name] = bool(valid and same_route)
        checks["tempo_720p_" + name] = bool(valid and performance)
    audit["confirmed_720p"] = all(
        runs[k]["integrity"] and runs[k]["trajectory_pass"] and runs[k]["performance_pass"]
        for k in ("same1", "temp", "same2"))
    for key, test in (("performance_pass", "desempenho"), ("trajectory_pass", "trajeto")):
        if not runs["first"][key]:
            audit.setdefault("warnings", []).append(f"A primeira captura em 720p falhou no teste de {test}.")


WORKER_TRIALS = ("1a", "0a", "2a", "2b", "0b", "1b")


def worker_trials(root, build):
    from verify_rc18 import MATCH, capture, measure
    baseline = read(root / "older20/chase/report.json")
    for key in WORKER_TRIALS:
        directory = root / "builders" / key
        workers = int(key[0])
        data, valid = measure(directory, build, [0, 1])
        log = (directory / "game.log").read_text(encoding="latin1")
        active = re.findall(r"geometry builds: (\d+) worker thread", log)
        fields = re.search(r"clock: (\d+) boundaries, (\d+) fields,", log)
        full = intervals(directory, data)
        recorded = data["encoder"]
        valid &= (capture(data, "1280x720") and analyze(directory, "chase")["ok"] and full["valid"]
                  and data["env"] == baseline["env"] + [f"TE_GFX_BUILD_THREADS={workers}"]
                  and active == ([str(workers)] if workers else [])
                  and all(data[k] == baseline[k] for k in MATCH)
                  and all(recorded[k] == baseline["encoder"][k] for k in ("first", "last", "threads", "preset", "input"))
                  and fields is not None and int(fields[1]) == data["stop"])
        if not valid:
            raise ValueError(f"Ensaio de geometria inconsistente em {directory}")
        yield key, data, full, int(fields[2]) - int(fields[1])


def check_rc20(audit, root: Path, baseline: Path):
    from verify_rc18 import measure, capture, MATCH, METRICS
    check_images(audit, root, baseline)
    checks = audit["checks"]
    checks["primeiro_swap"] = "OK: first swap, field phase recovery, timer gaps and mode changes" in (
        root / "tests.log").read_text(errors="replace")
    audit["render_tests"] = {}
    for scene in SCENES:
        for version, base in (("rc19", baseline.parent), ("rc20", root)):
            path = base / "combat" / scene
            timing = intervals(path, read(path / "report.json"))
            audit["combat"][scene][version]["all_frames"] = timing
            checks["amostra_" + version + "_" + scene] = timing["valid"]
    audit["geometry_trials"] = {key: {**{k: data[k] for k in METRICS}, "all_frames": full, "extra_fields": delta}
                                for key, data, full, delta in worker_trials(root, audit["exe"])}
    checks["ensaios_geometria"] = tuple(audit["geometry_trials"]) == WORKER_TRIALS
    for group, scenes in (("lite20", SCENES), ("smt20", SCENES), ("fast20", ("chase", "ants")), ("amf", ("nina", "chase", "dingodile")),
                          ("older19", ("chase",)), ("older20", ("chase",)), ("oldergpu", ("chase",))):
        legacy = group.startswith("older")
        smt = legacy or group in ("smt20", "fast20")
        for scene in scenes:
            folder = root / group / scene
            build = read(baseline / "pc-link.json")["sha256"] if group == "older19" else audit["exe"]
            r, valid = measure(folder, build, [0, 1] if smt else [0, 2])
            log = (folder / "game.log").read_text(encoding="latin1")
            base = read(root / "combat" / scene / "report.json")
            timing = intervals(folder, r)
            events = analyze(folder, scene)
            valid &= events["ok"] and timing["valid"] and all(
                r[k] == base[k] for k in ("rate", "stop", "frames", "pad_sha256"))
            enc = r["encoder"]
            if legacy:
                valid &= (r["config_sha256"] == base["config_sha256"] and (group == "oldergpu" or capture(r, "1280x720"))
                          and all(k in log for k in ("SSE2 forced", "prepared transforms: SSE2", "vertex stream: dynamic")))
                other = read(root / "older19/chase/report.json")
                valid &= all(r[k] == other[k] for k in (*MATCH, "env"))
            elif group == "lite20":
                other = read(root / "lite20/chase/report.json")
                valid &= (r["light"] and r["config_sha256"] == other["config_sha256"]
                          and all(k in log for k in ("hidden drawable: 1920x1080", "display: aspect 16:9",
                                                     "scale 1x, texture filter bilinear", "vsync off"))
                          and enc["file"] == other["encoder"]["file"] and enc["codec"] == "libx264"
                          and enc["frames"] > (r["frames"] + 130) * .8)
            elif group in ("smt20", "fast20"):
                other = read(root / ("smt20" if group == "fast20" else "lite20") / scene / "report.json")
                valid &= (r["config_sha256"] == base["config_sha256"]
                          and all(k in log for k in ("hidden drawable: 1920x1080", "display: aspect 4:3",
                                                     "scale 1x, texture filter title", "vsync off",
                                                     "SSE2 forced", "prepared transforms: SSE2", "vertex stream: dynamic"))
                          and all(enc[k] == other["encoder"][k] for k in ("file", "codec", "threads"))
                          and enc["preset"] == ("ultrafast" if group == "fast20" else "veryfast")
                          and (group != "fast20" or r["env"] == other["env"]))
            if group in ("amf", "oldergpu"):
                reference = other if legacy else base
                valid &= (all(reference[k] == r[k] for k in (*MATCH, "env")) and enc["codec"] == "h264_amf"
                          and enc["source"] == "game_ppm" and enc["output"] == "1280x720" and enc["rate"] == 60
                          and enc["frames"] == enc["last"] - enc["first"] + 1 == r["frames"] + 130
                          and enc["bitrate"] == 6000000 and enc["input"] == base["encoder"]["input"])
            key = group + "_" + scene
            checks["ensaio_" + key] = bool(valid)
            audit["render_tests"][key] = {**{k: r[k] for k in METRICS}, "events": events,
                                           "all_frames": timing, "encoded": enc["frames"]}
            if group in ("smt20", "lite20", "fast20"):
                audit["render_tests"][key]["encoder_speed"] = encode_speed(folder, r)


def check_rc21(audit, root: Path, baseline: Path):
    """Run the combat and clock checks on the installed or staged build."""
    from verify_rc18 import MATCH, METRICS, capture, measure

    checks = audit["checks"]
    checks["captura_rgb"] = "PPM: 16 exact RGB frames, 8 short buffers rejected" in (root / "ppm.log").read_text()
    for mode in range(3):
        report = (root / f"cpu/effects/report_{mode}.txt").read_text()
        checks[f"sombras_{mode}"] = (f"TE_GFX_SHADOW_SIMD={mode} " in report and
                                    "16384 particle views identical, 65536 shadows identical" in report)
    checks["primeiro_swap"] = "OK: first swap, field phase recovery, timer gaps and mode changes" in (
        root / "tests.log").read_text(errors="replace")

    previous, current = baseline.parent.name, root.name
    if current in ("rc22", "rc23", "rc24"):
        from test_geometry_reuse import check as check_reuse
        checks["reuso_de_geometria"] = check_reuse(root, read(root / "reuse/report.json"))
        checks["projecao_texturas"] = (root / "qcheck.log").read_text().count(
            "45 matching RGBA and depth images (1474560 bytes)") == 4
        for mode in range(3):
            log = (root / f"skin/report_{mode}.txt").read_text()
            checks[f"iluminacao_personagens_{mode}"] = (
                "32768 memory images (16384 bytes each) and return values identical" in log
                and f"TE_GFX_MESH_SIMD={mode} actual={mode}" in log)

    hashes = {previous: read(baseline / "pc-link.json")["sha256"], current: audit["exe"]}
    if current in ("rc23", "rc24"):
        # The affected diagnostic renderer was captured on the rejected build.
        resume = (root / "resume/report.txt").read_text()
        checks["relogio_50_60"] = (resume.strip().endswith("OK") and all(
            f"{hz} Hz, 16 starts (12 immediate), 32 fields" in resume for hz in (50, 60)))
        affected_exe = read(root.parent / "rc22/final/pc-link.json")["sha256"]
        result = read(root / "retire/report.json")
        r = result["runs"]
        checks["descarte_texturas"] = (
            result["ok"] and r["candidate"]["exe_sha256"] == hashes[current]
            and all(r[key]["exe_sha256"] == affected_exe for key in ("sync", "threaded", "probe"))
            and r["candidate"]["submitted"] == r["sync"]["submitted"] and r["sync"]["dropped"] == 15
            and r["candidate"]["dropped"] == r["threaded"]["dropped"] == 0
            and r["candidate"]["hashes"] == r["threaded"]["hashes"]
            and len(result["comparisons"]) == 7 and any(row["affected"] for row in result["comparisons"])
            and all(row["candidate_different_pixels"] == 0 for row in result["comparisons"]))
        audit["capture_queue"] = {}
        for name in SCENES:
            path = root / "combat" / name
            log = (path / "game.log").read_text(encoding="latin1")
            written = re.findall(r"\[te.ppm\] written=(\d+) failures=(\d+) waits=(\d+) peak=(\d+) "
                                 r"peak_bytes=(\d+) max_write_ms=([\d.]+)", log)
            totals = [sum(int(row[k]) for row in written) for k in range(3)]
            checks["gravacao_" + name] = (bool(written) and totals[0] == read(path / "report.json")["encoder"]["frames"]
                                          and totals[1] == 0 and all(0 < int(row[3]) <= 16 and
                                          0 < int(row[4]) <= 64 * 1024**2 for row in written))
            audit["capture_queue"][name] = dict(written=totals[0], failures=totals[1], waits=totals[2],
                                                peak=max((int(row[3]) for row in written), default=0))
            checks["retomada_" + name] = len(re.findall(
                r"\[te.clock\] restored picture wait [\d.]+ ms displayed=1", log)) == 1
    render = read(root / "pictures/report.json")
    if current == "rc24":
        from test_cortex_repeat import MIN_RUNS, TICKS
        repeated = read(root / "cortex-repeat/report.json")
        runs = repeated["runs"]
        stable = render["scenes"]["cortex"]["runs"][current]
        checks["reflexo_cortex"] = (
            repeated["ok"] and not repeated["drifts"] and not repeated["diagnostic_only"]
            and repeated["exe_sha256"] == hashes[current] and repeated["sampled_ticks"] == TICKS
            and len(runs) == repeated["requested_runs"] >= MIN_RUNS
            and all(r["hashes"] == runs[0]["hashes"] and r["probes_sha256"] == runs[0]["probes_sha256"]
                    and r["samples"] == stable["samples"] and r["pad"] == stable["pad"]
                    and r["workers"] > 0 and r["hashes"]["14986"] == stable["hashes"]["14986"]
                    and sorted(map(int, r["hashes"])) == TICKS for r in runs))
        audit["cortex_repeat"] = dict(runs=len(runs), frames_per_run=len(TICKS), drifts=repeated["drifts"])
    # The baseline is launched with automatic dispatch. The mesh path only
    # prints a tier if explicitly requested. Verify it against the previous build's forced
    # FMA run as well, independently of a missing label in a default run.
    forced = read(baseline.parent / ("repeat" if previous == "rc20" else "pictures") / "report.json")
    checks["referencia_fma"] = forced["ok"] and forced["executables"][previous] == hashes[previous]
    checks["imagens_hd"] = (render["executables"] == hashes and set(render["scenes"]) == set(SCENES)
                             and render["ok"])
    for scene, (_, keys) in SCENES.items():
        entry = render["scenes"][scene]
        runs = entry["runs"]
        ref = runs[previous]
        base = read(root / "combat" / scene / "report.json")
        known = forced["scenes"][scene]["runs"][previous]
        valid = (set(runs) == {previous, current, "sse2", "explicit"} and entry["equal"]
                 and known["transforms"] == "FMA" and known["hashes"] == ref["hashes"]
                 and known["pad"] == ref["pad"] and known["samples"] == ref["samples"])
        control = None
        for version in (previous, current, "sse2", "explicit"):
            details = runs[version]
            path = root / "pictures" / scene / version
            log = (path / "game.log").read_text(encoding="latin1")
            probes = [line for line in log.splitlines() if line.startswith("[probe] @") and " pos " in line]
            if version == previous:
                control = probes
            valid &= (details["hashes"] == ref["hashes"] and set(details["hashes"]) == set(map(str, keys))
                      and probes == control and len(probes) == details["samples"] and len(probes) >= base["frames"] // 10
                      and details["pad"] == base["pad_sha256"] and "hidden drawable: 1920x1080" in log
                      and (version == previous or details["transforms"] ==
                           ("SSE2" if version in ("explicit", "sse2") else "FMA")))
        checks["imagens_hd_" + scene] = bool(valid)
        for version, group in ((previous, baseline.parent), (current, root)):
            path = group / "combat" / scene
            data = read(path / "report.json")
            timing = intervals(path, data)
            audit["combat"][scene][version]["all_frames"] = timing
            checks["amostra_" + version + "_" + scene] = timing["valid"]
            if version == current:
                audit["combat"][scene][version]["clock"] = data["clock"]
                checks["relogio_" + scene] = clock_ok(path, data) and data["clock"]["extra_fields"] == 0

    audit["render_tests"] = {}
    def extra(group, scene, cpus, kind, cold=False, peer=False):
        path = root / group / scene
        data, valid = measure(path, audit["exe"], cpus)
        base = read(root / "combat" / scene / "report.json")
        log = (path / "game.log").read_text(encoding="latin1")
        events = analyze(path, scene)
        timing = intervals(path, data)
        valid &= (events["ok"] and timing["valid"] and clock_ok(path, data)
                  and all(data[k] == base[k] for k in ("rate", "stop", "frames", "pad_sha256"))
                  and ("initial black swap:" in log) == (not cold)
                  and ("renderer at game priority" in log) == (not peer))
        enc = data["encoder"]
        if kind == "light":
            ref = read(baseline.parent / f"lite{previous[2:]}" / scene / "report.json")
            valid &= (data["light"] and data["config_sha256"] == ref["config_sha256"]
                      and all(k in log for k in ("hidden drawable: 1920x1080", "display: aspect 16:9",
                                                 "scale 1x, texture filter bilinear", "vsync off"))
                      and all(enc[k] == ref["encoder"][k] for k in ("file", "codec", "threads", "preset"))
                      and enc["frames"] > (data["frames"] + 130) * .8)
        else:
            valid &= (data["config_sha256"] == base["config_sha256"]
                      and enc["input"] == "512x448" and enc["output"] == "1280x720"
                      and enc["rate"] == 60 and enc["source"] == "game_ppm"
                      and enc["frames"] == enc["last"] - enc["first"] + 1 == data["frames"] + 130)
            if kind == "amf":
                valid &= enc["codec"] == "h264_amf" and enc["bitrate"] == 6000000
            else:
                valid &= capture(data, "1280x720") and enc["preset"] == "veryfast" and enc["threads"] == 4
            if cpus in ([0, 1], [12, 13]):
                valid &= all(k in log for k in ("SSE2 forced", "prepared transforms: SSE2", "vertex stream: dynamic"))
        key = group + "_" + scene
        checks["ensaio_" + key] = bool(valid)
        audit["render_tests"][key] = {**{k: data[k] for k in METRICS}, "events": events, "all_frames": timing,
                                      "encoded": enc["frames"], "clock": data["clock"]}
        if kind == "light":
            audit["render_tests"][key]["encoder_speed"] = encode_speed(path, data)

    extra(f"older{current[2:]}", "chase", [0, 1], "x264")
    extra("oldergpu", "chase", [0, 1], "amf")
    for scene in SCENES:
        extra(f"lite{current[2:]}", scene, [4, 6], "light")
        extra("amf", scene, [8, 10], "amf")
    for i in range(8):
        extra(f"start{i}", "mecha", [12, 13], "x264", cold=i in (2, 3, 4, 5), peer=i in (1, 3, 4, 6))
    for i in range(4):
        extra(f"priority{i}", "chase", [12, 13], "x264", peer=i in (1, 2))

    # The first six seconds are sampled separately in both orders on a
    # single core. Preserve every outlier even when the final pose differs.
    reference = read(root / f"older{current[2:]}/chase/report.json")
    for i in range(8):
        folder = root / "startcore" / f"test{i}"
        data, valid = measure(folder, audit["exe"], [0, 1])
        text = (folder / "game.log").read_text(encoding="latin1")
        direct = i in (2, 3, 4, 5)
        peer = i in (1, 3, 4, 6)
        timing = intervals(folder, data)
        valid &= (all(data[k] == reference[k] for k in ("pad_sha256", "config_sha256", "rate", "cpus"))
                  and timing["valid"] and data["stop"] == 94560 and data["frames"] == 230
                  and clock_ok(folder, data) and ("renderer at game priority" in text) == (not peer)
                  and all(k in text for k in ("SSE2 forced", "prepared transforms: SSE2", "vertex stream: dynamic")))
        if direct:
            valid &= "encoder" not in data and "hidden drawable: 1920x1080" in text
        else:
            enc = data["encoder"]
            valid &= (enc["frames"] == 360 and enc["codec"] == "h264_amf" and enc["input"] == "512x448"
                      and enc["output"] == "1280x720" and enc["rate"] == 60 and enc["bitrate"] == 6000000)
        checks[f"inicio_perseguicao_{i}"] = bool(valid)
        audit["render_tests"][f"inicio_{i}"] = {**{k: data[k] for k in METRICS}, "clock": data["clock"],
                                                "all_frames": timing, "direct": direct, "peer": peer}


def clock_ok(path, data):
    log = (path / "game.log").read_text(encoding="latin1")
    result = re.search(r"clock: (\d+) boundaries, (\d+) fields, (\d+) parks, (\d+) late, (\d+) timeouts", log)
    clock = data["clock"]
    return (result is not None and clock["boundaries"] == data["stop"] and clock["timeouts"] == 0
            and clock["extra_fields"] == clock["fields"] - clock["boundaries"]
            and tuple(map(int, result.groups())) == tuple(clock[k] for k in ("boundaries", "fields", "parks", "late", "timeouts")))
