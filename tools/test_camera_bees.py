"""Reproduz a saída da cena das abelhas em Doc Amok com um cartão de teste descartável.

O ensaio padrão registra a aproximação. --require-locked exige a distância roteirizada.
--stick exige uma excursão suave e retorno ao centro, com --inverted para inverter X e Y.
"""
import argparse
from collections import Counter
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess

from PIL import Image, ImageDraw, ImageFont

from campaign_start import ROOT, sha256
from test_remaster_stages import PROFILE, PROBE, require
from test_stages import CARD, WARP

SOURCE = ROOT / "analysis/campaign-drive/routes/earth-farmer.padlog"
AREA = r"levels\earth\docamok\docamok1"
KEYS = (4935, 5025, 5106, 5190, 5219, 5220, 5280, 5320, 5330, 5340, 5345, 5346,
        5347, 5348, 5349, 5370)
STICK_KEYS = (4935, 5025, 5106, 5219, 5220, 5230, 5240, 5250, 5260, 5279, 5280,
              5290, 5300, 5310, 5320, 5347, 5348, 5355, 5370, 5398)
HOLD, RELEASE = 5220, 5280


def input_log(stop, stick):
    """Preserve the route's left stick and buttons, including the jump at b5278."""
    pad = {}
    for line in SOURCE.read_text(encoding="ascii").splitlines():
        if line and line[0].isdigit():
            t, *values = line.split()
            if int(t) <= stop:
                pad[int(t)] = values
    if stick:
        for t in (HOLD, RELEASE):
            if t not in pad:
                pad[t] = pad[max(k for k in pad if k < t)].copy()
        for t, values in pad.items():
            if HOLD <= t < RELEASE:
                values[3:] = ["238", "66"]
            elif t == RELEASE:
                values[3:] = ["128", "128"]
    header = "# twinsanityevolved padlog v1\n# text-language=portuguese\n# speech-language=english\n"
    return header + "".join(f"{t} {' '.join(pad[t])}\n" for t in sorted(pad))


def pause_log(stop):
    move = [row for row in input_log(stop, False).splitlines() if row.startswith("#") or int(row.split()[0]) < 5270]
    return "\n".join(move) + "\n5270 0008 128 128 128 128\n5274 0000 128 128 128 128\n"


def run(args, folder, *, pause_art=None, pause_resolution=None, contours=None, title=False):
    route = json.loads(SOURCE.with_suffix(".json").read_text(encoding="utf8"))
    require(route["chunk"] == AREA and sha256(SOURCE) == route["pad_sha256"], "Rota de referência inválida")
    folder.mkdir(parents=True, exist_ok=False)
    for sub in ("mc", "mods", "harness"):
        (folder / sub).mkdir()
    # Same fixture as test_stages.py and campaign_drive.py. No player card is read.
    copy = folder / "mc-SLUS-20909"
    shutil.copytree(CARD, copy)
    bank = copy / "mc0/BESLES-52568/Bank0.bin"
    bank.write_bytes(WARP["warp"](bank.read_bytes(), AREA, 0xffff, WARP["CHARACTERS"]["crash"], {}))
    if title:
        commands = input_log(1300, False)  # Start, then no further input on the main menu
    else:
        commands = input_log(args.stop, args.stick) if pause_art is None else pause_log(args.stop)
    (folder / "route.padlog").write_text(commands, encoding="ascii")
    profile = PROFILE
    if contours is not None:
        profile = profile.replace("video.texture_filter = bilinear", "video.texture_filter = title")
    if args.stick and not args.inverted:
        for axis in ("x", "y"):
            key = f"game.camera_invert_{axis} = "
            profile = profile.replace(key + "on", key + "off")
    (folder / "video.ini").write_text(profile, encoding="ascii")
    settings = dict(TE_GFX_HEADLESS="1", TE_GFX_QA_HD="1", SDL_AUDIODRIVER="dummy",
                    TE_CAMERA_TRACE="1", TE_CAMERA_REMASTER=str(args.camera), TE_CUTSCENE_STARTS="1",
                    TE_HARNESS_SAVE="1", TE_HARNESS_KEYS=",".join(map(str, args.keys)))
    if pause_art is not None:
        settings.update(TE_UI_DETAIL=str(int(pause_art)), TE_TEXTURE_TRACE="1")
        if pause_resolution is not None:
            # Keep the world behind the menu identical for the RC11/RC12 UI pair.
            settings.update(TE_TEXTURE_DETAIL=str(pause_resolution), TE_SURFACE_DETAIL="0", TE_ACTOR_MATERIALS="0")
            settings["TE_UI_SMOOTH"] = "1" if contours else "0"
    env = {k: v for k, v in os.environ.items() if not k.startswith("TE_")}
    env.update(settings)
    cmd = [str(args.exe.resolve(strict=True)), "--deterministic", "--config", "video.ini",
           "--mc-dir", "mc", "--mods-dir", "mods", "--play-pad", "route.padlog", "--disc-speed", "console",
           "--text-language", "portuguese", "--speech-language", "english", "--no-kbm", "--no-sdl-input",
           "--no-audio", "--skip-movies", "--trace-player", "1", "--trace-state", "--stop-at", str(args.stop),
           "--harness-out", "harness"]
    if args.iso:
        cmd.extend(["--iso", str(args.iso.resolve(strict=True))])
    si = subprocess.STARTUPINFO()
    si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    si.wShowWindow = subprocess.SW_HIDE
    meta = dict(command=cmd, exe_sha256=sha256(args.exe), settings=settings, keys=args.keys, stop=args.stop, pad=sha256(folder / "route.padlog"),
                contours=contours is not None, title=title,
                stick=args.stick, inverted=args.inverted or not args.stick,
                right_stick=[HOLD, RELEASE, 238, 66] if args.stick else None)
    (folder / "run.json").write_text(json.dumps(meta, indent=2), encoding="utf8")
    with (folder / "game.log").open("wb") as log:
        child = subprocess.run(cmd, cwd=folder, env=env, stdout=log, stderr=subprocess.STDOUT, timeout=240,
                               startupinfo=si, creationflags=subprocess.CREATE_NO_WINDOW)
    meta["exit"] = child.returncode
    (folder / "run.json").write_text(json.dumps(meta, indent=2), encoding="utf8")
    require(child.returncode == 0, f"Erro na reprodução em {folder}")


def fields(line):
    result = {}
    for name, value in re.findall(r"(\w+)=(\([^)]*\)|[-0-9.]+)", line):
        if value.startswith("("):
            result[name] = list(map(float, value[1:-1].split()))
        else:
            result[name] = float(value) if "." in value else int(value)
    return result


def read_trace(folder):
    lines = (folder / "game.log").read_text(encoding="utf8", errors="replace").splitlines()
    records, probes, pending = {}, {}, {}
    for line in lines:
        camera = re.match(r"^\[camera\.(draw|gate|mode|peek|rig)\] frame=", line)
        if camera:
            pending[camera[1]] = fields(line)
        if line.startswith("[probe] @"):
            # The controller counter is not the harness boundary. Attach the
            # traces to the following probe from the same update, even at cuts.
            match = PROBE.match(line)
            if match:
                boundary = int(match[1])
                probes[boundary] = match
                if 4920 <= boundary:
                    records[boundary] = pending
            pending = {}
    return lines, probes, records


def distances(records):
    samples = []
    for t, record in records.items():
        if t < 5022 or "draw" not in record:
            continue
        draw = record["draw"]
        old = math.dist(draw["eye"], draw["old"])
        new = math.dist(draw["eye"], draw["new"])
        record["distance"] = [round(old, 4), round(new, 4)]
        samples.append(dict(tick=t, frame=draw["frame"], old=round(old, 4), new=round(new, 4),
                            changed=draw["old"] != draw["new"] or bool(draw["corrected"] or draw["recovered"])))
    if not samples:
        return {}
    changed = [s["tick"] for s in samples if s["changed"]]
    jumps = [(abs(a["new"]-b["new"]), a["tick"], b["tick"]) for a, b in zip(samples, samples[1:])
             if a["tick"] + 1 == b["tick"]]
    jump, start, end = max(jumps, default=(0., None, None))
    return dict(samples=len(samples), changed=len(changed), first=changed[0] if changed else None,
                last=changed[-1] if changed else None, nearest=min(samples, key=lambda s: s["new"]),
                max_step=round(jump, 4), step_at=[start, end])


def excursion(records):
    seen = {t: v["peek"] for t, v in records.items() if "peek" in v}
    if not seen:
        return {}
    sides = {t: v["tangent"] for t, v in seen.items()}
    actual = [t for t, v in sides.items() if math.hypot(*v) > .001]
    # A command applied at a boundary reaches the next rendered tick.
    held = [t for t in sides if HOLD < t <= RELEASE]
    settled = [t for t in sides if t >= RELEASE+90]
    steps = [math.dist(v, sides[t-1]) for t, v in sides.items() if t-1 in sides]
    limits = [max(abs(v[i]) for v in sides.values()) for i in (0, 1)]
    returning = [math.hypot(*v) for t, v in sides.items() if t >= RELEASE]
    lenses = {t: records[t].get("draw", {}) for t in seen}
    turned = [t for t, lens in lenses.items() if lens.get("axis") != lens.get("view")]
    return dict(samples=len(sides), peak=limits, peak_step=round(max(steps, default=0.), 6),
                first=actual[0] if actual else None, last=actual[-1] if actual else None,
                held=len(held), settled_samples=len(settled), end=sides[max(sides)],
                response=sides[max(held)] if held else None,
                turned=len(turned), visible=RELEASE in turned and not any(t in turned for t in settled),
                decaying=all(b <= a+.00002 for a, b in zip(returning, returning[1:])),
                bounded=limits[0] <= .18001 and limits[1] <= .12001,
                centered=bool(settled) and all(math.hypot(*sides[t]) <= .002 for t in settled))


def overview(folder, keys, records):
    result = {}
    board = Image.new("RGB", (1600, 252*((len(keys)+3)//4)), "#10141b")
    draw = ImageDraw.Draw(board)
    font = ImageFont.truetype("consola.ttf", 15)
    for index, t in enumerate(keys):
        src = folder / "harness" / f"frame_{t:06d}.ppm"
        row = records.get(t, {})
        x, y = 400*(index % 4), 252*(index // 4)
        with Image.open(src) as image:
            require(image.size == (1920, 1080) and image.mode == "RGB", f"Resolução inválida em {src}")
            thumb = image.resize((400, 225), Image.Resampling.LANCZOS)
            if 5022 <= t:
                require(max(b for _, b in thumb.getextrema()) > 40, f"Quadro vazio em {src}")
            board.paste(thumb, (x, y))
        caption = f"b{t}"
        if "distance" in row:
            a, b = row["distance"]
            caption += f"   {a:.2f} -> {b:.2f}"
        if "peek" in row:
            u, v = row["peek"]["tangent"]
            caption += f"   ({u:+.3f}, {v:+.3f})"
        draw.text((x+6, y+229), caption, font=font, fill="#f7dc8b" if t in (5347, 5348) else "white")
        result[str(t)] = sha256(src)
    board.save(folder / "cena.jpg", quality=94)
    return result


def summarize(folder, locked, reference=None):
    meta = json.loads((folder / "run.json").read_text(encoding="utf8"))
    lines, probes, records = read_trace(folder)
    stop, keys = meta["stop"], meta["keys"]
    stick = meta.get("stick", False)
    camera = meta["settings"]["TE_CAMERA_REMASTER"] == "1"
    look = excursion(records)
    distance = distances(records)
    counts = Counter(tag for t, row in records.items() if t >= 5022 for tag in row if tag != "distance")
    counts.setdefault("gate", 0)
    trace = "\n".join(m.string for m in probes.values())
    report = dict(exe_sha256=meta.get("exe_sha256"), settings=meta["settings"], stick=stick, inverted=meta.get("inverted", True),
                  host=[line for line in lines if line.startswith("[camera.host]")],
                  samples=counts, distance=distance, peek=look, probes=len(probes),
                  simulation=hashlib.sha256(trace.encode("utf8")).hexdigest(),
                  frames=overview(folder, keys, records))
    checks = dict(completed=meta.get("exit") == 0 and any(f"--stop-at {stop} reached" in line for line in lines),
                  card=any("saves -> the vanilla card" in line for line in lines),
                  pad=sha256(folder / "route.padlog") == meta["pad"],
                  scene=all(t in probes and probes[t][5] == state and probes[t][6] == AREA
                            for t, state in ((3487, "13"), (5019, "13"), (5020, "11"), (5022, "12"))),
                  playing=all(t in probes and probes[t][3] == "0" and probes[t][5] == "12"
                              and probes[t][6] == AREA for t in range(5022, stop+1)),
                  renderer=any("[te.gfx] summary:" in line and "dropped 0" in line and "failed 0" in line
                               and not re.search(r"refused [1-9]", line) for line in lines),
                  trace=bool(report["host"]) and (not camera or counts["draw"] == stop-5022+1))
    if locked or stick:
        checks["authored_distance"] = camera and bool(distance) and distance["changed"] == 0
    if stick:
        sign = -1 if meta["inverted"] else 1
        checks["peek"] = bool(look) and look["held"] == RELEASE-HOLD and look["first"] == HOLD+1
        checks["direction"] = checks["peek"] and all(sign*v > .01 for v in look["response"])
        checks["turned"] = bool(look) and look["visible"]
        checks["smooth"] = bool(look) and look["decaying"] and look["peak_step"] < math.hypot(*look["peak"])
        checks["limits"] = bool(look) and look["bounded"]
        checks["center"] = bool(look) and look["centered"]
    if reference:
        _, other, _ = read_trace(reference)
        checks["same_probes"] = trace == "\n".join(m.string for m in other.values())
        overlap = {}
        for key, digest in report["frames"].items():
            path = reference / "harness" / f"frame_{int(key):06d}.ppm"
            if path.is_file():
                overlap[key] = sha256(path) == digest
        report["image_matches"] = overlap
    report.update(checks=checks, ok=all(checks.values()))
    (folder / "camera.json").write_text(json.dumps(records, indent=2), encoding="utf8")
    (folder / "report.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    print(distance, look, checks, flush=True)
    return report["ok"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, default=ROOT / "PC/Crash Twinsanity.exe")
    parser.add_argument("--iso", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--camera", type=int, choices=(0, 1), default=1)
    parser.add_argument("--stop", type=int, default=5400)
    parser.add_argument("--stick", action="store_true", help="Inclina o analógico direito de b5220 a b5279 sem inversão")
    parser.add_argument("--inverted", action="store_true", help="Mantém a inversão X/Y no ensaio --stick")
    parser.add_argument("--keys", type=int, nargs="+")
    parser.add_argument("--require-locked", action="store_true", help="Exige que a câmera conserve o braço original")
    parser.add_argument("--reference", type=Path, help="Outra saída desta ferramenta para conferir a simulação")
    parser.add_argument("--report-only", action="store_true")
    args = parser.parse_args()
    folder = args.out.resolve()
    if not args.report_only:
        args.keys = args.keys or (STICK_KEYS if args.stick else KEYS)
        if args.stick and (not args.camera or args.stop < RELEASE+90):
            parser.error("--stick precisa da câmera ativa e de tempo para recentralizar até b5370.")
        if not 5349 < args.stop <= 6100 or not all(1 <= t < args.stop for t in args.keys):
            parser.error("Use 5350..6100 como fim e chaves anteriores ao fim.")
        run(args, folder)
    return int(not summarize(folder, args.require_locked, args.reference))


if __name__ == "__main__":
    raise SystemExit(main())
