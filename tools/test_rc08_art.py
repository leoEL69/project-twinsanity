"""Short visual comparisons on an embedded RC08 package using isolated memory cards."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil

import numpy as np
from PIL import Image
from campaign_start import ROOT, read_pad, sha256
from test_remaster_detail import render

# All shots use the player's normal 16:9 projection. Let Cortex speak by
# releasing the controls as soon as the first boss introduction begins.
CASES = {
    "praia": (0, [1388, 2550, 2668, 2864, 3031, 3272, 3783, 4290]),
    "chefe": (18030, [18390, 18590, 18690, 18790, 18890, 19190, 19490, 19590, 19990, 20490]),
}
# Keep the exact same lens on both sides. Door and corridor have a separate
# camera A/B in test_remaster_stages.py.
DISABLE = dict(TE_GFX_MODEL_DETAIL="0", TE_ACTOR_MATERIALS="0", TE_SURFACE_DETAIL="0", TE_CAMERA_REMASTER="1")


def compare(folder, ticks):
    results = {}
    for tick in ticks:
        frames = {}
        for variant in ("anterior", "atual"):
            path = folder / variant / "harness" / f"frame_{tick:06}.ppm"
            with Image.open(path) as frame:
                if frame.size != (1920, 1080) or frame.mode != "RGB":
                    raise ValueError(path)
                frames[variant] = np.asarray(frame, dtype=np.int16)
        diff = abs(frames["atual"] - frames["anterior"])
        results[tick] = dict(pixels=int(np.count_nonzero(diff.max(2))), mean=float(diff.mean()),
                             digest={key: hashlib.sha256(im.astype("uint8").tobytes()).hexdigest()
                                     for key, im in frames.items()})
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--source", type=Path, default=ROOT / "analysis/campaign-start/new-game.padlog")
    parser.add_argument("--scene", required=True, choices=CASES)
    parser.add_argument("--seeds", type=Path)
    parser.add_argument("--camera-control", action="store_true",
                        help="Also check the initial beach transition against the original camera")
    args = parser.parse_args()
    exe, out = args.exe.resolve(strict=True), args.out.resolve()
    start, ticks = CASES[args.scene]
    report = dict(exe=sha256(exe), scene=args.scene, runs={}, checks={})
    out.mkdir(parents=True)
    pad = read_pad(args.source)
    stop = 18380 if start else max(ticks)+2
    lines = ["# twinsanityevolved padlog v1", "# text-language=portuguese", "# speech-language=english"]
    lines.extend(f"{t} {command}" for t, command in sorted(pad.items()) if t <= stop)
    if start:
        if not args.seeds:
            parser.error("--seeds is required for the boss introduction")
        seed = f"at{start}.ps2st"
        shutil.copyfile(args.seeds / seed, out / seed)
        shutil.copytree(args.seeds / "mc-SLUS-20909", out / "mc-SLUS-20909")
        report["save"] = sha256(out / seed)
        lines.append(f"{stop+1} 0000 128 128 128 128")
    (out / "campaign.padlog").write_text("\n".join(lines)+"\n", encoding="ascii")
    report["pad"] = sha256(out / "campaign.padlog")
    variants = [("anterior", DISABLE), ("atual", {"TE_CAMERA_REMASTER": "1"})]
    if args.camera_control:
        if start:
            parser.error("--camera-control requires --scene praia")
        variants.append(("camera-original", {"TE_CAMERA_REMASTER": "0"}))
    for variant, changes in variants:
        print(args.scene, variant, flush=True)
        shot = render(exe, out, out/variant, start, ticks, 4, True, True, TE_GFX_MODEL_TRACE="1",
                      TE_TEXTURE_TRACE="1", TE_CAMERA_TRACE="1", **changes)
        log = (out / variant / "game.log").read_text(encoding="utf8", errors="replace")
        shot["materials"] = sorted(set(re.findall(r"^\[te.surface\] (\w+ \w+)",log,re.M)))
        shot["refined"] = bool(re.search(r"^\[te.model\].*? curved [1-9]",log,re.M))
        shot["state"] = sha256(out / variant / "harness/state.trace")
        shot["audio"] = sha256(out / variant / "harness/audio.ahash")
        shot["corrections"] = len(re.findall(r"^\[camera.draw\].*? corrected=1", log, re.M))
        shot["tutorial_end"] = re.findall(r"game state @ boundary (31\d\d): StartingPlay .*next NoState", log)
        shot["options"] = changes
        report["runs"][variant] = shot
    report["frames"] = compare(out,ticks)
    old, new = report["runs"]["anterior"], report["runs"]["atual"]
    report["checks"].update(executable=sha256(exe)==report["exe"], pose=old["trace"]==new["trace"],
                            state=old["state"]==new["state"], audio=old["audio"]==new["audio"],
                            geometry=new["refined"] and not old["refined"],
                            surfaces=len(new["materials"])>5 and not old["materials"],
                            iris=any(v.endswith(" iris") for v in new["materials"]),
                            outfit=any(v.endswith(" outfit") for v in new["materials"]),
                            images=all((f["pixels"]>0)==(t!=1388) for t,f in report["frames"].items()))
    if args.scene=="chefe":
        report["checks"]["scene"] = "game state @ boundary 18380: Watching" in log
    if args.camera_control:
        reference = report["runs"]["camera-original"]
        report["checks"]["opening"] = (len(new["tutorial_end"])==1 and
                                       new["tutorial_end"]==reference["tutorial_end"] and
                                       new["trace"]==reference["trace"])
    report["ok"] = all(report["checks"].values())
    (out / "report.json").write_text(json.dumps(report,indent=2),encoding="utf8")
    print(report["checks"])
    return int(not report["ok"])


if __name__=="__main__":
    raise SystemExit(main())
