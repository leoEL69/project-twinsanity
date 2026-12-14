"""Check remapped keys through the SDL backend on a short beach state."""
import argparse, json, os, subprocess
from pathlib import Path
from campaign_start import sha256

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('exe','save','profile','out'):
        parser.add_argument('--'+name,required=True,type=Path)
    args=parser.parse_args()
    d=args.out.resolve()
    d.mkdir(parents=True)
    for child in ['mc','mods']:(d/child).mkdir()
    profile=args.profile.read_text()
    (d/'test.ini').write_text(profile)
    exe=args.exe.resolve()
    cmd=[str(exe),'--config','test.ini','--no-audio','--deterministic','--skip-movies','--mc-dir','mc','--mods-dir','mods',
         '--load-state',str(args.save.resolve()),'--record-pad','input.padlog','--trace-player','1','--stop-at','2741',
         '--inject-key','K@2690-2695','--inject-key','Space@2700-2705','--inject-key','Left Shift@2710-2715','--inject-key','W@2720-2725']
    env={k:v for k,v in os.environ.items() if not k.startswith('TE_')}
    # Only the injected keys should reach the pad log in this keyboard test.
    env.update(TE_GFX_HEADLESS='1',SDL_AUDIODRIVER='dummy',SDL_GAMECONTROLLER_IGNORE_DEVICES_EXCEPT='0x0000/0x0000')
    with (d/'game.log').open('wb') as f:
        subprocess.run(cmd,cwd=d,env=env,stdout=f,stderr=f,check=True,creationflags=subprocess.CREATE_NO_WINDOW,timeout=60)
    rows=[s.split() for s in (d/'input.padlog').read_text().splitlines() if s and s[0].isdigit()]
    def at(t):
        row=next(x for x in reversed(rows) if int(x[0])<=t)
        return int(row[1],16),int(row[3])
    checks=dict(jump=at(2692)[0]==0x4000,previous=at(2702)[0]==0,spin=at(2712)[0]==0x8000,
                forward=at(2722)[1]<5,release=at(2730)==(0,128),profile=(d/'test.ini').read_text()==profile)
    report=dict(ok=all(checks.values()),checks=checks,exe=sha256(exe),save=sha256(args.save),profile=sha256(args.profile))
    (d/'report.json').write_text(json.dumps(report,indent=2))
    print(report)
    if not report['ok']:raise SystemExit(1)

if __name__=='__main__':main()
