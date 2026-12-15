"""Passa pelo tronco de N. Sanity Island em 4:3, para e testa a órbita nos dois sentidos.

Use --against com uma execução anterior para comparar as imagens no mesmo percurso.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import subprocess

import numpy as np
from PIL import Image, ImageDraw

from campaign_start import ROOT, read_pad, sha256
from test_camera import settings
from test_camera_bees import fields
from test_rc14_routes import camera
from test_remaster_stages import PROBE, require

AREA = r"levels\earth\hub\huba"
KEYS = (6870, 6940, 7000, 7040, 7048, 7060, 7072, 7084,
        7100, 7140, 7180, 7220, 7300, 7400, 7540, 7660)
FIRST, STILL, STICK, STOP = 7000, 7043, 7230, KEYS[-1]

NEUTRAL = "0000 128 128 128 128"
LEFT = "0000 1 128 128 128"
LOOK_LEFT = "0000 128 128 0 128"
LOOK_RIGHT = "0000 128 128 255 128"
# First uninterrupted stretch next to the log, then the same stretch
# after jumping across. Keep the timings separate to cover each bank.
VARIANTS = {
    "b3": ((6925, 6990, 7110, 7220, 7320, 7390, 7520, 7710),
           {6905: NEUTRAL, 6930: LOOK_RIGHT, 7270: NEUTRAL, 7330: LOOK_LEFT, 7660: NEUTRAL}),
    "b4": ((6985, 7040, 7065, 7120, 7220, 7300, 7425, 7520),
           {6905: NEUTRAL, 6930: LEFT, 6960: NEUTRAL, 7000: LOOK_LEFT,
            7220: NEUTRAL, 7260: LOOK_RIGHT, 7480: NEUTRAL}),
    "b5": ((6994, 7050, 7150, 7314, 7434, 7474, 7514, 7554, 7574, 7594, 7610, 7630),
           {6958: NEUTRAL, 7010: LOOK_LEFT, 7280: NEUTRAL, 7320: LOOK_RIGHT, 7590: NEUTRAL}),
    "b6": ((7043, 7083, 7123, 7203, 7283, 7403, 7523, 7630),
           {6958: NEUTRAL, 7000: LEFT, 7040: NEUTRAL, 7065: LOOK_RIGHT,
            7280: NEUTRAL, 7320: LOOK_LEFT, 7590: NEUTRAL}),
}


def controls(case=None):
    pad = read_pad(ROOT / "analysis/campaign-start/new-game.padlog")
    # Jump over the first log, then walk left alongside it. Once stopped,
    # leave both sticks untouched for three seconds before testing orbit.
    steps = VARIANTS[case][1] if case else {
        6958: NEUTRAL, 7000: LEFT, 7040: NEUTRAL,
        STICK: LOOK_RIGHT, 7400: NEUTRAL, 7440: LOOK_LEFT, 7610: NEUTRAL}
    start = min(steps)
    pad = {t: v for t, v in pad.items() if t < start}
    pad.update(steps)
    return "# twinsanityevolved padlog v1\n# language-bank=0\n" + "".join(
        f"{t} {pad[t]}\n" for t in sorted(pad))


def play(args, case=None, *, remaster=True):
    out = args.out / case if case else args.out
    keys = VARIANTS[case][0] if case else KEYS
    out.mkdir(parents=True)
    for sub in ("mc", "mods", "harness"):
        (out / sub).mkdir()
    (out / "run.padlog").write_text(controls(case), encoding="ascii")
    config = settings("direct").replace("retail", "fixed") + "video.aspect = 4:3\nvideo.texture_scale = 1x\n"
    (out / "video.ini").write_text(config, encoding="ascii")
    cmd = [str(args.exe), "--config", "video.ini", "--mc-dir", "mc", "--mods-dir", "mods",
           "--deterministic", "--no-kbm", "--no-sdl-input", "--no-audio", "--skip-movies",
           "--trace-state", "--trace-player", "1", "--harness-out", "harness",
           "--play-pad", "run.padlog", "--stop-at", str(keys[-1]+1)]
    if args.iso:
        cmd += ["--iso", str(args.iso.resolve(strict=True))]
    if args.variants and not case:
        cmd += ["--save-state", "log.ps2st@6860"]
    save = args.out / "log.ps2st" if case else args.save
    if save:
        state = save.resolve(strict=True)
        shutil.copytree(state.parent / "mc-SLUS-20909", out / "mc-SLUS-20909")
        cmd += ["--load-state", str(state)]
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("TE_")}
    env.update(TE_GFX_HEADLESS="1", TE_CAMERA_TRACE="1", TE_CAMERA_REMASTER="1" if remaster else "0",
               SDL_AUDIODRIVER="dummy", TE_HARNESS_SAVE="1", TE_HARNESS_KEYS=",".join(map(str, keys)))
    if not remaster:
        require(args.variants, "A referência deve incluir todas as rotas")
    startup = subprocess.STARTUPINFO()
    startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startup.wShowWindow = subprocess.SW_HIDE
    with (out / "game.log").open("wb") as log:
        subprocess.run(cmd, cwd=out, env=env, stdout=log, stderr=subprocess.STDOUT, check=True,
                       startupinfo=startup, creationflags=subprocess.CREATE_NO_WINDOW, timeout=240)


def yaw(a, b):
    return abs(math.degrees(math.atan2(a[0]*b[1] - a[1]*b[0], a[0]*b[0] + a[1]*b[1])))


def measure(out, case=None):
    keys = VARIANTS[case][0] if case else KEYS
    first, stop = keys[0] if case else FIRST, keys[-1]
    log = (out / "game.log").read_text(encoding="latin1")
    require("aspect 4:3, fit 1, scale 1x, texture filter title, texture scale 1x" in log,
            "Perfil de vídeo incorreto")
    require(f"--stop-at {stop+1} reached" in log and "--stop-at: exit 0" in log, "Fim inesperado")
    trace = hashlib.sha256()
    samples, frames = {}, {}
    lens = framing = None
    for line in log.splitlines():
        if line.startswith("[camera.draw]"):
            lens = fields(line)
        if line.startswith("[camera.framing]"):
            framing = fields(line)
        probe = PROBE.match(line)
        if not probe:
            continue
        t = int(probe[1])
        if keys[0] <= t <= stop:
            require(probe[3] == "0" and probe[5] == "12" and probe[6] == AREA,
                    f"Percurso interrompido em {t}")
            trace.update((line + "\n").encode())
            if t in keys:
                img = out / "harness" / f"frame_{t:06d}.ppm"
                frames[str(t)] = dict(file=img.name, pos=probe[2], sha256=sha256(img))
            if t >= first:
                require(lens and framing and lens["frame"] == framing["frame"], f"Câmera ausente em {t}")
                samples[t] = lens | framing
        lens = framing = None
    require(len(samples) == stop-first+1 and len(frames) == len(keys), "Captura incompleta")
    if not case:
        eye = samples[STILL]["eye"]
        require(math.dist(eye, (-8.4, -.46, 27.71)) < .10 and
                all(samples[t]["eye"] == eye for t in range(STILL, stop+1)), "Crash não parou junto ao tronco")

    def interval(start, end):
        # The remaster pans the projection off axis. Measure the actual lens
        # around the character separately from the horizontal viewing axis.
        def arm(t, key="new"):
            s = samples[t]
            return tuple(s[key][i] - s["eye"][i] for i in (0, 2))

        ts = range(start, end+1)
        metrics = camera(out, start, end)
        metrics.update(
            automatic_turn_deg=round(max(yaw(arm(t), arm(t, "old")) for t in ts), 3),
            view_error_deg=round(max(yaw(samples[t]["axis"], samples[t]["view"]) for t in ts), 3),
            yaw_step_deg=round(max(yaw(arm(t-1), arm(t)) for t in ts if t > start), 3),
            sweep_deg=round(max(yaw(arm(start), arm(t)) for t in ts), 3),
            max_pitch_deg=round(max(abs(math.degrees(math.atan2(*samples[t]["pitch"]))) for t in ts), 3),
            recovered=sum(samples[t]["recovered"] for t in ts),
            min_scale=min(samples[t]["scale"] for t in ts))
        return metrics

    metrics = interval(first, stop) if case else dict(still=interval(STILL, STICK-1), orbit=interval(STICK, STOP))
    if case == "b5":
        # A leaf without a collision hull can hide the actor entirely
        # despite stable motion. Check the green area over his silhouette.
        green = {}
        for t in (7474, 7514, 7554, 7594):
            with Image.open(out / "harness" / frames[str(t)]["file"]) as img:
                region = np.asarray(img.resize((320, 240)), dtype=float)[90:174, 128:192]
                r, g, b = region.transpose(2, 0, 1)
                green[t] = round(float(((g > r*1.1) & (g > b*1.2)).mean()), 4)
        metrics["green_fraction"] = green
    return dict(trace=trace.hexdigest(), pad_sha256=sha256(out / "run.padlog"), metrics=metrics, frames=frames)


def sheet(out, before, keys=KEYS):
    rows = [(label, folder, keys[i:i+4]) for i in range(0, len(keys), 4)
            for label, folder in (("Antes", before), ("Atual", out)) if folder]
    review = Image.new("RGB", (4*320, len(rows)*264), "#10141b")
    draw = ImageDraw.Draw(review)
    for j, (label, folder, ticks) in enumerate(rows):
        for i, t in enumerate(ticks):
            x, y = 320*i, 264*j
            with Image.open(folder / "harness" / f"frame_{t:06d}.ppm") as im:
                review.paste(im.resize((320, 240), Image.Resampling.LANCZOS), (x, y))
            draw.text((x+6, y+244), f"{label}   {t}", fill="#ecf3fa")
    review.save(out / "prancha.jpg", quality=95, subsampling=0)


def compare_trace(out, before, keys):
    # Camera position and look direction can change. The actor's position,
    # velocity, direction, contact state and clock must match on every tick.
    def probes(folder):
        result = {}
        with (folder / "game.log").open(encoding="latin1") as lines:
            for line in lines:
                p = PROBE.match(line)
                if p and keys[0] <= int(p[1]) <= keys[-1]:
                    result[int(p[1])] = (
                        tuple(map(float, p[2].split())), line.split(" vel ")[1].split(" cam ")[0],
                        line.split(" gstate ")[1], p[4], line.split(" look ")[1].split(" gstate ")[0])
        return result

    a, b = probes(before), probes(out)
    require(a.keys() == b.keys() and len(a) == keys[-1]-keys[0]+1, "Registros da simulação incompletos")
    different = [t for t in a if a[t][:3] != b[t][:3]]
    return dict(equal=not different, mismatches=len(different), first=different[0] if different else None,
                state_changes=sum(a[t][1:3] != b[t][1:3] for t in a),
                max_position_error=round(max(math.dist(a[t][0], b[t][0]) for t in a), 5),
                first_camera_change=next((t for t in a if a[t][3:] != b[t][3:]), None))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, default=ROOT / "PC/Crash Twinsanity.exe")
    parser.add_argument("--iso", type=Path)
    parser.add_argument("--save", type=Path, help="Estado da compilação atual em campanha-en/at2668.ps2st")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--against", type=Path)
    parser.add_argument("--require-stable", action="store_true")
    parser.add_argument("--variants", action="store_true", help="Inclui quatro aproximações do tronco")
    args = parser.parse_args()
    args.exe = args.exe.resolve(strict=True)
    args.out = args.out.resolve()

    def test(case=None):
        play(args, case)
        out = args.out / case if case else args.out
        before = args.against / case if case and args.against else args.against
        result = measure(out, case)
        keys = VARIANTS[case][0] if case else KEYS
        if before:
            old = json.loads((before / "report.json").read_text(encoding="utf8"))
            require(result["pad_sha256"] == old["pad_sha256"], "Os comandos mudaram")
            result["simulation"] = compare_trace(out, before, keys)
            result["previous"] = old["metrics"]
        sheet(out, before, keys)
        return result

    report = test()
    report["exe_sha256"] = sha256(args.exe)
    still, orbit = report["metrics"]["still"], report["metrics"]["orbit"]
    report["checks"] = dict(turn=still["automatic_turn_deg"] < 30, distance=still["distance_min"] > 6,
                            pitch=still["max_pitch_deg"] < 40, response=orbit["sweep_deg"] > 60,
                            orbit_angle=orbit["automatic_turn_deg"] < 90,
                            orbit_pitch=orbit["pitch_step_deg"]["value"] < 3)
    if args.against:
        report["simulation_checks"] = {"main": report["simulation"]["equal"]}
    if args.variants:
        report["variants"] = {}
        for case in VARIANTS:
            record = test(case)
            record["exe_sha256"] = report["exe_sha256"]
            (args.out / case / "report.json").write_text(json.dumps(record, indent=2), encoding="utf8")
            m = record["metrics"]
            report["variants"][case] = m
            report["checks"][case] = m["automatic_turn_deg"] < 90 and m["pitch_step_deg"]["value"] < 3
            if args.against:
                report["simulation_checks"][case] = record["simulation"]["equal"]
            if case == "b5":
                report["checks"]["folhagem"] = max(m["green_fraction"].values()) < .5
            print(case, m, flush=True)
    report["camera_ok"] = all(report["checks"].values())
    report["ok"] = report["camera_ok"] and all(report.get("simulation_checks", {}).values())
    (args.out / "report.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    print(report["metrics"], report["checks"])
    if args.require_stable:
        require(report["ok"], "A câmera não passou pelo teste do tronco")


if __name__ == "__main__":
    main()
