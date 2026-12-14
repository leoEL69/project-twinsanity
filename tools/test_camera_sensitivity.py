"""Verify camera direction by real image motion in the beach and measure independent speed."""
import argparse
import json
import math
import os
import subprocess
from pathlib import Path
from PIL import Image
from campaign_start import sha256

def run(a,tag,rx,ry,ini):
    root=a.out/tag
    root.mkdir()
    for child in ('mc','mods','harness'):
        (root/child).mkdir()
    (root/'test.ini').write_text("game.slide_steering = retail\ngame.text_language = english\nvideo.aspect = 16:9\nvideo.scale = 2\nvideo.interp = off\n"+ini)
    (root/'pad.log').write_text(f"# twinsanityevolved padlog v1\n2669 0000 128 128 128 128\n2700 0000 128 128 {rx} {ry}\n")
    cmd=[str(a.exe)]+(['--iso',str(a.iso)] if a.iso else [])
    cmd+=['--config','test.ini','--no-sdl-input','--no-kbm','--no-audio','--deterministic','--skip-movies','--trace-player','1','--trace-state',
          '--load-state',str(a.save),'--play-pad','pad.log','--mc-dir','mc','--mods-dir','mods','--harness-out','harness','--stop-at','2722']
    env={k:v for k,v in os.environ.items() if not k.startswith("TE_")}
    env.update(TE_GFX_HEADLESS="1",TE_HARNESS_KEYS="2720",TE_GFX_QA_HD="1",TE_HARNESS_SAVE="1",TE_CAMERA_TRACE="1",SDL_AUDIODRIVER="dummy",TE_CUTSCENE_STATE="1")
    with (root/'game.log').open('wb') as log:
        subprocess.run(cmd,cwd=root,env=env,stdout=log,stderr=log,check=True,timeout=80,creationflags=subprocess.CREATE_NO_WINDOW)
    log=(root/'game.log').read_text(errors='replace')
    with Image.open(root/'harness/frame_002720.ppm') as im:
        im.resize((672,378),Image.Resampling.LANCZOS).save(a.out/(tag+'.png'))
    s=next(x for x in log.splitlines() if x.startswith('[cs.state] {"b":2720,'))
    s=json.loads(s.split('] ',1)[1])
    print(tag,s['camera'],flush=True)
    return s['camera']

def main():
    p=argparse.ArgumentParser()
    for k in ('exe','iso','save','out'):p.add_argument('--'+k,type=Path,required=k!='iso')
    a=p.parse_args()
    a.exe=a.exe.resolve()
    a.save=a.save.resolve()
    a.out=a.out.resolve()
    a.out.mkdir(parents=True)
    results={}
    for tag,x,y,extra in [('base',128,128,''),('right',255,128,''),('up',128,0,''),('left',0,128,''),('down',128,255,''),
                          ('inv_x',255,128,'game.camera_invert_x = on\n'),('inv_y',128,0,'game.camera_invert_y = on\n'),
                          ('slow_x',255,128,'game.camera_speed_x = 50\n'),('fast_x',255,128,'game.camera_speed_x = 150\n'),
                          ('slow_y',128,0,'game.camera_speed_y = 50\n'),('fast_y',128,0,'game.camera_speed_y = 150\n')]:
        results[tag]=run(a,tag,x,y,extra)
    r=results
    def travel(tag):
        return math.dist(r[tag],r["base"])
    checks=dict(x_inverted=r["inv_x"]==r["left"],y_inverted=r["inv_y"]==r["down"],
                positive_x=r["right"][0]<r["base"][0]<r["left"][0],
                positive_y=r["up"][1]<r["base"][1]<r["down"][1],
                x_speed=travel("slow_x")<travel("right")<travel("fast_x"),
                y_speed=travel("slow_y")<travel("up")<travel("fast_y"),
                independent=all(r[k][1]==r["base"][1] for k in ("right","slow_x","fast_x","left")))
    report=dict(ok=all(checks.values()),checks=checks,results=results,exe=sha256(a.exe),save=sha256(a.save))
    (a.out/'report.json').write_text(json.dumps(report,indent=2))
    if not report["ok"]: raise SystemExit(1)
if __name__=='__main__':main()
