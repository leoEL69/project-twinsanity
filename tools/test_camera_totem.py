"""Reproduz a passagem sob as árvores e o giro na quina de Totem Hokum.

Carrega pela interface uma cópia de teste de Doc Amok, sem alterar o banco.
Use --video para gravar um quadro a cada quatro ciclos e exportar um MP4 de 15 fps.
Use --report-only para reler um ensaio ou --reference para conferir a trajetória.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from campaign_start import ROOT, sha256
from test_camera_bees import AREA, fields, input_log, overview
from test_mod_checkpoints import hashes
from test_remaster_stages import PROBE, require

CARD = ROOT / "analysis/rc12/proprio/slot/mc-SLUS-20909"
PROFILE = """game.text_language = portuguese
game.speech_language = english
game.camera_precision = on
video.aspect = 16:9
video.scale = 4
video.texture_filter = title
video.frame_rate = 60
video.interp = off
video.vsync = on
"""
MOVES = [(3200, 1, 178), (3340, 128, 1), (3430, 128, 128), (3510, 128, 128, 255, 128),
         (3660, 128, 128), (3700, 128, 128, 128, 1), (3740, 128, 128, 128, 255),
         (3820, 128, 128, 1, 128), (3940, 128, 128)]
KEYS = [3200, 3220, 3240, 3260, 3280, 3300, 3320, 3340, 3360, 3380, 3400, 3440,
        3500, 3520, 3536, 3540, 3560, 3592, 3600, 3608, 3620, 3632, 3640, 3648,
        3660, 3680, 3700, 3704, 3720, 3740, 3760, 3780, 3796, 3800, 3804, 3820,
        3836, 3840, 3844, 3860, 3880, 3900, 3940, 4000]
VIDEO_KEYS = list(range(KEYS[0], KEYS[-1]+1, 4))


def controls(moves):
    lines = [input_log(2020, False).rstrip(), "3110 4000 128 128 128 128", "3114 0000 128 128 128 128"]
    for t, x, y, *stick in moves:
        rx, ry = stick or [128, 128]
        lines.append(f"{t} 0000 {x} {y} {rx} {ry}")
    return "\n".join(lines)+"\n"


def play(a, moves, keys):
    folder = a.out
    folder.mkdir(parents=True)
    for name in ("mc", "mods", "harness"):
        (folder / name).mkdir()
    card = folder / CARD.name
    shutil.copytree(CARD, card)
    before = hashes(card)
    bank = (card / "mc0/BESLES-52568/Bank0.bin").read_bytes()
    length, = struct.unpack_from("<I", bank, 20)
    slot, = struct.unpack_from("<H", bank, 24+length)
    story = (struct.unpack_from("<I", bank, 12)[0] >> 5) & 31
    require(bank[24:24+length].decode("ascii") == AREA and slot == 2 and story == 3, "Wrong checkpoint")
    (folder / "route.padlog").write_text(controls(moves), encoding="ascii")
    (folder / "settings.ini").write_text(PROFILE, encoding="ascii")
    settings = dict(TE_GFX_HEADLESS="1", TE_GFX_QA_HD="1", SDL_AUDIODRIVER="dummy", TE_CAMERA_TRACE="1",
                    TE_HARNESS_SAVE="1", TE_CAMERA_REMASTER="1", TE_CAMERA_VERTICAL_QA="1",
                    TE_HARNESS_KEYS=",".join(map(str,keys)))
    env = {k:v for k,v in os.environ.items() if not k.upper().startswith("TE_")}
    env.update(settings)
    cmd = [str(a.exe.resolve(strict=True)), "--config", "settings.ini", "--deterministic", "--mc-dir", "mc",
           "--mods-dir", "mods", "--no-kbm", "--no-sdl-input", "--no-audio", "--skip-movies", "--trace-state",
           "--trace-player", "1", "--play-pad", "route.padlog", "--harness-out", "harness", "--stop-at", str(max(keys)+4)]
    if a.iso:
        cmd.extend(["--iso", str(a.iso.resolve(strict=True))])
    si = subprocess.STARTUPINFO()
    si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    si.wShowWindow = subprocess.SW_HIDE
    meta = dict(command=cmd, moves=moves, keys=keys, settings=settings, pad_sha256=sha256(folder/"route.padlog"))
    (folder/"run.json").write_text(json.dumps(meta, indent=2))
    with (folder/"game.log").open("wb") as log:
        result = subprocess.run(cmd, cwd=folder, env=env, stdout=log, stderr=subprocess.STDOUT, startupinfo=si,
                                creationflags=subprocess.CREATE_NO_WINDOW, timeout=220)
    meta.update(exit=result.returncode, preserved=before==hashes(card))
    (folder/"run.json").write_text(json.dumps(meta, indent=2))
    require(result.returncode==0, "Replay failed")


def trace(folder):
    lines = (folder / "game.log").read_text(encoding="latin1").splitlines()
    pending, probes, records = {}, {}, {}
    for line in lines:
        kind = re.match(r"^\[camera\.([a-z_]+)\] frame=", line)
        if kind:
            pending[kind[1]] = fields(line)
        if not line.startswith("[probe] @"):
            continue
        match = PROBE.match(line)
        if match and KEYS[0] <= int(match[1]) <= KEYS[-1]:
            tick = int(match[1])
            probes[tick] = match
            records[tick] = dict(pending, player=list(map(float, match[2].split())))
            if "draw" in pending:
                lens = pending["draw"]
                records[tick]["distance"] = [round(math.dist(lens["eye"], lens[key]), 4)
                                              for key in ("old", "new")]
        pending = {}
    return lines, probes, records


def measure(records, start, stop):
    ticks = [t for t in range(start, stop + 1) if "distance" in records.get(t, {})]
    if not ticks:
        return dict(count=0)
    closest = min(ticks, key=lambda t: records[t]["distance"][1])
    changed = [t for t in ticks if records[t]["draw"]["corrected"]]
    steps = [(math.dist(records[t]["draw"]["new"], records[t-1]["draw"]["new"]), t)
             for t in ticks if t > start and "distance" in records.get(t-1, {})]
    step, at = max(steps, default=(0, start))
    return dict(start=start, end=stop, count=len(ticks), corrected=len(changed), closest=closest,
                minimum=records[closest]["distance"][1], max_step=round(step, 4), step_at=at,
                under_five=sum(records[t]["distance"][1] < 5 for t in ticks))


def video(folder):
    import imageio_ffmpeg
    args = [imageio_ffmpeg.get_ffmpeg_exe(), "-v", "error", "-y", "-f", "image2pipe",
            "-framerate", "15", "-vcodec", "ppm", "-i", "pipe:0", "-an", "-pix_fmt", "yuv420p",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "17", "-threads", "3",
            "-movflags", "+faststart", str(folder / "totem.mp4")]
    with subprocess.Popen(args, stdin=subprocess.PIPE, creationflags=subprocess.CREATE_NO_WINDOW) as encoder:
        for tick in VIDEO_KEYS:
            with (folder / "harness" / f"frame_{tick:06d}.ppm").open("rb") as src:
                shutil.copyfileobj(src, encoder.stdin)
        encoder.stdin.close()
        require(encoder.wait(timeout=60) == 0, "Vídeo incompleto")


def color_counts(folder):
    # Diagnostic only, never a test for whether Crash himself is visible.
    # The HUD is above this central region. Aku Aku shares some orange tones.
    rows = {}
    for tick in KEYS:
        with Image.open(folder / "harness" / f"frame_{tick:06d}.ppm") as image:
            r, g, b = np.asarray(image, dtype=np.int16).transpose(2, 0, 1)
        purple = (b-r > 45) & (r-g > 20) & (b > 150) & (g < 148)
        r, g, b = (k[210:1035,500:1420] for k in (r,g,b))
        orange = (r > 125) & (20*r > 37*g) & (5*g > 9*b) & (r-g >= 76) & (b < 42)
        rows[tick] = dict(purple=int(purple.sum()), center_orange=int(orange.sum()))
    return dict(center_bounds=[500,210,1420,1035], max_purple=max(r["purple"] for r in rows.values()),
                no_center_orange=[k for k,v in rows.items() if not v["center_orange"]], samples=rows)


def compare(folder, reference, probes, records):
    _, older, old = trace(reference)
    overlap = sorted(set(older) & set(probes))
    moves = [math.dist(records[t]["player"], old[t]["player"]) for t in overlap]
    hashes = {}
    samples = [3260, 3340, 3360, 3540, 3600, 3640, 3700, 3800, 3840, 3940]
    board = Image.new("RGB", (1600, ((len(samples)+1)//2)*252), "#121a25")
    draw = ImageDraw.Draw(board)
    font = ImageFont.truetype("consola.ttf", 16)
    for index, t in enumerate(samples):
        digests = []
        for offset, (name, src, data) in enumerate((("Antes", reference, old), ("Depois", folder, records))):
            path = src / "harness" / f"frame_{t:06d}.ppm"
            x, y = (index%2)*800 + 400*offset, index//2*252
            with Image.open(path) as image:
                board.paste(image.resize((400,225),Image.Resampling.LANCZOS), (x,y))
            digests.append(sha256(path))
            distance = data.get(t,{}).get("distance",(0,0))[1]
            draw.text((x+6,y+228), f"{name}  b{t}  {distance:.2f}", font=font, fill="white")
        hashes[t] = digests[0] != digests[1]
    board.save(folder / "comparacao.jpg", quality=95)
    return dict(common=len(overlap), identical_probes=all(probes[t][0] == older[t][0] for t in overlap),
                max_player_delta=max(moves, default=None), changed_images=hashes,
                same_pad=sha256(folder/"route.padlog") == sha256(reference/"route.padlog"))


def summarize(a):
    folder = a.out
    meta = json.loads((folder / "run.json").read_text())
    lines, probes, records = trace(folder)
    frames = overview(folder, KEYS, records)
    ticks = range(KEYS[0], KEYS[-1]+1)
    checks = dict(exit=meta["exit"] == 0 and any("site; 0 traps)" in l for l in lines)
                  and any(f"--stop-at {KEYS[-1]+4} reached" in l for l in lines),
                  pad=meta["pad_sha256"] == sha256(folder / "route.padlog")
                  and (folder/"route.padlog").read_text() == controls(MOVES), preserved=meta["preserved"],
                  live=all(t in probes and probes[t][3] == "0" and probes[t][5] == "12"
                           and probes[t][6] == AREA for t in ticks),
                  camera=all("distance" in records.get(t,{}) for t in ticks)
                  and any(l.startswith("[camera.host] mode=1 deterministic=1") for l in lines),
                  render=any(l.startswith("[te.gfx] summary:") and "dropped 0" in l and "failed 0" in l
                             and not re.search(r"refused [1-9]", l) for l in lines),
                  stick=all(abs(records.get(t,{}).get("mode",{}).get("input",[0,0])[axis]) > .95
                            for t, axis in ((3550,0), (3720,1), (3770,1), (3850,0))))
    sections = dict(leaves=(3220,3299), tree=(3320,3400), branch=(3510,3560), wall=(3590,3970))
    report = dict(exe_sha256=sha256(Path(meta["command"][0])), pad_sha256=meta["pad_sha256"],
                  trace_sha256=hashlib.sha256("\n".join(p[0] for p in probes.values()).encode()).hexdigest(),
                  frames=frames, colors=color_counts(folder), player_start=records.get(3200,{}).get("player"),
                  player_corner=records.get(3500,{}).get("player"),
                  sections={k: measure(records, *interval) for k, interval in sections.items()})
    checks["checkpoint"] = math.dist(report["player_start"] or [0]*3, [48.472, -25.143, 66.732]) < .02
    checks["corner"] = math.dist(report["player_corner"] or [0]*3, [62.56, -25.12, 77.18]) < 1
    if a.reference:
        report["comparison"] = compare(folder, a.reference, probes, records)
        checks["replay"] = report["comparison"]["same_pad"] and report["comparison"]["common"] == len(ticks)
    if a.video:
        require(meta["keys"] == VIDEO_KEYS, "É preciso capturar com --video antes da exportação")
        video(folder)
    if (folder / "totem.mp4").is_file() and meta["keys"] == VIDEO_KEYS:
        report["video"] = dict(file="totem.mp4", fps=15, frames=len(VIDEO_KEYS), width=1920, height=1080)
    report.update(checks=checks, ok=all(checks.values()))
    (folder / "camera.json").write_text(json.dumps(records, indent=2))
    (folder / "report.json").write_text(json.dumps(report, indent=2))
    print(checks, report["sections"], flush=True)
    return int(not report["ok"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path)
    parser.add_argument("--iso", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--reference", type=Path)
    parser.add_argument("--report-only", action="store_true")
    parser.add_argument("--video", action="store_true")
    args = parser.parse_args()
    args.out = args.out.resolve()
    if not args.report_only:
        if not args.exe:
            parser.error("--exe é obrigatório ao iniciar uma captura")
        play(args, MOVES, VIDEO_KEYS if args.video else KEYS)
    return summarize(args)


if __name__ == "__main__":
    raise SystemExit(main())
