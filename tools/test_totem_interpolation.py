"""Compara a interpolação entre quadros consecutivos de Totem Hokum na RC13."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from campaign_start import sha256
from test_camera_totem import AREA, CARD, PROFILE, MOVES, controls, hashes, require, trace

CASES = {
    "grass": ([(3200,128,255,235,170),(3260,128,128)], 3050),
    "wall": (MOVES, 3452),
}
PROFILE = PROFILE.replace("frame_rate = 60", "frame_rate = 180").replace("video.interp = off", "video.interp = on")


def capture(a, case, legacy):
    moves, picture = CASES[case]
    folder = a.out / case / ("legacy" if legacy else "current")
    folder.mkdir(parents=True)
    for name in ("mc", "mods", "frames"):
        (folder / name).mkdir()
    card = folder / CARD.name
    shutil.copytree(CARD, card)
    before = hashes(card)
    (folder/"route.padlog").write_text(controls(moves), encoding="ascii")
    (folder/"settings.ini").write_text(PROFILE, encoding="ascii")
    env = {k:v for k,v in os.environ.items() if not k.upper().startswith("TE_")}
    settings = dict(TE_GFX_HEADLESS="1", TE_GFX_QA_HD="1", TE_GFX_RENDER_THREAD="1",
                    TE_GFX_INTERP="1", TE_GFX_INTERP_PROBE="1", TE_GFX_INTERP_DIAG="1",
                    TE_GFX_DUMP_DIR="frames", TE_GFX_DUMP_FROM=str(picture), TE_GFX_DUMP_TO=str(picture+1),
                    TE_CAMERA_REMASTER="1", TE_CAMERA_VERTICAL_QA="1", TE_CAMERA_TRACE="1",
                    SDL_AUDIODRIVER="dummy")
    if legacy:
        settings["TE_GFX_DRAW_CAMERA"] = "0"
    env.update(settings)
    cmd=[str(a.exe), "--deterministic", "--config", "settings.ini", "--mc-dir", "mc", "--mods-dir", "mods",
         "--frame-rate", "180", "--skip-movies", "--no-kbm", "--no-sdl-input", "--no-audio",
         "--trace-player", "1", "--trace-state", "--play-pad", "route.padlog", "--stop-at", str(picture+198)]
    if a.iso:
        cmd.extend(["--iso",str(a.iso)])
    si=subprocess.STARTUPINFO()
    si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    si.wShowWindow=subprocess.SW_HIDE
    with (folder/"game.log").open("wb") as log:
        result=subprocess.run(cmd,cwd=folder,env=env,stdout=log,stderr=subprocess.STDOUT,
                              startupinfo=si,creationflags=subprocess.CREATE_NO_WINDOW,timeout=240)
    meta=dict(settings=settings,command=cmd,exit=result.returncode,preserved=before==hashes(card),
              frames=sorted(f.name for f in (folder/"frames").glob("*.ppm")))
    (folder/"run.json").write_text(json.dumps(meta,indent=2))
    print(case,legacy,meta["exit"],meta["frames"],flush=True)
    require(result.returncode==0 and len(meta["frames"])==2,"Falha ao gerar os quadros de interpolação")


def shift(before, after):
    # Estimate displacement of one textured floor patch by integer translation.
    def gray(im):
        return np.asarray(im.convert("L"),dtype=np.int16)
    base=gray(before)[760:841,1328:1433]
    candidates=gray(after)[745:856,1313:1448]
    patches=np.lib.stride_tricks.sliding_window_view(candidates,base.shape)
    errors=np.abs(patches[:,:,::4,::4]-base[::4,::4]).mean(axis=(2,3))
    y,x=np.unravel_index(errors.argmin(),errors.shape)
    return dict(dx=int(x)-15,dy=int(y)-15,residual=round(float(errors.min()),3),
                stationary=round(float(errors[15,15]),3))


def inspect(folder, case, legacy):
    meta=json.loads((folder/"run.json").read_text())
    moves,picture=CASES[case]
    lines,probes,records=trace(folder)
    text="\n".join(lines)
    # For this boot the game submits picture 1 after the first 188 boundaries.
    # The render thread can lag the game at exit, so its shutdown counters
    # alone do not identify which matrices produced a particular probe.
    first=picture+188
    sample=range(first,first+2)
    proj={}
    for line in lines:
        if line.startswith("[camera.projection]"):
            values={k:float(v) for k,v in re.findall(r"(\w+)=([-+0-9.eE]+)",line)}
            b=int(values["boundary"])
            if first-1<=b<=first+1:
                proj[b]=values
    judged={int(n):int(v) for n,v in re.findall(r"\[te\.gfx\.interp\] probe (\d+): (\d+) projected vertices",text)}
    summary=next(l for l in reversed(lines) if l.startswith("[te.gfx] summary:"))
    dropped=int(re.search(r"dropped (\d+)",summary)[1])
    checks=dict(clean=meta["exit"]==0 and f"--stop-at {picture+198} reached" in text and "site; 0 traps)" in text,
                protected=meta["preserved"], replay=(folder/"route.padlog").read_text()==controls(moves),
                threaded="headless, render thread on" in text and "frame rate 180 (the frames between two pictures interpolated)" in text,
                playing=all(t in probes and probes[t][3]=="0" and probes[t][5]=="12" and probes[t][6]==AREA for t in sample),
                interpolated=all(judged.get(t-188,0)>0 for t in sample),
                resources="failed 0" in summary and not re.search(r"(?:refused|missing) [1-9]",summary),
                matrices=len(proj)==3 and all(v["scene"]==v["chosen"]==v["draw"]==v["live"]==1
                    and v["legacy"]==legacy and v["restored"]>0 and v["error"]==(v["restored"] if legacy else 0)
                    for v in proj.values()))
    if case=="grass":
        checks["moving"]=all(records[t]["peek"]["tangent"][0]>.1 for t in sample) and (
            records[first+1]["player"][2]-records[first]["player"][2]>.13)
    else:
        checks["wall"]=all(records[t]["draw"]["corrected"]==1 for t in sample)
    signature=hashlib.sha256("\n".join(p[0] for p in probes.values()).encode()).hexdigest()
    shots=[]
    images=[]
    for boundary in sample:
        path=folder/"frames"/f"frame_{boundary-188:06d}_i500.ppm"
        with Image.open(path) as source:
            require(source.mode=="RGB" and source.size==(1920,1080),"Resolução inesperada")
            images.append(source.copy())
            r,g,b=np.asarray(source,dtype=np.int16).transpose(2,0,1)
            blue=(r==0)&(g==50)&(b==121)
            purple=(b-r>45)&(r-g>20)&(b>150)&(g<148)
            # Count single-pixel seams separately from larger gaps.
            blocks=blue[1:,1:] & blue[:-1,1:] & blue[1:,:-1] & blue[:-1,:-1]
            y,x=np.where(blue)
            box=[int(x.min()),int(y.min()),int(x.max()),int(y.max())] if x.size else None
        shots.append(dict(picture=boundary-188,boundary=boundary,blue=int(blue.sum()),purple=int(purple.sum()),
                          blue_blocks_2x2=int(blocks.sum()),blue_bounds=box,
                          player=records[boundary]["player"],projection=proj[boundary],sha256=sha256(path)))
    finding=dict(checks=checks,dropped=dropped,probes_sha256=signature,projected=judged,frames=shots)
    if case=="grass":
        finding["floor_motion"]=shift(*images)
    return finding,images


def report(a):
    board=Image.new("RGB",(1440,4*448),"#101822")
    draw=ImageDraw.Draw(board)
    font=ImageFont.truetype("consola.ttf",19)
    cases={}
    for i,key in enumerate(CASES):
        runs={}
        for j,mode in enumerate(("legacy","current")):
            runs[mode],images=inspect(a.out/key/mode,key,mode=="legacy")
            for n,(shot,image) in enumerate(zip(runs[mode]["frames"],images)):
                x,y=720*j,(2*i+n)*448
                board.paste(image.resize((720,405),Image.Resampling.LANCZOS),(x,y))
                label="Anterior" if mode=="legacy" else "Atual"
                text=f'{label}   b{shot["boundary"]}   azul {shot["blue"]} px   erro {shot["projection"]["error"]:.4g}'
                draw.text((x+10,y+412),text,font=font,fill="white")
        previous,current=runs["legacy"],runs["current"]
        linked=dict(probes=previous["probes_sha256"]==current["probes_sha256"],
                    projected=previous["projected"]==current["projected"],
                    restored=all(x["projection"]["restored"]==y["projection"]["restored"]
                                 for x,y in zip(previous["frames"],current["frames"])),
                    blue_reproduced=min(s["blue"] for s in previous["frames"])>10000)
        ok=all(linked.values()) and all(all(v["checks"].values()) for v in runs.values())
        cases[key]=dict(ok=ok,checks=linked,runs=runs)
    board.save(a.out/"comparacao.jpg",quality=95)
    frames=[p for case in cases.values() for p in case["runs"]["current"]["frames"]]
    checks=dict(interpolation=all(case["ok"] for case in cases.values()),
                no_blue_blocks_2x2=all(p["blue_blocks_2x2"]==0 for p in frames),
                no_blue_pixels=all(p["blue"]==0 for p in frames),
                no_dropped_draws=all(v["dropped"]==0 for case in cases.values() for v in case["runs"].values()))
    result=dict(ok=all(checks.values()),checks=checks,exe_sha256=sha256(a.exe),cases=cases)
    (a.out/"report.json").write_text(json.dumps(result,indent=2))
    print(checks)
    return int(not result["ok"])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe",type=Path,required=True)
    parser.add_argument("--iso",type=Path)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--report-only",action="store_true")
    a=parser.parse_args()
    a.exe=a.exe.resolve(strict=True)
    a.out=a.out.resolve()
    if a.iso:
        a.iso=a.iso.resolve(strict=True)
    if not a.report_only:
        for case in CASES:
            for legacy in (True,False):
                capture(a,case,legacy)
    return report(a)


if __name__=="__main__":
    raise SystemExit(main())
