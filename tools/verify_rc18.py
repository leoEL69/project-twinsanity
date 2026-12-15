"""Valida a versão de PC com replays de câmera, combate e captura local."""
import argparse
import json

from verify_rc16 import verify_common
from verify_rc17 import verify_camera
from verify_release import BASE, read

HISTORY = BASE / "rc18"
SCENES = ("ants", "chase", "nina", "cortex", "mecha", "dingodile")
MATCH = ("pad_sha256", "config_sha256", "rate", "stop", "frames", "cpus")
METRICS = ("swap_fps", "swap_min_second_fps", "swap_interval_ms", "swap_over_25_ms",
           "swap_over_33_ms", "frames", "cpus")


def log(folder):
    return (folder / "game.log").read_text(encoding="latin1")


def measure(folder, exe, cpus):
    r = read(folder / "report.json")
    valid = (r["exe_sha256"] == exe and r["rate"] == 60 and r["cpus"] == cpus
             and r["pictures"]["consecutive"] and r["end"] and not r["above_normal"])
    if folder.parent.name not in ("prev", "lite17"):
        valid = valid and "small CPU set: above normal priority" in log(folder)
    return r, bool(valid)


def capture(r, resolution):
    e = r["encoder"]
    return (e["source"] == "game_ppm" and e["rate"] == 60 and e["output"] == resolution
            and e["frames"] == r["frames"] + 130 and e["codec"] == "libx264"
            and e["last"] - e["first"] + 1 == e["frames"])


def check_campaign_segments(audit, root, rc):
    from prepare_mobs import PROBE, SCENES as mobs
    # Compare only the short segments under a fixed clock. Under real load
    # the retail engine can advance by extra time on a late frame.
    def positions(folder):
        tracks = {k: [] for k in mobs}
        with (folder / "game.log").open(encoding="latin1") as lines:
            for line in lines:
                probe = PROBE.match(line)
                if probe:
                    for name, scene in mobs.items():
                        if scene.start < int(probe[1]) <= scene.stop:
                            tracks[name].append(line)
        return tracks

    old, new = positions(HISTORY / "mobs17"), positions(rc / "mobs")
    for name, scene in mobs.items():
        seed = read(rc / "mobs" / name / "state.json")
        audit["checks"]["trajeto_" + name] = (
            seed["exe_sha256"] == audit["exe"] and seed["pad_sha256"] == read(
                root / "combat" / name / "report.json")["pad_sha256"]
            and len(old[name]) == (scene.stop - scene.start) // 10
            and old[name] == new[name])


def compare_combat(audit, root, baseline):
    from combat_timing import analyze
    old_build = read(baseline / "pc-link.json")["sha256"]
    previous = "rc17" if root == HISTORY else baseline.parent.name
    audit["combat"] = {}
    for scene in SCENES:
        a = (HISTORY / "prev" if root == HISTORY else baseline.parent / "combat") / scene
        b = root / "combat" / scene
        old, ref_ok = measure(a, old_build, [0, 2])
        new, test_ok = measure(b, audit["exe"], [0, 2])
        events = [analyze(path, scene) for path in (a, b)]
        # Realtime runs may activate an enemy a few ticks earlier than in
        # deterministic mode. Verify the actual events in each log.
        audit["checks"]["combat_" + scene] = (
            ref_ok and test_ok and all(old[k] == new[k] for k in (*MATCH, "env"))
            and all(capture(r, "1280x720") for r in (old, new))
            and all(e["ok"] for e in events) and abs(new["swap_fps"] - 60) < .1
            and new["swap_interval_ms"]["p99"] < 20)
        audit["combat"][scene] = {
            version: {**{k: r[k] for k in METRICS}, "events": e, "encoded": r["encoder"]["frames"]}
            for version, r, e in zip((previous, root.name), (old, new), events)
        }


def verify_geometry(checks, root, rc, baseline):
    from test_camera_log import VARIANTS
    for name in ("", *VARIANTS):
        old = read(baseline / "tronco" / name / "report.json")
        new = read(rc / "tronco" / name / "report.json")
        checks["imagem_" + (name or "principal")] = bool(old["frames"] and old["frames"] == new["frames"])
    filters = read(rc / "stream/report.json")["filters"]
    checks["filtros"] = set(filters) == {"title", "bilinear", "sharp"}
    for profile in filters:
        folder = rc / "stream" / profile
        old, new = (log(folder / d) for d in ("raw0-runs0", "raw1-runs1"))
        checks["caminho_" + profile] = (
            "vertex stream: dynamic" in old and "uniform sends: both programs" in old
            and "SSE2 forced" in new and "uniform sends: selected program" in new
            and "SHADOW SHARED CHECK: first comparison matched" in new and "differs, using reference" not in new)
        if root != HISTORY:
            checks["sse2_" + profile] = "prepared transforms: SSE2" in new
    checks["visibilidade"] = all("288000 exact matches" in (root / f"cpu/report_{mode}.txt").read_text()
                                  for mode in (0, 1, "sse2"))
    checks["efeitos"] = "16384 particle views identical, 65536 shadows identical" in (
        root / "cpu/effects/report.txt").read_text()
    uniforms = (root / "gfx/permanent/report.txt").read_text()
    checks["uniformes"] = uniforms.count("checks=30000 mismatches=0") == 2
    pace = (root / ("pacing.log" if root == HISTORY else "tests.log")).read_text(errors="replace")
    checks["cadencia"] = ("1842300" in pace and "external changes and restoration" in pace
                           and pace.strip().endswith("OK") and (root / "units.log").read_text().strip().endswith("OK"))
    if root != HISTORY:
        checks["mascaras"] = all(token in pace for token in (
            "30 checks, 0 failures", "reset: 512 masked draws, glColorMask 1024, glDepthMask 1024",
            "cached: 512 masked draws, glColorMask 2, glDepthMask 2", "Identical readbacks (1183744 bytes)"))
        for mode in (1, 2):
            report = (root / f"mesh/report_{mode}.txt").read_text()
            checks[f"malhas_{mode}"] = (f"TE_GFX_MESH_SIMD={mode} dispatch=1" in report
                                         and "Matched 6144 cases" in report and "509628 vertices x 34 bytes" in report
                                         and "checksum 32409872" in report)


def check_light(audit, root, baseline):
    from combat_timing import analyze
    audit["leve"] = {}
    previous_version = "rc17" if root == HISTORY else "rc18"
    for scene in ("chase", "cortex", "ants"):
        folder = root / ("lite" + root.name[2:]) / scene
        report, valid = measure(folder, audit["exe"], [0, 2])
        events = analyze(folder, scene)
        valid = (valid and report["light"] and events["ok"] and report["encoder"]["frames"] > report["frames"] * 0.8
                 and "display: aspect 16:9" in log(folder)
                 and read(root / "combat" / scene / "report.json")["pad_sha256"] == report["pad_sha256"])
        results = {root.name: {k: report[k] for k in METRICS}}
        if scene != "ants" or root != HISTORY:
            previous = HISTORY / ("lite" + previous_version[2:]) / scene
            old, ref_ok = measure(previous, read(baseline / "pc-link.json")["sha256"], [0, 2])
            valid = (valid and ref_ok and old["light"] and analyze(previous, scene)["ok"]
                     and all(old[k] == report[k] for k in (*MATCH, "env"))
                     and old["encoder"]["file"] == report["encoder"]["file"])
            results[previous_version] = {k: old[k] for k in METRICS}
        audit["leve"][scene] = results
        audit["checks"]["leve_" + scene] = bool(valid)


def verify_combat_variants(audit, root, baseline):
    """Keep follow-up runs separate from the original six-scene comparison."""
    from combat_timing import analyze
    from test_combat_render import SCENES as PIXELS

    checks = audit["checks"]
    builds = {"rc18": read(baseline / "pc-link.json")["sha256"], "rc19": audit["exe"]}
    pictures = read(root / "pictures/report.json")
    checks["imagens_combates"] = (pictures["ok"] and pictures["executables"] == builds
                                   and set(pictures["scenes"]) == set(SCENES))
    for scene in SCENES:
        item = pictures["scenes"][scene]
        runs = item["runs"]
        reference = runs["rc18"]
        expected = {str(tick) for tick in PIXELS[scene][1]}
        controls = read(root / "combat" / scene / "report.json")["pad_sha256"]
        event = audit["combat"][scene]["rc19"]["events"]
        checks["imagem_combate_" + scene] = (
            item["equal"] and set(runs) == {"rc18", "rc19", "sse2"}
            and set(reference["hashes"]) == expected and reference["samples"] >= (event["stop"] - event["start"]) // 10
            and runs["sse2"]["transforms"] == "SSE2" and runs["rc19"]["transforms"] == "FMA"
            and all(r["samples"] == reference["samples"] and r["pad"] == controls
                    and r["hashes"] == reference["hashes"] for r in runs.values()))
    audit["repeticoes"] = {}
    # Validate controls, timing and the observed encounter independently of
    # the resulting frame rate. Never substitute these for the first trial.
    for group, scene, version in (
            ("legacy18", "chase", "rc18"), ("legacy19", "chase", "rc19"),
            ("direct", "dingodile", "rc19"), ("external", "dingodile", "rc19"),
            ("second18", "nina", "rc18"), ("second19", "nina", "rc19"), ("external", "nina", "rc19")):
        folder = root / group / scene
        light = group.startswith("legacy")
        cpus = [0, 1] if light else [0, 2]
        r, valid = measure(folder, builds[version], cpus)
        ref = read(root / ("lite19" if light else "combat") / scene / "report.json")
        events = analyze(folder, scene)
        valid = valid and events["ok"] and all(r[k] == ref[k] for k in MATCH if k != "cpus")
        if light:
            text = log(folder)
            valid = (valid and "encoder" not in r and r["light"] and "vertex stream: dynamic" in text
                     and "SSE2 forced" in text and (version == "rc18" or "prepared transforms: SSE2" in text))
        elif group == "direct":
            valid = valid and "encoder" not in r
        elif group == "external":
            enc = r["encoder"]
            valid = (valid and enc["file"] == read(root / "lite19/ants/report.json")["encoder"]["file"]
                     and enc["codec"] == "libx264" and enc["frames"] > (r["frames"] + 130) * .8)
        else:
            valid = valid and capture(r, "1280x720")
        key = group + "_" + scene
        checks["controle_" + key] = bool(valid)
        audit["repeticoes"][key] = {**{k: r[k] for k in METRICS}, "events": events, "release": version}


def verify(installation_only=False, staged=False, release="rc24"):
    root = BASE / release
    rc = root / "final"
    baseline = BASE / "rc17" if release == "rc18" else BASE / f"rc{int(release[2:]) - 1}" / "final"
    if release == "rc23":
        # RC22 was rejected after clock overruns interrupted the Nina fight.
        # Compare the candidate to the last installed, complete replay set.
        baseline = BASE / "rc21/final"
    audit = verify_common(release, installation_only, staged)
    if installation_only:
        return audit
    verify_camera(audit, rc)
    checks = audit["checks"]
    verify_geometry(checks, root, rc, baseline)
    compare_combat(audit, root, baseline)
    check_campaign_segments(audit, root, rc)
    if release in ("rc21", "rc22", "rc23", "rc24"):
        from verify_combat_pc import check_rc21
        check_rc21(audit, root, baseline)
    elif release == "rc20":
        from verify_combat_pc import check_rc20
        check_rc20(audit, root, baseline)
    else:
        check_light(audit, root, baseline)
        if release == "rc19":
            verify_combat_variants(audit, root, baseline)
    audit["tempo"] = {}
    bench = read(rc / "bench/report.json")
    for case in ("bench", "capture", "stress", "two", "oldgl", "smt", "single", "gear", "school", "oldencode"):
        path = (rc if case in ("bench", "capture", "stress") else root / "low") / case
        cpus = {"single": [0], "smt": [0, 1], "stress": [0, 1, 2, 3]}.get(case, [0, 2])
        r, valid = measure(path, audit["exe"], cpus)
        if case in ("capture", "stress"):
            valid = valid and capture(r, "1920x1080" if case == "stress" else "1280x720")
        if case in ("oldgl", "oldencode", "school", "gear"):
            text = log(path)
            valid = valid and "SSE2 forced" in text and "vertex stream: dynamic" in text
            if release in ("rc19", "rc20", "rc21", "rc22", "rc23", "rc24"):
                valid = valid and "prepared transforms: SSE2" in text
        if case in ("bench", "oldencode"):
            old = read(HISTORY / "prev" / ("encode" if case == "bench" else "oldgl") / "report.json")
            valid = (valid and all(old[k] == r[k] for k in (*MATCH, "end"))
                     and old["encoder"]["file"] == r["encoder"]["file"] and r["encoder"]["frames"] > 1200)
        if case not in ("gear", "school"):
            valid = valid and all(bench[k] == r[k] for k in ("pad_sha256", "config_sha256", "stop", "frames"))
            # The 720p sweep checks the entire trajectory and final state
            # against independent controls for each run, including the first.
            if release not in ("rc20", "rc21", "rc22", "rc23", "rc24") or case != "capture":
                valid = valid and bench["end"] == r["end"]
        else:
            seed = read(rc / "lowend" / case / "state.json")
            old = read(HISTORY / "prev" / case / "report.json")
            valid = (valid and seed["exe_sha256"] == audit["exe"] and seed["pad_sha256"] == r["pad_sha256"]
                     and seed["stop"] == r["stop"] and all(old[k] == r[k] for k in (*MATCH, "end")))
        if release in ("rc20", "rc21", "rc22", "rc23", "rc24") and case == "capture":
            from verify_combat_pc import check_capture_sequence
            check_capture_sequence(audit, root, r, valid)
        else:
            checks["tempo_" + case] = bool(valid and abs(r["swap_fps"] - 60) < .1 and r["swap_interval_ms"]["p99"] < 20)
        audit["tempo"][case] = {k: r[k] for k in METRICS}
    audit["ok"] = all(checks.values())
    return audit


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staged", action="store_true")
    parser.add_argument("--release", choices=("rc18", "rc19", "rc20", "rc21", "rc22", "rc23", "rc24"), default="rc24")
    args = parser.parse_args()
    result = verify(staged=args.staged, release=args.release)
    print(json.dumps(result, indent=2))
    raise SystemExit(int(not result["ok"]))
