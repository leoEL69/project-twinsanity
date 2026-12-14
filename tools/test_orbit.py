"""Mede no próprio jogo a câmera nas diagonais e perto do centro do controle."""
import argparse
import json
import math
from pathlib import Path
import test_camera as cam

POINTS = {
    "neutral": (128, 128), "drift": (140, 118), "small": (158, 128),
    "diagonal": (150, 106), "opposite": (106, 150), "half": (192, 128),
    "right": (255, 128), "left": (0, 128), "up": (128, 0), "down": (128, 255),
}


def trial(args, mode):
    out = args.out.resolve() / mode
    out.mkdir(parents=True)
    ini = cam.settings("direct") + f"game.camera_precision = {mode}\n"
    (out / "test.ini").write_text(ini, encoding="ascii")
    launch = cam.cs.LAUNCH
    rows = {}
    try:
        cam.cs.LAUNCH = launch.replace("--config none", "--config ../test.ini")
        for name, (x, y) in POINTS.items():
            folder = out / name
            pad = {cam.START + 1: "0000 128 128 128 128", cam.BEGIN: f"0000 128 128 {x} {y}"}
            if cam.cs.run(folder, pad, cam.STOP, saves=(cam.STOP,), state=args.save.resolve(),
                          iso=args.iso.resolve() if args.iso else None, exe=args.exe.resolve()):
                raise RuntimeError(f"Falha no ensaio {folder}")
            row = cam.inspect(folder)
            if not all(row["checks"].values()):
                raise ValueError((name, [k for k,v in row["checks"].items() if not v]))
            base = rows.get("neutral",row)
            f = row["forward"]
            row["yaw"] = math.degrees(math.atan2(cam.dot(f[::2],base["right"][::2]),
                                                  cam.dot(f[::2],base["forward"][::2])))
            row["pitch"] = cam.pitch(f)-cam.pitch(base["forward"])
            rows[name] = row
            print(mode, name, round(row["yaw"],3),round(row["pitch"],3),flush=True)
    finally:
        cam.cs.LAUNCH = launch
    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--exe",type=Path,required=True)
    ap.add_argument("--iso",type=Path)
    ap.add_argument("--save",type=Path,required=True)
    ap.add_argument("--out",type=Path,required=True)
    args=ap.parse_args()
    exe_sha256 = cam.cs.sha256(args.exe)
    save_sha256 = cam.cs.sha256(args.save)
    args.out.mkdir(parents=True, exist_ok=False)
    new, old = trial(args,"on"), trial(args,"off")
    checks = {
        "same_executable": cam.cs.sha256(args.exe) == exe_sha256,
        "same_save": cam.cs.sha256(args.save) == save_sha256,
        "stationary": all(s["pos"] == old["neutral"]["pos"] for rows in (new,old) for s in rows.values()),
        "same_input": all(new[k]["raw_axes"] == old[k]["raw_axes"] for k in POINTS),
        "no_drift": new["drift"]["forward"] == new["neutral"]["forward"],
        "fine": old["small"]["forward"] == old["neutral"]["forward"] and
                0.05 < new["small"]["yaw"] < new["half"]["yaw"] < new["right"]["yaw"],
        "up_right": new["diagonal"]["yaw"] > .05 and new["diagonal"]["pitch"] > .05,
        "down_left": new["opposite"]["yaw"] < -.05 and new["opposite"]["pitch"] < -.05,
        "full_travel": all(new[k]["forward"] == old[k]["forward"] for k in ("right","left","up","down")),
    }
    result = dict(ok=all(checks.values()), checks=checks, precision=new, original=old,
                  exe_sha256=exe_sha256, save_sha256=save_sha256, embedded=args.iso is None)
    (args.out / "report.json").write_text(json.dumps(result,indent=2), encoding="utf8")
    print(checks)
    return int(not result["ok"])


if __name__=="__main__":
    raise SystemExit(main())
