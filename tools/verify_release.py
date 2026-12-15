"""Read-only checks of the installed PC game and its separate regression records."""
import argparse
import hashlib
import json
from pathlib import Path
import re

from campaign_order import itinerary, ordered
from campaign_proof import verify
from campaign_start import ROOT, sha256

BASE = ROOT / "analysis"
EXE = ROOT / "PC/Crash Twinsanity.exe"
PAD = BASE / "campaign-start/new-game.padlog"
USERDATA = EXE.parent / "userdata"
PRACTICE = USERDATA / "treino/Praia.ps2st"
LIVE = ("finalA", "finalB", "finalC", "final120", "final4", "final2", "finalIntro")
REMASTER = ("rc06", "rc06b")


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def check_userdata(rc):
    """Check existing configurations and the complete set of memory card files."""
    expected = {}
    for entry in read(rc / "userdata-before.json"):
        path = Path(entry["Path"]).resolve().relative_to(USERDATA.resolve())
        if path in expected:
            return False
        expected[path] = entry["Hash"].lower()

    def card(path):
        return any(part.lower().startswith("memcards") for part in path.parts[:-1])

    configs = {p for p in expected if p.suffix.lower() == ".ini"}
    cards = {p for p in expected if card(p)}
    current = {p.relative_to(USERDATA) for p in USERDATA.rglob("*") if p.is_file()}
    return (Path("ps2r.ini") in configs and Path("treino/ps2r.ini") in configs
            and any(p.suffix.lower() == ".bin" for p in cards)
            and cards == {p for p in current if card(p)} and configs <= current
            and all(sha256(USERDATA / p) == expected[p] for p in cards | configs))


def check_live(folder, game_hash, practice_hash):
    # Match bench_live.py's exact command. Reject an external disc, headless
    # rendering, disabled audio, and the use of real player cards or mods.
    from bench_live import live_checks

    r = read(folder / "report.json")
    if r.get("status") != "finished":
        raise ValueError(f"Benchmark status {r.get('status')!r}")
    intro = folder.name == "finalIntro"
    remaster = folder.parent.name in REMASTER
    config = ("leve.ini" if folder.name == "final2" else "bilingue.ini") if remaster else "ps2r.ini"
    begin = 0 if intro else 2668
    stop = begin + r["frames"]
    command = [str(EXE), "--config", "test.ini", "--mc-dir", "mc", "--mods-dir", "mods",
               "--trace-state", "--trace-player", "30", "--disc-speed", "device", "--stop-at", str(stop)]
    if not intro:
        command += ["--load-state", str(PRACTICE)]
    command += ["--play-pad", "test.padlog"]
    source = folder.parent / "start-pt.padlog" if intro else PAD
    log = (folder / "game.log").read_text(encoding="utf-8", errors="replace")
    measured = live_checks(log, r["windows"])
    checks = {
        "run": r["exit"] == 0 and r["complete"] and r["valid"] and r["frames"] > 0
               and r["begin"] == begin and f"--stop-at {stop} reached" in log
               and f"clock: {stop} boundaries" in log and "(play 60 Hz)" in log,
        "embedded": r["exe_sha256"] == game_hash and r["command"] == command
                    and f"disc overlay over {EXE}: layers region:SLUS-20909" in log,
        "config": r["source_config_sha256"] == sha256(USERDATA / config)
                  and r["config_sha256"] == sha256(folder / "test.ini")
                  and r["config"] == (folder / "test.ini").read_text(encoding="utf8"),
        "pad": r["source_pad_sha256"] == sha256(source)
               and r["pad_sha256"] == sha256(folder / "test.padlog"),
        "window": measured["visible_samples"] > 0 and all(
            width > 128 and height > 0 for _, windows in r["windows"] for width, height, _ in windows),
        "audio": measured["audio_active"] and measured["audio"]["ticks"] == stop,
        "video": measured["video_active"],
        "counters": all(r[k] == v for k, v in measured.items()),
    }
    if remaster:
        from bench_live import presentmon
        times = presentmon(folder / "present.csv", 1000/r["rate"], r["warmup"], .3)
        checks["display"] = (r["display_measured"] and times.get("displayed") is not None
                             and all(r[k] == v for k, v in times.items()))
        checks["portuguese"] = "-> text portuguese by " in log and "; speech english by " in log
    if intro:
        checks["state"] = r["state_sha256"] is None and "savestate: loaded " not in log
        movies = re.findall(r"movie: .*?([A-Z0-9_]+)\.PSS;1 opened:", log)
        checks["opening"] = ("-> text portuguese by " in log and "; speech english by " in log
                             and movies == ["VIVENDI", "TTIDENT", "H01_A"] and stop == 4870
                             and ": NewGame (10) <- MainMenu (8)" in log
                             and "[movie] present " in log.split("H01_A.PSS;1 opened:")[-1])
        if remaster:
            checks["subtitles"] = "[caption] 3600 ms " in log and "[caption] 6800 ms off" in log
    else:
        checks["state"] = (r["state_sha256"] == practice_hash and log.count("savestate: loaded ") == 1
                           and f"savestate: loaded {PRACTICE} (boundary {begin}," in log
                           and r"gstate 12 chunk levels\earth\hub\beach" in log)
        cores = {"final4": 4, "final2": 2}.get(folder.name, 0)
        rate = {"final120": 120, "final4": 120, "final2": 60}.get(folder.name, 180)
        checks["profile"] = (stop == 3808 and len(set(r["cpu"] or [])) == cores and r["rate"] == rate
                             and re.search(rf"presenter: frame rate {rate}\b", log) is not None)
    return dict(ok=all(checks.values()), failed=[k for k, v in checks.items() if not v],
                begin=begin, stop=stop, focus_ratio=measured["focus_ratio"],
                visible_samples=measured["visible_samples"], audio=measured["audio_active"],
                video=measured["video_active"], display_measured=r["display_measured"])


def check_live_audio(rc, game_hash):
    """Check device counters in the nine live captures, separate from SDL dummy tests."""
    from bench_live import live_checks
    for name in ("finalA", "final120", "final4", "final2", "finalIntro",
                 "slideRefI", "slideNewI", "throne-fight", "throne-live"):
        folder = rc / name
        run = read(folder / "report.json")
        log = (folder / "game.log").read_text(encoding="utf8", errors="replace")
        actual = live_checks(log, run["windows"])
        if not (run["exe_sha256"] == game_hash and actual["audio_active"] and actual["video_active"]
                and actual["focus_ratio"] == 1 and actual["audio"] == run["audio"]
                and all(actual["audio"][key] == 0 for key in ("dropped", "overruns", "underruns"))):
            return False
    return True


def check_slide(rc, game_hash, summary):
    """Replay the measurements from the raw display and vertex traces."""
    from bench_live import live_checks, presentmon
    from check_vertex_trace import analyze

    seed = rc / "slideSeed"
    state = seed / "at187580.ps2st"
    source = seed / "mc-SLUS-20909/mc0/BESLES-52568"
    card = {f.name: sha256(f) for f in source.iterdir() if f.is_file()}
    if len(card) != 7:
        return False
    inputs = []
    for name, mode in (("slideRefI", "legacy"), ("slideNewI", "reuse")):
        folder = rc / name
        report = read(folder / "report.json")
        log = (folder / "game.log").read_text(encoding="utf-8", errors="replace")
        live = live_checks(log, report["windows"])
        timing = analyze(folder, warmup=2, endtrim=.3, top=0)
        display = presentmon(folder / "present.csv", 1000/120, 2, .3)
        env = dict(report["env"])
        selected = env.pop("TE_VERTEX_RING", "reuse")
        command = [str(EXE), "--config", "test.ini", "--mc-dir", "mc", "--mods-dir", "mods",
                   "--trace-state", "--trace-player", "30", "--disc-speed", "device",
                   "--stop-at", "188720", "--load-state", str(state), "--play-pad", "test.padlog"]
        if not (report["valid"] and report["exit"] == 0 and report["complete"]
                and report["command"] == command and report["cpu"] is None
                and report["test_card"] == card and report["exe_sha256"] == game_hash
                and report["state_sha256"] == sha256(state) and report["source_pad_sha256"] == sha256(PAD)
                and report["pad_sha256"] == sha256(folder / "test.padlog")
                and report["config_sha256"] == sha256(folder / "test.ini")
                and "presenter: frame rate 120 " in log and "(play 60 Hz)" in log
                and r"gstate 12 chunk levels\ice\slipslide" in log and "-> text portuguese by " in log
                and live["audio_active"] and live["video_active"] and live["audio"]["ticks"] == 188720
                and report["display_measured"] and display.get("displayed")
                and all(report[k] == v for k, v in display.items())
                and env.get("TE_VERTEX_TRACE") == "1" and selected == mode
                and timing["matching"] == "full" and set(timing["modes"]) == {mode}
                and not timing["malformed_trace"] and not timing["malformed_pacing"]):
            return False
        inputs.append((report["config_sha256"], report["pad_sha256"], env))
        stats = timing["selection"]
        summary[mode] = dict(displayed=display["displayed"], focus_ratio=live["focus_ratio"],
                             slow_windows=stats["slow_windows"], with_switch=stats["slow_with_event"],
                             first_upload_ms=stats["matched_events_ms"]["first_upload"])
    return inputs[0] == inputs[1]


def check_sharp(rc, game_hash):
    report = read(rc / "sharp-pt/report.json")
    meta, runs = report["capture"], report["runs"]
    off, on = runs["off"], runs["on"]
    # The isolated RC06 package was rendered before installation. Its entire
    # file (including the embedded disc) must match the installed executable.
    allowed = {EXE}
    if rc.name in REMASTER:
        allowed.add(rc / "pacote" / EXE.name)
    if not (report["ok"] and report["resolution"] == [1920, 1080]
            and meta["exe_sha256"] == game_hash and Path(meta["command"][0]) in allowed
            and meta["text_language"] == "portuguese"
            and not off["sharp_log"] and on["sharp_log"]
            and all(off[k] == on[k] for k in ("states", "beach_probe", "settings", "padlog"))):
        return False
    for name, tick, state in (("menu", 1388, "MainMenu"), ("beach", 2668, "Playing")):
        scene = report["scenes"][name]
        actual = next((label for t, label in reversed(on["states"]) if t <= tick), None)
        if not (actual == state and scene["boundary"] == tick and scene["changed_pixels"] > 0
                and scene["off"]["rgb_sha256"] != scene["on"]["rgb_sha256"]
                and all(scene[m]["gradient_rms"] > 0 for m in ("off", "on"))):
            return False
    return True


def check_languages(rc, game_hash):
    """Validate both changes through Options, then the persisted setting on restart."""
    runs = read(rc / "languages/report.json")
    expected = (("en-pt", "english", "portuguese"), ("pt-en", "portuguese", "english"),
                ("en-reopen", "english", "english"))
    labels = {
        "english": ("new game", "game options", "text language : en"),
        "portuguese": ("novo jogo", "op\u00e7\u00f5es de jogo", "idioma do texto : pt-br"),
    }
    if len(runs) != len(expected):
        return False
    for run, (name, before, after) in zip(runs, expected):
        changed = before != after
        if not (run["run"] == name and run["exe_sha256"] == game_hash
                and run["text_before"] == before and run["text_after"] == after
                and run["speech"] == "english" and run["writes"] == ([after] if changed else [])
                and run["states"][-2:] == ["Title", "MainMenu"] and "NewGame" not in run["states"]):
            return False
        pages = [(1420, before, 0)]
        if changed:
            pages += [(1580, before, 1), (1820, before, 2), (1940, after, 2), (2060, after, 1)]
            if rc.name in REMASTER:
                from test_languages import SCREENS
                for tick, key in ((2260, "video"), (2560, "video-scroll"), (2860, "mods")):
                    shot = run["screens"][len(pages)]
                    if abs(shot["boundary"] - tick) > 24 or not set(SCREENS[after][key]) <= set(shot["labels"]):
                        return False
                    pages.append((tick, after, None))
                pages.append((3150, after, 0))
            else:
                pages.append((2180, after, 0))
        if len(run["screens"]) != len(pages):
            return False
        for shot, (tick, language, page) in zip(run["screens"], pages):
            if abs(shot["boundary"] - tick) > 24 or (page is not None and labels[language][page] not in shot["labels"]):
                return False
            if page == 2 and language == "portuguese" and not {"00E7", "00E3", "00F5"} <= set(shot["accents"]):
                return False
    return True


def check_remaster_movies(rc, game_hash):
    frames = read(rc / "caption-frames/report.json")
    repeated = read(rc / "movie-reset/report.json")
    restore = read(rc / "movie-resume/report.json")
    if rc.name == "rc06b" and not all(
            run["meta"]["embedded"] and run["meta"]["exe_sha256"] == game_hash
            for run in restore["runs"].values()):
        return False
    runs = repeated["runs"]
    required = {"one_hold", "rendered", "movie_closed", "music_returns", "stop_caption", "beach", "complete"}
    return (frames["ok"] and frames["exe_sha256"] == game_hash and len(frames["frames"]) == 8
            and all(f["ok"] for f in frames["frames"].values()) and frames["frames"]["duas-linhas"]["box"]
            and repeated["ok"] and repeated["embedded"] and repeated["exe_sha256"] == game_hash
            and repeated["repeat"] == len(runs) >= 12 and repeated["resets"] == sum(len(r["waits"]) for r in runs) > 0
            and len({r["pad_sha256"] for r in runs}) == 1
            and all(r["ok"] and required <= r["checks"].keys() and all(r["checks"].values())
                    and r["log_sha256"] == sha256(rc / f"movie-reset/run-{i:02d}/skip/stderr.log")
                    for i, r in enumerate(runs, 1))
            and not restore["errors"] and set(restore["runs"]) == {"movies_resume", "skip_resume"}
            and all(r["checks"]["jump_after_resume"] and all(r["checks"].values())
                    for r in restore["runs"].values()))


def check_cards(rc, game_hash):
    slots = []
    for name, language in (("en", "english"), ("pt", "portuguese")):
        r = read(rc / f"save-{name}/save-reload.json")
        before, saved, loaded = r["bank0_sha256"]
        if not (r["ok"] and r["exe_sha256"] == game_hash and r["embedded"] and r["text_language"] == language
                and r["checks"]["ice_checkpoint"] and r["checks"]["no_state_on_load"] and all(r["checks"].values())
                and before != saved == loaded and r["save"]["last"].endswith("lives 15")):
            return False
        slots.append(saved)
    return slots[0] == slots[1]


def check_precision(rc, game_hash, practice_hash):
    orbit = read(rc / "orbit/report.json")
    required = {"stationary", "same_input", "no_drift", "fine", "up_right", "down_left", "full_travel"}
    if rc.name == "rc06b":
        required.update(("same_executable", "same_save"))
        if not (orbit["embedded"] and orbit["exe_sha256"] == game_hash
                and orbit["save_sha256"] == practice_hash == sha256(rc / "campanha-en/at2668.ps2st")):
            return False
    return orbit["ok"] and required <= orbit["checks"].keys() and all(orbit["checks"].values())


def check_save_visual(rc, game_hash):
    """Recheck title bounds in the actual captures and compare cold-load images."""
    from test_save_visual import LOAD, SAVE, fits, title_bounds
    saved = read(rc / "save-pt/save-reload.json")["bank0_sha256"][1]
    images, originals = set(), set()
    for name in ("antigo", "novo", "caca"):
        folder = rc / "save-visual" / name
        report = read(folder / "report.json")
        originals.add(report["original_bank"])
        if not (report["exe_sha256"] == game_hash and report["ok"] and all(report["checks"].values())
                and report["checks"]["original_unchanged"] and report["checks"]["slot_preserved"]
                and report["load"]["bank_before"] == report["load"]["bank_after"] == saved
                and report["load"]["checks"]["cold_load"] and report["load"]["checks"]["full_title"]):
            return False
        if name == "antigo":
            if report["original_bank"] != saved or "save" in report:
                return False
        elif not (report["save"]["bank_before"] == report["original_bank"]
                  and report["save"]["bank_after"] == saved):
            return False
        for action, ticks, frames in (("load", (1800, 1910), LOAD), ("save", (116440, 116564), SAVE)):
            if action == "save" and name == "antigo":
                continue
            run = report[action]
            captures = folder / ("card" + action) / "harness"
            if not (run["checks"]["title_fit"] and all(run["checks"].values()) and run["frames"] == list(frames)):
                return False
            for tick in ticks:
                box = title_bounds(captures / f"frame_{tick:06d}.ppm")
                if not fits(box) or box != run["title_boxes"][str(tick)]:
                    return False
            if action == "load":
                images.add(tuple(sha256(captures / f"frame_{tick:06d}.ppm") for tick in frames))
    return len(images) == 1 and len(originals) == 3


def check_final_room(rc, game_hash):
    from campaign_final import inspect, OUT, SAVES
    root = OUT / rc.name
    summary = read(root / "summary.json")
    if summary["sha256"] != game_hash or summary["iso"] is not None:
        return False
    for mode in ("main", *SAVES):
        actual = inspect(root / mode, mode)
        if json.loads(json.dumps(actual)) != summary["tests"][mode]:
            return False
    return True


def check_live_final(rc, game_hash, summary):
    """Do not mix the 30 Hz movie cadence into the combat measurement."""
    from bench_live import live_checks, presentmon
    seed = BASE / "campaign-final" / rc.name / "main"
    state = seed / "s16861.ps2st"

    def probes(log):
        return {int(m[1]): m[0] for m in re.finditer(r"^\[probe\] @(\d+) pos .*$", log, re.M)}

    reference = probes((seed / "stderr.log").read_text(encoding="utf8", errors="replace"))
    for name, stop in (("throne-fight", 17317), ("throne-live", 18051)):
        folder = rc / name
        r = read(folder / "report.json")
        log = (folder / "game.log").read_text(encoding="utf8", errors="replace")
        live = live_checks(log, r["windows"])
        timing = presentmon(folder / "present.csv", 1000/180, 2, .3)
        observed = probes(log)
        if not (r["valid"] and r["exit"] == 0 and r["complete"] and r["exe_sha256"] == game_hash
                and r["command"][0] == str(EXE) and "--iso" not in r["command"]
                and r["begin"] == 16861 and r["begin"] + r["frames"] == stop
                and r["state_sha256"] == sha256(state) and r["source_pad_sha256"] == sha256(seed / "final.padlog")
                and r["pad_sha256"] == sha256(folder / "test.padlog") and r["config_sha256"] == sha256(folder / "test.ini")
                and live["video_active"] and live["audio_active"] and live["audio"]["ticks"] == stop
                and r["display_measured"] and timing.get("displayed") and r["displayed"] == timing["displayed"]
                and live["visible_samples"] > 0 and "(play 60 Hz)" in log and "Restarting (" not in log
                and list(observed) == list(range(16862, stop + 1, 30))
                and all(row == reference.get(b) and row.endswith("lives 5") for b, row in observed.items())):
            return False
        if name == "throne-fight":
            if "Movie (14)" in log or "Watching (13)" in log:
                return False
            summary["combat"] = timing["displayed"]
        elif not ("boundary 17318: Watching (13) <- Playing" in log
                  and "boundary 17931: Movie (14) <- Watching" in log):
            return False
        summary[name] = dict(matching_samples=len(observed), end=stop)
    return True


def check_artwork(rc, game_hash):
    r = read(rc / "arte/report.json")
    runs = r["runs"]
    scenes = r["images"]
    return (r["ok"] and r["exe_sha256"] == game_hash and r["pad_sha256"] == sha256(PAD)
            and set(runs) == {"base", "textures", "auto"} and runs["base"]["reconstructions"] == 0
            and runs["textures"]["reconstructions"] == runs["auto"]["reconstructions"] > 0
            and len({(t["poses"], t["trace"], t["states"]) for t in runs.values()}) == 1
            and set(scenes) == {"menu", "praia", "corrida", "trilha", "retomada", "ilha"}
            and all(s["textures"]["changed_pixels"] > 0 and
                    (s["lighting"]["changed_pixels"] > 0) == (k != "menu") for k, s in scenes.items()))


def check_high_seas(rc, game_hash):
    r = read(rc / "high-seas/suite/report.json")
    required = {f"{lang}/{route}" for lang in ("en", "pt", "same")
                for route in ("neutral", "stall", "one-tick", "pass", "card")}
    required.update(("en/card-write-read", "pt/card-write-read"))
    return (r["exe_sha256"] == game_hash and r["ok"] and required <= r["checks"].keys()
            and all(r["checks"].values()) and all(
                r["languages"][lang]["state_sha256"] == sha256(rc / f"campanha-{lang}/at187580.ps2st")
                for lang in ("en", "pt")))


def control_digest(folder):
    """Compare every controller sample, ignoring comments and language headers."""
    digest = hashlib.sha256()
    with (folder / "campaign.padlog").open("rb") as stream:
        for line in stream:
            sample = line.partition(b"#")[0].split()
            if sample:
                digest.update(b" ".join(sample) + b"\n")
    return digest.hexdigest()


def campaign_language(folder, meta, language):
    # Verify selection in the game log as well as the recording and runner.
    with (folder / "stderr.log").open("rb") as stream:
        initial = stream.read(100000).decode("utf8", errors="replace")
    with (folder / "campaign.padlog").open("r", encoding="ascii") as stream:
        header = [stream.readline().strip() for _ in range(3)]
    if language == "english":
        return (header[1] == "# language-bank=0" and "-> text english by raw slot 0:" in initial
                and "; speech english by raw slot 0:" in initial) or (
                    header[1:] == ["# text-language=english", "# speech-language=english"]
                    and "-> text english by name:" in initial and "; speech english by name:" in initial)
    return (meta["text_language"] == "portuguese" and meta["checks"]["language"]
            and "--text-language portuguese --speech-language english" in meta["mode_detail"]
            and header[1:] == ["# text-language=portuguese", "# speech-language=english"]
            and "requested text 'portuguese' speech 'english' -> text portuguese by name:" in initial
            and "; speech english by name:" in initial and "row 'portuguese'" in initial
            and "text: the language's own font read" in initial)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release", choices=("rc04", "rc05", *REMASTER, "rc07f", "rc08f", "rc09", "rc10", "rc11", "rc12", "rc13", "rc14", "rc15", "rc16", "rc17", "rc18", "rc19", "rc20", "rc21", "rc22", "rc23", "rc24"), default="rc24")
    parser.add_argument("--campaign", type=Path, help="Override the English campaign or single replay (RC04)")
    parser.add_argument("--installation-only", action="store_true",
                        help="Skip the long replays and do not assert story completion.")
    args = parser.parse_args()
    rc = BASE / args.release
    if args.release in ("rc12", "rc13", "rc14", "rc15", "rc16", "rc17", "rc18", "rc19", "rc20", "rc21", "rc22", "rc23", "rc24"):
        if args.campaign:
            parser.error("Use campaign_proof.py for an independent campaign replay.")
        if args.release in ("rc18", "rc19", "rc20", "rc21", "rc22", "rc23", "rc24"):
            from functools import partial
            from verify_rc18 import verify as verify_desktop
            verify_package = partial(verify_desktop, release=args.release)
        elif args.release == "rc17":
            from verify_rc17 import verify as verify_package
        elif args.release == "rc16":
            from verify_rc16 import verify as verify_package
        elif args.release == "rc15":
            from verify_rc15 import verify as verify_package
        elif args.release == "rc14":
            from verify_rc14 import verify as verify_package
        elif args.release == "rc13":
            from verify_rc13 import verify as verify_package
        else:
            from verify_rc12 import verify as verify_package
        audit = verify_package(installation_only=args.installation_only)
        print(json.dumps(audit, indent=2))
        return int(not audit["ok"])
    if args.release in ("rc07f", "rc08f", "rc09", "rc10", "rc11"):
        if args.campaign:
            parser.error("--campaign applies to the earlier campaign audit. Use campaign_proof.py for a custom pad run.")
        if args.release in ("rc09", "rc10", "rc11"):
            from verify_rc09 import verify as verify_art
        elif args.release == "rc08f":
            from verify_rc08 import verify as verify_art
        else:
            from verify_remaster import verify as verify_art
        audit = verify_art(rc, args.installation_only)
        print(json.dumps(audit, indent=2))
        return int(not audit["ok"])
    link = read(BASE / "pc-link.json")
    coverage = read(BASE / "us-coverage.json")
    game_hash = sha256(EXE)
    practice_hash = sha256(PRACTICE)
    tests = {
        "single_exe": list(EXE.parent.rglob("*.exe")) == [EXE],
        "package": link == read(rc / "pc-link.json") and game_hash == link["sha256"]
                   and EXE.stat().st_size == link["package"]["bytes"],
        "rust_module": link["game_functions"] == link["rust_definitions"]
                    == coverage["pc_module"]["rust"] == (8746 if args.release in REMASTER else 8733)
                    and link["rust_objects"] == 48,
        "static_analysis": coverage["ee"]["functions"] == coverage["ida"]["direct"] == 8692
                    and coverage["iop"]["functions"] == 2379 and coverage["ida"]["comments"] == 4205,
        "icon": link["package"]["icons"] == 8,
    }
    result = dict(release=args.release, exe=game_hash, checks=tests, campaign_checked=False)

    def check(name, action):
        # Do not report a partial release as passing while captures are pending.
        try:
            tests[name] = bool(action())
        except (OSError, ValueError, KeyError, IndexError, TypeError, ImportError) as exc:
            tests[name] = False
            reason = exc.strerror if isinstance(exc, OSError) else str(exc)
            result.setdefault("errors", {})[name] = reason or type(exc).__name__

    def check_icons():
        icons = read(rc / "icon/report.json")
        return (icons["ok"] and icons["exe"] == game_hash and icons["exit"] == 0
                and set(icons["resource"]) == {"small", "large"} and icons["window"] == icons["resource"])

    def check_camera():
        camera = read(rc / "freecam/report.json")
        tests["practice"] = practice_hash == camera["meta"]["save_sha256"]
        return (camera["ok"] and camera["meta"]["exe_sha256"] == game_hash
                and camera["runs"]["default"]["ok"]
                and (args.release == "rc04" or camera["meta"]["profile"] == "default"))

    def check_screen():
        screen = read(rc / "screen/report-correct.json")
        tests["practice"] = tests.get("practice", False) and practice_hash == screen["meta"]["save_sha256"]
        keys = ("geometry_checks", "run_checks", "expected_checks")
        result["screen"] = {k: len(screen[k]) for k in keys}
        return (screen["matches_expectation"] and screen["meta"]["exe_sha256"] == game_hash
                and (args.release == "rc04" or (screen["profile"] == "correct" and screen["meta"]["movie"]))
                and screen["captures_ok"] and all(screen[k] and all(screen[k].values()) for k in keys))

    check("window_icons", check_icons)
    check("camera", check_camera)
    check("screen", check_screen)
    if args.release == "rc04":
        code_hash = sha256(ROOT / "native/build-pc/TwinsanityRust.exe")
        graphics = read(rc / "visual/report.json")
        ship = read(rc / "softlock/result.json")
        boot = read(BASE / "package-04/portable-test/report.json")
        tests["standalone"] = all(all(boot[k].values()) for k in ("beach", "boot"))
        tests["graphics"] = (graphics["exe"] == code_hash and len(graphics["runs"]) == 4
                             and all(r["exit"] == 0 and all(r["checks"].values()) for r in graphics["runs"].values()))
        tests["high_seas"] = (ship["ok"] and ship["build"]["sha256"] == code_hash
                              and all(ship[k]["ok"] and ship[k]["playing"] for k in ("stall", "one-tick", "pass")))
    else:
        tests["coverage_hash"] = coverage["pc_module"]["sha256"] == game_hash
        check("userdata", lambda: check_userdata(rc))
        check("sharp_pt", lambda: check_sharp(rc, game_hash))
        check("languages", lambda: check_languages(rc, game_hash))
        result["slide"] = {}
        check("slide_comparison", lambda: check_slide(rc, game_hash, result["slide"]))
        result["live"] = {}

        def live(name):
            row = check_live(rc / name, game_hash, practice_hash)
            result["live"][name] = row
            return row["ok"]

        if args.release in REMASTER:
            check("movie_skip_and_captions", lambda: check_remaster_movies(rc, game_hash))
            check("save_and_reload", lambda: check_cards(rc, game_hash))
            check("final_room", lambda: check_final_room(rc, game_hash))
            result["throne"] = {}
            check("final_live", lambda: check_live_final(rc, game_hash, result["throne"]))
            check("precision", lambda: check_precision(rc, game_hash, practice_hash))
            if args.release == "rc06b":
                check("save_visual", lambda: check_save_visual(rc, game_hash))
                check("live_audio", lambda: check_live_audio(rc, game_hash))
            check("artwork", lambda: check_artwork(rc, game_hash))
            check("high_seas", lambda: check_high_seas(rc, game_hash))
        for name in (("finalA", "final120", "final4", "final2", "finalIntro") if args.release in REMASTER else LIVE):
            check(name, lambda name=name: live(name))

    traces = {}

    def campaign(folder, language):
        meta = read(folder / "report.json")
        trace = verify(folder, 518300, "return", PAD)
        path = ordered(trace["chunks"], itinerary())
        valid = (meta["ok"] and meta["embedded"] and meta["exe_sha256"] == game_hash
                 and meta["source_sha256"] == sha256(PAD) and trace["ok"]
                 and trace["player_blocks_sha256"] == meta["player_blocks_sha256"]
                 and trace["milestones"] == meta["milestones"] and not path["missing"])
        # The short names in the historical itinerary repeat across both dimensions.
        locations = [name for _, name in trace["chunks"] if name.startswith("levels\\")]
        portal = [r"levels\ice\hub\psycho", r"levels\altearth\lab\psycho",
                  r"levels\altearth\lab\ptexit", r"levels\altearth\lab\labext"]
        suffix = "_pt" if language == "portuguese" else ""
        if args.release in REMASTER:
            tests["continuous" + suffix] = (trace["probe_range"] == [1280, 518300]
                                             and trace["discontinuities"] == 0 and trace["samples"] == 517021)
        tests["portal" + suffix] = any(locations[i:i+len(portal)] == portal for i in range(len(locations)))
        details = dict(milestones=trace["milestones"], full_paths=len(set(locations)),
                       observed_transitions=len(locations) - 1, transitions=len(path["visited"]) - 1,
                       areas=len(set(itinerary())), samples=trace["samples"], lives=trace["lives"][-1][1],
                       loss=not trace["survival"]["no_loss"], loads=trace["state_loads"])
        if args.release != "rc04":
            tests["language" + suffix] = campaign_language(folder, meta, language)
            valid = valid and trace["pad_sha256"] == meta["pad_sha256"] and trace["inputs"] == meta["inputs"]
            details.update(inputs=trace["inputs"], controls_sha256=control_digest(folder),
                           movement_blocks=len(trace["player_blocks_sha256"]))
        if not valid:
            details["campaign_failure"] = dict(
                first_death=trace["first_death"], restarts=len(trace["restarts"]),
                failed=[k for k, passed in trace["checks"].items() if not passed],
                last_chunk=locations[-1] if locations else None)
        if suffix:
            result["campaign_pt"] = details
        else:
            result.update(details)
        traces[language] = trace
        return valid

    if not args.installation_only:
        primary = "campaign" if args.release == "rc04" else "campanha-en"
        folder = (args.campaign or rc / primary).resolve()
        check("campaign", lambda: campaign(folder, "english"))
        if args.release != "rc04":
            check("campaign_pt", lambda: campaign(rc / "campanha-pt", "portuguese"))
            paired = len(traces) == 2
            tests["same_controls"] = paired and result["controls_sha256"] == result["campaign_pt"]["controls_sha256"]
            tests["same_movement"] = paired and all(
                traces["english"][key] == traces["portuguese"][key]
                for key in ("player_blocks_sha256", "samples", "chunks", "milestones"))
            result["campaign_checked"] = paired
        else:
            result["campaign_checked"] = "english" in traces
    result["ok"] = all(tests.values())
    print(json.dumps(result, indent=2))
    return int(not result["ok"])


if __name__ == "__main__":
    raise SystemExit(main())
