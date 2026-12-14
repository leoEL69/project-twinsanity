"""Audit the RC12 package, isolated menu replays, rendering and card migration."""
import argparse
import hashlib
import json
from pathlib import Path

import campaign_final
from verify_release import BASE, EXE, PRACTICE, ROOT, USERDATA, read, sha256

RC = BASE / "rc12"
HOST = ROOT / "native/platform/nativeee/host"
CARD = Path("memcards-SLUS-20909")


def report(name):
    return read(RC / name / "report.json")


def passed(data):
    return data["ok"] and all(data.get("checks", {}).values())


def migration():
    # Compare cards and INI files against the pre-install manifest. The two
    # stock presets have exactly two replacements. User preferences win.
    old = {Path(r["Path"]).relative_to(USERDATA): r["Hash"].lower()
           for r in read(RC / "preservado/userdata-before.json")}
    expected = {k: v for k, v in old.items() if k.suffix.lower() == ".ini" or
                k.parts[0].lower().startswith("memcards")}
    for p in (Path("remaster.ini"), Path("leve.ini")):
        data = (USERDATA / p).read_bytes()
        if b"video.frame_rate = auto" not in data or b"video.interp = on" not in data:
            return False
        prev = data.replace(b"video.frame_rate = auto", b"video.frame_rate = 60")
        prev = prev.replace(b"video.interp = on", b"video.interp = off")
        if hashlib.sha256(prev).hexdigest() != expected.pop(p):
            return False
    if (RC / "proprio/report.json").is_file():
        marker = CARD / "local-test.slot"
        if (USERDATA / marker).read_bytes() != b"Bank0.bin\n":
            return False
        expected[marker] = sha256(USERDATA / marker)
    current = {p.relative_to(USERDATA) for p in USERDATA.glob("memcards*/**/*") if p.is_file()}
    return (current == {p for p in expected if p.parts[0].lower().startswith("memcards")}
            and CARD / "mc0/BESLES-52568/Bank0.bin" in expected and Path("ps2r.ini") in expected
            and all(sha256(USERDATA / p) == h for p, h in expected.items()))


def controls(build, training, checks):
    intro, axes, orbit = report("campanha-en"), report("freecam"), report("orbit")
    checks["beach"] = (passed(intro) and intro["embedded"] and intro["exe_sha256"] == build
                       and intro["boundaries"] == 2740)
    checks["camera"] = (passed(axes) and axes["same_raw_axes"] and passed(orbit)
                        and axes["meta"]["exe_sha256"] == orbit["exe_sha256"] == build
                        and axes["meta"]["save_sha256"] == orbit["save_sha256"] == training)
    catalog = sha256(HOST / "checkpoint_catalog.h")
    points, routes, mods = report("checkpoints"), report("rotas"), report("mods")
    checks["catalog"] = (passed(points) and points["catalog_sha256"] == catalog
                         and points["points"] == points["loaded"] == 151 and points["rooms"] == 95
                         and points["restarted"] == 8)
    checks["routes"] = (passed(routes) and routes["catalog_sha256"] == catalog
                        and routes["embedded"] and routes["exe_sha256"] == build
                        and routes["chapters"] == 31 and routes["last"] == 27
                        and routes["passed"] == routes["total"] == 41)
    checks["menu"] = (passed(mods) and mods["embedded"] and mods["exe_sha256"] == build
                      and {"locked", "test", "clear", "pause", "cancel", "manual", "reload",
                           "protected", "english"} <= mods["checks"].keys())
    if (RC / "proprio/report.json").is_file():
        local = report("proprio")
        bank = "mc0/BESLES-52568/Bank0.bin"
        checks["local_slot"] = (local["ok"] and local["exe_sha256"] == build
                                and local["before"][bank] == sha256(USERDATA / CARD / bank))
    final = RC / "vitoria/main"
    victory = campaign_final.inspect(final, "main")
    checks["victory"] = (victory["story"][-1][1] == 24 and victory["playing_again"] > victory["credits_start"]
                         and (final / "mc-SLUS-20909/campaign.clear").read_text().strip() == "Twinsanity 24"
                         and "[campaign] final story reached, mods unlocked" in
                         (final / "stderr.log").read_text(encoding="utf8", errors="replace"))


def images(build, checks):
    texture = report("texturas/final")
    font = ROOT / "native/build-pc/language/portuguese/data/ptbr.font"
    sources = (font, HOST / "interface_detail.h", HOST / "texture_detail.h",
               HOST / "texture_remaster.cpp", HOST / "surface_detail.h")
    checks["textures"] = (texture["ok"] and texture["source"] == {p.name: sha256(p) for p in sources}
                          and texture["entries"] == 1524 and texture["pages"] == 63
                          and texture["scales"] == {"16": 131, "8": 514, "2": 879}
                          and texture["cache_peak"] <= 24 * 1024**2)
    pause = report("teste-ui")
    checks["totem"] = (passed(pause) and pause["exe_sha256"] == build
                       and pause["runs"]["antes"]["totem"] == [512, 512]
                       and pause["runs"]["depois"]["totem"] == texture["totem"] == [2048, 2048]
                       and set(pause["frames"]) == {"5340", "5400", "5450"})
    for key, frame in pause["frames"].items():
        checks["totem"] &= not frame["background_changed"] and frame["regions"]["title"]["changed"] > 0
        for mode in ("antes", "depois"):
            image = RC / "teste-ui/pausa-bees" / mode / "harness" / f"frame_{int(key):06}.ppm"
            checks["totem"] &= sha256(image) == frame["images"][mode]
    video = report("cinema/test1")
    checks["movies"] = (video["ok"] and len(video["movies"]) == 22 and video["frames"] == 88
                        and video["sources"]["movie_scaler.h"] == sha256(HOST / "movie_scaler.h")
                        and video["movies"]["H01_A.PSS"]["output"] == [2048, 1152])
    a, b = report("origem"), report("filmes")
    old, new = a["runs"]["movies"], b["runs"]["movies"]
    checks["playback"] = (not a["errors"] and not b["errors"] and new["meta"]["exe_sha256"] == build
                          and new["meta"]["hd_movies"] and new["meta"]["embedded"]
                          and all(new["checks"].values()) and new["checks"]["hd_upload"]
                          and new["checks"]["captions_end"] and old["captions"] == new["captions"]
                          and old["states"] == new["states"] and old["mix"] == new["mix"]
                          and sha256(RC / "origem/movies/mix.f32") == sha256(RC / "filmes/movies/mix.f32")
                          and "[movie] high detail upscale active" in
                          (RC / "filmes/movies/stderr.log").read_text(encoding="utf8", errors="replace"))
    for tick in (3938, 4290, 4630):
        path = f"movies/harness/frame_{tick:06}.ppm"
        checks["playback"] &= sha256(RC / "origem" / path) != sha256(RC / "filmes" / path)
    checks["gallery"] = ((RC / "Comparar RC12.html").is_file() and
                         "OK 10 Pausa / Totem Hokum" in (RC / "interacao-result.html").read_text(encoding="utf8"))


def refresh(build, checks):
    unit = report("hz/isolado2")
    checks["pacing"] = passed(unit) and unit["synthetic"]["vertices_compared"] == 1842300
    # A focus refusal allows a monitor-detection check, never a claim of
    # sustained foreground FPS. Keep raw run status visible in the audit.
    samples = {}
    for name in ("rc12padrao", "rc12jogador", "rc12padraoB", "rc12jogadorB"):
        run = report("hz/" + name)
        fps = run["presentmon"]["displayed"]["fps"]
        checks[name + "_detection"] = (run["exe_sha256"] == build and run["mode"] == ["auto"]
                                      and run["selected"][0] in run["monitors"]
                                      and all(run["checks"][k] for k in ("finished", "active", "audio", "desktop",
                                                                        "field", "displayed", "ceiling", "interpolation"))
                                      and run["pacing"]["event_counts"]["interpolated"] > 0
                                      and abs(run["pacing"]["pictures_per_second"] - 60) < 0.5)
        samples[name] = dict(fps=fps, monitor=run["monitors"], focused=run["checks"]["focused"],
                             target_reached=run["reaches_target"], benchmark_passed=run["ok"])
    return samples


def verify(installation_only=False, staged=False):
    game = RC / "pacote" / EXE.name if staged else EXE
    build = sha256(game)
    link = read(RC / "pc-link.json")
    index = read(RC / "map/summary.json")
    training = sha256(RC / "campanha-en/at2668.ps2st")
    checks = {}
    result = dict(release="rc12", exe=build, installed=not staged, checks=checks, campaign_checked=False)
    checks["package"] = (build == link["sha256"] and game.stat().st_size == link["package"]["bytes"]
                         and link["package"]["icons"] == 8 and link["rust_objects"] == 48
                         and link["game_functions"] == link["rust_definitions"] == index["rust_defined"] == 8772
                         and link["platform_imports"] == index["imports"] == 251 and index["strict_matches"] == 4205
                         and link["package"]["sha1_dvd"] == "4f1a56f633c1b500bf3e39a0df1fdc8f101018ff")
    if not installation_only:
        controls(build, training, checks)
        images(build, checks)
        result["monitor_samples"] = refresh(build, checks)
    if not staged:
        checks["installation"] = (list(EXE.parent.rglob("*.exe")) == [EXE] and read(BASE / "pc-link.json") == link
                                  and read(BASE / "us-coverage.json")["pc_module"]["sha256"] == build
                                  and sha256(PRACTICE) == training)
        checks["userdata"] = migration()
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
