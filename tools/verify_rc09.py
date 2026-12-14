"""Read-only checks on RC09–RC11, the preceding release images and short local test runs."""
import argparse
import json
from pathlib import Path
import re
from campaign_start import ROOT, sha256
from verify_release import check_userdata, read
from test_rc09_scenes import GROUPS, compare, reference
from test_scenery_light import SOURCES

RC08 = "f664974f26adced99e279f61091ade0e949af604b5ce334bab2c88acb98a6345"


RC09 = "d7c725d5840aa2b9ca6d45c0efd3b84f466b0b28576424d22411b07dd9e11bc6"


RC10 = "3ace6887702ecaca03c79d4f098aad954899a4016eceb7febd1a8a3845fe75c0"
PREVIOUS = {"rc09": ("rc08f", RC08), "rc10": ("rc09", RC09), "rc11": ("rc10", RC10)}


def check_pairs(rc, group, build, full):
    version, digest = PREVIOUS[rc.name]
    base = rc / "cenas" / group
    r = read(base / "report.json")
    if not (r["ok"] and r["unchanged"] and r["embedded"] and r["exe_sha256"] == build
            and r["reference_sha256"] == digest and set(r["cases"]) == set(GROUPS[group])):
        return False
    if group == "chefe" and r["save_sha256"] != sha256(rc / "campanha-pt/at18030.ps2st"):
        return False
    for name, result in r["cases"].items():
        old, keys, archive = reference(group, name, version)
        new = base / name
        different = {int(k) for k, v in result["frames"].items() if v["pixels"] > 0}
        if rc.name == "rc11":
            # A pose with no treated surface in view can be identical.
            # Require the two corner sequences and the featured poses.
            required = {"chefe": {18790, 18890, 19490}, "nina": {2763, 2792},
                        "corredor": {3215, 3240}, "batente": {3172, 3210}, "praia": {1388, 2550, 2668}}
            if not required.get(name, set()) <= different:
                return False
        elif different != set(keys) - ({1388, 2550, 18390} if rc.name == "rc10" else {1388}):
            return False
        if not (result["ok"] and all(result["checks"].values()) and result["new"]["samples"] > 0
                and not any(result["new"]["counters"].values())
                and set(map(int,result["frames"])) == set(keys)):
            return False
        if full:
            actual = compare(old, new, name, keys, archive)
            actual["frames"] = {str(k): v for k,v in actual["frames"].items()}
            if actual != result:
                return False
            log = (new / "game.log").read_bytes()
            if b"[te.light] draws " not in log:
                return False
            if name == "chefe" and not re.search(rb"\[te.model\].*arcs [1-9]",log):
                return False
    return True


def check_directed(rc, build, checks, full):
    simulations = set()
    exe = rc / "pacote/Crash Twinsanity.exe"
    # The recordings are from the portable build, without an external disc.
    checks["directed_build"] = sha256(exe) == build
    for name, sign in (("abelhas", 0), ("olhar", 1), ("inverter", -1)):
        root = rc / name
        run = read(root / "run.json")
        result = read(root / "report.json")
        simulations.add(result["simulation"])
        distance, look = result["distance"], result["peek"]
        checks[name] = (result["ok"] and all(result["checks"].values())
                        and Path(run["command"][0]) == exe and "--iso" not in run["command"] and run["exit"] == 0
                        and run["pad"] == sha256(root / "route.padlog") and result["probes"] == 3956
                        and result["stick"] == bool(sign) and result["samples"]["draw"] == 379
                        and distance["samples"] == 379 and distance["changed"] == 0 and distance["max_step"] < .1
                        and look["centered"] and look["bounded"] and look["decaying"])
        if sign:
            checks[name] &= (result["inverted"] == (sign < 0) and look["held"] == 60 and look["visible"]
                             and all(sign * v > .01 for v in look["response"]))
        else:
            checks[name] &= look["turned"] == 0
        if full:
            checks[name] &= all(sha256(root / "harness" / f"frame_{int(t):06}.ppm") == digest
                                for t, digest in result["frames"].items())
    checks["directed_simulation"] = len(simulations) == 1


def check_presentation(rc, build, checks, full):
    host = ROOT / "native/platform/nativeee/host"
    font = ROOT / "native/build-pc/language/portuguese/data/ptbr.font"
    ui = read(rc / "interface/final/report.json")
    checks["interface"] = (ui["ok"] and ui["legacy"] and ui["pages"] == 63 and ui["titles"] == 18
                           and ui["fonts"] == 5 and ui["icons"] == 40 and ui["unchanged"] == 8
                           and ui["source"] == {p.name: sha256(p) for p in
                                                (font, host / "interface_detail.h", host / "texture_remaster.cpp")}
                           and all(v["max_alpha_area_error"] < .004 and v["cache_bytes"] < 24 * 1024**2
                                   for v in ui["scales"].values()))
    pause = read(rc / "teste-ui/report.json")
    checks["totem"] = (pause["ok"] and pause["exe_sha256"] == build and all(pause["checks"].values())
                       and set(pause["frames"]) == {"5340", "5400", "5450"}
                       and pause["runs"]["depois"]["ui_pages"] == {"title": 3, "icon": 38, "font": 5}
                       and not pause["runs"]["antes"]["ui_pages"])
    if full:
        for key, frame in pause["frames"].items():
            for mode in ("antes", "depois"):
                image = rc / "teste-ui/pausa-bees" / mode / "harness" / f"frame_{int(key):06}.ppm"
                checks["totem"] &= sha256(image) == frame["images"][mode]
    checks["details"] = ((rc / "Detalhes RC11.html").is_file() and
                         "OK 8 Tronco / Analógico / Pausa / Totem Hokum / Letras / Ícones / Ilha / Estátua"
                         in (rc / "detalhes-result.html").read_text(encoding="utf8"))
    video = read(rc / "video/report.json")
    checks["videos"] = (video["ok"] and len(video["movies"]) == 22 and video["frames"] == 88
                        and video["sources"]["movie_scaler.h"] == sha256(host / "movie_scaler.h"))
    audio = read(rc / "filmes/report.json")
    movies = audio["runs"]["movies"]
    checks["movie_playback"] = (not audio["errors"] and movies["meta"]["exe_sha256"] == build
                                and movies["meta"]["hd_movies"] and movies["checks"]["hd_upload"]
                                and movies["checks"]["captions_end"] and all(movies["checks"].values()))


def verify(rc, installation_only=False, staged=False):
    rc = rc.resolve()
    latest = rc.name == "rc11"
    current = latest or rc.name == "rc10"
    pc = rc / "pacote" if staged else ROOT / "PC"
    game = pc / "Crash Twinsanity.exe"
    build = sha256(game)
    checks = {}
    result = dict(release=rc.name, exe=build, installed=not staged, checks=checks,
                  campaign_checked=False, images_rechecked=not installation_only)
    link = read(rc / "pc-link.json")
    index = read(rc / "map/summary.json")
    checks["package"] = (build == link["sha256"] and link["package"]["bytes"] == game.stat().st_size
                         and link["game_functions"] == link["rust_definitions"] == index["rust_defined"] == (8765 if latest else 8764 if current else 8756)
                         and link["platform_imports"] == index["imports"] == (247 if current else 245) and index["strict_matches"] == 4205
                         and link["package"]["icons"] == 8
                         and link["package"]["sha1_dvd"] == "4f1a56f633c1b500bf3e39a0df1fdc8f101018ff")
    for lang, text, end in (("en","english",2740),("pt","portuguese",18102)):
        r = read(rc / f"campanha-{lang}/report.json")
        checks[lang] = (r["ok"] and all(r["checks"].values()) and r["embedded"]
                        and r["exe_sha256"] == build and r["boundaries"] == end and r["text_language"] == text)
    training = sha256(rc / "campanha-en/at2668.ps2st")
    old = read(rc / "cartao-anterior/report.json")
    checks["old_card"] = old["ok"] and old["exe_sha256"] == build and all(old["checks"].values())
    light = read(rc / "luz/report.json")
    checks["lighting"] = (light["ok"] and light["checks"] >= 14000 and
                          light["sources"] == {p.name:sha256(p) for p in SOURCES})
    mat = read(rc / "materiais/report.json")
    checks["materials"] = (mat["ok"] and mat["entries"] == 1453 and mat["scenery"] == 571 and mat["actor"] == (34 if latest else 27 if current else 4)
                           and mat["materials"]["iris"] == 2 and mat["materials"]["original"] == (848 if latest else 855 if current else 878)
                           and mat["catalogue"] == sha256(ROOT / "native/platform/nativeee/host/surface_catalog.h"))
    if current:
        checks["actor_maps"] = mat["only_actors"] and mat["rc09_matches"] and mat["actor_hd"] == (33 if latest else 26) and mat["actor_masked"] == 1
    if latest:
        checks["new_textures"] = (mat["rc10_matches"] and sum(mat["since_rc10"].values()) >= 15 and
                                  all(mat["since_rc10"][key] for key in ("nina","nina_eye","gauntlet","doctor_close"))
                                  and mat["actor_source"] == sha256(ROOT / "native/platform/nativeee/host/surface_detail.h"))
    geom = read(rc / "modelos" / ("pacote" if latest else "final") / "report.json")
    checks["models"] = (geom["default"]["refine"] and geom["1"]["refine"] and not geom["rc08"]["refine"]
                        and not geom["0"]["enabled"] and all(any("Skin detail checks passed" in s
                        for s in geom[key]["output"]) for key in ("0","1","default","rc08"))
                        and (current or "Eyelids: 12 parts, 20 matched edges and 80 coincident XY ZQ positions over 120 poses"
                             in geom["default"]["output"])
                        and "Skin shadow detail: 54 comparisons passed" in geom["presentation"])
    if current:
        output = geom["default"]["output"]
        checks["faces"] = (geom["default"]["profile"] and not geom["rc09"]["profile"]
                           and "Crash eyelids: 20 matched edges and 80 coincident XYZQ positions over 120 poses" in output
                           and "Cortex eyelids: 22 matched edges and 88 coincident XYZQ positions over 120 poses. 417 matched facial seams." in output)
    if latest:
        checks["volume"] = (geom["default"]["volume"] and not geom["rc10"]["volume"]
                            and "Curved volume checks passed: 120 poses, four UV islands, protected creases and boundaries" in output
                            and "Diffuse interpolation checks passed: 241 light directions, alpha and material seams" in output
                            and "Volume fixture: 567 of 4340 vertex records adjusted, 1924 seam and eyelid endpoints preserved" in output)
    camera = read(rc / "freecam/report.json")
    orbit = read(rc / "orbit/report.json")
    manual = read(rc / "orbita/final/report.json")
    checks["camera"] = (camera["ok"] and orbit["ok"] and all(orbit["checks"].values())
                        and camera["meta"]["exe_sha256"] == orbit["exe_sha256"] == build
                        and camera["meta"]["save_sha256"] == orbit["save_sha256"] == training)
    checks["manual"] = (manual["ok"] and manual["embedded"] and manual["exe_sha256"] == build
                        and manual["save_sha256"] == training and all(manual["checks"].values())
                        and 1.20 < manual["yaw_gain"] < 1.30)
    unit = read(rc / "camera/final/report.json")
    cap = unit["captures"]
    checks["corners"] = (len(unit["tests"]) == (20 if latest else 16 if current else 12) and all(re.fullmatch(r"[1-9]\d+ checks passed", s)
                         for s in unit["tests"].values()) and cap["exe_sha256"] == build
                         and set(cap["stages"]) == {"corredor", "batente"}
                         and all(s["identical_probes"] == 1879 and s["draw_samples"] == 902
                                 and s["reference"] == ("RC10" if latest else "RC09" if current else "RC08") and s["corrected"] > 0
                                 and (s["adjusted_above_70_deg"] == 0 if latest else s["adjusted_above_70_deg"] < s["reference_above_70_deg"])
                                 for s in cap["stages"].values()))
    if current:
        if latest:
            from test_camera_exit import EXITS, inspect_exit
            from test_camera_remaster import measure_captures
            exits = read(rc / "saida/report.json")
            checks["exits"] = (exits["ok"] and exits["embedded"] and not exits["preview"]
                               and exits["exe_sha256"] == build and set(exits["routes"]) == set(EXITS)
                               and all(r["ok"] and all(r["checks"].values()) for r in exits["routes"].values()))
            if not installation_only:
                checks["exits"] &= all(inspect_exit(rc / "saida", name, False) == exits["routes"][name] for name in EXITS)
                checks["matrix_logs"] = cap == measure_captures(rc / "movimento")
            checks["view"] = all(s["reference_axes"]["at_least_90_deg"] > 0
                                 and s["adjusted_axes"]["at_least_90_deg"] == 0
                                 and s["adjusted_axes"]["max_control_error_deg"] < 85
                                 and s["adjusted_axes"]["max_optical_elevation_deg"] < 70
                                 and s["adjusted_axes"]["max_view_step_deg"] < 12
                                 for s in cap["stages"].values())
        else:
            checks["view"] = all(s["adjusted_above_55_deg"] == 0 and s["adjusted_max_elevation_deg"] < 45
                                 and s["adjusted_max_direction_step_deg"] < 4 for s in cap["stages"].values())
        menu = read(rc / "menu/report.json")
        checks["menu"] = menu["ok"] and menu["embedded"] and menu["exe"] == build and menu["frames"] >= 14
        controls = read(rc / "controles/report.json")
        checks["controllers"] = controls["ok"] and controls["samples"] == 613 and all(controls["checks"].values())
        for key in ("axes", "vivo", "pausa"):
            run = read(rc / key / "report.json")
            checks[key] = (run["ok"] and run["exe"] == build and run["save"] == training
                           and all(run["checks"].values()))
        checks["axes"] &= camera["same_raw_axes"] and set(camera["runs"]) == {"default","direct","inverted","x","y"}
        checks["vivo"] &= read(rc / "vivo/report.json")["profile"] == sha256(rc / "menu/teclado/after.ini")
    for group in GROUPS:
        checks[group] = check_pairs(rc, group, build, not installation_only)
    motion = read(rc / "movimento/report.json")
    page = read(rc / "teste-pagina/report.json")
    checks["motion"] = (motion["ok"] and motion["embedded"] and motion["unchanged"] and
                        motion["exe_sha256"] == build and set(motion["routes"]) == set(cap["stages"])
                        and all(r["ok"] and all(r["checks"].values()) and r["samples"] == 48 and r["changed"]
                                for r in motion["routes"].values()))
    checks["playback"] = (page["ok"] and page["unchanged"] and all(r["pairs"] == 48 for r in page["routes"].values())
                          and page["page_sha256"] == motion["page"]["sha256"] ==
                          sha256(rc / "movimento" / motion["page"]["file"]))
    checks["gallery"] = ((rc / f"Comparar {rc.name.upper()}.html").is_file() and
                         "OK 10 Crash" in (rc / "interacao-result.html").read_text(encoding="utf8"))
    if latest:
        check_directed(rc, build, checks, not installation_only)
        check_presentation(rc, build, checks, not installation_only)
    if not staged:
        checks["installed"] = (list(pc.rglob("*.exe")) == [game] and read(rc.parent / "pc-link.json") == link
                               and read(rc.parent / "us-coverage.json")["pc_module"]["sha256"] == build
                               and sha256(pc / "userdata/treino/Praia.ps2st") == training)
        checks["userdata"] = check_userdata(rc / ("preservado" if latest else "salvamento"))
        icon = read(rc / "icon/report.json")
        checks["window"] = icon["ok"] and icon["exe"] == build and icon["resource"] == icon["window"]
        profile = (pc / "userdata/remaster.ini").read_text(encoding="utf-8-sig")
        checks["hd_profile"] = ((ROOT / "Remaster HD.lnk").is_file() and "video.scale = 4" in profile
                                and "video.aspect = 16:9" in profile and "video.frame_rate = 60" in profile)
    result["ok"] = all(checks.values())
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release", type=Path, default=ROOT / "analysis/rc11")
    parser.add_argument("--staged", action="store_true")
    args = parser.parse_args()
    result = verify(args.release, staged=args.staged)
    print(json.dumps(result, indent=2))
    raise SystemExit(int(not result["ok"]))
