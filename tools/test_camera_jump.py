"""Compara o movimento vertical da câmera em saltos simples e duplos na praia."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
from PIL import Image, ImageDraw
from campaign_start import controls, sha256
from test_camera import settings, START
from test_camera_bees import fields
from test_remaster_stages import PROBE, require


FIRST, LAST = 2700, 3040
JUMPS = [2730, 2820, 2836, 2940, 2958]


def play(out, exe, iso):
    out.mkdir(parents=True, exist_ok=False)
    for d in ["mc", "mods", "harness"]:
        (out / d).mkdir()
    pad = {t: line for t, line in controls().items() if t < START}
    for tick in JUMPS:
        pad[tick] = "4000 128 128 128 128"
        pad[tick+7] = "0000 128 128 128 128"
    script = "# twinsanityevolved padlog v1\n# language-bank=0\n"
    (out / "jump.padlog").write_text(script+"".join(f"{t} {pad[t]}\n" for t in sorted(pad)), encoding="ascii")
    (out / "settings.ini").write_text(settings("direct")+"video.aspect = 16:9\n", encoding="ascii")
    env = {k:v for k,v in os.environ.items() if not k.upper().startswith("TE_")}
    env.update(TE_GFX_HEADLESS="1", TE_CAMERA_TRACE="1", TE_CAMERA_REMASTER="1", SDL_AUDIODRIVER="dummy",
               TE_HARNESS_SAVE="1", TE_HARNESS_KEYS=",".join(map(str, range(2816,2900,4))))
    args = [str(exe.resolve(strict=True)), "--config", "settings.ini", "--mc-dir", "mc", "--mods-dir", "mods",
            "--deterministic", "--no-kbm", "--no-sdl-input", "--no-audio", "--skip-movies",
            "--trace-state", "--trace-player", "1", "--harness-out", "harness", "--play-pad", "jump.padlog",
            "--stop-at", str(LAST+1)]
    if iso:
        args.extend(["--iso", str(iso.resolve(strict=True))])
    with (out / "game.log").open("wb") as log:
        subprocess.run(args, cwd=out, env=env, stdout=log, stderr=subprocess.STDOUT,
                       creationflags=subprocess.CREATE_NO_WINDOW, check=True, timeout=180)


def angle(draw, framing):
    # The projection moves its principal point by 0.86 times the vertical
    # offset. The optical axis alone misses the rapid shifts in the RC13.
    if framing:
        require(draw["frame"] == framing["frame"], "Quadro da lente inconsistente")
        tilt = math.atan2(*framing["pitch"])
        offset = framing["offset"][1]
    else:
        # RC13 logged the horizontal axes and the points rounded to 0.01.
        # This route has no bank, no lateral motion and looks down throughout.
        ax, az = draw["view"]
        horizontal = math.hypot(ax, az)
        tilt = -math.acos(min(1., horizontal))
        x, y, z = (a-b for a,b in zip(draw["eye"], draw["new"]))
        ahead = (ax*x+az*z)/horizontal
        depth = ahead*horizontal+y*math.sin(tilt)
        require(6 < depth < 13, "Referência fora da faixa da praia")
        height = (y*horizontal-ahead*math.sin(tilt))/depth
        fade = min(1., (13-depth)/5.5)
        offset = height*fade*fade*(3-2*fade)*max(0., min(1., (abs(height)-0.095)*10))
    return math.degrees(tilt + math.atan(0.86*offset))


def inspect(folder):
    log = (folder / "game.log").read_text(encoding="latin1")
    require("--stop-at: exit 0" in log and "site; 0 traps)" in log, "Execução incompleta")
    draw = framing = None
    ticks, heights, probes = {}, [], hashlib.sha256()
    recorded = 0
    for line in log.splitlines():
        if line.startswith("[camera.draw]"):
            draw = fields(line)
        if line.startswith("[camera.framing]"):
            framing = fields(line)
        probe = PROBE.match(line)
        if not probe:
            continue
        tick = int(probe[1])
        if FIRST <= tick <= LAST:
            require(draw and not draw["recovered"] and probe[6] == r"levels\earth\hub\beach"
                    and probe[3] == "0" and probe[5] == "12", f"Cena inesperada em {tick}")
            probes.update(line.encode("ascii"))
            ticks[tick] = angle(draw, framing)
            heights.append(draw["eye"][1])
            recorded += int(bool(framing))
        draw = framing = None
    require(len(ticks) == LAST-FIRST+1 and recorded in (0, len(ticks)), "Traço incompleto")
    require(max(heights)-min(heights) > 3.5, "Salto duplo ausente")
    speed = {t: ticks[t]-ticks[t-1] for t in range(FIRST+1, LAST+1)}
    accel = {t: speed[t]-speed[t-1] for t in range(FIRST+2, LAST+1)}

    def peak(samples):
        value, tick = max((abs(v), t) for t,v in samples.items())
        return dict(value=round(value, 3), tick=tick)

    return dict(count=len(ticks), trace=probes.hexdigest(), estimated=not recorded,
                pitch_range_deg=round(max(ticks.values())-min(ticks.values()), 3),
                step_deg=peak(speed), accel_deg_per_tick2=peak(accel))


def compare(folder, previous):
    rows = [2816, 2824, 2840, 2848, 2864, 2872, 2880, 2896]
    sheet = Image.new("RGB", (720, 228*len(rows)))
    draw = ImageDraw.Draw(sheet)
    for i, tick in enumerate(rows):
        for x, src, label in ((0, previous, "Antes"), (360, folder, "Depois")):
            with Image.open(src / "harness" / f"frame_{tick:06d}.ppm") as image:
                sheet.paste(image.resize((360, 202), Image.Resampling.LANCZOS), (x, i*228))
            draw.text((x+8, i*228+205), f"{label} - {tick}")
    sheet.save(folder / "saltos.jpg", quality=94)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path)
    parser.add_argument("--iso", type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--against", type=Path)
    parser.add_argument("--report-only", action="store_true")
    args = parser.parse_args()
    if not args.report_only:
        if not args.exe:
            parser.error("Use --exe ou --report-only")
        play(args.out, args.exe, args.iso)
    report = inspect(args.out)
    if not args.report_only:
        report["exe_sha256"] = sha256(args.exe)
    if args.against:
        old = inspect(args.against)
        report["previous"] = old
        require(report["trace"] == old["trace"], "A simulação mudou")
        require(not report["estimated"], "É necessário registrar a projeção atual")
        require(report["step_deg"]["value"] < 2 and report["accel_deg_per_tick2"]["value"] < 1,
                "Tranco na câmera durante os saltos")
        compare(args.out, args.against)
    (args.out / "report.json").write_text(json.dumps(report, indent=2)+"\n", encoding="utf8")
    print(report)
