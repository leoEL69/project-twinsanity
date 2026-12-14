"""Auditoria da cobertura de cenas e fases do jogo nativo. Preserva os testes que falharam."""
import json,re
from pathlib import Path
from collections import Counter
from campaign_sweep import ROOT,JUDGE,STATES
BASE=ROOT/'analysis'
def read(d):return json.loads((d/'report.json').read_text())['results']
def watches(states,after):
    # Critério de trechos de native/tools/cutscenes/verify.py. Une intervalos menores que 31.
    starts=[];i=0
    while i<len(states):
        t,g=states[i]
        if t<=after or g!=13:i+=1;continue
        j=i+1
        while j<len(states):
            if states[j][1]==12:
                nxt=next(((t1,g1) for t1,g1 in states[j+1:] if g1!=12),None)
                if not nxt or nxt[1]!=13 or nxt[0]-states[j][0]>30:break
            j+=1
        if j<len(states):starts.append([t,states[j][0]])
        i=j+1
    return starts
def scene(item,r,s):
    states=[(int(t),int(code)) for t,_,code in STATES.findall(s)]
    after=(r['start'] or [0])[0];vis=watches(states,after)
    n=item.get('nth',1)
    events=[(int(t),int(g)) for t,g in re.findall(r'^\[cs\.starts\] b (\d+): .+? runs (\d+)',s,re.M) if int(g) in item['graphs'] and int(t)>2000]
    w=vis[n-1] if n<=len(vis) else None
    before=[e for e in events if w and e[0]<=w[0]+10]
    seen=bool(w and r['complete'] and (not item.get('start') or after))
    observed=bool(seen and before)
    return dict(name=item['name'],watching=w,graph=before[-1] if before else None,nth=n,
                original_check=r['ok'],watched_and_resumed=seen,graph_observed=observed,
                graph_within_240=bool(observed and w[0]-before[-1][0]<=240),
                site=item['site'],explicit_trigger=bool(item.get('start')),actions=bool(item.get('test')),
                chapter_load=True,exit=r['exit'])
def main():
    a=BASE/'campaign-sweep';b=BASE/'campaign-late';c=BASE/'campaign-reference'
    scenes={x['name']:x for x in json.loads(JUDGE.read_text())['cutscenes']}
    failed={x['target']:x for x in read(c)}
    maps={x['target']:dict(exit=x['exit'],same_reference_failure=x['target'] in failed and failed[x['target']]['exit']==x['exit'] and failed[x['target']]['traps']==x['traps']) for x in read(a) if x['kind']=='map'}
    tests=[]
    def keep(t,tag,path):
        if t.lower() in maps:maps[t.lower()].setdefault(tag,path)
    for d in [a,b]:
        for r in read(d):
            log=d/r['name']/'err.log';s=log.read_text(errors='replace')
            if r['kind']=='scene':tests.append(scene(scenes[r['name']],r,s))
            if not r['complete']:continue
            short=log.relative_to(ROOT).as_posix()
            for t,frame in r['visited'].items():keep(t,'active',[short,frame])
            for line in s.splitlines():
                if line.startswith('[cs.links] {'):
                    e=json.loads(line[11:])
                    if e['i']:keep(e['chunk'],'instances',[short,e['b'],len(e['i'])])
                elif line.startswith('[probe]   link '):
                    m=re.search(r'-> (levels\S+) \(flags \w+, linked 0x0*[1-9a-f]',line,re.I)
                    if m:keep(m[1],'linked',short)
                elif line.startswith('[probe]   inst '):
                    for leaf,part in [('HubBoat2',r'levels\earth\hub\hubboat2'),('Roof04',r'levels\school\rooftop\roof04')]:
                        if "'|"+leaf+"|" in line:keep(part,'actor',short)
    assert len(maps)==134 and len(tests)==51
    counts={tag:sum(bool(t[tag]) for t in tests) for tag in ['original_check','watched_and_resumed','graph_observed','graph_within_240','explicit_trigger','actions']}
    counts['scene_entries']=len(tests)
    counts['maps']={k:sum(bool(r.get(k)) for r in maps.values()) for k in ['active','instances','actor','linked','same_reference_failure']}
    counts['maps']['total']=len(maps)
    counts['maps']['evidence']=sum(any(r.get(k) for k in ('actor','active','instances','linked')) for r in maps.values())
    report=dict(summary=counts,scenes=tests,maps=maps)
    (BASE/'campaign-audit.json').write_text(json.dumps(report,indent=2))
    print(counts)
    for t in tests:
        if not t['graph_within_240']:print(t['name'],t['watching'],t['graph'])
    print('sem evidencia', [k for k,r in maps.items() if not any(r.get(tag) for tag in ('actor','active','instances','linked'))])
if __name__=='__main__':main()

