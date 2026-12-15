"""Audit the RC13 build, targeted replays and installation without opening the user's card for writing."""
import argparse
import json

from verify_release import BASE, ROOT, EXE, PRACTICE, check_userdata, read, sha256

QA = BASE / "rc13"
RC = QA / "entrega"
HOST = ROOT / "native/platform/nativeee/host"


def report(name):
    return read(RC / name / "report.json")


def passed(test, build):
    return (test["ok"] and all(test.get("checks", {}).values()) and
            test.get("exe_sha256", test.get("meta", {}).get("exe_sha256")) == build)


def controls(build, training, checks):
    intro, axes, orbit = (report(n) for n in ("campanha-en", "freecam", "orbit"))
    checks["beach"] = (passed(intro, build) and intro["embedded"] and intro["boundaries"] == 2740)
    checks["axes"] = (passed(axes, build) and axes["same_raw_axes"] and passed(orbit, build)
                      and axes["meta"]["save_sha256"] == orbit["save_sha256"] == training)
    for name in ("abelhas", "inversao"):
        r = report(name)
        checks[name] = (passed(r, build) and r["stick"] and r["inverted"] == (name == "inversao")
                        and r["checks"]["authored_distance"] and r["checks"]["center"])
    school = report("escola/final")
    checks["school"] = (passed(school, build) and not school["preview"] and school["embedded"]
                        and len(school["routes"]) == 4 and all(r["ok"] and all(r["checks"].values())
                            for r in school["routes"].values()))
    units = read(QA / "camera-unit/report.json")
    checks["units"] = len(units["tests"]) == 20 and all("checks passed" in s for s in units["tests"].values())


def crossing(build, checks, result):
    run = report("totem/final")
    comparison = run["comparison"]
    before = read(QA / "totem/rc12/report.json")
    wall = run["sections"]["wall"]
    checks["crossing"] = (passed(run, build) and comparison["common"] == 801 and comparison["same_pad"]
                          and comparison["max_player_delta"] < .03 and before["pad_sha256"] == run["pad_sha256"]
                          and run["video"]["frames"] == 201 and not run["colors"]["no_center_orange"]
                          and run["colors"]["max_purple"] < 500 and wall["count"] == 381
                          and wall["under_five"] < 30 and wall["max_step"] < .6)
    result["wall_close_frames"] = [r["sections"]["wall"]["under_five"] for r in (before, run)]
    # Test the original camera mismatch separately from isolated raster edges.
    # Preserve the strict pixel-perfect result and per-frame counts in the audit.
    test = report("totem/interpolacao")
    frames = [f for case in test["cases"].values() for f in case["runs"]["current"]["frames"]]
    result["interpolation"] = dict(strict=test["ok"], checks=test["checks"], blue=[f["blue"] for f in frames])
    checks["interpolation"] = (test["exe_sha256"] == build and test["checks"]["interpolation"]
                               and test["checks"]["no_dropped_draws"] and test["checks"]["no_blue_blocks_2x2"]
                               and len(frames) == 4 and all(f["blue"] == 0 or (f["blue_bounds"][1] == f["blue_bounds"][3]
                                   and f["blue"] < 0.01 * 1920) for f in frames)
                               and all(f["projection"]["error"] == 0 for f in frames))


def graphics(build, checks):
    menu = report("video/final")
    checks["settings"] = (passed(menu, build) and menu["embedded"] and
                          menu["limits"] == [16, 0, 1, 2, 4, 8, 16] and
                          "upload failed" not in (RC / "video/final/cycle/game.log").read_text(encoding="latin1"))
    changes = report("video/pausa")
    checks["pause_settings"] = (passed(changes, build) and changes["checks"]["threaded"]
                                and changes["save_sha256"] == sha256(RC / "campanha-en/at2668.ps2st"))
    totem = report("video/totem")
    checks["totem_settings"] = passed(totem, build) and totem["checks"]["card"] and totem["checks"]["portuguese"]
    ring = report("ui/anel")
    checks["ring"] = (ring["ok"] and ring["versions"][-1] == build and all(ring["checks"].values()))
    texture = read(QA / "ui/final/report.json")
    sources = [ROOT / "native/build-pc/language/portuguese/data/ptbr.font"] + [
        HOST / f for f in ("interface_detail.h", "texture_detail.h", "texture_remaster.cpp", "surface_detail.h")]
    checks["textures"] = (texture["ok"] and texture["selector"] and texture["maximum_scale"] == 16
                          and texture["entries"] == 1524 and texture["authored_mips"] == 3933
                          and texture["contours_sha256"] == sha256(HOST / "interface_contours.h")
                          and texture["source"] == {p.name: sha256(p) for p in sources})
    gpu = read(QA / "projecao/gpu/report.json")
    checks["gpu"] = gpu["ok"] and len(gpu["cases"]) == 9 and all(r["ok"] for r in gpu["cases"])
    for name in ("titulo", "pausa"):
        ui = report("ui/" + name)
        checks[name] = passed(ui, build) and ui["comparison"] == "RC12/RC13"


def verify(installation_only=False, staged=False):
    game = RC / "pacote" / EXE.name if staged else EXE
    build = sha256(game)
    link = read(RC / "pc-link.json")
    index = read(RC / "map/summary.json")
    training = sha256(RC / "campanha-en/at2668.ps2st")
    checks = {}
    result = dict(release="rc13", exe=build, installed=not staged, checks=checks, campaign_checked=False)
    checks["package"] = (build == link["sha256"] and game.stat().st_size == link["package"]["bytes"]
                         and link["package"]["icons"] == 8 and link["rust_objects"] == 48
                         and link["game_functions"] == link["rust_definitions"] == index["rust_defined"]
                         and link["platform_imports"] == index["imports"] and index["strict_matches"] == 4205
                         and link["package"]["sha1_dvd"] == "4f1a56f633c1b500bf3e39a0df1fdc8f101018ff")
    if not installation_only:
        checks["userdata"] = check_userdata(QA / "preservado")
        controls(build, training, checks)
        crossing(build, checks, result)
        graphics(build, checks)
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
