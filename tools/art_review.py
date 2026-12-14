"""Pranchas de inspeção das capturas da campanha. Os arquivos PPM do jogo ficam intactos."""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from campaign_start import ROOT


def summarize(path, box):
    with Image.open(path) as original:
        if original.size != (1920, 1080):
            raise ValueError(f"Resolução inesperada {original.size} em {path}")
        frame = original.crop(box)
    arr = np.asarray(frame)
    y = np.asarray(frame.convert("L"))
    metrics = dict(sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                   mean_rgb=[round(float(v), 2) for v in arr[::4, ::4].mean(axis=(0, 1))],
                   luma=[float(v) for v in np.percentile(y[::2, ::2], [1, 10, 50, 90, 99])],
                   near_black=round(float((y < 5).mean()), 5), near_white=round(float((y > 250).mean()), 5))
    return frame, metrics


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("--plan", type=Path, default=ROOT / "analysis/rc07/arte/roteiro.json")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--pages", type=int, nargs="+")
    parser.add_argument("--detail", type=int, nargs="+", help="Copiar o quadro completo para PNG, sem redimensionar")
    parser.add_argument("--wide", action="store_true")
    parser.add_argument("--final", action="store_true", help="Verificar presença de todas as imagens e gerar índice")
    args = parser.parse_args()
    out = args.out or args.run / "review"
    out.mkdir(parents=True, exist_ok=True)
    data = json.loads(args.plan.read_text(encoding="utf-8"))
    frames = data["frames"]
    sources = {t: args.run / "harness" / f"frame_{t:06d}.ppm" for t in frames}
    if args.detail:
        for t in args.detail:
            with Image.open(sources[t]) as image:
                image.save(out / f"detail-{t}.png")
        return
    if sorted(sources) != frames:
        raise ValueError("O roteiro deve ter chaves únicas em ordem cronológica")
    segments = {t: s for s in data["segments"] for t in s["frames"]}
    if set(segments) != set(frames):
        raise ValueError("Há capturas sem estado ou área")
    font = ImageFont.truetype("consola.ttf", 15)
    width, height = (384, 216) if args.wide else (320, 240)
    box = (0, 0, 1920, 1080) if args.wide else (240, 0, 1680, 1080)
    index = []
    missing = []
    for i in range(0, len(frames), 16):
        page = i // 16 + 1
        ids = frames[i:i + 16]
        basename = out / f"page-{page:02d}"
        if not args.final and args.pages and page not in args.pages:
            continue
        if not args.final and not args.pages and basename.with_suffix(".json").exists():
            continue
        absent = [t for t in ids if not sources[t].is_file() or sources[t].stat().st_size != 6220817]
        if absent:
            missing.extend(absent)
            if not args.final:
                continue
        panel = Image.new("RGB", (4 * width, (height + 25) * ((len(ids) + 3) // 4)), "#11151d")
        draw = ImageDraw.Draw(panel)
        rows = []
        for slot, t in enumerate(ids):
            x, y = slot % 4 * width, slot // 4 * (height + 25)
            s = segments[t]
            label = f"{t:06d}  {s['path'].split(chr(92))[-1]}  {s['state']}"
            draw.text((x + 7, y + height + 4), label, fill="#f1eff7", font=font)
            if t in absent:
                draw.text((x + 16, y + 25), "Sem captura", fill="#ffa77b", font=font)
                continue
            image, measures = summarize(sources[t], box)
            panel.paste(image.resize((width, height), Image.Resampling.LANCZOS), (x, y))
            rows.append(dict(page=page, tick=t, visit=s["visit"], path=s["path"], state=s["state"], **measures))
        panel.save(basename.with_suffix(".jpg"), quality=94, subsampling=0)
        basename.with_suffix(".json").write_text(json.dumps(rows, indent=2), encoding="utf8")
        index.extend(rows)
        print(page, ids[0], ids[-1], len(rows), flush=True)
    if args.final:
        summary = dict(expected=len(frames), captured=len(index), missing=missing, frames=index,
                       paths=len({r["path"] for r in index}), visits=len({r["visit"] for r in index}),
                       dark=[r["tick"] for r in index if r["near_black"] > .94],
                       bright=[r["tick"] for r in index if r["near_white"] > .94])
        (out / "index.json").write_text(json.dumps(summary, indent=2), encoding="utf8")
        return int(bool(missing))


if __name__ == "__main__":
    raise SystemExit(main())
