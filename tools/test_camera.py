"""Mede a visão no jogo com a câmera da praia e um INI próprio em cada ensaio."""
import argparse
from datetime import datetime
import json
import math
from pathlib import Path
import re
import struct

import campaign_start as cs

BASE = cs.OUT / "camera"
STOP = 2730
START = 2668
BEGIN = 2700
BEACH = cs.ROOT / "PC/userdata/treino/Praia.ps2st"
DIRECTIONS = dict(neutral=(128,128), right=(255,128), left=(0,128), up=(128,0), down=(128,255))
# O primeiro par é a orientação esperada, o último campo indica se o INI inclui as opções.
PROFILES = dict(none=(True, True, False), legacy=(True, True, False), default=(False, False, False),
                direct=(False, False, True), inverted=(True, True, True),
                x=(True, False, True), y=(False, True, True))


def ram(path):
    with path.open("rb") as f:
        magic, version, count, tick = struct.unpack("<8sIIQ8x", f.read(32))
        if (magic, version, tick) != (b"PS2SAVE1", 2, STOP):
            raise ValueError(f"Estado incompatível em {path}")
        for _ in range(count):
            tag, size = struct.unpack("<4s12xQ", f.read(24))
            if tag == b"RAM0":
                data = f.read(size)
                if len(data) == 32 * 1024 * 1024:
                    return data
                raise ValueError("RAM0 incompleta")
            f.seek(size, 1)
    raise ValueError(f"Sem RAM0 em {path}")


def settings(profile):
    x, y, enabled = PROFILES[profile]
    text = "game.text_language = english\ngame.speech_language = english\ngame.slide_steering = retail\n"
    if profile != "legacy":
        text += "video.scale = 1\nvideo.frame_rate = 60\nvideo.texture_filter = title\nvideo.interp = off\n"
    if enabled:
        for key, flag in (("x", x), ("y", y)):
            text += f"game.camera_invert_{key} = {'on' if flag else 'off'}\n"
    return text


def play(out, profile, exe, iso, beach=BEACH):
    out.mkdir(parents=True, exist_ok=False)
    ini = out / "test.ini"
    if profile != "none":
        ini.write_text(settings(profile), encoding="ascii")
    launch = cs.LAUNCH
    try:
        if profile != "none":
            cs.LAUNCH = launch.replace("--config none", "--config ../test.ini")
        for name, (rx, ry) in DIRECTIONS.items():
            pad = {START+1: "0000 128 128 128 128", BEGIN: f"0000 128 128 {rx} {ry}"}
            if cs.run(out / name, pad, STOP, saves=(STOP,), state=beach, iso=iso, exe=exe):
                raise RuntimeError(f"Falha do jogo em {out / name}")
    finally:
        cs.LAUNCH = launch


def inspect(out, no_config=False):
    log = (out / "stderr.log").read_text(encoding="utf-8", errors="replace")
    check = cs.inspect_run(out, STOP)
    probes = [s for s in log.splitlines() if s.startswith("[probe] @") and " pos (" in s]
    pos = {re.search(r" pos \((.*?)\)", s)[1] for s in probes}
    chunks = re.findall(r"\[probe\] @\d+ chunk (0x[0-9A-Fa-f]+) 'levels\\earth\\hub\\beach'", log)
    last = check["last"]
    if not chunks or last is None:
        raise ValueError(f"Sem amostra final da praia em {out}")
    data = ram(out / f"at{STOP}.ps2st")
    # te_probe.cpp usa as linhas 0 e 2 da matriz do chunk para lateral e frente.
    m = struct.unpack_from("<16f", data, int(chunks[-1],16) + 0x10)
    right, forward, camera = m[:3], m[8:11], m[12:15]
    # O texto do monitor trunca cada componente a uma casa decimal.
    values = tuple(map(float, re.search(r" cam \((.*?)\) look \((.*?)\)", last)[1].split()))
    # O port nativo conserva a tabela original das classes PAL. O disco fornecido é NTSC-U.
    rigs = {}
    for hit in re.finditer(re.escape(struct.pack("<I",0x2F37A0)), data):
        base = hit.start()-0x30
        if base >= 0 and base % 16 == 0 and base + 0x700 <= len(data):
            raw = struct.unpack_from("<5f", data, base + 0x60)
            rigs[f"0x{base:08X}"] = list(raw)
    checks = dict(check["checks"])
    config_ok = ("settings none," in log and "display: aspect auto, fit 1, scale 1x" in log
                 if no_config else "settings ../test.ini," in log and "slide steering retail" in log)
    checks.update(ini_used=config_ok,
                  loaded=f"(boundary {START}, " in log and "savestate: loaded " in log,
                  tracking=len(probes)==STOP-START and all(" gstate 12 " in s for s in probes),
                  stationary=len(pos)==1, camera_matches_probe=all(abs(a-b)<0.101 for a,b in zip(camera,values)),
                  basis=abs(math.hypot(*forward)-1)<0.01 and abs(math.hypot(*right)-1)<0.01,
                  only_beach=len(check["chunks"])==1, rig=bool(rigs))
    return dict(right=right, forward=forward, camera=camera, raw_axes=rigs, checks=checks,
                pos=sorted(pos), last=last, pad_sha256=check["pad_sha256"])


def dot(x,y):
    return sum(a*b for a,b in zip(x,y))


def pitch(f):
    return math.degrees(math.atan2(f[1], math.hypot(f[0],f[2])))


def report(out, profile):
    rows = {name: inspect(out / name, profile == "none") for name in DIRECTIONS}
    base = rows["neutral"]
    forward = base["forward"][::2]
    lateral = base["right"][::2]
    x, y, _ = PROFILES[profile]
    ini = out / "test.ini"
    checks = {"ini": not ini.exists() if profile=="none" else ini.read_text(encoding="ascii")==settings(profile)}
    for name, row in rows.items():
        look = row["forward"]
        yaw = math.degrees(math.atan2(dot(look[::2],lateral)/math.hypot(*lateral),
                                      dot(look[::2],forward)/math.hypot(*forward)))
        dy = pitch(look) - pitch(base["forward"])
        row["yaw_right_deg"] = round(yaw,4)
        row["pitch_up_deg"] = round(dy,4)
        checks[name+"_run"] = all(row["checks"].values()) and row["pos"]==base["pos"]
        if name == "neutral":
            checks["neutral_raw"] = all(max(map(abs,v)) < 0.05 for v in row["raw_axes"].values())
            continue
        horizontal = name in ("right","left")
        sign = 1 if name in ("right","up") else -1
        inverted = x if horizontal else y
        main, cross = (yaw,dy) if horizontal else (dy,yaw)
        checks[name+"_orientation"] = main * sign * (-1 if inverted else 1) > 5.0
        checks[name+"_cross"] = abs(cross) < 2.0
        axis = 0 if horizontal else 1
        checks[name+"_raw"] = sum(sign * v[axis] > 0.9 and abs(v[1-axis]) < 0.05
                                  and max(map(abs,v[2:])) < 0.05 for v in row["raw_axes"].values()) == 1
    return dict(ok=all(checks.values()), profile=profile, checks=checks, rows=rows,
                expected=dict(invert_x=x,invert_y=y), cycle=STOP, command_at=BEGIN)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--profile", choices=[*PROFILES, "all"], default="all")
    ap.add_argument("--out", type=Path, default=BASE/datetime.now().strftime("test-%Y%m%d-%H%M%S"))
    ap.add_argument("--exe", type=Path, default=cs.EXE)
    ap.add_argument("--iso", type=Path, default=cs.ISO)
    ap.add_argument("--save", type=Path, default=BEACH, help="Estado da praia no ciclo 2668 desta compilação")
    ap.add_argument("--inspect", action="store_true", help="Recalcular o relatório usando o diretório --out")
    args = ap.parse_args()
    out = args.out.resolve()
    if not args.inspect:
        out.mkdir(parents=True, exist_ok=False)
        meta = dict(exe=str(args.exe.resolve()), exe_sha256=cs.sha256(args.exe), iso=str(args.iso.resolve()),
                    save=str(args.save.resolve()), save_sha256=cs.sha256(args.save), profile=args.profile)
        (out/"meta.json").write_text(json.dumps(meta, indent=2)+"\n",encoding="utf8")
    meta = json.loads((out/"meta.json").read_text(encoding="utf8"))
    profiles = [p for p in PROFILES if p not in ("legacy", "none")] if meta["profile"]=="all" else [meta["profile"]]
    runs = {}
    print(out, flush=True)
    for name in profiles:
        path = out / name
        if not args.inspect:
            play(path, name, args.exe.resolve(), args.iso.resolve(), args.save.resolve())
        result = runs[name] = report(path, name)
        print(name, "OK" if result["ok"] else [k for k,v in result["checks"].items() if not v],
              {k:[v["yaw_right_deg"],v["pitch_up_deg"]] for k,v in result["rows"].items()}, flush=True)
    same_raw = all(r["rows"][key]["raw_axes"] == runs[profiles[0]]["rows"][key]["raw_axes"]
                   for key in DIRECTIONS for r in runs.values())
    valid = all(r["ok"] for r in runs.values()) and same_raw
    (out/"report.json").write_text(json.dumps(dict(ok=valid, meta=meta, same_raw_axes=same_raw, runs=runs),
                                              indent=2, allow_nan=False)+"\n", encoding="utf8")
    return int(not valid)


if __name__ == "__main__":
    raise SystemExit(main())
