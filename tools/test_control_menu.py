"""Navigate the game's own controls pages using a separate profile and memory card."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
from PIL import Image
from campaign_start import sha256

BUTTONS = dict(start=8,up=16,right=32,down=64,left=128,back=4096,x=16384,square=32768)
KEYS = dict(start="Y",up="Up",right="Right",down="Down",left="Left",back="E",x="Space",square="LShift")
OPEN = [(1300,"start"),(1450,"down"),(1470,"down"),(1495,"x"),(1600,"down"),(1620,"down"),
        (1640,"down"),(1660,"down"),(1680,"x")]
CAMERA = OPEN+[(1790,"x")]
CHANGE = CAMERA+[(1900,"right"),(1920,"down"),(1940,"down"),(1960,"right"),(1980,"down"),(2000,"left"),
                 (2020,"down"),(2040,"left"),(2060,"down"),(2080,"right"),(2150,"back"),
                 (2250,"down"),(2270,"x"),(2410,"x"),(2470,"square"),(2550,"back"),
                 (2650,"down"),(2670,"x")]
REBIND = OPEN+[(1800,"down"),(1820,"down"),(1840,"x"),(1990,"x"),(2050,"K"),(2150,"back")]
RESET = CAMERA+[(1900+20*i,"down") for i in range(6)]+[(2050,"x"),(2160,"up"),(2190,"x")]
SHOTS = [1580,1770,1880,2130,2380,2450,2530,2780]

def require(cond, msg):
    if not cond:
        raise ValueError(msg)

def play(a,name,commands,shots,keyboard=False,from_save=None,threaded=False):
    out=a.out/name
    out.mkdir()
    (out/"harness").mkdir()
    cmd=[str(a.exe)]
    if a.iso:
        cmd+=["--iso",str(a.iso)]
    cmd+=["--config","../profile.ini","--mc-dir","../mc","--mods-dir","../mods","--deterministic","--skip-movies",
          "--no-audio","--harness-out","harness","--stop-at",str(max(shots)+3),"--trace-state"]
    if from_save:
        cmd+=["--load-state",str(from_save.resolve())]
    if keyboard:
        for t,k in commands:
            cmd+=["--inject-key",f"{KEYS.get(k,k)}@{t}-{t+4}"]
    else:
        lines=["# twinsanityevolved padlog v1","1 0000 128 128 128 128"]
        for t,k in commands:
            lines.extend([f"{t} {BUTTONS[k]:04X} 128 128 128 128",f"{t+4} 0000 128 128 128 128"])
        (out/"commands.padlog").write_text("\n".join(lines)+"\n",encoding="ascii")
        cmd+=["--no-sdl-input","--no-kbm","--play-pad","commands.padlog"]
    env={k:v for k,v in os.environ.items() if not k.startswith("TE_")}
    env.update(TE_GFX_HEADLESS="1",TE_GFX_DIAG_TEXT="1",TE_HARNESS_KEYS=",".join(map(str,shots)),
               TE_HARNESS_SAVE="1",TE_GFX_QA_HD="1",TE_CONTROLS_TRACE="1",SDL_AUDIODRIVER="dummy")
    if threaded:
        env["TE_GFX_RENDER_THREAD"]="1"
    if keyboard:
        # A connected controller can also move the selection during this replay.
        env["SDL_GAMECONTROLLER_IGNORE_DEVICES_EXCEPT"] = "0x0000/0x0000"
    with (out/"game.log").open("wb") as log:
        subprocess.run(cmd,cwd=out,env=env,stdout=log,stderr=log,check=True,timeout=120,creationflags=subprocess.CREATE_NO_WINDOW)
    log=(out/"game.log").read_text(encoding="latin1")
    labels=sorted(set(re.findall(r"^\[te\.gfx\.diag\] present \d+ text .* string '(.*)'$",log,re.M)))
    (out/"labels.txt").write_text("\n".join(labels),encoding="utf8")
    profile=(a.out/"profile.ini").read_text()
    (out/"after.ini").write_text(profile)
    for shot in shots:
        with Image.open(out/"harness"/f"frame_{shot:06}.ppm") as im:
            im.save(out/f"{shot}.png")
    print(name,re.findall(r'\[controls\] saved .*',log),flush=True)
    require("site; 0 traps)" in log and "--stop-at: exit 0" in log,name)
    return profile,labels

def test(a):
    a.out.mkdir(parents=True)
    for d in ("mods","mc"):
        (a.out/d).mkdir()
    initial="game.text_language = portuguese\ngame.speech_language = english\nvideo.scale = 4\nvideo.aspect = 16:9\nvideo.frame_rate = 60\nvideo.interp = off\nvideo.vsync = off\n"
    (a.out/"profile.ini").write_text(initial)
    exe=sha256(a.exe)
    profile,labels=play(a,"alterar",CHANGE,SHOTS)
    require(all(s in profile for s in ["game.camera_invert_x = on","game.camera_speed_x = 125","game.camera_speed_y = 75",
             "game.camera_precision = off","game.mouse_speed = 125","game.pad_map = 1,0,2,3,4,5,6,7,8,9"]),"camera and gamepad")
    saved,keyboard=play(a,"teclado",REBIND,[1960,2030,2120],keyboard=True)
    require("game.key_map = 21,1,2,3,4,5,6,7,8,9,10,11,12,13" in saved and "pular : k" in keyboard,"keyboard")
    restored,defaults=play(a,"restaurar",RESET,[1890,2140,2300])
    require(all(s in restored for s in ["game.camera_invert_x = off","game.camera_invert_y = off","game.camera_speed_x = 100",
          "game.camera_speed_y = 100","game.camera_precision = on","game.mouse_speed = 100","game.pad_map = 1,0",
          "game.key_map = 21,1"]),"restore camera")
    require(all(x in restored for x in initial.splitlines()) and sha256(a.exe)==exe,"profile or package changed")
    report=dict(ok=True,exe=exe,embedded=not a.iso,frames=len(SHOTS)+6)
    (a.out/"report.json").write_text(json.dumps(report,indent=2))
    print(report)

def pause(a,save):
    a.out.mkdir(parents=True)
    for folder in ("mc","mods"):
        (a.out/folder).mkdir()
    (a.out/"profile.ini").write_text("game.text_language = portuguese\ngame.speech_language = english\nvideo.scale = 4\nvideo.aspect = 16:9\nvideo.frame_rate = 60\nvideo.interp = off\n")
    commands=[(2710,"start"),(2820,"down"),(2840,"x"),(2960,"down"),(2980,"down"),
              (3000,"down"),(3020,"down"),(3040,"x"),(3150,"x"),(3260,"down"),
              (3280,"right"),(3360,"back"),(3450,"back"),(3540,"back"),(3650,"start")]
    profile,labels=play(a,"pausa",commands,[2800,2940,3130,3240,3340,3620,3770],from_save=save)
    checks=dict(y="game.camera_invert_y = on" in profile,x="game.camera_invert_x" not in profile)
    report=dict(ok=all(checks.values()),exe=sha256(a.exe),save=sha256(save),checks=checks)
    (a.out/"report.json").write_text(json.dumps(report,indent=2))
    require(report["ok"],"menu de pausa")

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--exe",type=Path,required=True)
    p.add_argument("--iso",type=Path)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--pause",type=Path)
    a=p.parse_args()
    a.exe=a.exe.resolve()
    if a.iso:a.iso=a.iso.resolve()
    a.out=a.out.resolve()
    if a.pause: pause(a,a.pause)
    else: test(a)
