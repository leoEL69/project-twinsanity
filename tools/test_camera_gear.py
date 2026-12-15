"""Reproduz a passagem da câmera pelo eixo da primeira engrenagem em Ice Climb.

Use --against para confirmar que o trajeto e as entradas continuam iguais aos
da referência. --require-smooth verifica também a saída da oclusão na imagem.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess

from campaign_start import ROOT, read_pad, sha256
from test_camera_bees import fields
from test_checkpoint_menu_routes import padlog
from test_rc14_routes import camera
from test_remaster_stages import PROFILE, PROBE, graphics, require, sheet


AREA = r"levels\ice\iceclimb\bergint"
KEYS = (3100, 3165, 3330, 3550, 3650, 3675, 3695, 3698,
        3699, 3700, 3701, 3702, 3703, 3710, 3760, 3800)
START, STOP = 3110, KEYS[-1]


def controls():
    menu, _ = padlog(8, 3)
    # Double jump up the three platforms. The checkpoint faces straight
    # ahead, unlike the running approach recorded during the campaign.
    pad = {}
    for t, x, release in ((2785, 139, 2821), (2861, 122, 2902), (2942, 122, 2986)):
        for delta, button in ((0, "4000"), (10, "0000"), (24, "4000"), (34, "0000")):
            pad[t + delta] = f"{button} {x} 1 128 128"
        pad[release] = "0000 128 128 128 128"
    pad[2760] = "0000 139 1 128 128"
    # Turn onto the gear and release the stick. The gear itself carries
    # Crash across the obstruction, without any right-stick movement.
    route = read_pad(ROOT / "analysis/campaign-start/new-game.padlog")
    pad.update((3034 + k - 124130, v) for k, v in route.items() if 124130 <= k <= 124260)
    require(pad[3164] == "0000 128 128 128 128", "Fim da rota incorreto")
    return menu + "".join(f"{k} {pad[k]}\n" for k in sorted(pad))


def run(args):
    out = args.out
    out.mkdir(parents=True)
    for sub in ("mc", "mc-SLUS-20909", "mods", "harness"):
        (out / sub).mkdir()
    (out / "mc-SLUS-20909/campaign.clear").write_text("Twinsanity 24\n", encoding="ascii")
    (out / "video.ini").write_text(PROFILE, encoding="ascii")
    (out / "stage.padlog").write_text(controls(), encoding="ascii")
    cmd = [str(args.exe), "--config", "video.ini", "--mc-dir", "mc", "--mods-dir", "mods",
           "--play-pad", "stage.padlog", "--trace-player", "1", "--disc-speed", "console",
           "--text-language", "portuguese", "--speech-language", "english", "--no-kbm",
           "--no-sdl-input", "--no-audio", "--skip-movies", "--stop-at", str(STOP + 2),
           "--harness-out", "harness", "--deterministic"]
    if args.iso:
        cmd += ["--iso", str(args.iso.resolve(strict=True))]
    settings = dict(TE_GFX_HEADLESS="1", TE_GFX_QA_HD="1", SDL_AUDIODRIVER="dummy",
                    TE_HARNESS_KEYS=",".join(map(str, KEYS)), TE_HARNESS_SAVE="1",
                    TE_CAMERA_TRACE="1", TE_CAMERA_REMASTER="1")
    settings.update(graphics(args.env))
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("TE_")}
    env.update(settings)
    startup = subprocess.STARTUPINFO()
    startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startup.wShowWindow = subprocess.SW_HIDE
    with (out / "game.log").open("wb") as log:
        subprocess.run(cmd, cwd=out, env=env, stdout=log, stderr=subprocess.STDOUT, check=True,
                       startupinfo=startup, creationflags=subprocess.CREATE_NO_WINDOW, timeout=180)
    (out / "run.json").write_text(json.dumps(dict(command=cmd, environment=settings), indent=2))


def measure(out):
    text = (out / "game.log").read_text(encoding="latin1")
    require(f"[practice] chapter=8 checkpoint=3 chunk={AREA} place=0" in text, "Destino incorreto")
    require(f"--stop-at {STOP + 2} reached" in text, "Reprodução incompleta")
    trace = hashlib.sha256()
    scale, lens = None, None
    size = {}
    frames = {}
    for line in text.splitlines():
        if line.startswith("[camera.framing] frame="):
            scale = fields(line)["scale"]
        if line.startswith("[camera.draw] frame="):
            lens = fields(line)
        probe = PROBE.match(line)
        if not probe:
            continue
        t = int(probe[1])
        if KEYS[0] <= t <= STOP:
            require(probe[3] == "0" and probe[5] == "12" and probe[6] == AREA,
                    f"Percurso interrompido em {t}")
            trace.update((line + "\n").encode())
            if t in KEYS:
                image = out / "harness" / f"frame_{t:06d}.ppm"
                frames[str(t)] = dict(file=image.name, pos=probe[2], sha256=sha256(image))
            if t >= START:
                require(lens and scale and scale > 0, f"Sem câmera em {t}")
                # Screen-space size also depends on the projection. A sudden
                # dolly can be hidden by a simultaneous change in field of view.
                size[t] = scale / math.dist(lens["eye"], lens["new"])
        lens, scale = None, None
    require(len(size) == STOP - START + 1 and len(frames) == len(KEYS), "Captura incompleta")
    require(math.dist(list(map(float, frames["3700"]["pos"].split())), (12.67, -44.30, -4.88)) < .2,
            "A rota não atingiu o ponto de oclusão")
    metrics = camera(out, START, STOP)
    step, tick = max((abs(size[t] / size[t - 1] - 1), t) for t in range(START + 1, STOP + 1))
    metrics["size_step_percent"] = dict(value=round(step * 100, 3), tick=tick)
    return dict(pad_sha256=sha256(out / "stage.padlog"), trace=trace.hexdigest(),
                metrics=metrics, frames=frames)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, default=ROOT / "PC/Crash Twinsanity.exe")
    parser.add_argument("--iso", type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--env", action="append", default=[])
    parser.add_argument("--against", type=Path)
    parser.add_argument("--require-smooth", action="store_true")
    args = parser.parse_args()
    args.exe = args.exe.resolve(strict=True)
    args.out = args.out.resolve()
    run(args)
    rec = measure(args.out)
    rec["exe_sha256"] = sha256(args.exe)
    groups = []
    if args.against:
        old = json.loads((args.against / "report.json").read_text(encoding="utf8"))
        for key in ("pad_sha256", "trace"):
            require(old[key] == rec[key], f"{key} divergiu da referência")
        rec["previous"] = old["metrics"]
        print("Antes", old["metrics"])
    for i in range(0, len(KEYS), 4):
        group = [str(t) for t in KEYS[i:i+4]]
        if args.against:
            groups.append(("antes", args.against, {k: old["frames"][k] for k in group}))
        groups.append(("atual", args.out, {k: rec["frames"][k] for k in group}))
    sheet(args.out / "prancha.jpg", groups)
    (args.out / "report.json").write_text(json.dumps(rec, indent=2), encoding="utf8")
    metrics = rec["metrics"]
    print("Atual", metrics)
    if args.require_smooth:
        require(metrics["lens_step"]["value"] < .6, "Deslocamento brusco da câmera")
        require(metrics["size_step_percent"]["value"] < 10, "Zoom brusco na engrenagem")


if __name__ == "__main__":
    main()
