"""Capturas breves de cenários no executável NTSC-U de Windows.

Abre o seletor integrado pelos menus, com cartão isolado de campanha concluída, e move
o personagem pelo controle. Não usa estados rápidos, alterações de save
ou comandos de progresso. Cada execução exige uma pasta de saída nova.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from campaign_start import EXE, ROOT, read_pad, sha256


# Row in the built-in level selector, PlayState.character, chunk, pad, pictures.
# Each pad change is (boundary, LX, LY[, buttons]). Neutral holds until changed.
WALK = [(2760, 128, 0), (2845, 128, 128), (2900, 255, 128), (2950, 128, 128)]
DOOR = [(2760, 0, 101), (2806, 128, 128), (2870, 255, 128), (2873, 214, 10)]
DEFAULTS = ("escola", "sala", "laboratorio", "nina", "cortex", "ilha")
CORRIDOR = r"school\rooftop\roofcor2"
CASES = {
    "escola": (13, 0, r"school\sch_hub\sch_hub", WALK, (2772, 2818, 2855, 2930)),
    "sala": (15, 0, r"school\crash\crashent", WALK, (2788, 2810, 2841, 2929)),
    "laboratorio": (7, 0, r"ice\hub\labext", WALK[:2], (2764, 2786, 2816, 2842)),
    "nina": (16, 3, r"school\rooftop\roof01",
             [(2760, 128, 0), (2779, 128, 0, 0x4000), (2786, 128, 0), (2808, 128, 128)],
             (2763, 2776, 2792, 2807)),
    "cortex": (17, 1, r"school\madame\amberly", WALK, (2765, 2800, 2855, 2930)),
    "ilha": (18, 0, r"altearth\hub\alta", WALK, (2767, 2814, 2855, 2930)),
    "batente": (17, 1, CORRIDOR, DOOR + [(2933, 47, 1), (3019, 128, 128), (3080, 128, 255)],
                (3172, 3210, 3235, 3300)),
    "corredor": (17, 1, CORRIDOR, DOOR + [(2933, 35, 1), (3019, 128, 128), (3080, 200, 255)],
                 (3180, 3215, 3240, 3300)),
}
PROFILE = """video.aspect = 16:9
video.scale = 4
video.fullscreen = borderless
video.fit_mode = fit
video.texture_filter = bilinear
video.frame_rate = 60
video.vsync = off
video.interp = off
game.camera_invert_x = on
game.camera_invert_y = on
game.camera_precision = off
game.slide_steering = fixed
game.text_language = portuguese
game.speech_language = english
"""
PROBE = re.compile(r"^\[probe\] @(\d+) pos \(([^)]+)\).*?dead (\d+) cam \(([^)]+)\).*?gstate (\d+) chunk (\S+) ")


def require(value, message):
    if not value:
        raise RuntimeError(message)


def graphics(values):
    result = {}
    for item in values:
        key, sep, value = item.partition("=")
        if (not sep or not re.fullmatch(r"TE_[A-Z0-9_]+", key) or not value
                or key.startswith(("TE_HARNESS_", "TE_QA_", "TE_AUDIO_", "TE_TEST_", "TE_CUTSCENE_"))
                or key in {"TE_GFX_HEADLESS", "TE_GFX_QA_HD", "TE_GFX_NO_DRAW"}):
            raise ValueError(f"Variável de comparação inválida {item!r}")
        result[key] = value
    return result


def controls(row, steps, stop):
    # The title of the USA disc differs from the PAL menu fixture by 18 fields.
    src = ROOT / "native/fixtures/padlogs/level_select_row16.padlog"
    # Open the intermediate chapter page earlier so that the final confirm
    # still happens on the exact tick used by the original approach.
    pad = {tick + (18 if 1 < tick < 1400 else -58 if tick >= 1400 else 0): value
           for tick, value in read_pad(src).items() if tick < 1708}
    for i in range(row + 1):
        t = 1650 + 12 * i
        pad[t] = ("0040" if i < row else "4000") + " 128 128 128 128"
        pad[t + 4] = "0000 128 128 128 128"
    pad[t+76] = "4000 128 128 128 128"
    pad[t+80] = "0000 128 128 128 128"
    for t, lx, ly, *buttons in steps:
        if t <= stop:
            pad[t] = f"{buttons[0] if buttons else 0:04x} {lx} {ly} 128 128"
    if steps[:len(DOOR)] == DOOR:
        # Walk back from Amberly to the rooftop. Replay the short turn from
        # the campaign in this room, approaching from two different angles.
        turn = read_pad(ROOT / "analysis/campaign-start/new-game.padlog")
        pad.update((3159 + t - 376690, v) for t, v in turn.items() if 376690 <= t <= 376764)
    return ("# twinsanityevolved padlog v1\n# text-language=portuguese\n# speech-language=english\n"
            + "".join(f"{k} {pad[k]}\n" for k in sorted(pad)))


def play(exe, out, name, changes, *, iso=None, linked=None):
    row, character, target, steps, keys = CASES[name]
    stop = keys[-1] + 2
    out.mkdir(parents=True)
    for sub in ("mc", "mods", "harness"):
        (out / sub).mkdir()
    card = out / "mc-SLUS-20909"
    card.mkdir()
    (card / "campaign.clear").write_text("Twinsanity 24\n", encoding="ascii")
    (out / "video.ini").write_text(PROFILE, encoding="ascii")
    (out / "stage.padlog").write_text(controls(row, steps, stop), encoding="ascii")
    cmd = [str(exe), "--config", "video.ini", "--mc-dir", "mc", "--mods-dir", "mods",
           "--play-pad", "stage.padlog", "--trace-player", "1", "--trace-state", "--disc-speed", "console",
           "--text-language", "portuguese", "--speech-language", "english", "--no-kbm", "--no-sdl-input",
           "--no-audio", "--skip-movies", "--stop-at", str(stop), "--harness-out", "harness", "--deterministic"]
    if iso:
        cmd.extend(["--iso", str(iso.resolve(strict=True))])
    settings = dict(TE_GFX_HEADLESS="1", TE_GFX_QA_HD="1", SDL_AUDIODRIVER="dummy",
                    TE_CUTSCENE_STATE="15", TE_HARNESS_KEYS=",".join(map(str, keys)),
                    TE_HARNESS_SAVE="1", TE_TEXTURE_TRACE="1")
    settings.update(changes)
    env = {k: v for k, v in os.environ.items() if not k.startswith("TE_")}
    env.update(settings)
    startup = subprocess.STARTUPINFO()
    startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startup.wShowWindow = subprocess.SW_HIDE
    with (out / "game.log").open("wb") as log:
        result = subprocess.run(cmd, cwd=out, env=env, stdout=log, stderr=subprocess.STDOUT,
                                startupinfo=startup, creationflags=subprocess.CREATE_NO_WINDOW, timeout=180)
    meta = dict(command=cmd, environment=settings, exit=result.returncode, pad_sha256=sha256(out / "stage.padlog"))
    (out / "run.json").write_text(json.dumps(meta, indent=2), encoding="utf8")
    lines = (out / "game.log").read_text(encoding="utf8", errors="replace").splitlines()
    entry = "levels\\" + (CASES["cortex"][2] if target == CORRIDOR else target)
    target = "levels\\" + target
    for needle in (f"[practice] chapter={row} checkpoint=0 chunk={entry} place=65535", "[campaign] clear=1",
                   "aspect 16:9", "at 4x = 2048x1792", "headless, render thread off", f"--stop-at {stop} reached"):
        require(any(needle in line for line in lines), f"{out} sem confirmação de {needle!r}")
    require(result.returncode == 0, f"Erro ao reproduzir {out}")
    probes, active = {}, []
    for line in lines:
        hit = PROBE.match(line)
        if hit:
            probes[int(hit[1])] = hit
        if line.startswith("[cs.state] {"):
            header, sep, _ = line[11:].partition(',"chunks":')
            sample = json.loads(header + ("}" if sep else ""))
            if sample["gs"] == 12:
                active.append((sample["b"], (sample["play"] >> 8) & 15))
    require(active and active[0][0] <= keys[0], f"Fase não iniciou em {out}")
    require(all(actor == character for _, actor in active), f"Personagem incorreto em {out}")
    require(all(t in probes and probes[t][3] == "0" and probes[t][5] == "12"
                for t in range(active[0][0], stop + 1)), f"Controle interrompido em {out}")
    frames = {}
    for t in keys:
        probe = probes[t]
        expected = "levels\\" + linked[1] if linked and t >= linked[0] else target
        require(probe[6] == expected, f"Local incorreto em {out} no ciclo {t}")
        image = out / "harness" / f"frame_{t:06d}.ppm"
        with Image.open(image) as im:
            require(im.size == (1920, 1080) and im.mode == "RGB", f"Tamanho incorreto em {image}")
            pixels = np.asarray(im)
            require(int(pixels.max()) > 30 and pixels.std() > 1, f"Imagem vazia em {image}")
        frames[str(t)] = dict(file=image.name, sha256=sha256(image), pos=probe[2], camera=probe[4], chunk=probe[6])
    for field in ("pos", "camera", "sha256"):
        require(len({f[field] for f in frames.values()}) >= 2, f"Sem movimento de {field} em {out}")
    trace = hashlib.sha256("\n".join(v.string for v in probes.values()).encode()).hexdigest()
    return dict(row=row, character=character, playing=active[0][0], chunk=target, frames=frames,
                pad_sha256=meta["pad_sha256"], trace=trace, settings=changes)


def compare(current, reference, frames, previous):
    require(list(frames) == list(previous), "Quadros diferentes entre os dois perfis")
    stats = {}
    for key, record in frames.items():
        a = current / "harness" / record["file"]
        b = reference / "harness" / previous[key]["file"]
        require(sha256(b) == previous[key]["sha256"], f"Referência mudou em {b}")
        with Image.open(a) as src, Image.open(b) as ref:
            delta = np.abs(np.asarray(src, dtype=np.int16) - np.asarray(ref, dtype=np.int16))
        changed = np.any(delta, axis=2)
        stats[key] = dict(changed=int(changed.sum()), mean_absolute=float(delta.mean()), maximum=int(delta.max()),
                          position_matches=record["pos"] == previous[key]["pos"],
                          camera_matches=record["camera"] == previous[key]["camera"])
    return stats


def sheet(path, groups):
    width, height = 448, 252
    review = Image.new("RGB", (4 * width, len(groups) * (height + 26)), "#10141b")
    draw = ImageDraw.Draw(review)
    font = ImageFont.truetype("consola.ttf", 16)
    for j, (label, folder, frames) in enumerate(groups):
        for i, (key, frame) in enumerate(frames.items()):
            x, y = i * width, j * (height + 26)
            with Image.open(folder / "harness" / frame["file"]) as img:
                review.paste(img.resize((width, height), Image.Resampling.LANCZOS), (x, y))
            draw.text((x + 8, y + height + 3), f"{label}   {key}", font=font, fill="#ecf3fa")
    review.save(path, quality=96, subsampling=0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, default=EXE)
    parser.add_argument("--iso", type=Path, help="Disco local opcional em compilações sem pacote")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--only", nargs="+", choices=tuple(CASES), default=DEFAULTS,
                        help="As seis áreas são o padrão. Para as oclusões use --only batente corredor")
    parser.add_argument("--env", action="append", default=[], metavar="TE_NOME=VALOR",
                        help="Ajuste para todas as execuções, repetível")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--compare-env", action="append", default=[], metavar="TE_NOME=VALOR",
                       help="Renderiza também uma referência com estas diferenças, repetível")
    group.add_argument("--against", type=Path, help="Compara com os resultados de uma pasta anterior")
    args = parser.parse_args()
    current = graphics(args.env)
    other = {**current, **graphics(args.compare_env)}
    exe = args.exe.resolve(strict=True)
    out = args.out.resolve()
    prior = None
    if args.against:
        prior = json.loads((args.against / "report.json").read_text(encoding="utf8"))
        require(prior["complete"] and set(args.only) <= set(prior["stages"]), "Referência incompleta")
    out.mkdir(parents=True)
    report = dict(exe=str(exe), exe_sha256=sha256(exe), complete=False, stages={},
                  comparison_sha256=prior["exe_sha256"] if prior else None)
    group_rows = []
    for name in dict.fromkeys(args.only):
        print("Capturando", name, flush=True)
        current_dir = out / name / "normal"
        stage = play(exe, current_dir, name, current, iso=args.iso)
        if prior or args.compare_env:
            if prior:
                old_dir = args.against / name / "normal"
                old = prior["stages"][name]
            else:
                old_dir = out / name / "anterior"
                old = play(exe, old_dir, name, other, iso=args.iso)
            require(stage["pad_sha256"] == old["pad_sha256"], "Os comandos de controle mudaram")
            stage["comparison"] = dict(source=str(old_dir), same_trace=stage["trace"] == old["trace"],
                                       settings=old["settings"], frames=compare(current_dir, old_dir,
                                                                                stage["frames"], old["frames"]))
            group_rows.append((name + " anterior", old_dir, old["frames"]))
        group_rows.append((name, current_dir, stage["frames"]))
        report["stages"][name] = stage
        (out / "report.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    sheet(out / "prancha.jpg", group_rows)
    require(sha256(exe) == report["exe_sha256"], "Executável alterado durante o teste")
    report["complete"] = True
    (out / "report.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    print("Pronto", out, flush=True)


if __name__ == "__main__":
    main()
