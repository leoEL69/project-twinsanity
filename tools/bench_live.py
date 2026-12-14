"""Benchmark the Windows game in the foreground with a real audio device. No external accounts or player saves."""
import argparse, csv, ctypes as ct, json, math, os, re, statistics, subprocess as sp, time
from ctypes import wintypes as w
from pathlib import Path
import psutil

ROOT = Path(__file__).resolve().parents[1]
MON = Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "AMD/CNext/CNext/PresentMon-x64.exe"
BASE = ROOT / "PC"
GAME = BASE / "Crash Twinsanity.exe"
DATA = BASE / "userdata"
PAD = ROOT / "analysis/campaign-start/new-game.padlog"


def window(pid):
    found = []
    cb = ct.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
    u = ct.WinDLL("user32")
    @cb
    def match(hwnd, unused):
        owner = w.DWORD()
        u.GetWindowThreadProcessId(w.HWND(hwnd), ct.byref(owner))
        if owner.value == pid and u.IsWindowVisible(w.HWND(hwnd)):
            rect = w.RECT()
            u.GetClientRect(w.HWND(hwnd), ct.byref(rect))
            if rect.right > 128:
                found.append([rect.right, rect.bottom, int(hwnd) == u.GetForegroundWindow()])
        return True
    u.EnumWindows(match, 0)
    return found


def metrics(xs, target):
    if not xs:
        return None
    vals = sorted(xs)
    at = lambda q: round(vals[math.ceil(q*len(vals))-1], 3)
    return dict(n=len(vals), fps=round(1000/statistics.mean(vals), 3),
                p01=at(.01), median=at(.5), p95=at(.95), p99=at(.99), worst=at(1),
                stdev=round(statistics.pstdev(vals),3),
                over_1_5x=sum(x>target*1.5+0.10 for x in vals), over_25ms=sum(x>25 for x in vals))


def presentmon(path, target, warmup, endtrim):
    if not path.exists():
        return {}
    with path.open(encoding="utf-8-sig") as fh:
        rows = list(csv.DictReader(fh))
    if not rows:
        return {}
    from collections import Counter
    primary = Counter(r['SwapChainAddress'] for r in rows).most_common(1)[0][0]
    rows = [r for r in rows if r['SwapChainAddress']==primary]
    times = [float(r['TimeInSeconds']) for r in rows]
    rows = [r for t,r in zip(times,rows) if times[0]+warmup <= t <= times[-1]-endtrim]
    def samples(k):
        return [float(r[k]) for r in rows if r.get(k) not in ('NA','','N/A',None) and float(r[k])>0]
    return dict(submit=metrics(samples("msBetweenPresents"), target),
                displayed=metrics(samples("msBetweenDisplayChange"), target),
                dropped=sum(r.get("Dropped")=="1" for r in rows),
                modes=Counter(r.get("PresentMode") for r in rows))


def run(a):
    folder = a.out.resolve()
    folder.mkdir(parents=True, exist_ok=False)
    for sub in ("mc", "mods"):
        (folder/sub).mkdir()
    cfg = a.config.read_text(encoding="utf-8-sig")
    if a.set:
        for item in a.set:
            key, val = item.split("=", 1)
            cfg = re.sub("(?m)^"+re.escape(key)+r"\s*=.*$", "", cfg)
            cfg += f"\n{key} = {val}\n"
    (folder/"test.ini").write_text(cfg, encoding="utf8")
    cmd = [str(a.exe.resolve()),"--config","test.ini","--mc-dir","mc","--mods-dir","mods","--trace-state",
           "--trace-player","30","--disc-speed","device","--stop-at",str(a.begin+a.frames)]
    if a.iso:
        cmd += ["--iso", str(a.iso.resolve())]
    if a.begin:
        cmd += ["--load-state", str(a.save.resolve())]
    if a.pad:
        selected = {int(s.split()[0]):s.split("#")[0].strip().split(maxsplit=1)[1]
                    for s in a.pad.read_text().splitlines() if s[:1].isdigit()}
        if a.begin:
            selected[a.begin+1]=selected[max(k for k in selected if k<=a.begin+1)]
        (folder/"test.padlog").write_text("# twinsanityevolved padlog v1\n# language-bank=0\n"+
            ''.join(f"{k} {v}\n" for k,v in sorted(selected.items()) if k==1 or a.begin<k<=a.begin+a.frames),
            encoding='ascii')
        cmd += ["--play-pad","test.padlog"]
    env={k:v for k,v in os.environ.items() if not k.startswith(("TE_", "SDL_AUDIODRIVER","SDL_VIDEODRIVER"))}
    env.update(TE_TICK_LOG_MS="12",TE_GFX_SUMMARY_EVERY="600",TE_FRAME_TIMES="pacing.csv")
    for opt in a.env or []:
        k,v=opt.split("=",1)
        if not k.startswith("TE_"):
            raise ValueError(k)
        env[k]=v
    t0=time.monotonic()
    mon=None
    obs=[]
    with (folder/"game.log").open("wb") as g, (folder/"capture.log").open("wb") as m:
        game=sp.Popen(cmd, cwd=folder, env=env, stdout=g, stderr=sp.STDOUT, creationflags=sp.CREATE_NO_WINDOW)
        p=psutil.Process(game.pid)
        if a.cpus:
            p.cpu_affinity(a.cpus)
        if a.mon.is_file() and not a.no_mon:
            mon=sp.Popen([str(a.mon),"--process_id",str(game.pid),"--output_file","present.csv",
                          "--no_track_input","--no_console_stats","--session_name",f"Twinsanity_{game.pid}",
                          "--v1_metrics","--terminate_on_proc_exit","--timed",str(5+math.ceil(a.frames/56)),
                          "--terminate_after_timed"], cwd=folder,stdout=m,stderr=sp.STDOUT,creationflags=sp.CREATE_NO_WINDOW)
        print("game",game.pid,"capture",mon.pid if mon else None,flush=True)
        while game.poll() is None:
            obs.append([round(time.monotonic()-t0,1),window(game.pid)])
            time.sleep(.5)
        rc=game.wait()
        dur=time.monotonic()-t0
        if mon:
            mon.wait(timeout=30)
    log=(folder/"game.log").read_text(encoding="utf-8",errors="replace")
    seen=[ln[:470] for ln in log.splitlines() if any(k in ln for k in
            ("display: aspect","audio: device=","] present=","] ticks:","] clock:","[te.gfx] presenter: frame rate",
             "underflow","underrun","audio: banks","[te.gfx] pace:", "movie: \\FMV"))]
    probes=[s for s in log.splitlines() if s.startswith("[probe] @") and " pos " in s]
    result=dict(exit=rc,seconds=round(dur,3),complete=f"--stop-at {a.begin+a.frames} reached" in log,
                cpu=a.cpus, frames=a.frames, begin=a.begin, config=cfg, windows=obs,
                command=cmd, first=probes[:1],last=probes[-1:],census=seen,monitor_exit=mon.returncode if mon else None)
    result.update(presentmon(folder/"present.csv",1000/a.rate,a.warmup,.3))
    (folder/"report.json").write_text(json.dumps(result, indent=2),encoding="utf-8")
    print({k:v for k,v in result.items() if k not in ("windows","command","census","config")},flush=True)
    print(seen[-6:],flush=True)
    return int(rc!=0 or not result["complete"])


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("out",type=Path)
    p.add_argument("--exe",type=Path,default=GAME)
    p.add_argument("--config",type=Path,default=DATA/"ps2r.ini")
    p.add_argument("--iso",type=Path)
    p.add_argument("--begin",type=int,default=2668)
    p.add_argument("--frames",type=int,default=1080)
    p.add_argument("--save",type=Path,default=DATA/"treino/Praia.ps2st")
    p.add_argument("--pad",type=Path,default=PAD)
    p.add_argument("--mon",type=Path,default=MON)
    p.add_argument("--no-mon",action="store_true")
    p.add_argument("--cpus",nargs="+",type=int)
    p.add_argument("--set",action="append")
    p.add_argument("--env",action="append")
    p.add_argument("--rate",type=int,default=120,help="Reference for interval statistics only")
    p.add_argument("--warmup",type=float,default=2)
    raise SystemExit(run(p.parse_args()))
