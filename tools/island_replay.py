"""Confere a rota dos capítulos 20 e 21 a partir de uma nova chegada a Rockslide."""
import argparse
import json
import re
import math
from pathlib import Path
from campaign_drive import QA, readpad, drive, ROOT
from campaign_resume import trace, compare, dense, concise
from campaign_loss import loss_report

BASE = ROOT / "analysis/campaign-start/island2"

def try_it(state, tag, begin=113809, end=148451, shifts=(), stages=(), diagnostic=False, tweak=None):
    t0 = int(state.stem.removeprefix('at'))
    delta = t0 - begin
    folder = QA / tag
    def offset(t):
        return t + delta + sum(gap for point, gap in shifts if t>=point)
    meta = json.loads((BASE/'chain.json').read_text())
    if not 113809 <= begin < end <= 148451:
        raise ValueError((begin,end))
    keys = dense(readpad(BASE/'campaign.padlog'),begin+1,end)
    clip = {offset(k):v for k,v in keys.items() if t0 < offset(k) <= offset(end)}
    if t0+1 not in clip:
        clip[t0+1] = keys[begin+1]
    if tweak:
        tweak(clip,offset)
    cut = stages or [b for _,_,b in meta['parts']]
    saves = sorted({offset(t) for t in [*cut,end] if begin<t<=end})
    if not diagnostic:
        drive(tag, offset(end),pad=concise(clip,t0+1,offset(end)),state=state.resolve(),saves=saves,testcfg=True)
    ref = trace(BASE/'verification/stderr.log', begin+1, end)
    obs = trace(folder/'err.log',t0+1,offset(end))
    aligned = {t:obs[offset(t)] for t in ref if offset(t) in obs}
    report = compare(ref,aligned,keys,0)
    report['actual_origin'] = t0
    report['loss'] = loss_report((folder/'err.log').read_text(errors='replace'))
    report['saves'] = saves
    report['end'] = [obs[max(obs)].chunk,obs[max(obs)].pos(),obs[max(obs)].lives]
    report['same_position'] = sum(s.pos()==ref[t].pos() for t,s in aligned.items())
    print({k:report[k] for k in ['compared','max_distance','first_drift','death','same_position','end']})
    print('no_loss',report['loss']['no_loss'],report['loss']['first_dead'])
    (folder/'alignment.json').write_text(json.dumps(report,indent=2))
    return report

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("state",type=Path)
    p.add_argument("tag")
    p.add_argument("--begin",type=int,default=113809)
    p.add_argument("--end",type=int,default=148451)
    p.add_argument("--shift",nargs=2,action="append",type=int,default=[])
    p.add_argument("--save",action="append",type=int,default=[])
    p.add_argument("--inspect",action="store_true")
    a=p.parse_args()
    try_it(a.state, a.tag, a.begin, a.end, a.shift, a.save, a.inspect)

