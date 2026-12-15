"""Exercise the native video settings using an isolated profile and the game's own controller menu."""
import argparse
import json
from pathlib import Path
import re

from campaign_start import sha256
from test_control_menu import play

OPEN = [(1300, "start"), (1450, "down"), (1470, "down"), (1495, "x"), (1600, "x")]
SCALE = OPEN + [(1740 + 24*i, "down") for i in range(4)]
CHOOSE = SCALE + [(1890, "left"), (2110, "down"), (2150, "right"), (2300, "right")]
KEYS = [1520, 1720, 1870, 2090, 2260, 2450]


def pause(a):
    # Start in gameplay. Switch faster than the six-at-a-time background
    # uploads, then let the last revision complete and resume the same room.
    commands = [(2710,"start"), (2820,"down"), (2840,"x"), (2960,"x")]
    commands += [(3080+24*i, "down") for i in range(4)]
    commands += [(3200+18*i, "right") for i in range(5)]
    commands += [(3340, "down"), (3370, "right"), (3660, "back"), (3760, "back"), (3870, "start")]
    shots = [2800,2940,3060,3180,3310,3560,3730,3840,4010]
    if a.totem:
        from shutil import copytree
        from test_camera_totem import CARD, hashes
        card = copytree(CARD, a.out/"mc-SLUS-20909")
        before = hashes(card)
        load = [(1291,"start"),(1371,"down"),(1421,"x"),(1821,"down"),(1921,"x"),(3110,"x")]
        commands = load + [(t+520, key) for t, key in commands]
        shots = [t+520 for t in shots]
    selected, labels = play(a, "pause", commands, shots, from_save=a.pause, threaded=True)
    log = (a.out/"pause/game.log").read_text(encoding="latin1")
    queue = re.findall(r"\[te\.texture\.refresh\] revision (\d+), queued (\d+)", log)
    sent = re.findall(r"\[te\.texture\.refresh\] revision (\d+), submitted (\d+)", log)
    checks = dict(
        scale="video.texture_scale = 16x" in selected,
        filter="video.texture_filter = bicubic" in selected,
        labels=any("bicúbico" in s for s in labels) and any("16x" in s for s in labels),
        refresh=len(queue) == 5 and bool(sent) and queue[-1] == sent[-1],
        threaded="render thread on" in log,
        upload="upload failed" not in log and "decode failed" not in log,
        draws=any("dropped 0" in s and "failed 0" in s for s in log.splitlines() if "[te.gfx] summary:" in s)
    )
    if a.totem:
        checks["card"] = before == hashes(card)
        checks["portuguese"] = "opções de vídeo" in labels and "retomar" in labels
    data = dict(ok=all(checks.values()), checks=checks, exe_sha256=sha256(a.exe),
                save_sha256=sha256(a.pause) if a.pause else None, queued=queue, submitted=sent)
    (a.out/"report.json").write_text(json.dumps(data, indent=2))
    print(checks, queue, sent)
    return int(not data["ok"])


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--exe", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--iso", type=Path)
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--pause", type=Path, help="Test rapid changes from this beach state.")
    mode.add_argument("--totem", action="store_true", help="Test rapid changes at the Totem checkpoint.")
    a = ap.parse_args()
    a.exe = a.exe.resolve(strict=True)
    a.out = a.out.resolve()
    if a.iso:
        a.iso = a.iso.resolve(strict=True)
    a.out.mkdir(parents=True)
    for name in ("mc","mods"):
        (a.out/name).mkdir()
    (a.out/"profile.ini").write_text(
        "game.text_language = portuguese\ngame.speech_language = english\nvideo.aspect = 16:9\n"
        "video.scale = 4\nvideo.texture_filter = bilinear\nvideo.frame_rate = 60\nvideo.interp = off\n")
    if a.pause or a.totem:
        return pause(a)
    selected, labels = play(a, "choose", CHOOSE, KEYS)
    print(selected, labels)
    log = (a.out/"choose/game.log").read_text(encoding="latin1")
    preset, again = play(a, "reload", SCALE + [(1930,"down")], [1860,2030])
    print(preset, again)
    boot = (a.out/"reload/game.log").read_text(encoding="latin1")
    fields = dict(re.findall(r"^(video\.\w+)\s*=\s*(\S+)", selected, re.M))
    # Visit all six limits without leaving the menu. Wait long enough
    # between presses to finish the incremental uploads on each revision.
    presses = SCALE + [(1910 + 240*i, "right") for i in range(6)]
    presses += [(3330, "down")] + [(3410 + 70*i, "right") for i in range(5)]
    cycle, choices = play(a, "cycle", presses, [1850, 2100, 2340, 2580, 2820, 3060, 3270, 3740])
    stream = (a.out/"cycle/game.log").read_text(encoding="latin1")
    limits = [int(x) for x in re.findall(r"texture detail: requested (\d+), target \d+x, revision", stream)]
    uploads = {op: re.findall(r"\[te\.texture\.refresh\] revision (\d+), " + op + r" (\d+)", stream)
               for op in ("queued", "submitted")}
    checks = dict(
        cycle=limits == [16, 0, 1, 2, 4, 8, 16] and cycle == selected,
        refresh=uploads["queued"] == uploads["submitted"] and len(uploads["queued"]) == 6
                and all(int(count) > 0 for _, count in uploads["submitted"]),
        filters=all("filtro : " + key in choices
                    for key in ("original", "sem filtro", "bilinear", "bicúbico", "nítido")),
        scale=fields.get("video.texture_scale")=="16x" and fields.get("video.scale")=="4",
        filter=fields.get("video.texture_filter")=="sharp",
        reload=selected==preset and "texture filter sharp, texture scale 16x" in boot,
        menu=all(any(key in line for line in labels) for key in ("texturas", "16x", "filtro", "bicúbico", "nítido")),
        persistent=any("nítido" in line for line in again) and any("16x" in line for line in again),
        changed="texture filter bicubic" in log and "texture filter sharp" in log
    )
    result = dict(ok=all(checks.values()), checks=checks, limits=limits, uploads=uploads, exe_sha256=sha256(a.exe), embedded=not a.iso)
    (a.out/"report.json").write_text(json.dumps(result,indent=2))
    print(checks)
    return int(not result["ok"])


if __name__ == "__main__":
    raise SystemExit(main())
