"""Reconstrói os comandos de direção pelo mapa a partir de trechos já verificados."""
import argparse
import json
import re
from pathlib import Path
from campaign_drive import QA, drive

STEP = re.compile(r"^\[autopilot\] @(\d+) step \d+ \(line (\d+)\): ",re.M)
def plans(route, begin, end, offset, folder=QA):
    info=json.loads((folder/route/'replay.json').read_text())
    if not info['verified'] or not info['no_loss']:
        raise ValueError('Rota de referência inválida')
    steps=['at '+str(begin+offset+1)]
    for part,first,last in info['parts']:
        if first>end or last<=begin:
            continue
        if first<=begin:
            raise ValueError('Comece no final de um trecho '+part)
        source=folder/part
        if not (source/'route.plan').exists():
            raise ValueError(f'{part} usa padlog em {first} a {last}')
        lines=(source/'route.plan').read_text().splitlines()
        log=(source/'err.log').read_text(errors='replace')
        finish=min(last,end)
        markers=[(int(t),lines[int(k)-1].split('#')[0].strip().split()) for t,k in STEP.findall(log) if int(t)<=finish]
        for i,(t,op) in enumerate(markers):
            if not op or op[0] in ('instances','tables','watch','hulls','stop'):
                continue
            if op[0]=='at':
                op[1]=str(min(int(op[1]),finish+1)+offset)
            if i+1==len(markers):
                length=finish-t+1
                if op[0] in ('wait','idle','at'):
                    continue
                j={'goto':4,'gotoj':4,'dash':3,'hold':2}.get(op[0])
                if j and len(op)>j:op[j]=str(min(int(op[j]),length))
            steps.append(' '.join(op))
        steps.append(f'at {finish+1+offset}')
    steps.append('wait 240')
    return '\n'.join(steps)+'\n'

def follow(source,name,begin,end,save=(),route='boiler-classroom',testcfg=False):
    offset=int(Path(source).stem.removeprefix("at"))-begin
    plan=plans(route,begin,end,offset)
    return drive(name,end+offset,state=Path(source),plan=plan,saves=[s+offset for s in save],testcfg=testcfg)

if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('source',type=Path)
    ap.add_argument('name')
    ap.add_argument('begin',type=int)
    ap.add_argument('end',type=int)
    ap.add_argument('saves',nargs='*',type=int)
    ap.add_argument('--route',default='boiler-classroom')
    ap.add_argument('--testcfg',action='store_true')
    args=ap.parse_args()
    follow(args.source,args.name,args.begin,args.end,args.saves,args.route,args.testcfg)

