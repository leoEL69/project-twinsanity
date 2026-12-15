"""Compare o caminho de geometria do PC com o anterior na mesma compilação."""
import argparse
import json
import os
import re
import subprocess
from pathlib import Path

from campaign_start import ROOT, sha256

KEYS = (2680, 2704, 2744, 2803, 2830, 2910, 2980, 3050, 3130, 3150, 3170, 3240, 3310, 3370, 3450, 3490)


def capture(opt, profile, raw, runs):
    folder = opt.out / profile / f"raw{raw}-runs{runs}"
    folder.mkdir(parents=True, exist_ok=False)
    for d in ("mc", "mods", "harness"):
        (folder/d).mkdir()
    (folder/"profile.ini").write_text(
        "video.scale = 4\nvideo.aspect = 16:9\nvideo.texture_scale = 16x\n"
        f"video.texture_filter = {profile}\nvideo.vsync = off\nvideo.interp = off\n", encoding="ascii")
    pad = (ROOT/"analysis/campaign-start/new-game.padlog").read_text().splitlines()
    script = {int(s.split()[0]): s.split(maxsplit=1)[1] for s in pad if s[:1].isdigit()}
    script[2669] = script[max(k for k in script if k <= 2669)]
    (folder/"pad").write_text("# twinsanityevolved padlog v1\n# language-bank=0\n"+
                              "".join(f"{k} {script[k]}\n" for k in sorted(script) if k==1 or 2669<=k<=KEYS[-1]), encoding="ascii")
    env = {k:v for k,v in os.environ.items() if not k.upper().startswith("TE_")}
    env.update(TE_GFX_HEADLESS="1", TE_GFX_QA_HD="1", SDL_AUDIODRIVER="dummy",
               TE_CAMERA_REMASTER="1", TE_HARNESS_KEYS=",".join(map(str, KEYS)),
               TE_GFX_PC_RAW=str(raw), TE_GFX_PC_RUNS=str(runs))
    # The reference also uses the dynamic buffer on Windows drivers which
    # support persistent mapping, exercising the older OpenGL fallback.
    if not raw and not runs:
        env.update(TE_VERTEX_RING="dynamic", TE_GFX_UNIFORM_SYNC="0", TE_GFX_SHADOW_SHARED="0",
                   TE_GFX_MESH_SIMD="0", TE_GFX_EXPAND_VIEW="0", TE_GFX_PC_MASK_CACHE="0")
    else:
        env.update(TE_GFX_UNIFORM_CHECK="1", TE_CULLING_SSE2="1", TE_GFX_SHADOW_SHARED="2",
                   TE_GFX_MESH_SIMD="1", TE_GFX_EXPAND_VIEW="1", TE_GFX_PC_MASK_CACHE="1")
    cmd = [str(opt.exe.resolve(strict=True)), "--load-state", str(opt.save.resolve(strict=True)),
           "--config", "profile.ini", "--deterministic", "--no-audio", "--skip-movies",
           "--no-kbm", "--no-sdl-input", "--play-pad", "pad", "--mc-dir", "mc", "--mods-dir", "mods",
           "--harness-out", "harness", "--stop-at", str(KEYS[-1]+2)]
    with (folder/"game.log").open("wb") as f:
        subprocess.run(cmd, cwd=folder, env=env, stdout=f, stderr=subprocess.STDOUT,
                       check=True, timeout=180, creationflags=subprocess.CREATE_NO_WINDOW)
    log = (folder/"game.log").read_text(encoding="utf8", errors="replace")
    hashes = {int(k):h for k,h in re.findall(r"^(\d+),(\w+)",(folder/"harness/frames.fhash").read_text(), re.M) if int(h,16)}
    if ("differs, using reference" in log or set(hashes)!=set(KEYS) or f"--stop-at {KEYS[-1]+2} reached" not in log or
        re.search(r"(?:dropped|failed|refused|missing) [1-9]\d*", log) or f"texture filter {profile}" not in log):
        raise RuntimeError(f"Falha na captura em {folder}")
    return hashes


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--exe", required=True, type=Path)
    p.add_argument("--save", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--filters", nargs="+", default=["sharp","bilinear"])
    args=p.parse_args()
    result={"exe_sha256":sha256(args.exe), "ok":True, "filters":{}}
    for setting in args.filters:
        ref=capture(args, setting, 0, 0)
        current=capture(args, setting, 1, 1)
        diff=[k for k in KEYS if ref[k]!=current[k]]
        result["filters"][setting]=dict(before=ref, after=current, changed=diff)
        result["ok"] &= not diff
        print(setting, len(KEYS), "different", diff, flush=True)
    (args.out/"report.json").write_text(json.dumps(result,indent=2))
    raise SystemExit(0 if result["ok"] else 1)
