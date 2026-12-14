"""Compara a órbita manual na praia com relógio normal e entradas idênticas."""
import argparse
import json
import math
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess

import campaign_start as cs
from test_camera import BEGIN, START, settings


RELEASE = BEGIN + 20
STOP = RELEASE + 90
TICKS = range(START + 1, STOP + 1)
MODES = {"old": "0", "default": None, "forced": "1"}
# Analógico direito durante 20 ciclos, esquerdo depois de soltar o direito.
CASES = {"yaw": ((255, 128), (128, 128)), "pitch": ((128, 255), (128, 0))}


def prepare(args):
    # Só a partida inicial é determinística. Nenhum perfil usa esse relógio no teste.
    if args.save is None:
        seed = args.out / "seed"
        if cs.run(seed, cs.controls(), START + 2, saves=(START,), exe=args.exe,
                  iso=args.iso, text_language="portuguese"):
            raise RuntimeError(f"Falha iniciando a partida em {seed}")
        args.save = seed / f"at{START}.ps2st"
    with args.save.open("rb") as f:
        magic, version, _, boundary = struct.unpack("<8sIIQ", f.read(24))
    if (magic, version, boundary) != (b"PS2SAVE1", 2, START):
        raise ValueError(f"Use um estado da praia no ciclo {START} desta compilação.")


def play(args, out, axis, mode):
    out.mkdir()
    for folder in ("mc", "mods"):
        (out / folder).mkdir()
    card = args.save.parent / "mc-SLUS-20909"
    if card.is_dir():
        shutil.copytree(card, out / card.name)
    ini = settings("direct").replace("text_language = english", "text_language = portuguese")
    (out / "test.ini").write_text(ini + "game.camera_precision = on\n", encoding="ascii")
    (rx, ry), (lx, ly) = CASES[axis]
    (out / "input.padlog").write_text(
        "# twinsanityevolved padlog v1\n# text-language=portuguese\n# speech-language=english\n"
        f"{START + 1} 0000 128 128 128 128\n{BEGIN} 0000 128 128 {rx} {ry}\n"
        f"{RELEASE} 0000 {lx} {ly} 128 128\n", encoding="ascii")
    cmd = [str(args.exe)]
    if args.iso:
        cmd.extend(["--iso", str(args.iso)])
    cmd.extend(["--config", "test.ini", "--mc-dir", "mc", "--mods-dir", "mods",
                "--play-pad", "input.padlog", "--trace-player", "1", "--trace-state",
                "--no-sdl-input", "--no-kbm", "--no-audio", "--skip-movies",
                "--load-state", str(args.save), "--stop-at", str(STOP)])
    env = {k: v for k, v in os.environ.items() if not k.startswith("TE_")}
    env.update(TE_GFX_HEADLESS="1", SDL_AUDIODRIVER="dummy", TE_CUTSCENE_STATE="1", TE_CAMERA_TRACE="1")
    if mode is not None:
        env["TE_CAMERA_REMASTER"] = mode
    startup = subprocess.STARTUPINFO()
    startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startup.wShowWindow = subprocess.SW_HIDE
    with (out / "game.log").open("wb") as log:
        result = subprocess.run(cmd, cwd=out, env=env, stdout=log, stderr=subprocess.STDOUT,
                                startupinfo=startup, creationflags=subprocess.CREATE_NO_WINDOW, timeout=60)
    (out / "exit.txt").write_text(str(result.returncode), encoding="ascii")
    if result.returncode:
        raise RuntimeError(f"Erro {result.returncode} em {out / 'game.log'}")


def inspect(out, axis, mode):
    log = (out / "game.log").read_text(encoding="utf8", errors="replace")
    samples = {}
    for line in log.splitlines():
        if line.startswith("[cs.state] {"):
            head, split, _ = line.removeprefix("[cs.state] ").partition(',"chunks":')
            s = json.loads(head + "}" if split else head)
            p, c = s["player"]["p"], s["camera"]
            samples[s["b"]] = dict(player=p, camera=c, state=s["gs"], chunk=s["player"]["chunk"],
                                   yaw=math.degrees(math.atan2(p[0] - c[0], p[2] - c[2])),
                                   height=c[1] - p[1])
    if list(samples) != list(TICKS):
        raise RuntimeError(f"Trajetória incompleta em {out}")
    (out / "samples.json").write_text(json.dumps(samples, indent=2), encoding="utf8")
    clock = re.search(rf"clock: {STOP} boundaries, {STOP} fields, \d+ parks, (\d+) late, "
                      r"0 timeouts \(play 60 Hz\); catch-up 0 boundaries, 0 fields dropped", log)
    host = re.findall(r"\[camera.host\] mode=(-?\d+) deterministic=(\d+) speedrun=(\d+) flags=(\d+)", log)
    before = samples[BEGIN - 1]
    moving = max(math.dist(s["player"], before["player"]) for s in samples.values())
    checks = {
        "clean_exit": "--stop-at: exit 0" in log and "site; 0 traps)" in log,
        "normal_play": bool(clock) and "mods=0:0:0" in log and "headless" in log,
        "loaded": "savestate: loaded " in log and f"(boundary {START}, " in log,
        "playing": all(s["state"] == 12 and s["chunk"] == r"levels\earth\hub\beach" for s in samples.values()),
        "profile": host == [(mode or "-1", "0", "0", "39" if mode == "0" else "63")],
        "unobstructed": "[camera.gate]" not in log and "corrected=1" not in log,
        "movement": moving == 0 if axis == "yaw" else moving > 1,
    }
    peak = max(range(RELEASE, STOP + 1), key=lambda b: samples[b]["height"])
    row = dict(checks=checks, frames=len(samples), late=int(clock[1]) if clock else None,
               host=host, pad_sha256=cs.sha256(out / "input.padlog"),
               trajectory_sha256=cs.sha256(out / "samples.json"))
    if axis == "yaw":
        row["degrees"] = (samples[STOP]["yaw"] - before["yaw"] + 180) % 360 - 180
    else:
        row.update(peak_boundary=peak, frames_to_peak=peak - RELEASE,
                   ms_to_peak=(peak - RELEASE) * 1000 / 60,
                   height_28=samples[RELEASE + 28]["height"] - before["height"],
                   height_final=samples[STOP]["height"] - before["height"])
    return row, samples


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("exe", "iso", "save", "out"):
        parser.add_argument("--" + name, type=lambda p: Path(p).resolve(), required=name in ("exe", "out"))
    args = parser.parse_args()
    exe_hash = cs.sha256(args.exe)
    args.out.mkdir(parents=True)
    prepare(args)
    save_hash = cs.sha256(args.save)
    cases, checks = {}, {}
    for axis in CASES:
        rows, paths = {}, {}
        for name, mode in MODES.items():
            out = args.out / f"{axis}-{name}"
            play(args, out, axis, mode)
            rows[name], paths[name] = inspect(out, axis, mode)
            print(axis, name, rows[name].get("degrees", rows[name].get("frames_to_peak")), flush=True)
        cases[axis] = rows
        checks[axis + "_runs"] = all(all(r["checks"].values()) for r in rows.values())
        checks[axis + "_same_input"] = len({r["pad_sha256"] for r in rows.values()}) == 1
        checks[axis + "_default_on"] = paths["default"] == paths["forced"]
        checks[axis + "_same_start"] = all(paths["old"][b] == paths["default"][b] for b in TICKS if b < BEGIN)
        checks[axis + "_same_route"] = all(math.dist(paths["old"][b]["player"], paths["default"][b]["player"])
                                           < 0.01 for b in TICKS)
    old, new = cases["yaw"]["old"]["degrees"], cases["yaw"]["default"]["degrees"]
    gain = new / old if old else 0
    checks["full_turn"] = 38 < old < 41 and 1.22 < gain < 1.28
    # O pico da altura relativa inclui o amortecimento da câmera. Ele mede o
    # resultado na tela, não o valor exato do temporizador interno.
    old, new = cases["pitch"]["old"], cases["pitch"]["default"]
    checks["delayed_peak"] = old["frames_to_peak"] < 12 and 24 <= new["frames_to_peak"] <= 32
    checks["hold"] = new["height_28"] - old["height_28"] > 2
    checks["recenter"] = abs(new["height_final"] - old["height_final"]) < 0.15
    checks["unchanged_files"] = cs.sha256(args.exe) == exe_hash and cs.sha256(args.save) == save_hash
    report = dict(ok=all(checks.values()), checks=checks, yaw_gain=gain, release=RELEASE, stop=STOP,
                  cases=cases, exe_sha256=exe_hash, save_sha256=save_hash, embedded=args.iso is None)
    (args.out / "report.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    print(checks)
    return int(not report["ok"])


if __name__ == "__main__":
    raise SystemExit(main())
