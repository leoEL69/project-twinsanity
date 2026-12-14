"""Audit the RC07 PC package, its short A/B tests and the independent art survey."""
import argparse
import hashlib
import json
from pathlib import Path
import re

from campaign_start import ROOT, sha256
from test_remaster_detail import SHOTS


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def verify(rc, installation_only=False, staged=False):
    from verify_release import check_cards, check_userdata
    analysis = ROOT / "analysis"
    art = analysis / "rc07"
    pc = rc / "pacote" if staged else ROOT / "PC"
    game = pc / "Crash Twinsanity.exe"
    training = rc / "campanha-en/at2668.ps2st"
    build = sha256(game)
    link = read(rc / "pc-link.json")
    checks = {}
    result = dict(release=rc.name, exe=build, installed=not staged, checks=checks,
                  art_review_checked=False, campaign_checked=False)
    checks["package"] = (link["sha256"] == build and game.stat().st_size == link["package"]["bytes"]
                         and link["game_functions"] == link["rust_definitions"] == 8747
                         and link["platform_imports"] == 245 and link["package"]["icons"] == 8
                         and link["package"]["sha1_dvd"] == "4f1a56f633c1b500bf3e39a0df1fdc8f101018ff")
    controllers = read(rc / "controles/compilado/report.json")
    checks["controllers"] = (controllers["ok"] and all(controllers["checks"].values())
                             and controllers["virtual"] and controllers["backend"] == "compiled"
                             and controllers["samples"] == 613 and len(controllers["profiles"]) == 10
                             and {"Xbox360", "XboxOne", "XboxSeries", "DualShock4", "DualSense",
                                  "SwitchPro", "USB-POV", "USB-buttons", "USB-override", "DualAction"}
                             == set(controllers["profiles"]))
    camera = read(rc / "freecam/report.json")
    orbit = read(rc / "orbit/report.json")
    checks["camera"] = (camera["ok"] and orbit["ok"] and all(orbit["checks"].values())
                        and camera["meta"]["exe_sha256"] == orbit["exe_sha256"] == build
                        and camera["meta"]["save_sha256"] == orbit["save_sha256"] == sha256(training))
    checks["cards"] = check_cards(rc, build)
    old = read(rc / "cartao-anterior/report.json")
    checks["old_card"] = old["ok"] and old["exe_sha256"] == build and all(old["checks"].values())
    captions = read(rc / "caption-frames/report.json")
    checks["captions"] = (captions["ok"] and captions["exe_sha256"] == build
                          and read(rc / "legendas.json")["unique_cues"] == 440
                          and len(captions["frames"]) == 8 and all(f["ok"] for f in captions["frames"].values()))
    audio = read(rc / "movie-resume/report.json")
    checks["opening_audio"] = (not audio["errors"] and set(audio["runs"]) == {"movies_resume", "skip_resume"}
                               and all(r["meta"]["exe_sha256"] == build and all(r["checks"].values())
                                       for r in audio["runs"].values()))
    if not staged:
        checks["installed"] = (list(pc.rglob("*.exe")) == [game] and read(analysis / "pc-link.json") == link
                               and read(analysis / "us-coverage.json")["pc_module"]["sha256"] == build
                               and sha256(pc / "userdata/treino/Praia.ps2st") == sha256(training))
        checks["userdata"] = check_userdata(rc)
        icon = read(rc / "icon/report.json")
        checks["window"] = icon["ok"] and icon["exe"] == build and icon["resource"] == icon["window"]
        profile = (pc / "userdata/remaster.ini").read_text(encoding="utf-8-sig")
        checks["hd_profile"] = ((ROOT / "Remaster HD.lnk").is_file() and "video.scale = 4" in profile
                                and "video.aspect = 16:9" in profile and "video.frame_rate = 60" in profile)

    def shot_test(scene, ticks):
        folder = rc / "detalhes" / scene
        report = read(folder / "report.json")
        runs = report["runs"]
        if not (report["ok"] and report["exe_sha256"] == build
                and set(runs) == {"before", "normal", "hd"}
                and len({v["trace"] for v in runs.values()}) == 1
                and set(map(int, report["changes"])) == set(ticks)):
            return False
        for label, run in runs.items():
            path = folder / label
            log = (path / "game.log").read_bytes()
            if label == "hd" and b"[gl] area resolve: 2048x1792" not in log:
                return False
            poses = re.findall(rb"^\[probe\] @\d+ pos [^\r\n]+", log, re.M)
            if (b"skin shadow detail " + (b"off" if label == "before" else b"on") not in log
                    or f"--stop-at {max(ticks)+2} reached".encode() not in log
                    or run["poses"] != len(poses)
                    or run["trace"] != hashlib.sha256(b"\n".join(poses)).hexdigest()
                    or any((path / "harness" / f"frame_{t:06d}.ppm").stat().st_size != 6220817 for t in ticks)):
                return False
        return any(c["resolution_changes"] > 0 for c in report["changes"].values())

    for scene, (_, ticks) in SHOTS.items():
        checks["image_" + scene] = shot_test(scene, ticks)
    checks["light"] = (all(v["pixels"] > 0 and v["min_delta"] >= 0
                           for v in read(rc / "detalhes/gruta/report.json")["changes"].values())
                       and read(rc / "detalhes/praia/report.json")["changes"]["1388"]["pixels"] == 0)
    checks["light_profile"] = (b"skin shadow detail off" in (rc / "leve/game.log").read_bytes()
                               and b"at 1x = 512x448" in (rc / "leve/game.log").read_bytes())
    checks["models"] = "Skin shadow detail: 54 comparisons passed" in (rc / "modelos.log").read_text()
    area = rc / "area/0"
    hd = rc / "detalhes/praia/hd"
    checks["area_filter"] = (b"[gl] area resolve" not in (area / "game.log").read_bytes()
                             and (area / "video.ini").read_bytes() == (hd / "video.ini").read_bytes()
                             and all(sha256(area / "harness" / f"frame_{t:06d}.ppm")
                                     != sha256(hd / "harness" / f"frame_{t:06d}.ppm")
                                     for t in SHOTS["praia"][1]))
    wall = read(rc / "parede.json")
    checks["wall"] = wall["ok"] and all(wall["checks"].values())
    if not installation_only:
        plan = read(art / "arte/roteiro.json")
        index = read(art / "arte43/review/index.json")
        checks["survey"] = (plan["visual"]["synchronized"] and index["expected"] == index["captured"] == 839
                            and index["paths"] == 123 and index["visits"] == 139
                            and plan["counts"]["scenes"] == 71 and not index["missing"]
                            and plan["frames"] == [f["tick"] for f in index["frames"]]
                            and all((art / f"arte43/review/page-{i:02d}.jpg").is_file() for i in range(1, 54)))
        films = read(art / "filmes/final.json")
        mix = read(art / "filmes/mix.json")
        origin = read(art / "filme/meta.json")
        checks["movie_captures"] = (len(list((art / "filme/harness").glob("frame_*.ppm"))) == 951
                                   and all((art / "filme/harness" / f"frame_{t:06d}.ppm").stat().st_size == 6220817
                                           for t in map(int, (art / "filmes/replay/frames.txt").read_text().split(","))))
        tracks = films["trajectory"]
        flags = films["checks"]
        result["strict_match"] = films["strict_match"]
        result["frame_time_differences"] = tracks["frame_time_differences"]
        checks["survey_trajectory"] = (flags["trajectory"] and flags["frame_time_outside_movies"]
                                       and tracks["trajectory_mismatches"] == 0
                                       and tracks["frame_time_outside_movies_mismatches"] == 0
                                       and tracks["difference_count"] == len(tracks["frame_time_differences"]))
        checks["survey_audio"] = (films["complete"] and flags["sound"] and flags["audio_video_totals"]
                                  and flags["scene_advances"] and flags["audio_length"] and flags["timeline"]
                                  and films["trajectory"]["samples"] == 517021 and len(films["sound"]) == 14
                                  and mix["ok"] and mix["frames"] == 552424 * 800 and len(mix["visits"]) == 140
                                  and mix["exe_sha256"] == films["exe_sha256"] == origin["exe_sha256"])
        result.update(art_review_checked=all(checks[k] for k in ("survey", "movie_captures",
                                                                 "survey_audio", "survey_trajectory")),
                      survey_exe=films["exe_sha256"], studio_mix_frames=mix["frames"])
    result["ok"] = all(checks.values())
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release", type=Path, default=ROOT / "analysis/rc07f")
    parser.add_argument("--staged", action="store_true", help="Test the candidate before installation")
    parser.add_argument("--installation-only", action="store_true", help="Omit the separate route survey")
    args = parser.parse_args()
    report = verify(args.release, args.installation_only, args.staged)
    print(json.dumps(report, indent=2))
    return int(not report["ok"])


if __name__ == "__main__":
    raise SystemExit(main())
