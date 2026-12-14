"""Benchmark the Windows game in the foreground with a real audio device. No external accounts or player saves."""
import argparse, csv, ctypes as ct, hashlib, json, math, os, re, statistics, subprocess as sp, time
from ctypes import wintypes as w
from pathlib import Path
import psutil

ROOT = Path(__file__).resolve().parents[1]
MON = Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "AMD/CNext/CNext/PresentMon-x64.exe"
BASE = ROOT / "PC"
GAME = BASE / "Crash Twinsanity.exe"
DATA = BASE / "userdata"
PAD = ROOT / "analysis/campaign-start/new-game.padlog"


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(4 * 1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def save_report(folder, result):
    # Keep the last complete snapshot available while the benchmark runs.
    tmp = folder / "report.json.tmp"
    tmp.write_text(json.dumps(result, indent=2, allow_nan=False), encoding="utf-8")
    tmp.replace(folder / "report.json")


def window(pid, handles=None):
    found = []
    cb = ct.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
    u = ct.WinDLL("user32")
    u.GetForegroundWindow.restype = w.HWND
    foreground = u.GetForegroundWindow()
    @cb
    def match(hwnd, unused):
        owner = w.DWORD()
        u.GetWindowThreadProcessId(w.HWND(hwnd), ct.byref(owner))
        if owner.value == pid and u.IsWindowVisible(w.HWND(hwnd)):
            rect = w.RECT()
            u.GetClientRect(w.HWND(hwnd), ct.byref(rect))
            if rect.right > 128 and rect.bottom > 0 and not u.IsIconic(w.HWND(hwnd)):
                found.append([rect.right, rect.bottom, int(hwnd) == foreground])
                if handles is not None:
                    handles.append(int(hwnd))
        return True
    u.EnumWindows(match, 0)
    return found


def live_checks(log, obs):
    # Sample the game's own visible windows once per poll. Startup and shutdown
    # with no window should not count as the player switching applications.
    visible = sum(bool(windows) for _, windows in obs)
    focused = sum(any(win[2] for win in windows) for _, windows in obs)
    audio_lines = re.findall(r"audio: device=\d+[^\r\n]*", log)
    audio = {key: int(value) for key, value in
             re.findall(r"(\w+)=(\d+)", audio_lines[-1] if audio_lines else "")}
    audio_active = "audio: device open" in log and all(
        audio.get(key, 0) > 0 for key in ("device", "frames", "pushed", "pulled"))
    # The interpolating renderer can log 'with draws 0' even with millions
    # of submitted draws. Require the window renderer and a real submission.
    renderer = re.search(r"\[te\.gfx\] renderer started: .*?window [1-9]\d*x[1-9]\d*", log)
    summaries = re.findall(r"\[te\.gfx\] summary: presents (\d+).*?submitted (\d+)", log)
    presents, submitted = map(int, summaries[-1]) if summaries else (0, 0)
    video_active = bool(renderer and visible and presents and submitted)
    return dict(window_samples=len(obs), visible_samples=visible, focused_samples=focused,
                focus_ratio=focused / visible if visible else None, audio=audio,
                audio_active=audio_active, video_active=video_active,
                presents=presents, submitted_draws=submitted)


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
    def number(field):
        try:
            value = float(field)
        except (TypeError, ValueError):
            return None
        return value if math.isfinite(value) else None

    with path.open(encoding="utf-8-sig", errors="replace", newline="") as fh:
        timed = [(number(r.get("TimeInSeconds")), r) for r in csv.DictReader(fh)
                 if r.get("SwapChainAddress")]
    timed = [(t, r) for t, r in timed if t is not None]
    if not timed:
        return {}
    from collections import Counter
    primary = Counter(r["SwapChainAddress"] for _, r in timed).most_common(1)[0][0]
    timed = [(t, r) for t, r in timed if r["SwapChainAddress"] == primary]
    start = min(t for t, _ in timed) + warmup
    stop = max(t for t, _ in timed) - endtrim
    rows = [r for t, r in timed if start <= t <= stop]
    def samples(k):
        return [x for r in rows if (x := number(r.get(k))) is not None and x > 0]
    return dict(submit=metrics(samples("msBetweenPresents"), target),
                displayed=metrics(samples("msBetweenDisplayChange"), target),
                dropped=sum(r.get("Dropped")=="1" for r in rows),
                modes=Counter(r.get("PresentMode") for r in rows))


def activate_at_start(u, before, pid, elapsed, handles):
    """A single normal Windows activation request for the newly opened game.

    None means the game hasn't shown its window yet. All other values are
    terminal, including denial and the foreground changing during startup.
    """
    if elapsed > 3:
        return "expired"
    current = u.GetForegroundWindow()
    if current in handles:
        return "already_active"
    if not before or current != before:
        return "foreground_changed"
    if not handles:
        return None
    hwnd = w.HWND(handles[0])
    owner = w.DWORD()
    u.GetWindowThreadProcessId(hwnd, ct.byref(owner))
    if owner.value != pid or not u.IsWindowVisible(hwnd) or u.IsIconic(hwnd):
        return "unavailable"
    if u.GetForegroundWindow() != before:
        return "foreground_changed"
    return "requested" if u.SetForegroundWindow(hwnd) else "denied"


def run(a, *, activate_once=False):
    if a.begin < 0 or a.frames <= 0 or a.rate <= 0 or not math.isfinite(a.warmup) or a.warmup < 0:
        raise ValueError("Expected a non-negative begin/warmup and positive frames/rate")
    folder = a.out.resolve()
    folder.mkdir(parents=True, exist_ok=False)
    for sub in ("mc", "mods"):
        (folder/sub).mkdir()
    # A mid-campaign state expects the autosave slot created at New Game.
    # Copy only those seven files from the replay, never use the player's card.
    seed = {}
    if a.copy_test_card:
        if not a.begin or not a.save.resolve().is_relative_to((ROOT/"analysis").resolve()):
            raise ValueError("Use a campaign test state under analysis for --copy-test-card")
        relative = Path("mc-SLUS-20909/mc0/BESLES-52568")
        base = a.save.resolve().parent
        (folder/relative).mkdir(parents=True)
        for name in ["Bank0.bin","Bank1.bin","Bank2.bin","Bank3.bin","BASLUS-20909","Crash.ico","icon.sys"]:
            source = base/relative/name
            if not source.resolve(strict=True).is_relative_to(base) or source.stat().st_size > 1024*1024:
                raise ValueError("Invalid test card")
            target = folder/relative/name
            target.write_bytes(source.read_bytes())
            seed[name] = sha256(target)
            if seed[name] != sha256(source):
                raise ValueError("Test card changed during copy")
    cfg = a.config.read_text(encoding="utf-8-sig")
    overrides = {}
    if a.set:
        for item in a.set:
            key, val = item.split("=", 1)
            overrides[key.strip().lower()] = val.strip()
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
        # A legacy bank header overrides the INI on replay. Preserve old trials
        # byte-for-byte unless the caller explicitly requests a language.
        languages = "# language-bank=0\n"
        if "game.text_language" in overrides or "game.speech_language" in overrides:
            text = overrides.get("game.text_language", "english")
            speech = overrides.get("game.speech_language", "english")
            languages = f"# text-language={text}\n# speech-language={speech}\n"
        (folder/"test.padlog").write_text("# twinsanityevolved padlog v1\n"+languages+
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
    # Hash exact input bytes (including line endings) before starting the
    # stopwatch. Capture both source and generated inputs after --set/clipping.
    result = dict(status="prepared", complete=False, valid=False, cpu=a.cpus,
                  frames=a.frames, begin=a.begin, config=cfg, command=cmd, test_card=seed,
                  rate=a.rate, warmup=a.warmup, env={k:v for k,v in env.items() if k.startswith("TE_")},
                  exe_sha256=sha256(Path(cmd[0])), config_sha256=sha256(folder/"test.ini"),
                  pad_sha256=sha256(folder/"test.padlog") if a.pad else None,
                  source_config_sha256=sha256(a.config),
                  source_pad_sha256=sha256(a.pad) if a.pad else None,
                  state_sha256=sha256(a.save) if a.begin else None)
    save_report(folder, result)
    t0=time.monotonic()
    mon=None
    obs=[]
    with (folder/"game.log").open("wb") as g, (folder/"capture.log").open("wb") as m:
        if activate_once:
            u = ct.WinDLL("user32")
            u.GetForegroundWindow.restype = w.HWND
            u.SetForegroundWindow.argtypes = [w.HWND]
            u.SetForegroundWindow.restype = w.BOOL
            before = u.GetForegroundWindow()
            result["startup_activation"] = None
        game=sp.Popen(cmd, cwd=folder, env=env, stdout=g, stderr=sp.STDOUT, creationflags=sp.CREATE_NO_WINDOW)
        result.update(status="running", pid=game.pid)
        save_report(folder, result)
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
            elapsed = time.monotonic()-t0
            handles = [] if activate_once and result["startup_activation"] is None else None
            obs.append([round(elapsed,1),window(game.pid, handles)])
            if handles is not None:
                result["startup_activation"] = activate_at_start(u, before, game.pid, elapsed, handles)
            time.sleep(.5)
        rc=game.wait()
        dur=time.monotonic()-t0
        if mon:
            try:
                mon.wait(timeout=30)
            except sp.TimeoutExpired:
                result["monitor_timeout"] = True
                mon.kill()
                mon.wait()
    log=(folder/"game.log").read_text(encoding="utf-8",errors="replace")
    seen=[ln[:470] for ln in log.splitlines() if any(k in ln for k in
            ("display: aspect","audio: device=","] present=","] ticks:","] clock:","[te.gfx] presenter: frame rate",
             "underflow","underrun","audio: banks","[te.gfx] pace:", "movie: \\FMV"))]
    probes=[s for s in log.splitlines() if s.startswith("[probe] @") and " pos " in s]
    result.update(status="finished", exit=rc, seconds=round(dur,3),
                  complete=f"--stop-at {a.begin+a.frames} reached" in log,
                  windows=obs, first=probes[:1], last=probes[-1:], census=seen,
                  monitor_exit=mon.returncode if mon else None)
    result.update(live_checks(log, obs))
    result["valid"] = rc == 0 and result["complete"] and result["audio_active"] and result["video_active"]
    try:
        result.update(presentmon(folder/"present.csv",1000/a.rate,a.warmup,.3))
    except (OSError, csv.Error) as exc:
        result["monitor_error"] = str(exc)
    result["display_measured"] = result["monitor_exit"] == 0 and bool(result.get("displayed"))
    save_report(folder, result)
    print({k:v for k,v in result.items() if k not in ("windows","command","census","config")},flush=True)
    print(seen[-6:],flush=True)
    return int(not result["valid"])


def parser():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("out",type=Path)
    p.add_argument("--exe",type=Path,default=GAME)
    p.add_argument("--config",type=Path,default=DATA/"ps2r.ini")
    p.add_argument("--iso",type=Path)
    p.add_argument("--copy-test-card", action="store_true",
                   help="Seed autosave from the isolated campaign folder beside the test state")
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
    return p


if __name__=="__main__":
    raise SystemExit(run(parser().parse_args()))
