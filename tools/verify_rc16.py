"""Confere o pacote, os testes dirigidos da RC16 e a instalação local."""
import argparse
import json

from verify_release import BASE, EXE, PRACTICE, check_userdata, read, sha256

def verify(installation_only=False, staged=False):
    return verify_common("rc16", installation_only, staged)


def verify_common(release, installation_only, staged):
    root = BASE / release
    RC = root / "final" if release in ("rc16", "rc18", "rc19", "rc20", "rc21", "rc22", "rc23", "rc24") else root

    def report(name):
        return read(RC / name / "report.json")

    game = RC / "pacote" / EXE.name if staged else EXE
    build = sha256(game)
    link = read(RC / "pc-link.json")
    index = read(RC / "map/summary.json")
    training = sha256(RC / "campanha-en/at2668.ps2st")
    checks = {}
    result = dict(release=release, exe=build, installed=not staged, checks=checks, campaign_checked=False)
    checks["package"] = (build == link["sha256"] and game.stat().st_size == link["package"]["bytes"]
                         and link["package"]["icons"] == 8 and link["rust_objects"] == 48
                         and link["game_functions"] == link["rust_definitions"] == index["rust_defined"]
                         and link["platform_imports"] == index["imports"] and index["strict_matches"] == 4205
                         and link["package"]["sha1_dvd"] == "4f1a56f633c1b500bf3e39a0df1fdc8f101018ff")
    import pefile
    pe = pefile.PE(str(game), fast_load=True)
    try:
        pe.parse_data_directories(directories=[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_EXPORT"]])
        names = {s.name for s in pe.DIRECTORY_ENTRY_EXPORT.symbols if s.address and pe.get_dword_at_rva(s.address) == 1}
        checks["gpu"] = {b"NvOptimusEnablement", b"AmdPowerXpressRequestHighPerformance"} <= names
    finally:
        pe.close()
    if not installation_only:
        checks["userdata"] = check_userdata(root / "preservado")
        for name in ("campanha-en", "orbit", "abelhas", "inversao", "totem"):
            r = report(name)
            checks[name] = r["exe_sha256"] == build and r["ok"] and all(r.get("checks", {}).values())
        checks["treino"] = report("orbit")["save_sha256"] == training
        checks["dirigida"] = all(report(n)["stick"] and report(n)["inverted"] == (n == "inversao")
                                  and report(n)["checks"]["authored_distance"] for n in ("abelhas", "inversao"))
        before, after = read(BASE / "rc15/gear/after/report.json"), report("engrenagem")
        metrics = after["metrics"]
        checks["engrenagem"] = (
            before["exe_sha256"] == read(BASE / "rc15/pc-link.json")["sha256"]
            and after["exe_sha256"] == build and before["metrics"] == after["previous"]
            and all(before[k] == after[k] for k in ("trace", "pad_sha256"))
            and metrics["start"] == 3110 and metrics["stop"] == 3800
            and before["metrics"]["lens_step"]["value"] < .6
            and metrics["lens_step"]["value"] < .6 and metrics["distance_min"] > 7
            and metrics["size_step_percent"]["value"] < 10)
        result["engrenagem"] = metrics
        routes = report("routes")
        original = read(BASE / "rc15/routes/report.json")["stages"]
        checks["rotas"] = (routes["exe_sha256"] == build and all(
            routes["stages"][n][key] == original[n][key] for n in ("fenda", "mola")
            for key in ("pad_sha256", "trace")))
        for stage, window in (("fenda", "gap"), ("mola", "spring")):
            m = routes["stages"][stage]["metrics"][window]
            checks[stage] = (m["distance_min"] > 5 and m["pitch_step_deg"]["value"] < 2
                             and m["lens_step"]["value"] < .45)
        school = report("school")
        checks["escola"] = (school["exe_sha256"] == build and school["ok"] and not school["preview"]
                             and len(school["routes"]) == 4 and all(r["ok"] for r in school["routes"].values()))
        log = report("tronco")
        old = read(BASE / "rc16/beach/reference/report.json")
        checks["tronco"] = (log["exe_sha256"] == build and log["camera_ok"] and all(log["checks"].values())
                            and log["pad_sha256"] == old["pad_sha256"]
                            and old["metrics"]["still"]["automatic_turn_deg"] > 120
                            and log["metrics"]["still"]["automatic_turn_deg"] < 5
                            and log["metrics"]["still"]["distance_min"] > 7
                            and log["metrics"]["orbit"]["pitch_step_deg"]["value"] < 2
                            and len(log["variants"]) == 4 and log["checks"]["folhagem"])
        result["tronco"] = log["metrics"]
        # Check the controls, velocity, contact, game state and clock
        # independently of exact position equality during idle animations.
        traces = {"main": log["simulation"]}
        for case in log["variants"]:
            traces[case] = report("tronco/" + case)["simulation"]
        result["simulation"] = traces
        result["identical_replay"] = log["ok"]
        checks["estado"] = all(t["state_changes"] == 0 for t in traces.values())
        checks["trajeto_principal"] = traces["main"]["equal"]
        stream = report("stream")
        checks["geometria"] = (stream["exe_sha256"] == build and stream["ok"] and all(
            len(v["before"]) == 16 and v["before"] == v["after"] for v in stream["filters"].values()))
        bench = report("bench")
        base = read(BASE / ("rc16/bench/rc15/report.json" if release == "rc16" else "rc16/final/bench/report.json"))
        checks["desempenho"] = (bench["exe_sha256"] == build and bench["frames"] > 1400
                                  and bench["encoder"]["frames"] > 1200 and bench["fps"] > 59
                                  and all(base[k] == bench[k] for k in ("pad_sha256", "config_sha256", "end", "rate")))
        jumps = report("saltos")
        checks["saltos"] = (jumps["exe_sha256"] == build and jumps["count"] == 341
                             and jumps["trace"] == jumps["previous"]["trace"] and not jumps["estimated"]
                             and jumps["step_deg"]["value"] < 2 and jumps["accel_deg_per_tick2"]["value"] < 1)
        tests = read(root / "unit/report.json")["tests"]
        checks["camera"] = len(tests) == 20 and all(v.endswith(" checks passed") for v in tests.values())
    if not staged:
        checks["installation"] = (list(EXE.parent.rglob("*.exe")) == [EXE] and read(BASE / "pc-link.json") == link
                                  and read(BASE / "us-coverage.json")["pc_module"]["sha256"] == build
                                  and sha256(PRACTICE) == training)
        icon = report("icon")
        checks["window"] = icon["ok"] and icon["exe"] == build and icon["resource"] == icon["window"]
    result["ok"] = all(checks.values())
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staged", action="store_true")
    audit = verify(staged=parser.parse_args().staged)
    print(json.dumps(audit, indent=2))
    raise SystemExit(int(not audit["ok"]))
