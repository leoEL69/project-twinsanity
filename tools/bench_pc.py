"""Medição do port PC. Janela oculta, renderização real com o relógio de jogo."""
import argparse,os,time,re,json,subprocess,hashlib,statistics,shutil
from pathlib import Path
from campaign_drive import EXE,ROOT,ISO,PROBE,readpad

from campaign_start import sha256 as hashfile


def run(args,rate):
    d=args.out/str(rate)
    d.mkdir(parents=True,exist_ok=False)
    for sub in ['mc','mods','leg']:(d/sub).mkdir()
    shutil.copyfile(args.config,d/'test.ini')
    if not args.repeat:
        with (d/'test.ini').open('a') as cfg:cfg.write('\nvideo.interp = on\n')
    pad=readpad(args.padlog)
    first=args.start
    active=max(k for k in pad if k<=first+1)
    pad[first+1]=pad[active]
    stop=first+args.frames
    (d/'test.padlog').write_text('# twinsanityevolved padlog v1\n# language-bank=0\n'+''.join(f'{t} {v}\n' for t,v in sorted(pad.items()) if first<t<=stop or t==1),encoding='ascii')
    cmd=[str(args.exe.resolve()),'--iso',str(ISO),'--load-state',str(args.save.resolve()),'--config','test.ini',
         '--frame-rate',rate,'--skip-movies','--no-kbm','--no-sdl-input','--disc-speed','console','--trace-state',
         '--trace-player','1','--play-pad','test.padlog','--mc-dir','mc','--mods-dir','mods','--stop-at',str(stop),'--harness-out','leg']
    env={k:v for k,v in os.environ.items() if not k.startswith('TE_')}
    keys=list(range(first+120,stop-10,180))
    env.update(TE_GFX_HEADLESS='1',TE_GFX_RENDER_THREAD='1',SDL_AUDIODRIVER='dummy',
               TE_GFX_SUMMARY_EVERY=str(40 if rate=='uncapped' else int(rate)//6),
               TE_TICK_LOG_MS='0',TE_HARNESS_KEYS=','.join(map(str,keys)))
    si=subprocess.STARTUPINFO()
    si.dwFlags|=subprocess.STARTF_USESHOWWINDOW
    si.wShowWindow=subprocess.SW_HIDE
    t0=time.perf_counter()
    with (d/'run.log').open('w',encoding='utf8') as f:
        p=subprocess.Popen(cmd,cwd=d,env=env,stderr=subprocess.PIPE,stdout=subprocess.DEVNULL,
                           startupinfo=si,creationflags=subprocess.CREATE_NO_WINDOW,text=True,errors='replace')
        for line in p.stderr:
            f.write('%.6f %s'%(time.perf_counter()-t0,line))
        rc=p.wait()
    s=(d/'run.log').read_text(encoding='utf8')
    if rc or f'--stop-at {stop} reached' not in s:raise RuntimeError((rc,s[-700:]))
    ticks=[(float(t),int(b),float(ms)) for t,b,ms in re.findall(r'^([\d.]+) \[twinsanityevolved\] tick: boundary (\d+) took ([\d.]+) ms',s,re.M) if int(b)>=first+100]
    summary=[(float(t),int(b)) for t,b in re.findall(r'^([\d.]+) \[te.gfx\] summary: presents (\d+) ',s,re.M) if ticks and float(t)>=ticks[0][0]]
    def rateof(items):
        return round((items[-1][1]-items[0][1])/(items[-1][0]-items[0][0]),2) if len(items)>1 else None
    probes=PROBE.findall(re.sub(r'^[\d.]+ ','',s,flags=re.M))
    hashes={int(k):h for k,h in re.findall(r'^(\d+),(\S+)',(d/'leg/frames.fhash').read_text(),re.M) if int(h,16)}
    data=dict(setting=rate,exe=hashfile(args.exe),start=first,clock_frames=args.frames,control=hashfile(args.padlog),config=hashfile(d/'test.ini'),fps=rateof(summary),hz=rateof(ticks),
              tick_p99_ms=round(statistics.quantiles([v[2] for v in ticks],n=100)[-1],3) if len(ticks)>100 else None,
              samples=len(probes),trajectory=hashlib.sha256(str(probes).encode()).hexdigest(),end=probes[-1:] or None,
              render_windows=len(summary),real_frames=hashes,keys_ok=set(keys)==set(hashes),
              census=[s1[:300] for s1 in s.splitlines() if re.search(r'\[twinsanityevolved\] (clock:|ticks:|present=|audio: device=)|\[te.gfx\] presenter: frame rate',s1)])
    (d/'stats.json').write_text(json.dumps(data,indent=2))
    print(rate,data['fps'],data['hz'],data['tick_p99_ms'],data['samples'],len(hashes),data['end'],flush=True)
    return data

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('out',type=Path)
    p.add_argument('rates',nargs='+',choices=['30','60','120','144','240','uncapped'])
    p.add_argument('--repeat',action='store_true')
    p.add_argument('--frames',type=int,default=840)
    p.add_argument('--save',type=Path,default=ROOT/'PC/userdata/treino/Praia.ps2st')
    p.add_argument('--exe',type=Path,default=EXE)
    p.add_argument('--start',type=int,default=2668,help='Último ciclo já executado no estado fornecido')
    p.add_argument('--padlog',type=Path,default=ROOT/'analysis/campaign-start/route.padlog')
    p.add_argument('--config',type=Path,default=ROOT/'PC/userdata/ps2r.ini')
    args=p.parse_args()
    if args.frames<240:p.error('São necessários ao menos 240 ciclos para a medição.')
    data=[run(args,r) for r in args.rates]
    report=dict(runs=data,same_path=all(x['samples'] and x['trajectory']==data[0]['trajectory'] for x in data),
                same_frames=all(x['keys_ok'] and x['real_frames']==data[0]['real_frames'] for x in data))
    (args.out/'report.json').write_text(json.dumps(report,indent=2))
