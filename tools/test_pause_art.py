"""Compara a ampliação de Totem Hokum na RC11 e na RC12.

--verify-only lê as duas execuções existentes, sem abrir o jogo. O áudio
comparado é o registro do ensaio sem dispositivo de reprodução.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import re

import numpy as np
from PIL import Image, ImageDraw, ImageFont

import test_camera_bees as bees
from campaign_start import ROOT, sha256
from test_rc09_scenes import inspect

KEYS = (5340, 5400, 5450)
STOP = 5453
RUNS = ("antes", "depois")
REGIONS = {
    "title": (600, 146, 1160, 626),
    "icon_crash": (390, 395, 540, 535),
    "icon_wumpa": (462, 140, 592, 290),
    "icon_crystal": (520, 565, 663, 818),
    "icon_shoulders": (200, 889, 414, 957),
    "font": (690, 646, 1230, 990),
    "font_hint": (90, 963, 444, 1034),
}
UI = re.compile(r"^\[te.ui\] ([0-9a-f]{16}) (title|font|icon) (\d+)x(\d+) -> (\d+)x(\d+)$", re.M)


def collect(folder, after, exe, modern, contours=False):
    harness = folder / "harness"
    meta = json.loads((folder / "run.json").read_text(encoding="utf8"))
    runtime = dict(line.split("=", 1) for line in (harness / "run.meta").read_text(encoding="utf8").splitlines()
                   if "=" in line)
    log = (folder / "game.log").read_text(encoding="utf8", errors="replace")
    data, poses, hashes = inspect(folder, STOP, "route.padlog")
    ticks = {int(m[1]): m for pose in poses if (m := bees.PROBE.match(pose))}
    keys = {k: v for k, v in hashes.items() if int(v, 16)}
    rows = UI.findall(log)
    unique = set(rows)
    pages = Counter(row[1] for row in unique)
    enabled = modern or after
    expected = {"title": 3, "icon": 38, "font": 5} if enabled else {}
    # Check the fingerprint as well as the dimensions. The translated
    # glyphs and the Totem title share their size with several other pages.
    catalog = (ROOT / "native/platform/nativeee/host/interface_detail.h").read_text(encoding="utf8")
    known = {(key, kind.lower(), w, h) for key, w, h, kind in re.findall(
        r"\{0x([0-9a-f]{16})ull,\s*(\d+),\s*(\d+),\s*Page::(\w+)\}", catalog)}
    signatures = sorted({row[0] for row in unique})
    settings = meta["settings"]
    cap = 16 if contours or (modern and after) else 0
    cache = re.findall(r"^\[te\.texture\].*?retained (\d+) B, fallback (\d+),", log, re.M)

    def valid_page(k, tag, w, h, a, b):
        scale = 4
        if cap:
            scale = 16 if (tag == "title" and h == "128") or (tag == "icon" and w == "32") else 8
        return (k, tag, w, h) in known and int(a) == scale*int(w) and int(b) == scale*int(h)

    audio = (harness / "audio.ahash").read_text(encoding="ascii").splitlines()
    checks = data["checks"]
    checks.update(
        exe=Path(meta["command"][0]).resolve() == exe and meta["exit"] == 0
            and exe.stat().st_mtime_ns <= (folder / "game.log").stat().st_mtime_ns,
        settings=meta["keys"] == list(KEYS) and meta["stop"] == STOP and settings["TE_GFX_HEADLESS"] == "1"
                 and settings["TE_GFX_QA_HD"] == "1" and settings["TE_HARNESS_SAVE"] == "1"
                 and settings.get("TE_UI_DETAIL", str(int(enabled))) == str(int(enabled)),
        completed=runtime["finalized"] == "1" and runtime["exit_status"] == "0"
                  and runtime["frame_size"] == "1920x1080" and "text9=novo jogo" in runtime["language"],
        route=data["pad"] == meta["pad"] and (folder / "route.padlog").read_text() == bees.pause_log(STOP),
        pause=all(t in ticks and ticks[t][5] == ("12" if t < 5272 else "15")
                  and ticks[t][6] == bees.AREA and ticks[t][3] == "0" for t in range(5270, STOP+1))
              and (harness / "state.trace").read_text().splitlines()[-1] == "5272,15,Paused",
        captured=sorted(map(int, keys)) == list(KEYS),
        audio_log=len(audio) > 0 and all(row.startswith(f"{n},0x") for n, row in enumerate(audio)),
        toggle=re.findall(r"^\[te.gfx\] interface art: (\d+)x \(TE_UI_DETAIL\)$", log, re.M)
               == ["4" if enabled else "0"],
        resolution=not modern or (
            settings.get("TE_TEXTURE_DETAIL") == str(cap)
            and settings.get("TE_SURFACE_DETAIL") == settings.get("TE_ACTOR_MATERIALS") == "0"
            and re.findall(r"^\[te.gfx\] high resolution textures: cap (\d+)x \(TE_TEXTURE_DETAIL\)$",
                           log, re.M) == [str(cap)]),
        cache=not modern or (len(cache) == log.count("[te.texture]") > 0
                              and all(int(n) <= 24 * 1024**2 and int(fail) == 0 for n, fail in cache)),
        contours=not contours or (
            meta.get("contours") and settings.get("TE_UI_SMOOTH") == str(int(after))
            and "texture filter title" in log and "video.texture_filter = title" in (folder / "video.ini").read_text()
            and ("UI contours on" if after else "UI contours off") in log),
        ui_pages=pages == expected and len(rows) == log.count("[te.ui]") and len(signatures) == len(unique)
                 and all(valid_page(*row) for row in rows),
        totem_pt=not enabled or {"58cfc8d131e25c1b", "7e01f448c938dc57"} <= set(signatures))
    data.update(ui_pages=pages, ui_loads=len(rows), ui_signatures=signatures, audio_records=len(audio),
                build=runtime["build_id"], keys=keys, scales=Counter(int(row[4])//int(row[2]) for row in unique),
                totem=next(([int(row[4]), int(row[5])] for row in rows if row[0] == "58cfc8d131e25c1b"), None))
    return data


def edge_energy(pixels):
    """Mean squared luminance difference between neighboring pixels."""
    luma = pixels @ np.array([.2126, .7152, .0722])
    return sum(np.square(np.diff(luma, axis=axis)).mean() for axis in (0, 1)) / 2


def roughness(pixels):
    """Relative high-frequency variation, reported alongside edge energy."""
    luma = pixels @ np.array([.2126, .7152, .0722])
    d1 = sum(np.square(np.diff(luma, axis=i)).mean() for i in (0, 1))
    d2 = sum(np.square(np.diff(luma, n=2, axis=i)).mean() for i in (0, 1))
    return round(float(d2 / max(d1, 1e-9)), 6)


def compare(root, key, board, modern, contours=False):
    path = Path("harness") / f"frame_{key:06d}.ppm"
    frames = []
    for name in RUNS:
        with Image.open(root / name / path) as image:
            if image.mode != "RGB" or image.size != (1920, 1080):
                raise ValueError(f"Captura inválida em {name}/{path}")
            frames.append(np.asarray(image, dtype=np.int16))
    delta = np.abs(frames[0] - frames[1])
    mask = np.any(delta, axis=2)
    regions = {}
    for name, (x, y, r, b) in REGIONS.items():
        area = np.s_[y:b, x:r]
        before, after = (edge_energy(frame[area]) for frame in frames)
        regions[name] = dict(changed=int(mask[area].sum()), pixels=int(mask[area].size),
                             mean_absolute=round(float(delta[area].mean()), 4), maximum=int(delta[area].max()),
                             roughness=[roughness(frame[area]) for frame in frames],
                             energy=[round(float(v), 3) for v in (before, after)],
                             energy_percent=round(float(100*(after/before-1)), 3) if before else None)
    # Exclude the bottom HUD from the left and right background witnesses.
    margins = mask[:94].sum() + mask[94:885, :290].sum() + mask[94:885, 1630:].sum()
    if key == 5400:
        font = ImageFont.truetype("segoeui.ttf", 19)
        draw = ImageDraw.Draw(board)
        labels = ("RC11 · 4×", "RC12 · até 16×") if modern else ("RC10 · 2×", "RC11 · 4×")
        if contours:
            labels = ("RC12 · até 16×", "RC13 · até 16×")
        for column, (src, label) in enumerate(zip((*frames, np.minimum(delta*8, 255)),
                                                 (*labels, "Diferença ampliada 8×"))):
            x = column * 712 + 10
            draw.text((x, 6), label, fill="#ffdb93", font=font)
            image = Image.fromarray(src.astype("uint8"))
            # Measurements use tight regions. Show the whole title and all
            # labels in the review, including the longer autosave option.
            board.paste(image.crop((540, 146, 1232, 636)), (x, 38))
            board.paste(image.crop((385, 382, 555, 542)), (x, 540))
            board.paste(image.crop((450, 130, 607, 290)), (x+182, 540))
            crystal = image.crop((500, 565, 680, 825)).resize((111, 160), Image.Resampling.LANCZOS)
            board.paste(crystal, (x+351, 540))
            board.paste(image.crop((201, 892, 419, 961)), (x+474, 545))
            board.paste(image.crop((1499, 892, 1717, 961)), (x+474, 626))
            menu = image.crop((500, 644, 1414, 994)).resize((692, 265), Image.Resampling.LANCZOS)
            board.paste(menu, (x, 712))
    return dict(changed=int(mask.sum()), background_changed=int(margins),
                mean_absolute=round(float(delta.mean()), 4), maximum=int(delta.max()), regions=regions,
                images={name: sha256(root / name / path) for name in RUNS})


def verify(out, exe):
    root = out / "pausa-bees"
    meta = [json.loads((root/name/"run.json").read_text(encoding="utf8")) for name in RUNS]
    modern = any("TE_TEXTURE_DETAIL" in run["settings"] for run in meta)
    contours = any(run.get("contours") for run in meta)
    runs = {name: collect(root / name, name == "depois", exe, modern, contours) for name in RUNS}
    old, new = (runs[name] for name in RUNS)
    board = Image.new("RGB", (2136, 987), "#121921")
    frames = {str(t): compare(root, t, board, modern, contours) for t in KEYS}
    checks = {key: old[key] == new[key] for key in ("trace", "camera_position", "camera_direction",
              "player_direction", "render_camera", "state", "audio", "profile", "pad", "build")}
    checks.update({name: all(data["checks"].values()) for name, data in runs.items()})
    checks.update(pause=all(data["checks"]["pause"] for data in runs.values()),
                  ui_pages=all(data["checks"]["ui_pages"] for data in runs.values()),
                  backgrounds=all(row["background_changed"] == 0 for row in frames.values()),
                  distinct=all(old["keys"].get(k) != new["keys"].get(k) for k in frames))
    if modern:
        checks["same_pages"] = old["ui_signatures"] == new["ui_signatures"]
        checks["totem_scale"] = (old["totem"] == ([2048, 2048] if contours else [512, 512])
                                 and new["totem"] == [2048, 2048])
        if contours:
            checks["smoother"] = all(
                region["roughness"][1] < region["roughness"][0] and region["energy"][1] > .45*region["energy"][0]
                for frame in frames.values() for name, region in frame["regions"].items()
                if name in ("title", "icon_wumpa", "icon_crash", "icon_crystal"))
            # Button legends are part of the font page. Only the illustration
            # and pictorial icons are processed by the directional filter.
            checks["font"] = all(frame["regions"][name]["changed"] == 0 for frame in frames.values()
                                 for name in ("font", "font_hint", "icon_shoulders"))
        else:
            checks["edge_contrast"] = all((region["energy_percent"] or 0) > 0
                                          for frame in frames.values() for region in frame["regions"].values())
    for group in (("title", "icon") if contours else ("title", "icon", "font")):
        checks[group] = all(reg["changed"] > reg["pixels"]*.01 for row in frames.values()
                            for name, reg in row["regions"].items() if name.startswith(group)
                            and not (contours and name == "icon_shoulders"))
    board.save(out / "pausa.png")
    return dict(ok=all(checks.values()), exe_sha256=sha256(exe), checks=checks, runs=runs, frames=frames,
                comparison="RC12/RC13" if contours else "RC11/RC12" if modern else "RC10/RC11",
                regions=REGIONS, stop=STOP, pause=5272, area=bees.AREA)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--exe", type=Path)
    parser.add_argument("--iso", type=Path)
    parser.add_argument("--contours", action="store_true", help="Compara os contornos da RC12 e da RC13 no filtro do jogo")
    parser.add_argument("--verify-only", action="store_true", help="Reutiliza os pares antes/depois em pausa-bees")
    args = parser.parse_args()
    out = args.out.resolve()
    if args.verify_only and not args.exe:
        meta = json.loads((out / "pausa-bees/antes/run.json").read_text(encoding="utf8"))
        args.exe = Path(meta["command"][0])
    args.exe = (args.exe or ROOT / "PC/Crash Twinsanity.exe").resolve(strict=True)
    if not args.verify_only:
        out.mkdir(parents=True, exist_ok=False)
        args.keys, args.stop, args.stick, args.inverted, args.camera = KEYS, STOP, False, False, 1
        for name in RUNS:
            after = name == "depois"
            bees.run(args, out / "pausa-bees" / name, pause_art=True,
                     pause_resolution=16 if args.contours or after else 0,
                     contours=after if args.contours else None)
    report = verify(out, args.exe)
    (out / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
    print(report["checks"], flush=True)
    return int(not report["ok"])


if __name__ == "__main__":
    raise SystemExit(main())
