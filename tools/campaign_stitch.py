"""Repetição integral a partir de LOAD GAME com comandos das tentativas curtas."""
from campaign_drive import *
from campaign_loss import loss_report
def stitch(leaf,stop,name,save=()):
    route={};at=stop;parts=[]
    while True:
        work=QA/leaf;info=json.loads((work/'result.json').read_text())
        assert info['complete'] and info['rc']==0
        cmd=info['cmd']
        parent=Path(cmd[cmd.index('--load-state')+1]) if '--load-state' in cmd else None
        first=int(parent.stem)+1 if parent else 1
        assert first<=at<=int(cmd[cmd.index('--stop-at')+1])
        pad=readpad(work/'route.padlog')
        assert min(pad)==first, (leaf,first,min(pad))
        route.update({k:v for k,v in pad.items() if first<=k<=at})
        parts.append([leaf,first,at])
        if not parent:break
        leaf=parent.parent.relative_to(QA).as_posix()
        at=first-1
    character=re.search(r'^# character=(\S+)',(PADS/(leaf+'.padlog')).read_text(),re.M) if leaf.startswith('entries/') else None
    target=QA/name
    seed=info.get('seed') or {'character':character[1] if character else 'crash'}
    result=drive(name,stop,route,info['initial'],saves=save,**seed)
    def load(f):
        return {int(t):[p,dead,g,part] for t,p,dead,g,part in PROBE.findall((QA/f/'err.log').read_text(errors='replace'))}
    joined=load(name);mismatches=[];seen=0
    for piece,first,last in reversed(parts):
        old=load(piece)
        for t in range(first,last+1):
            if t in old or t in joined:
                seen+=1
                if old.get(t)!=joined.get(t):mismatches.append([piece,t,old.get(t),joined.get(t)])
    log=(target/'err.log').read_text(errors='replace')
    replay=dict(**loss_report(log),
                seed=seed,start=info['initial'],parts=parts[::-1],samples=seen,divergences=len(mismatches),first=mismatches[:4],
                command=result['cmd'],verified=result['complete'] and not mismatches and seen>0,sha256=hashlib.sha256((target/'route.padlog').read_bytes()).hexdigest())
    (target/'replay.json').write_text(json.dumps(replay,indent=2))
    print('checked',seen,'differences',len(mismatches),mismatches[:1])
    return replay
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('leaf');p.add_argument('stop',type=int);p.add_argument('name')
    a=p.parse_args()
    assert stitch(a.leaf,a.stop,a.name)['verified']

