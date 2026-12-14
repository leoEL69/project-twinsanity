"""Reexecuta rotas de controle com LOAD GAME em um cartão temporário."""
import argparse
import hashlib
import json
import re
from pathlib import Path

from campaign_drive import QA, drive, readpad, PROBE
from campaign_loss import loss_report

ROUTES = QA / "routes"
CALDEIRAS = "boiler_1 boiler_2 boiler_x boiler_3 boiler_4 boiler_5"
TUBOS = [("BOILER_SPINVALVE_SMALL",1613,14),("BOILER_STRAIGHT_PIPE_SECTION",3369,6),
         ("BOILER_PIPE_SECTION_FUNNEL5",3375,4),("PIPE_COVER_SLIDING2",1109,2),("PIPE_COVER_SLIDING",1109,2)]
PONTE = [("GLOBAL_CORTEX_SWITCH",1911,4),("CORTEX_BALL_REMOVER",5065,2),
         ("BOILER_EXTENDING_BRIDGE_ANIM7",3997,6)]

SLIDE = "l10start l10roids l10chasa l10chasb l10end slipjoin"
SLOPE = [("CHECKPOINTCRATE",1055,5),("CRYSTAL",5195,1),("ANTPROD",1813,8)]
DOC_PATH = "altdoc altdoc_b altdoc_c"
DOC_MARKERS = [("DETONATOR_CRATE",4791,8),("CHECKPOINTCRATE",1055,3),
               ("act_TWINTECH_ELECTRIC_FUSE1",5425,13),("act_DRONE_FLAMER_SENTRY2",4167,3),
               ("act_CORTEX",5179,3)]
CHASE = [("act_TWINTECH_ELECTRIC_FUSE1",5425,16),("act_CORTEX",5179,3),
         ("act_DRONE_FLAMER_SENTRY2",4167,3),("act_ALTEARTH_DOCAMOK_SPIN_SWITCH6",5253,11),
         ("DETONATOR_CRATE",4791,9),("IRONSWITCHCRATE",77,6),("act_TWINTECH_CANNON",5313,1),
         ("CRYSTAL",5197,1),("act_CORTEX_FOLLOW_MANAGER",6361,1),("act_CORTEX",6359,1)]
CASES = {
    "chase-core": dict(path=DOC_PATH+" coreent corea", events=CHASE+[
        ("CHECKPOINTCRATE",1055,5),("act_ALTEARTH_COREINTRO_CUTSCENE_DIRECTOR",6435,1),
        ("act_ALTEARTH_ANTCAVES_GIANT_BLASTDOOR",6495,1)]),
    "evil-crash": dict(path=DOC_PATH,events=CHASE+[("CHECKPOINTCRATE",1055,3)]),
    "doc-pistons": dict(path=DOC_PATH,events=DOC_MARKERS+[("IRONSWITCHCRATE",77,2)]),
    "rock-doc": dict(path=SLIDE+" alta altdoc",
        events=SLOPE[:2]+[("ANTPROD",1813,11),("IRONSPRINGCRATE",95,35),("EVILCRASH_HOUSE_CUTSCENE_DIRECTOR",6643,1)]),
    "rock-slide": dict(path=SLIDE, events=SLOPE),
    "rock-island": dict(path=SLIDE+" alta", events=SLOPE+[("IRONSPRINGCRATE",95,35)]),
    "boiler-classroom": dict(path=CALDEIRAS+" boiler_6 boil2lck sch_hub crashent crgpa01 crgpa02",
        boss=True,events=TUBOS+PONTE+[("CHECKPOINTCRATE",1055,10),("DINGODILE_BOSSFIGHT_DIRECTOR",5229,1)]),
    "rock-nitro": dict(path="l10start l10roids", rock="neutral",
        events=[("act_CRASH",4895,4),("act_CORTEX",1621,4)]),
    "rock-turn": dict(path="l10start l10roids", rock="turn",
        events=[("act_CRASH",4895,1),("act_CORTEX",1621,1)]),
    "boiler-dingodile": dict(path=CALDEIRAS+" boiler_6 boil2lck", boss=True,
        events=TUBOS+PONTE+[("CHECKPOINTCRATE",1055,9),("DINGODILE_BOSSFIGHT_DIRECTOR",5229,1)]),
    "boiler-rooms": dict(path=CALDEIRAS+" boiler_6",
        events=TUBOS+PONTE+[("CHECKPOINTCRATE",1055,7)]),
    "boiler-late-retry": dict(path=CALDEIRAS,
        retry=(43563,43658,43694,"38.400 -1.099 -31.999","boiler_5"),
        events=TUBOS+PONTE+[("CHECKPOINTCRATE",1055,8),("act_CRASH1",4895,1)]),
    "boiler-turbines": dict(path=CALDEIRAS,
        events=TUBOS+[("CHECKPOINTCRATE",1055,7),("GLOBAL_CORTEX_SWITCH",1911,3)]),
    "boiler-valve-retry": dict(
        path="boiler_1 boiler_2 boiler_x boiler_3 boiler_4", together=True,
        retry=(27857,27952,27988,"39.200 6.619 67.199","boiler_4"),
        events=[("CHECKPOINTCRATE",1055,7),("act_CRASH1",4895,1),
                ("BOILER_SPINVALVE_SMALL",1613,6),("BOILER_STRAIGHT_PIPE_SECTION",3369,4),
                ("act_CORTEX",5129,2)]),
    "boiler-spinners": dict(
        path="boiler_1 boiler_2 boiler_x boiler_3 boiler_4",
        together=True,
        events=[("GLOBAL_CORTEX_SWITCH",1911,3),("BOILER_EXTENDING_BRIDGE_ANIM7",3997,4),
                ("BOILER_VERTICAL_DOOR_ANIM1",4031,2),("CHECKPOINTCRATE",1055,5)]),
    "boiler-bridge": dict(
        path="boiler_1 boiler_2 boiler_x boiler_3",
        events=[("GLOBAL_CORTEX_SWITCH",1911,1),("BOILER_EXTENDING_BRIDGE_ANIM7",3997,3),
                ("CHECKPOINTCRATE",1055,4)]),
    "boiler-retry": dict(
        path="boiler_1 boiler_2 boiler_x", retry=(13966,14061,14097,"0.000 -36.160 28.800","boiler_x"),
        events=[("GLOBAL_CORTEX_SWITCH",1911,1),("BOILER_EXTENDING_BRIDGE_ANIM7",3997,3),
                ("CHECKPOINTCRATE",1055,4),("act_CRASH1",4895,1)]),
    "earth-farmer": dict(
        path="docamok1 docamok2 docamok3 docamok4 l03river l03creep l03beach l03stock l03chase totemex hubd",
        events=[("EARTH_WORM",3813,7),("EARTH_WORM",1513,1),("TOTEM_FALLING_CUTSCENE_DIRECTOR",5913,1),
                ("act_CRASH",723,15),("WHACKAWORM_WORM",3721,5),("CORTEX_FOLLOW_MANAGER1",6361,1)]),
    "boiler-pipe": dict(
        path="boiler_1 boiler_2",
        events=[("CHECKPOINTCRATE",1055,2),("PIPE_COVER_SLIDING",1109,2),
                ("SPINVALVE_SMALL",1613,1),("STRAIGHT_PIPE_SECTION",3369,1),("CORTEX_BALL_REMOVER",5065,1)]),
}

def fingerprint(target, case):
    p=QA/target
    data=json.loads((p/"result.json").read_text())
    cmd=data["cmd"]
    log=(p/"err.log").read_text(encoding="utf8",errors="replace")
    life=loss_report(log)
    def require(ok, what):
        if not ok:
            raise ValueError(f"{target}: {what}")
    require(data["complete"] and data["rc"]==0 and "--play-pad" in cmd and
            "--load-state" not in cmd and "--autopilot" not in cmd, "execução incompleta")
    if not case.get("retry") and not case.get("rock"):
        require(life["no_loss"], life)
    samples=PROBE.findall(log)
    stop=int(cmd[cmd.index("--stop-at")+1])
    require(samples and int(samples[-1][0])==stop and samples[-1][3]=="12","sem controle no fim")
    path=[key.split("\\")[-1] for key in data["visited"]]
    require(path==case["path"].split(),path)
    markers={}
    for label,event,count in case["events"]:
        ticks=list(map(int,re.findall(r"^\[cs.starts\] b (\d+): .*?"+re.escape(label)+
                                      r" r0 runs "+str(event)+r" <-",log,re.M)))
        require(len(ticks)==count,(label,event,count,ticks))
        markers[f"{label}:{event}"]=ticks
    if case.get("rock"):
        steer=case["rock"]=="turn"
        attempts=1 if steer else 3
        impacts=[8792,9152,9512,9872][:1 if steer else 4]
        require(life["restarts"]==[8992,9352,9712][:attempts] and
                life["life_changes"]==[[8956,5,4],[9316,4,3],[9676,3,2]][:attempts],life)
        for label in ["act_CRASH:4895","act_CORTEX:1621"]:
            require(markers[label]==impacts,(label,impacts))
        require(all(re.search(r"b "+str(k)+r": .*act_CRASH r0 runs 4895 <- NITROCRATE",log)
                    for k in impacts),impacts)
        pad=readpad(p/"route.padlog")
        state=None
        for t in range(1, stop+1):
            state=pad.get(t,state)
            if t>=8791:
                left=steer and 9073<=t<9147
                require(state==("0000 64 128 128 128" if left else "0000 128 128 128 128"),(t,state))
        markers["resume"]=[next(int(k) for k,_,dead,g,_ in samples if int(k)>b and
                                 g=="12" and dead=="0") for b in life["restarts"]]
        if steer:
            require(float(samples[-1][1].split()[0])<50, samples[-1])
    if case.get("boss"):
        intro=markers["DINGODILE_BOSSFIGHT_DIRECTOR:5229"][0]
        exit_tick=next(int(k) for k,_,_,_,a in samples if a.endswith("boil2lck"))
        slams=[int(k) for k in re.findall(r"^\[cs.starts\] b (\d+): .*?act_CRASH1 r0 runs 297 <-",log,re.M)
               if intro<int(k)<exit_tick]
        gems=[int(k) for k in re.findall(r"^\[cs.starts\] b (\d+): .*?boiler_6 CRYSTAL r0 runs 5197 <-",log,re.M)]
        require(len(gems)==1 and gems[0]<intro and len(slams)==4 and
                slams[-1]<exit_tick<markers["CHECKPOINTCRATE:1055"][-1],(gems,slams,exit_tick))
        markers.update(crystal=gems,slams=slams,exit_boss=[exit_tick])
    if case.get("together"):
        import math
        arrivals=[]
        for n,(tick,pos,dead,state,area) in enumerate(samples):
            if state!="12" or (arrivals and area==arrivals[-1][1]):
                continue
            arrivals.append((int(tick),area,pos))
        require([a[1].split("\\")[-1] for a in arrivals]==
                "boiler_1 boiler_2 boiler_x boiler_3 boiler_x boiler_4".split(),arrivals)
        for k,area,pos in arrivals[-2:]:
            after=log.split(f"[probe] @{k} pos ",1)[1].split(f"[probe] @{k+1} pos ",1)[0]
            cortex=re.search(r"act_CORTEX' at \(([^)]+)\)",after)
            require(cortex and math.dist(list(map(float,pos.split())),list(map(float,cortex[1].split())))<2.2,
                    (k,area,pos,"Cortex distante ou ausente"))
            markers["dupla:"+str(k)]=[pos,cortex[1]]
    if case.get("retry"):
        death,debit,reset,location,area=case["retry"]
        require(life["first_dead"]==[death] and life["restarts"]==[reset]
                and life["life_changes"]==[[debit,5,4]] and not life["no_loss"],life)
        checkpoint,again=markers["CHECKPOINTCRATE:1055"][-2:]
        back=next((v for v in samples if int(v[0])>life["restarts"][0] and v[3]=="12"),None)
        require(back and int(back[0])==again and back[1]==location
                and back[2]=="0" and back[4].endswith(area),back)
        if area in ("boiler_4","boiler_5"):
            events=[v for v in log.splitlines() if v.startswith(f"[cs.starts] b {again-1}: ") and
                    area+" " in v]
            require(sum("STRAIGHT_PIPE_SECTION r0 runs 3367 " in v for v in events)==(3 if area=="boiler_4" else 2),events)
            require(any("act_CORTEX r0 runs 389 " in v for v in events),events)
        life["retry"]={"checkpoint":checkpoint,"return":again,
                       "ticks_to_death":life["first_dead"][0]-checkpoint,
                       "ticks_to_return":again-life["first_dead"][0]}
    return dict(exe=data["exe_sha256"],stop=stop,chunk=data["initial"],seed=data.get("seed",{}),
                path=path,markers=markers,life=life,samples=len(samples),end=data["end"],
                pad_sha256=hashlib.sha256((p/"route.padlog").read_bytes()).hexdigest(),
                trajectory=hashlib.sha256(json.dumps(samples).encode()).hexdigest())

def verify(name, run):
    case=CASES[name]
    reference=fingerprint(name,case)
    report=json.loads((QA/name/"replay.json").read_text())
    if not (report["verified"] and not report["divergences"] and report["sha256"]==reference["pad_sha256"]):
        raise ValueError("O trajeto original ainda não foi verificado")
    ROUTES.mkdir(exist_ok=True)
    pad=ROUTES/(name+".padlog")
    if not pad.exists():
        pad.write_bytes((QA/name/"route.padlog").read_bytes())
    if hashlib.sha256(pad.read_bytes()).hexdigest()!=reference["pad_sha256"]:
        raise ValueError("Padlog divergente")
    if run:
        dst=f"{run}/{name}"
        drive(dst,reference["stop"],pad=readpad(pad),chunk=reference["chunk"],**reference["seed"])
        actual=fingerprint(dst,case)
        different=[k for k,v in reference.items() if actual[k]!=v and not(k=="seed" and not v)]
        if different:
            raise ValueError((dst,different))
        reference["independent_replay"]=dst
    doc=(QA/run if run else ROUTES)/(name+".json")
    doc.write_text(json.dumps(reference,indent=2))
    print(name,"OK",reference["samples"],reference["life"]["life_range"],flush=True)

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run",help="nome de uma pasta nova dentro de analysis/campaign-drive")
    parser.add_argument("cases",nargs="*")
    args=parser.parse_args()
    if args.run and not re.fullmatch(r"[a-zA-Z0-9_-]+",args.run):
        parser.error("nome de pasta inválido")
    for name in args.cases or CASES:
        verify(name,args.run)

