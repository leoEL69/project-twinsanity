"""Reprodução NTSC-U segmentada, sem alterações no executável e sem alterar o cartão do jogador."""
import argparse,json,os,re,subprocess,shutil,hashlib
from pathlib import Path
from campaign_start import sha256
from concurrent.futures import ThreadPoolExecutor
from campaign_sweep import EXE,ROOT,NATIVE,CARD,ISO,WARP,PROBE
PADS=NATIVE/'fixtures/padlogs'
QA=ROOT/'analysis/campaign-drive'
NEUTRAL='0000 128 128 128 128'
def readpad(f,offset=0):
    out={}
    for line in f.read_text().splitlines():
        if line and line[0].isdigit():
            k,record=line.split(' ',1)
            out[int(k)+(offset if int(k)>1 else 0)]=record.split('#')[0].strip()
    return out
def fixture(name):
    return readpad(PADS/(name+'.padlog'),18)
def drive(name,stop,pad=None,chunk=None,state=None,saves=(),capture=0,plan=None,character='crash',story=None,extra=(),testcfg=False,second=None,pairing=None,cs_interval=None):
    d=QA/name
    d.mkdir(parents=True,exist_ok=False)
    (d/'mods').mkdir()
    shutil.copyfile(ROOT/'PC/userdata/ps2r.ini',d/'test.ini')
    if state:
        if not state.is_absolute():state=QA/state
        assert state.is_file()
        chunk=None
        if (state.parent/'mc-SLUS-20909').exists():shutil.copytree(state.parent/'mc-SLUS-20909',d/'mc-SLUS-20909')
    elif chunk:
        shutil.copytree(CARD,d/'mc-SLUS-20909')
        bank=d/'mc-SLUS-20909/mc0/BESLES-52568/Bank0.bin'
        bank.write_bytes(WARP['warp'](bank.read_bytes(),chunk,65535,WARP['CHARACTERS'][character],story or {},WARP['CHARACTERS'].get(second),pairing))
    cmd=[str(EXE),'--iso',str(ISO),'--deterministic','--skip-movies','--config','none' if testcfg else 'test.ini',
         '--no-kbm','--no-sdl-input','--no-audio','--trace-state','--trace-player','1','--mc-dir','mc','--mods-dir','mods']
    if state:cmd+=['--load-state',str(state)]
    if pad is not None:
        assert plan is None
        (d/'route.padlog').write_text('# twinsanityevolved padlog v1\n# language-bank=0\n'+''.join(
           f'{t} {pad[t]}\n' for t in sorted(pad) if t<=stop),encoding='ascii')
        cmd+=['--play-pad','route.padlog']
    else:
        assert plan
        for line in plan.splitlines():
            row=line.split('#')[0].strip()
            if row:assert row.split()[0] in 'goto gotoj dash jump spin hold look wait idle at until-chunk until-gstate instances tables until-inst until-air until-flag watch hulls until-graph stop'.split()
        (d/'route.plan').write_text(plan,encoding='ascii')
        cmd+=['--autopilot','route.plan','--record-pad','route.padlog','--disc-speed','console']
    cmd+=['--stop-at',str(stop),'--dump-collision','.',*extra]
    for n in saves:cmd+=['--save-state',f'{n}.ps2st@{n}']
    env={k:v for k,v in os.environ.items() if not k.startswith('TE_')}
    env.update(TE_GFX_HEADLESS='1',TE_CUTSCENE_STARTS='1')
    if cs_interval:env['TE_CUTSCENE_STATE']=str(int(cs_interval))
    if capture:
        (d/'frames').mkdir()
        env.update(TE_GFX_DUMP_DIR='frames',TE_GFX_DUMP_EVERY=str(capture))
    else:env['TE_GFX_NO_DRAW']='1'
    si=subprocess.STARTUPINFO()
    si.dwFlags|=subprocess.STARTF_USESHOWWINDOW
    si.wShowWindow=subprocess.SW_HIDE
    with (d/'err.log').open('wb') as f:
        rc=subprocess.run(cmd,cwd=d,env=env,stderr=f,stdout=subprocess.DEVNULL,timeout=max(400,stop/90),startupinfo=si,creationflags=subprocess.CREATE_NO_WINDOW).returncode
    buf=(d/'err.log').read_text(encoding='utf8',errors='replace')
    visited={}; events=[];end=None;dead=0
    for k,p,death,status,part in PROBE.findall(buf):
        if status!='12':continue
        here=part.split('\\')[-1]
        end=[int(k),p,here,int(death)]
        if not events or events[-1][2:]!=end[2:]:events.append(end)
        dead+=int(death)
        visited.setdefault(part,int(k))
    ok=rc==0 and f'--stop-at {stop} reached' in buf and not re.search('invalid call_indirect|wasm trap|[1-9][0-9]* traps',buf)
    info=dict(name=name,rc=rc,complete=ok,cmd=cmd,initial=chunk,seed=dict(character=character,second=second,story=story,pairing=pairing,testcfg=testcfg),events=events,visited=visited,end=end,dead=dead,exe_sha256=sha256(EXE))
    (d/'result.json').write_text(json.dumps(info,indent=2))
    print(name,rc,[(a,c,e) for a,b,c,e in events][:15],end,flush=True)
    return info
def trial(name):
    if name.startswith('entries/'):
        p=PADS/(name+'.padlog')
        opts=dict(re.findall(r"^# (character|chunk)=(\S+)",p.read_text(),re.M))
        pad=readpad(p,18)
        if p.stem in ('ice_highseas_gpa01','ice_slipslide_l05start'):
            pad={k+(40 if k>2000 else 0):v for k,v in pad.items()}
        return drive(name,3300,pad,opts['chunk'],saves=[3200],character=opts.get('character','crash'))
    if name in ('cavern_nitrocav','iceclimb_bergs','totem_beach'):
        start,stop={'cavern_nitrocav':(r'earth\cavern\cavent',8350),'iceclimb_bergs':(r'ice\iceclimb\caveent',4420),'totem_beach':(r'earth\totem\l03beach',4100)}[name]
        return drive(name,stop,fixture(name),'levels\\'+start,saves=[stop-20])
    if name.startswith('totem'):
        diff=int(name[5:])
        pad={k:v for k,v in fixture('totem_beach').items() if k<2850}
        pad.update({k+diff:v for k,v in fixture('totem_hokum_user_desktop').items() if k>=3054})
        return drive(name,9220+diff,pad,r'levels\earth\totem\l03beach',saves=[3500,5600])
    raise ValueError(name)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('names',nargs='+')
    a=p.parse_args()
    if a.names==['entries']:a.names=['entries/'+p.stem for p in sorted((PADS/'entries').glob('*.padlog'))]
    with ThreadPoolExecutor(max_workers=3) as pool:list(pool.map(trial,a.names))

