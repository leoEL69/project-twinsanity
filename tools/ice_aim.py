"""Verificação somente de leitura da mira na gravação dec-to-credits.

Os três estados auxiliares vêm dos ensaios intermediários. A conclusão da
rota é comprovada por um replay à parte, sem essas restaurações.
"""
import json
import struct
from pathlib import Path

from campaign_drive import QA, readpad

PROOF = QA / "ice-proof"
TRIAL = QA / "ice-explore"


def look(path):
    # native/game/include/game/characters.h, LookController.
    # Identificadores específicos desta gravação e deste executável.
    data=path.read_bytes()
    key=struct.pack("<II",0x2F3580,0xD3D640)
    offsets=[]
    pos=0
    while (pos:=data.find(key,pos))>=0:
        if struct.unpack_from("<5f",data,pos+0x3c)==(-1.,.5,1.,-1.,1.):
            offsets.append(pos)
        pos+=1
    assert len(offsets)==1
    p=offsets[0]
    return dict(state=path.relative_to(QA).as_posix(),file_offset=p,attached=data[p+8],
                rest_seconds=struct.unpack_from("<f",data,p+0x60)[0],
                aim=struct.unpack_from("<4f",data,p+0x70))


def samples(path):
    for line in path.open(encoding="utf8",errors="replace"):
        if not line.startswith("[cs.state] {"):
            continue
        state=json.loads(line.split(" ",1)[1])
        for chunk in state["chunks"]:
            if chunk["c"].endswith(r"\throne"):
                yield state["b"],chunk["i"]


def main():
    logs=TRIAL/"dec-aim"
    snapshots=[look(TRIAL/(name+".ps2st")) for name in
               ("ac356/79556","ac369a0/80431","ac371/80916")]
    assert [x["attached"] for x in snapshots]==[0,0,1]
    durations=[x["rest_seconds"] for x in snapshots]
    assert durations[0]>durations[1]>0>durations[2]
    commands=readpad(PROOF/"dec-to-credits"/"route.padlog")
    assert readpad(logs/"route.padlog")=={b:v for b,v in commands.items() if b>=79557}
    records=[]
    transitions=[]
    floor=None
    prior=None
    for b,actors in samples(logs/"err.log"):
        for actor in actors:
            obj=actor["n"]
            if obj=="MECHA_ROCKET" and floor is None and actor["p"][1]<=0.001:
                floor=dict(frame=b,id=actor["id"],xyz=actor["p"])
            if obj=="MECHA_FIST" and b in (79625,79832,80530,80540,80550,80560,80570,80580,80620):
                records.append(dict(frame=b,xyz=actor["p"]))
            if obj=="|throne|act_FINAL_BOSS":
                current=next((node for code,node,_ in actor["r"][0] or [] if code==5729),None)
                if current!=prior:
                    transitions.append([b,current])
                prior=current
    assert floor["frame"]==79832 and len(records)==9
    assert [x[1] for x in transitions]==[0,1,5,2,6,4,7,3,8,None]
    output=dict(look_snapshots=snapshots,first_rocket_at_floor=floor,
                fist_samples=records,graph_5729=transitions)
    (PROOF/"dec-aim.json").write_text(json.dumps(output,indent=2)+"\n",encoding="utf8")
    print(floor,transitions)


if __name__=="__main__":
    main()
