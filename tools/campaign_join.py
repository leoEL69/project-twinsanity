"""Une os trechos a partir do capítulo 15 ao controle da campanha iniciada pelo título."""
from campaign_drive import QA, readpad, PROBE
from campaign_loss import loss_report
from campaign_start import OUT, run, inspect_run, sha256
from pathlib import Path
import json,hashlib,re,argparse

def require(ok,why):
    if not ok:raise ValueError(str(why))

def chain(name,stop,origin):
    parts=[]
    while True:
        d=(QA/name).resolve()
        meta=json.loads((d/'result.json').read_text())
        cmd=meta["cmd"]
        require(meta["complete"] and cmd[cmd.index('--config')+1]=='none',name)
        require(int(cmd[cmd.index('--stop-at')+1])>=stop,name)
        state=Path(cmd[cmd.index('--load-state')+1]).resolve()
        start=int(state.stem.removeprefix("at"))
        require(start<stop,name)
        parts.append((d,start+1,stop))
        if state==origin or not state.parent.is_relative_to(QA):break
        name=state.parent.relative_to(QA).as_posix()
        stop=start
    require(state==origin, (state,origin))
    return state,parts[::-1]

def record(target,state,parts,prefix):
    start=int(state.stem.removeprefix('at'))
    data=readpad(prefix)
    require(min(data)==1 and max(data)<=start,"intervalo incorreto do prefixo")
    rows=[]
    probes={}
    for folder,begin,end in parts:
        pad=readpad(folder/'route.padlog')
        require(min(pad)==begin,(folder,begin))
        data.update({k:v for k,v in pad.items() if begin<=k<=end})
        trace=(folder/'err.log').read_text(errors="replace")
        for t,p,dead,g,chunk in PROBE.findall(trace):
            k=int(t)
            if begin<=k<=end:probes[k]=(p,dead,g,chunk)
        rows.append([folder.relative_to(QA).as_posix(),begin,end])
    target.mkdir(parents=True,exist_ok=False)
    padlog=target/'campaign.padlog'
    padlog.write_text('# twinsanityevolved padlog v1\n# language-bank=0\n'+''.join(f'{k} {v}\n' for k,v in sorted(data.items())), encoding='ascii')
    require(len(probes)==parts[-1][2]-start,len(probes))
    meta=dict(parts=rows,source=str(state),start_sha256=sha256(state),samples=len(probes),pad_sha256=sha256(padlog))
    (target/'chain.json').write_text(json.dumps(meta,indent=2))
    return data,probes

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("leaf")
    ap.add_argument("stop",type=int)
    ap.add_argument("name")
    ap.add_argument("--verify",action="store_true")
    ap.add_argument("--save",type=int,action="append",default=[])
    ap.add_argument("--origin",type=Path,default=OUT/'hs229/at244110.ps2st')
    ap.add_argument("--prefix",type=Path,default=OUT/'journey22/campaign.padlog')
    a=ap.parse_args()
    require(re.fullmatch(r'[A-Za-z0-9_-]+',a.name),'pasta')
    target=OUT/a.name
    state,parts=chain(a.leaf,a.stop,a.origin.resolve())
    data,probes=record(target,state,parts,a.prefix.resolve())
    print(len(parts),len(probes),target)
    if not a.verify:return
    out=target/'verification'
    require(run(out,data,a.stop,state=state,saves=a.save)==0,'reprodução')
    doc=inspect_run(out,a.stop)
    log=(out/'stderr.log').read_text(errors='replace')
    doc['survival']=loss_report(log)
    actual={int(k):(p,d,g,c) for k,p,d,g,c in PROBE.findall(log)}
    diffs=sorted(k for k in set(probes)|set(actual) if probes.get(k)!=actual.get(k))
    doc['differences']=len(diffs)
    doc['first_differences']=diffs[:4]
    doc['checks']['same']=not diffs
    doc['checks']['no_loss']=doc['survival']['no_loss']
    (target/'report.json').write_text(json.dumps(doc,indent=2))
    print(doc['checks'],len(diffs),doc['last'])
    require(all(doc['checks'].values()),doc['checks'])

if __name__=="__main__":main()
