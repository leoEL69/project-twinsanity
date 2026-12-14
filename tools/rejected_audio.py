"""Localiza solicitações de som recusadas antes do primeiro retorno ao Iceberg Lab."""
import argparse, os, re, json, subprocess
from pathlib import Path
from campaign_drive import ROOT, ISO
from campaign_start import OUT, sha256

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('out', type=Path)
    ap.add_argument('--exe', type=Path, default=ROOT/'native/build-pc/TwinsanityRust.exe')
    ap.add_argument('--stop', type=int, default=115800)
    args=ap.parse_args()
    dst=args.out.resolve()
    dst.mkdir(parents=True,exist_ok=False)
    for folder in ['mods','mc']:
        (dst/folder).mkdir()
    exe=args.exe.resolve()
    pad=OUT/'journey22/campaign.padlog'
    env={k:v for k,v in os.environ.items() if not k.startswith('TE_')}
    env.update(TE_GFX_HEADLESS='1',TE_GFX_NO_DRAW='1',TE_AUDIO_REJECTIONS='1')
    cmd=[str(exe),'--iso',str(ISO),'--deterministic','--config','none','--skip-movies','--no-sdl-input',
         '--no-kbm','--no-audio','--trace-state','--trace-player','1','--mc-dir','mc',
         '--mods-dir','mods','--play-pad',str(pad),'--stop-at',str(args.stop)]
    previous=None
    rejects=[]
    total=None
    with (dst/'stderr.log').open('w') as log:
        rc=subprocess.run(cmd,env=env,cwd=dst,creationflags=subprocess.CREATE_NO_WINDOW,
                          stderr=log,stdout=subprocess.DEVNULL,timeout=1800).returncode
    for row in (dst/'stderr.log').open(errors='replace'):
        if row.startswith('[probe] @') and ' pos ' in row:
            previous=row.strip()
        if row.startswith('[audio.reject]'):
            reject=dict(re.findall(r'(\w+)=(-?\d+)',row))
            print(row, previous)
            rejects.append(dict(play=reject,previous=previous))
        if m:=re.search(r'plays=(\d+) refused=(\d+)',row):
            total=list(map(int,m.groups()))
    ok=rc==0 and total is not None and total[1]==len(rejects)
    (dst/'report.json').write_text(json.dumps(dict(ok=ok,exe=sha256(exe),control=sha256(pad),
        until=args.stop,rc=rc,total=total,refusals=rejects),indent=2))
    if not ok:raise SystemExit('A telemetria de recusas não coincidiu com o contador.')

if __name__=='__main__':main()
