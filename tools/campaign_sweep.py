"""Provas de integração por mapa e por cena. Nunca usar como prova de campanha contínua."""
import argparse, csv, hashlib, json, os, re, shutil, subprocess, sys
from pathlib import Path
from campaign_start import sha256
from concurrent.futures import ThreadPoolExecutor
from test_stages import ROOT,NATIVE,CARD,ISO,WARP
sys.path.insert(0,str(NATIVE/'tools/cutscenes'))
from census import archive_chunks
EXE = Path(os.environ["TE_QA_EXE"]).resolve() if os.environ.get("TE_QA_EXE") else ROOT / "PC/Crash Twinsanity.exe"
JUDGE=NATIVE/'fixtures/judges/cutscene_skip_pal.json'
LOAD=NATIVE/'fixtures/padlogs/entries/school_sch_hub_sch_hub.padlog'
PROBE=re.compile(r'\[probe\] @(\d+) pos \(([^)]*)\).*? dead (\d+).*? gstate (\d+) chunk (\S+) clock')
STATES=re.compile(r'game state @ boundary (\d+): (\w+) \((\d+)\)')
FLAGS=['--deterministic','--skip-movies','--config','settings.ini','--no-kbm','--no-sdl-input','--no-audio',
       '--trace-state','--trace-player','10','--mc-dir','mc','--mods-dir','mods','--play-pad','route.padlog']
def cases():
    scripts=json.loads(JUDGE.read_text(encoding='utf8'))['cutscenes']
    for item in scripts:
        yield dict(item,kind='scene')
    for chunk in archive_chunks(str(ISO)):
        char='crash'
        if '\\school\\cortex\\' in chunk or '\\school\\madame\\' in chunk:char='cortex'
        if '\\school\\rooftop\\' in chunk:char='nina'
        yield dict(name=chunk.replace('\\','_'),chunk=chunk,kind='map',character=char)
def pad(item,delta):
    src=(NATIVE/item['padlog'] if 'padlog' in item else LOAD).read_text(encoding='utf8')
    return re.sub(r'^(\d{3,}) ',lambda m: str(int(m[1])+(delta if int(m[1])>2000 else 18))+' ',src,flags=re.M)
def analyze(d,item,rc,stop,delta):
    buf=(d/'err.log').read_text(encoding='utf8',errors='replace')
    st=[(int(t),name,int(code)) for t,name,code in STATES.findall(buf)]
    visited={};samples=0;dead=0
    for k,p,death,state,chunk in PROBE.findall(buf):
        if state=='12':
            visited.setdefault(chunk.lower(),int(k))
            samples+=1;dead+=int(death)
    chunks=item['chunk'].lower()
    linked=bool(re.search(r'-> '+re.escape(chunks)+r' \(flags [^,]+, linked 0x0*[1-9a-f]',buf,re.I))
    traps=re.findall(r'wasm trap|trap:|invalid call_indirect|SIGBUS|SIGSEGV|[1-9]\d* traps',buf,re.I)
    completed=rc==0 and not traps and f'--stop-at {stop} reached' in buf
    direct=chunks in visited
    trigger=[int(t) for t in re.findall(r'^\[cs\.start\] b (\d+): .* given starter',buf,re.M)]
    running=[(int(b),int(g)) for b,g in re.findall(r'^\[cs\.starts\] b (\d+): .+? runs (\d+)',buf,re.M)]
    hit=[b for b,g in running if g==item.get('site')]
    sequence=[(b,name) for b,name,c in st if b>=2400]
    watches=[b for b,name,c in st if c==13 and b>=(trigger[0] if trigger else 0)]
    returned=[b for b,name,c in st if c==12 and watches and b>watches[0]]
    valid=completed and direct and samples>0
    if item['kind']=='scene':
        valid=completed and bool(hit) and any(-10<=b-hit[0]<=240 for b in watches) and any(b>hit[0] for b in returned)
        if item.get('start') and not trigger:valid=False
    result=dict(name=item['name'],kind=item['kind'],target=item['chunk'],character=item.get('character','crash'),
                site=item.get('site'),synthetic_start=item.get('start',''),synthetic_actions=item.get('test',''),
                ok=valid,complete=completed,exit=rc,stop=stop,delta=delta,traps=traps,visited=visited,direct=direct,
                linked=linked,samples=samples,dead_samples=dead,states=sequence,start=trigger,
                site_at=hit,watching=watches,resumed=returned,graph_count=len(set(g for _,g in running)))
    (d/'result.json').write_text(json.dumps(result,indent=2),encoding='utf8')
    print('OK' if valid else 'CHECK',item['name'],rc,'play',samples,'site',hit[:2],'watch',watches[:3],flush=True)
    return result
def run(args):
    item,root,delta,stop,report=args
    out=root/item['name']
    if item['kind']=='scene':stop=stop or max(5900,item.get('stop',4800)+900)
    else:stop=stop or 3620
    if report:
        meta=json.loads((out/'launch.json').read_text())
        return analyze(out,item,meta['rc'],meta['stop'],meta['delta'])
    out.mkdir(parents=True,exist_ok=False)
    (out/'mods').mkdir()
    shutil.copyfile(ROOT/'PC/userdata/ps2r.ini',out/'settings.ini')
    mc=out/'mc-SLUS-20909'
    shutil.copytree(CARD,mc)
    bank=mc/'mc0/BESLES-52568/Bank0.bin'
    chars=WARP['CHARACTERS']
    bank.write_bytes(WARP['warp'](bank.read_bytes(),item['chunk'],65535,chars[item.get('character','crash')],
                                  {k:item[k] for k in ['area','story','open'] if k in item},
                                  chars.get(item.get('second')),item.get('pairing')))
    (out/'route.padlog').write_text(pad(item,delta),encoding='utf8')
    env={k:v for k,v in os.environ.items() if not k.startswith('TE_')}
    env.update(TE_GFX_HEADLESS='1',TE_GFX_NO_DRAW='1')
    if item['kind']=='scene':
        env.update(TE_CUTSCENE_STARTS='1')
        for k,e in [('start','TE_CUTSCENE_START'),('test','TE_TEST_ACTIONS')]:
            if k in item:env[e]=re.sub(r'@(\d+)',lambda m:'@'+str(int(m[1])+delta),item[k])
    else:env['TE_CUTSCENE_LINKS']='play'
    cmd=[str(EXE),'--iso',str(ISO),*FLAGS,'--stop-at',str(stop)]
    si=subprocess.STARTUPINFO()
    si.dwFlags|=subprocess.STARTF_USESHOWWINDOW
    si.wShowWindow=subprocess.SW_HIDE
    with (out/'err.log').open('wb') as f:
        try:
            rc=subprocess.run(cmd,cwd=out,env=env,stderr=f,stdout=subprocess.DEVNULL,timeout=100,
                              startupinfo=si,creationflags=subprocess.CREATE_NO_WINDOW).returncode
        except subprocess.TimeoutExpired:rc=-1
    (out/'launch.json').write_text(json.dumps(dict(stop=stop,delta=delta,rc=rc,cmd=cmd,sha256=sha256(EXE))),encoding='utf8')
    return analyze(out,item,rc,stop,delta)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--only',default='')
    p.add_argument('--kind',choices=['map','scene','all'],default='all')
    p.add_argument('--delta',type=int,default=18)
    p.add_argument('--stop',type=int,default=0)
    p.add_argument('--jobs',type=int,default=4)
    p.add_argument('--report',action='store_true')
    p.add_argument('--exe',type=Path,default=EXE)
    a=p.parse_args()
    EXE=a.exe.resolve()
    wanted=[(item,a.out.resolve(),a.delta,a.stop,a.report) for item in cases() if a.kind in ('all',item['kind']) and re.search(a.only,item['name'])]
    assert wanted
    with ThreadPoolExecutor(max_workers=a.jobs) as pool:
        results=list(pool.map(run,wanted))
    summary={k:{'passed':sum(r['ok'] for r in results if r['kind']==k),'total':sum(r['kind']==k for r in results),
                'traps':sum(bool(r['traps']) for r in results if r['kind']==k)} for k in ['scene','map']}
    (a.out/'report.json').write_text(json.dumps(dict(summary=summary,results=results),indent=2),encoding='utf8')
    print(summary)


