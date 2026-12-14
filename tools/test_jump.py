"""Testa salto duplo e giro em ambos os builds e gera um estado opcional da praia."""
from pathlib import Path
import argparse, json, os, subprocess
from test_native import ROOT, FIXTURES, ISO, PROBE, sha256, require, LAUNCH

def run(exe,out,iso,save):
    out.mkdir(parents=True,exist_ok=False)
    for d in ('mc','mods','harness'):
        (out/d).mkdir()
    entry=(FIXTURES/'padlogs/hub_entry_ntsc.padlog').read_text(encoding='ascii')
    actions=entry.split('# end at boundary')[0]+"""
2678 4000 128 128 128 128  # cross
2694 0000 128 128 128 128
2700 4000 128 128 128 128  # cross again
2710 0000 128 128 128 128
2780 8000 128 128 128 128  # spin
2790 0000 128 128 128 128
2812 0000 128 1 128 128
2900 0000 128 128 128 128
"""
    (out/'actions.padlog').write_text(actions,encoding='ascii')
    script=LAUNCH.replace('walk.padlog','actions.padlog')
    if save:
        script=script.replace('--harness-out harness','--harness-out harness --save-state Praia.ps2st@2668')
    env={k:v for k,v in os.environ.items() if not k.startswith('TE_')}
    env.update(QA_EXE=str(exe),QA_OUT=str(out),QA_STOP='2950',QA_ISO=str(iso),TE_GFX_HEADLESS='1')
    subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',script],
                   env=env,check=True,creationflags=subprocess.CREATE_NO_WINDOW)
    if save:
        require((out/'Praia.ps2st').stat().st_size>32*1024**2,'Estado não foi criado')
    return check(out)

def check(out):
    data=(out/'stderr.log').read_text(encoding='utf8',errors='replace').splitlines()
    probes={int(m[1]):m.groups()[1:] for l in data if (m:=PROBE.match(l))}
    require(probes[2678][3]=='12' and probes[2950][3]=='12','Fora da fase')
    ys=[float(x[0].split()[1]) for k,x in probes.items() if 2678<=k<2780]
    require(max(ys)-ys[0] > 3.5 and abs(ys[-1]-ys[0])<0.12,'Salto ou aterrissagem inesperados')
    traces={p:sha256(out/'harness'/p) for p in ['state.trace','audio.ahash','frames.fhash']}
    require(len((out/'harness/frames.fhash').read_text().splitlines())==2762,'Contagem de quadros divergente')
    return (traces,probes)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out',required=True,type=Path)
    p.add_argument('--iso',type=Path,default=ISO)
    p.add_argument('--baseline',type=Path,default=ROOT/'native/build-pc/baseline.exe')
    p.add_argument('--rust',type=Path,default=ROOT/'PC/Crash Twinsanity.exe')
    args=p.parse_args()
    out=args.out.resolve()
    base=run(args.baseline.resolve(),out/'reference',args.iso.resolve(),False)
    game=run(args.rust.resolve(),out/'rust',args.iso.resolve(),True)
    require(base==game,'Diferença entre a trajetória ou os hashes das duas versões')
    report={'hashes':game[0],'samples':len(game[1]),'exe':sha256(args.rust),
            'save':sha256(out/'rust/Praia.ps2st')}
    (out/'result.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    print('OK',report)
