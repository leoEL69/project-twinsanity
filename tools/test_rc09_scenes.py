"""Reproduz cada trecho uma vez e compara com a captura arquivada da versão de referência."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from campaign_start import ROOT, sha256
import test_rc08_art as art
import test_remaster_stages as stages


GROUPS = {"praia": ("praia",), "chefe": ("chefe",), "locais": stages.DEFAULTS,
          "portas": ("corredor", "batente")}
ARCHIVE = ROOT / "analysis/rc08f"


def reference(group, name, version="rc08f"):
    if version in ("rc09", "rc10"):
        base = ROOT / "analysis" / version / "cenas" / group
        report = json.loads((base / "report.json").read_text(encoding="utf8"))
        stages.require(report["ok"] and report["cases"][name]["ok"], f"Referência {version.upper()} incompleta")
        keys = art.CASES[name][1] if group in art.CASES else stages.CASES[name][-1]
        return base / name, list(keys), report
    if group in art.CASES:
        root = ARCHIVE / "arte-fixa" / group
        folder, keys = root / "atual", art.CASES[group][1]
    else:
        root = ARCHIVE / ("visao" if group == "portas" else "locais/final")
        folder, keys = root / name / "normal", stages.CASES[name][-1]
    report = json.loads((root / "report.json").read_text(encoding="utf8"))
    stages.require(report.get("ok", report.get("complete")), f"Referência incompleta em {root}")
    return folder, list(keys), report


def run(args, name, old, new, report):
    if name in art.CASES:
        start, keys = art.CASES[name]
        # O pad arquivado já solta o controle no início da fala, no ciclo 18381.
        seed = args.out / "seed"
        seed.mkdir()
        shutil.copyfile(old / "campaign.padlog", seed / "campaign.padlog")
        if start:
            shutil.copyfile(args.save, seed / f"at{start}.ps2st")
            shutil.copytree(args.save.parent / "mc-SLUS-20909", seed / "mc-SLUS-20909")
        art.render(args.exe, seed, new, start, keys, 4, True, True, iso=args.iso,
                   TE_GFX_MODEL_TRACE="1", TE_TEXTURE_TRACE="1", TE_CAMERA_TRACE="1", TE_CAMERA_REMASTER="1",
                   TE_GFX_SCENE_TRACE="1")
    else:
        if "cases" in report:
            settings = {"TE_CAMERA_REMASTER": "1", "TE_GFX_SCENE_TRACE": "1"}
            if report["cases"][name]["new"]["camera_host"]:
                settings["TE_CAMERA_TRACE"] = "1"
        else:
            settings = {**report["stages"][name]["settings"], "TE_GFX_SCENE_TRACE": "1"}
        stages.require(settings["TE_CAMERA_REMASTER"] == "1", "Referência sem correção de câmera")
        stages.play(args.exe, new, name, settings, iso=args.iso)


def digest(lines):
    return hashlib.sha256("\n".join(lines).encode("utf8")).hexdigest()


def inspect(path, stop, pad):
    log = (path / "game.log").read_text(encoding="utf8", errors="replace")
    poses = re.findall(r"^\[probe\] @\d+ pos [^\n]+", log, re.M)
    headings = re.findall(r"^\[probe\] @(\d+) pos .*? face (\([^)]+\)).*? cam (\([^)]+\)) look (\([^)]+\))", log, re.M)
    summaries = re.findall(r"^\[te.gfx\] summary: presents .*$", log, re.M)
    stages.require(summaries, f"Resumo gráfico ausente em {path}")
    # Os resumos a cada 600 quadros são cumulativos.
    counters = {k: max(sum(map(int, re.findall(rf"\b{k} (\d+)", row))) for row in summaries)
                for k in ("dropped", "refused", "failed", "missing")}
    clock = re.search(rf"clock: {stop} boundaries, {stop} fields, 0 parks, 0 late, 0 timeouts "
                      r"\(deterministic 60 Hz\); catch-up 0 boundaries, (\d+) fields dropped", log)
    host = re.findall(r"^\[camera.host\] (.+)$", log, re.M)
    draw = re.findall(r"^\[camera.draw\] .+$", log, re.M)
    harness = path / "harness"
    frames = (harness / "frames.fhash").read_text(encoding="ascii").splitlines()
    checks = dict(clock=bool(clock) and int(clock[1]) == 0, trace=bool(poses) and len(poses) == len(headings),
                  exit="--stop-at: exit 0" in log and "site; 0 traps)" in log,
                  render=all(k + " " in summaries[-1] for k in counters) and not any(counters.values()),
                  display=all(key in log for key in ("aspect 16:9", "at 4x = 2048x1792", "headless, render thread off")),
                  frames=bool(frames) and len(frames) == len({s.split(",")[0] for s in frames}))
    data = dict(checks=checks, counters=counters, fields_dropped=int(clock[1]) if clock else None,
                samples=len(poses), frames=len(frames), trace=digest(poses),
                player_direction=digest(f"{t} {face}" for t, face, _, _ in headings),
                camera_direction=digest(f"{t} {look}" for t, _, _, look in headings),
                camera_position=digest(f"{t} {cam}" for t, _, cam, _ in headings),
                state=sha256(harness / "state.trace"), audio=sha256(harness / "audio.ahash"),
                pad=sha256(path / pad), profile=sha256(path / "video.ini"), camera_host=host,
                render_camera=digest(draw) if draw else None,
                corrections=sum("corrected=1" in line for line in draw))
    return data, poses, dict(s.split(",", 1) for s in frames)


def compare(old, new, name, keys, report):
    direct = name in art.CASES
    pad = "campaign.padlog" if direct else "stage.padlog"
    a, pa, fa = inspect(old, keys[-1] + 2, pad)
    b, pb, fb = inspect(new, keys[-1] + 2, pad)
    previous = report.get("cases", {}).get(name)
    original = previous["new"] if previous else report["runs"]["atual"] if direct else report["stages"][name]
    checks = {key: a[key] == b[key] for key in ("trace", "state", "player_direction", "camera_direction",
                                                "camera_position", "audio", "pad", "profile", "camera_host")}
    checks.update(reference=a["trace"] == original["trace"] and
                  a["pad"] == (original["pad"] if previous else report["pad"] if direct else original["pad_sha256"]),
                  old_run=all(a["checks"].values()), new_run=all(b["checks"].values()),
                  frame_keys=list(fa) == list(fb),
                  captured_keys=all([int(k) for k, v in table.items() if int(v, 16)] == keys for table in (fa, fb)))
    first = next(({"old": x, "new": y} for x, y in zip(pa, pb) if x != y), None)
    if first is None and len(pa) != len(pb):
        first = dict(old=pa[len(pb):len(pb)+1], new=pb[len(pa):len(pa)+1])
    images = {}
    for key in keys:
        file = Path("harness") / f"frame_{key:06d}.ppm"
        with Image.open(old / file) as left, Image.open(new / file) as right:
            stages.require(left.size == right.size == (1920, 1080) and left.mode == right.mode == "RGB", str(file))
            src, dst = np.asarray(left), np.asarray(right)
        digests = [hashlib.sha256(x.tobytes()).hexdigest() for x in (src, dst)]
        if previous:
            valid = digests[0] == previous["frames"][str(key)]["new_rgb"]
        else:
            expected = report["frames"][str(key)] if direct else original["frames"][str(key)]
            valid = digests[0] == expected["digest"]["atual"] if direct else sha256(old / file) == expected["sha256"]
        stages.require(valid, f"Captura de referência alterada em {old / file}")
        delta = np.abs(src.astype(np.int16) - dst)
        changed = int(np.count_nonzero(np.any(delta, axis=2)))
        images[key] = dict(pixels=changed, mean_absolute=float(delta.mean()), maximum=int(delta.max()),
                           old_rgb=digests[0], new_rgb=digests[1], visible=bool(dst.std() > 1))
    checks["visible"] = all(r["visible"] for r in images.values())
    # O traço de simulação acompanha a câmera lógica. A renderização pode
    # corrigir obstruções depois desse ponto, sem alterar o controle.
    render_match = a["render_camera"] == b["render_camera"] if a["render_camera"] is not None else None
    return dict(ok=all(checks.values()), checks=checks, old=a, new=b, first_trace_difference=first,
                render_camera_matches=render_match,
                source=str(old), captures=str(new), frames=images,
                changed_frame_hashes=sum(fa.get(str(t)) != fb.get(str(t)) for t in keys),
                changed_captures=sum(r["pixels"] > 0 for r in images.values()))


def sheet(out, cases, version):
    labels = {"rc08f": ("RC08f", "RC09"), "rc09": ("RC09", "RC10"), "rc10": ("RC10", "RC11")}[version]
    w, h = 512, 288
    rows = [(name, key, scene) for name, scene in cases.items() for key in scene["frames"]]
    image = Image.new("RGB", (4*w + 16, ((len(rows)+1)//2)*(h+30)), "#111721")
    draw = ImageDraw.Draw(image)
    font = ImageFont.truetype("consola.ttf", 17)
    for i, (name, key, scene) in enumerate(rows):
        x, y = i % 2 * (2*w + 16), i // 2 * (h+30)
        for j, (title, folder) in enumerate(zip(labels, ("source", "captures"))):
            with Image.open(Path(scene[folder]) / "harness" / f"frame_{int(key):06d}.ppm") as shot:
                image.paste(shot.resize((w, h), Image.Resampling.LANCZOS), (x + j*w, y+30))
            draw.text((x + j*w + 8, y+4), f"{title}   {name}   {key}", font=font,
                      fill="#dce5f5" if j == 0 else "#6de6bf")
    image.save(out / "prancha.jpg", quality=96, subsampling=0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--group", choices=GROUPS, required=True)
    parser.add_argument("--reference", choices=("rc08f","rc09","rc10"), default="rc08f")
    for key in ("exe", "out", "iso", "save"):
        parser.add_argument("--" + key, type=Path, required=key in ("exe", "out"))
    args = parser.parse_args()
    if (args.group == "chefe") != bool(args.save):
        parser.error("--save é obrigatório apenas para chefe")
    args.out, args.exe = args.out.resolve(), args.exe.resolve(strict=True)
    args.out.mkdir(parents=True)
    report = dict(ok=False, group=args.group, exe_sha256=sha256(args.exe), embedded=not args.iso, cases={})
    if args.save:
        report["save_sha256"] = sha256(args.save)
    output = args.out / "report.json"
    for name in GROUPS[args.group]:
        old, keys, base = reference(args.group, name, args.reference)
        new = args.out / name
        report["reference_sha256"] = base.get("exe_sha256") or base["exe"]
        print("Capturando", name, flush=True)
        run(args, name, old, new, base)
        result = compare(old, new, name, keys, base)
        report["cases"][name] = result
        output.write_text(json.dumps(report, indent=2), encoding="utf8")
        print(name, result["changed_captures"], "/", len(keys), "alteradas", result["checks"], flush=True)
    sheet(args.out, report["cases"], args.reference)
    report["unchanged"] = sha256(args.exe) == report["exe_sha256"] and (
        not args.save or sha256(args.save) == report["save_sha256"])
    report["ok"] = report["unchanged"] and all(r["ok"] for r in report["cases"].values())
    output.write_text(json.dumps(report, indent=2), encoding="utf8")
    return int(not report["ok"])


if __name__ == "__main__":
    raise SystemExit(main())
