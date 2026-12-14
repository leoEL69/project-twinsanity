"""Exercise Mods through the original menus on isolated NTSC-U test cards."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
from campaign_start import ROOT, sha256
from test_control_menu import BUTTONS, OPEN

CARD=ROOT/"analysis/rc06b/save-visual/antigo/origem/mc-SLUS-20909"
PROFILE="""game.text_language = portuguese
game.speech_language = english
video.aspect = 16:9
video.scale = 4
video.frame_rate = 60
video.interp = off
"""
MODS=OPEN[:-2]+[(1660,"x")]
SELECT=MODS+[(1770,"x")]
TOTEM=SELECT+[(1890+20*i,"down") for i in range(5)]+[(2010,"x")]
JUMP=TOTEM+[(2140,"down"),(2160,"down"),(2220,"x")]

def hashes(folder):
    return {p.relative_to(folder).as_posix():sha256(p) for p in folder.rglob("*") if p.is_file()}

def play(a,name,events,shots,access):
    root=a.out/name
    root.mkdir(parents=True)
    card=root/"mc-SLUS-20909"
    shutil.copytree(a.out/"manual/mc-SLUS-20909" if access=="reload" else CARD,card)
    (root/"mods").mkdir()
    (root/"harness").mkdir()
    bank=card/"mc0/BESLES-52568/Bank0.bin"
    if access=="test":
        (card/"local-test.slot").write_text("Bank0.bin\n")
    if access in ("clear","near","invalid"):
        data=bytearray(bank.read_bytes())
        current=struct.unpack_from("<I",data,12)[0]
        struct.pack_into("<I",data,12,(current&~(31<<5))|((23 if access=="near" else 24)<<5))
        if access=="invalid":
            data[-4:]=b"FAIL"
        bank.write_bytes(data)
    before=hashes(card)
    (root/"settings.ini").write_text(PROFILE.replace("portuguese","english") if name=="english" else PROFILE)
    log=["# twinsanityevolved padlog v1","1 0000 128 128 128 128"]
    for t,k in events:
        log.extend([f"{t} {BUTTONS[k]:04X} 128 128 128 128",f"{t+4} 0000 128 128 128 128"])
    (root/"menu.padlog").write_text("\n".join(log)+"\n")
    cmd=[str(a.exe)]
    if a.iso:cmd+=["--iso",str(a.iso)]
    if access in ("invalid","near"): cmd+=["--mod","infinite_lives"]
    cmd+=["--deterministic","--config","settings.ini","--mc-dir","mc","--mods-dir","mods","--skip-movies",
          "--no-kbm","--no-sdl-input","--no-audio","--trace-state","--trace-player","1","--play-pad","menu.padlog",
          "--harness-out","harness","--stop-at",str(max(shots)+4)]
    env={k:v for k,v in os.environ.items() if not k.startswith("TE_")}
    env.update(TE_GFX_HEADLESS="1",TE_HARNESS_SAVE="1",TE_GFX_QA_HD="1",TE_GFX_DIAG_TEXT="1",SDL_AUDIODRIVER="dummy",
               TE_HARNESS_KEYS=",".join(map(str,shots)))
    with (root/"game.log").open("wb") as f:
        subprocess.run(cmd,cwd=root,env=env,stderr=f,stdout=f,check=True,timeout=150,creationflags=subprocess.CREATE_NO_WINDOW)
    text=(root/"game.log").read_text(encoding="latin1")
    labels=sorted(set(re.findall(r"^\[te\.gfx\.diag\] present \d+ text .* string '(.*)'$",text,re.M)))
    (root/"labels.txt").write_text("\n".join(labels),encoding="utf8")
    after=hashes(card)
    changed=sorted(k for k in before.keys()|after.keys() if before.get(k)!=after.get(k))
    r=dict(events=re.findall(r"^\[(?:campaign|practice)\].*$",text,re.M),
           states=re.findall(r"game state @ boundary (\d+): (\w+)",text),
           last=next((x for x in reversed(text.splitlines()) if x.startswith("[probe]")),""),
           before=before,after=after,changed=changed,separate=(root/"mc-SLUS-20909-mods").exists(),
           labels=labels,finished="site; 0 traps)" in text and "--stop-at: exit 0" in text)
    (root/"result.json").write_text(json.dumps(r,indent=2,ensure_ascii=False),encoding="utf8")
    print(name,r["events"],changed,r["last"][:120],flush=True)
    return r

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--iso",type=Path)
    a=parser.parse_args()
    a.exe=a.exe.resolve()
    a.out=a.out.resolve()
    if a.iso:a.iso=a.iso.resolve()
    runs={}
    runs["test"]=play(a,"test",JUMP+[ (3220,"start") ],[1634,1740,1880,2100,2200,3040,3330],"test")
    runs["near"]=play(a,"near",SELECT,[1648,1760,1860],"near")
    runs["clear"]=play(a,"clear",TOTEM+[(2120,"back"),(2230,"back")],[2090,2210,2320],"clear")
    runs["invalid"]=play(a,"invalid",SELECT,[1860],"invalid")
    runs["english"]=play(a,"english",TOTEM,[2090],"clear")
    confirm=JUMP+[(3520,'start'),(3640,'down'),(3660,'down'),(3680,'x'),(4050,'down'),(4130,'x')]
    runs["manual"]=play(a,"manual",confirm+[(4510,"up"),(4580,"x"),(5070,"x")],[3600,4000,4320,4560,4800,5250],"test")
    runs["cancel"]=play(a,"cancel",confirm+[(4580,"x")],[4320,4800],"test")
    load=[(1291,"start"),(1371,"down"),(1421,"x"),(1821,"down"),(1921,"x"),(2698,"x")]
    # Confirm the autosave notice, then observe the live player after the
    # scripted entrance and before standing still causes a death in this chase.
    runs["reload"]=play(a,"reload",load+[(3090,"x")],[1910,3020,3200,3600],"reload")
    # Start with a standard slot, collect the autosave-on notice and make
    # the choice from the pause screen on an already active campaign.
    pause=load+[(3310,"start"),(3410,"down"),(3430,"x"),(3550,"down"),(3570,"down"),
                (3590,"down"),(3610,"x"),(3740,"x")]
    jump=pause+[(t+1970,b) for t,b in JUMP[len(SELECT):]]
    runs["pause"]=play(a,"pause",jump,[3330,3520,3710,3860,4160,5700],"test")
    # Chapter 5 warp 2 is agent 1 of Doc Amok 2. No saved state or
    # hand-written warp into the target is used by any of these tests.
    def dest(r):
        return "gstate 12" in r["last"] and "dead 0" in r["last"] and r"levels\earth\docamok\docamok2" in r["last"]
    def picked(r):
        return any("chapter=5 checkpoint=2" in x and "place=1" in x for x in r["events"])
    def position(r):
        return tuple(map(float, re.search(r"pos \(([^)]+)\)",r["last"])[1].split()))
    manual=runs["manual"]
    checks=dict(clean=all(r["finished"] and not r["separate"] for r in runs.values()),
                protected=all(not r["changed"] for name,r in runs.items() if name!="manual"),
                locked=all("mods - zere o jogo" in runs[k]["labels"] and "escolher fase" not in runs[k]["labels"]
                           and not any("mods=1" in x for x in runs[k]["events"]) for k in ("near","invalid")),
                clear="salvamento manual" in runs["clear"]["labels"],
                english="manual saves only" in runs["english"]["labels"] and "02  traps" in runs["english"]["labels"],
                test=dest(runs["test"]) and picked(runs["test"]) and "02  armadilhas" in runs["test"]["labels"],
                pause=dest(runs["pause"]) and picked(runs["pause"]) and any("event=3 slot=0" in x for x in runs["pause"]["events"]),
                cancel="quer substituir~este jogo salvo?" in runs["cancel"]["labels"] and not runs["cancel"]["changed"],
                manual=dest(manual) and "jogo salvo" in manual["labels"] and
                       manual["changed"]==["mc0/BESLES-52568/BASLUS-20909","mc0/BESLES-52568/Bank0.bin"],
                reload=dest(runs["reload"]) and manual["after"]==runs["reload"]["before"] and not picked(runs["reload"])
                       and any("event=3 slot=0" in x for x in runs["reload"]["events"])
                       and all(abs(x-y)<0.03 for x,y in zip(position(manual),position(runs["reload"]))))
    report=dict(ok=all(checks.values()),checks=checks,runs=runs,exe_sha256=sha256(a.exe),embedded=not a.iso)
    (a.out/"report.json").write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding="utf8")
    print(checks)
    if not report["ok"]: raise SystemExit(1)
