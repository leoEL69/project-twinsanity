"""Confere o pacote, os testes dirigidos da RC14 e a instalação local."""
import argparse
import json

from verify_release import BASE, EXE, PRACTICE, check_userdata, read, sha256

RC = BASE / "rc14"


def report(name):
    return read(RC / name / "report.json")


def verify(installation_only=False, staged=False):
    game = RC / "pacote" / EXE.name if staged else EXE
    build = sha256(game)
    link = read(RC / "pc-link.json")
    index = read(RC / "map/summary.json")
    training = sha256(RC / "campanha-en/at2668.ps2st")
    checks = {}
    result = dict(release="rc14", exe=build, installed=not staged, checks=checks, campaign_checked=False)
    checks["package"] = (build == link["sha256"] and game.stat().st_size == link["package"]["bytes"]
                         and link["package"]["icons"] == 8 and link["rust_objects"] == 48
                         and link["game_functions"] == link["rust_definitions"] == index["rust_defined"]
                         and link["platform_imports"] == index["imports"] and index["strict_matches"] == 4205
                         and link["package"]["sha1_dvd"] == "4f1a56f633c1b500bf3e39a0df1fdc8f101018ff")
    if not installation_only:
        checks["userdata"] = check_userdata(RC / "preservado")
        for name in ("campanha-en", "orbit", "abelhas", "inversao", "camera-dev/totem", "camera-dev/school"):
            r = report(name)
            checks[name] = r["exe_sha256"] == build and r["ok"] and all(r.get("checks", {}).values())
        checks["treino"] = report("orbit")["save_sha256"] == training
        checks["dirigida"] = all(report(n)["stick"] and report(n)["inverted"] == (n == "inversao")
                                  and report(n)["checks"]["authored_distance"] for n in ("abelhas", "inversao"))
        routes = report("routes")
        original = report("rotas/rc13")["stages"]
        checks["rotas"] = (routes["exe_sha256"] == build and all(
            routes["stages"][n][key] == original[n][key] for n in ("fenda", "mola", "gelo")
            for key in ("pad_sha256", "trace")))
        gap = routes["stages"]["fenda"]["metrics"]["gap"]
        checks["fenda"] = (gap["pitch_step_deg"]["value"] < 2 and gap["lens_step"]["value"] < .45
                            and gap["distance_min"] > 5)
        jumps = report("saltos/final")
        checks["saltos"] = (jumps["exe_sha256"] == build and jumps["count"] == 341
                             and jumps["trace"] == jumps["previous"]["trace"] and not jumps["estimated"]
                             and jumps["step_deg"]["value"] < 2 and jumps["accel_deg_per_tick2"]["value"] < 1)
        ice = report("gelo/final")
        checks["reflexos"] = ice["ok"] and ice["exe_sha256"] == build and ice["pairs"] == 45
        stream = report("stream")
        checks["geometria"] = (stream["exe_sha256"] == build and stream["ok"] and all(
            len(stream["filters"][k]["before"]) == 16 and
            stream["filters"][k]["before"] == stream["filters"][k]["after"]
            for k in ("sharp", "bilinear")))
        result["monitor"] = {}
        for name in ("rc13", "rc14", "rc14b"):
            trial = report("live/" + name)
            result["monitor"][name] = dict(focused=trial["checks"]["focused"],
                                           fps=trial["presentmon"]["displayed"]["fps"])
            if name != "rc13":
                checks[name] = (report("live/" + name + "/live")["exe_sha256"] == build
                                and all(v for k, v in trial["checks"].items() if k != "focused"))
        result["controlled_display_comparison"] = all(r["focused"] for r in result["monitor"].values())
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
