"""Audit the RC08 Windows build and its short visual and camera comparisons."""
import argparse
import json
from pathlib import Path
import re

from campaign_start import ROOT, sha256
from verify_release import check_userdata, read

PREVIOUS = "a6b07cd9fddc13e420d5745d12028290f04c3457b59437e7ac2c255d4ee59553"


def check_art(folder, scene, build, full):
    from test_rc08_art import CASES, DISABLE, compare

    r = read(folder / "report.json")
    runs = r["runs"]
    old, new = runs["anterior"], runs["atual"]
    ticks = CASES[scene][1]
    if not (r["ok"] and r["scene"] == scene and r["exe"] == build and all(r["checks"].values())
            and old["options"] == DISABLE and new["options"] == {"TE_CAMERA_REMASTER": "1"}
            and old["trace"] == new["trace"] and old["poses"] == new["poses"] > 2000
            and old["state"] == new["state"] and old["audio"] == new["audio"]
            and not old["refined"] and new["refined"] and not old["materials"]
            and {"iris", "outfit"} <= {v.split()[1] for v in new["materials"]}
            and set(map(int, r["frames"])) == set(ticks)
            and all((f["pixels"] > 0) == (int(t) != 1388) for t, f in r["frames"].items())):
        return False
    if scene == "praia" and not r["checks"]["opening"]:
        return False
    if scene == "chefe" and r["save"] != sha256(folder.parents[1] / "campanha-pt/at18030.ps2st"):
        return False
    if not full:
        return True
    for variant, run in runs.items():
        base = folder / variant
        log = (base / "game.log").read_bytes()
        summaries = re.findall(rb"^\[te.gfx\] summary: .*", log, re.M)
        if (not summaries or re.search(rb"(dropped|failed|refused|missing) [1-9]", summaries[-1])
                or run["state"] != sha256(base / "harness/state.trace")
                or run["audio"] != sha256(base / "harness/audio.ahash")
                or r["pad"] != sha256(base / "campaign.padlog")):
            return False
    return {str(k): v for k, v in compare(folder, ticks).items()} == r["frames"]


def check_stages(path, build, camera, full):
    from test_remaster_stages import CASES, DEFAULTS

    r = read(path / "report.json")
    names = {"batente", "corredor"} if camera else set(DEFAULTS)
    if not (r["complete"] and r["exe_sha256"] == build and set(r["stages"]) == names
            and r["comparison_sha256"] == (None if camera else PREVIOUS)):
        return False
    for name, stage in r["stages"].items():
        diff = stage["comparison"]
        if not (diff["same_trace"] and stage["settings"]["TE_CAMERA_REMASTER"] == "1"
                and (not camera or diff["settings"]["TE_CAMERA_REMASTER"] == "0")
                and set(stage["frames"]) == set(diff["frames"]) == set(map(str, CASES[name][-1]))):
            return False
        for t, frame in stage["frames"].items():
            comp = diff["frames"][t]
            if not (comp["position_matches"] and comp["camera_matches"] and comp["changed"] > 0):
                return False
            if full and sha256(path / name / "normal/harness" / frame["file"]) != frame["sha256"]:
                return False
    return True


def verify(rc, installation_only=False, staged=False):
    pc = rc / "pacote" if staged else ROOT / "PC"
    game = pc / "Crash Twinsanity.exe"
    build = sha256(game)
    training = sha256(rc / "campanha-en/at2668.ps2st")
    checks = {}
    result = dict(release=rc.name, exe=build, installed=not staged, checks=checks,
                  campaign_checked=False, images_rechecked=not installation_only)
    link = read(rc / "pc-link.json")
    index = read(rc / "map/summary.json")
    checks["package"] = (build == link["sha256"] and link["package"]["bytes"] == game.stat().st_size
                         and link["game_functions"] == link["rust_definitions"] == index["rust_defined"] == 8751
                         and link["platform_imports"] == index["imports"] == 245 and index["strict_matches"] == 4205
                         and link["package"]["icons"] == 8
                         and link["package"]["sha1_dvd"] == "4f1a56f633c1b500bf3e39a0df1fdc8f101018ff")
    for lang, text, end in (("en", "english", 2740), ("pt", "portuguese", 18102)):
        proof = read(rc / f"campanha-{lang}/report.json")
        checks["prefix_" + lang] = (proof["ok"] and all(proof["checks"].values()) and proof["embedded"]
                                    and proof["exe_sha256"] == build and proof["boundaries"] == end
                                    and proof["text_language"] == text)
    old = read(rc / "cartao-anterior/report.json")
    checks["old_card"] = old["ok"] and old["exe_sha256"] == build and all(old["checks"].values())
    camera = read(rc / "freecam/report.json")
    orbit = read(rc / "orbit/report.json")
    manual = read(rc / "orbita/final/report.json")
    checks["camera"] = (camera["ok"] and orbit["ok"] and all(orbit["checks"].values())
                        and camera["meta"]["exe_sha256"] == orbit["exe_sha256"] == build
                        and camera["meta"]["save_sha256"] == orbit["save_sha256"] == training)
    checks["manual"] = (manual["ok"] and manual["embedded"] and manual["exe_sha256"] == build
                        and manual["save_sha256"] == training and all(manual["checks"].values())
                        and 1.20 < manual["yaw_gain"] < 1.30)
    unit = read(rc / "camera/report.json")
    cap = unit["captures"]
    checks["obstacles"] = (len(unit["tests"]) == 8 and set(unit["tests"].values()) == {"5404 checks passed"}
                           and cap["exe_sha256"] == build and set(cap["stages"]) == {"corredor", "batente"}
                           and all(s["identical_probes"] == 1879 and s["draw_samples"] == 902
                                   and s["corrected"] > 0 and s["adjusted_max_elevation_step_deg"] < 3.1
                                   for s in cap["stages"].values()))
    mat = read(rc / "materiais/report.json")
    checks["materials"] = (mat["ok"] and mat["entries"] == 1453 and mat["scenery"] == 571 and mat["actor"] == 4
                           and mat["hd"] == 549 and mat["masked"] == 22 and mat["materials"]["original"] == 878
                           and mat["catalogue"] == sha256(ROOT / "native/platform/nativeee/host/surface_catalog.h"))
    geom = read(rc / "modelos/report.json")
    checks["geometry"] = (geom["default"]["enabled"] and geom["1"]["enabled"] and not geom["0"]["enabled"]
                          and all(any("Skin detail checks passed" in s for s in geom[key]["output"])
                                  for key in ("0", "1", "default"))
                          and "Skin shadow detail: 54 comparisons passed" in geom["presentation"])
    for name in ("praia", "chefe"):
        checks[name] = check_art(rc / "arte-fixa" / name, name, build, not installation_only)
    checks["scenery"] = check_stages(rc / "locais/final", build, False, not installation_only)
    checks["visibility"] = check_stages(rc / "visao", build, True, not installation_only)
    checks["gallery"] = ((rc / "Comparar RC08.html").is_file() and
                         "OK 10 Crash" in (rc / "interacao-result.html").read_text(encoding="utf8"))
    if not staged:
        checks["installed"] = (list(pc.rglob("*.exe")) == [game] and read(rc.parent / "pc-link.json") == link
                               and read(rc.parent / "us-coverage.json")["pc_module"]["sha256"] == build
                               and sha256(pc / "userdata/treino/Praia.ps2st") == training)
        checks["userdata"] = check_userdata(rc.parent / "rc08/salvamento")
        icon = read(rc / "icon/report.json")
        checks["window"] = icon["ok"] and icon["exe"] == build and icon["resource"] == icon["window"]
        profile = (pc / "userdata/remaster.ini").read_text(encoding="utf-8-sig")
        checks["hd_profile"] = ((ROOT / "Remaster HD.lnk").is_file() and "video.scale = 4" in profile
                                and "video.aspect = 16:9" in profile and "video.frame_rate = 60" in profile)
    result["ok"] = all(checks.values())
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release", type=Path, default=ROOT / "analysis/rc08f")
    parser.add_argument("--staged", action="store_true")
    args = parser.parse_args()
    result = verify(args.release, staged=args.staged)
    print(json.dumps(result, indent=2))
    raise SystemExit(int(not result["ok"]))
