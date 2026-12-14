"""Verifica a cadência do port sem usar preferências nem cartão de um jogador.

--unit compila somente o seletor e o relógio do apresentador.
--inspect lê uma pasta já registrada por bench_live.py, sem abrir o jogo.
--exe inicia um ensaio em primeiro plano com áudio e PresentMon.
"""

import argparse
import csv
import json
import math
import re
import statistics
import subprocess
from collections import Counter
from pathlib import Path

import bench_live as bench


def activation_test():
    """Exercise the startup guard using fake handles only."""
    class Desktop:
        owner, foreground, minimized, visible, requests = 42, 8, False, True, 0

        def GetForegroundWindow(self):
            return self.foreground

        def GetWindowThreadProcessId(self, hwnd, owner):
            owner._obj.value = self.owner

        def IsWindowVisible(self, hwnd):
            return self.visible

        def IsIconic(self, hwnd):
            return self.minimized

        def SetForegroundWindow(self, hwnd):
            if hwnd.value != 14:
                raise ValueError("Janela incorreta")
            self.requests += 1
            return False

    u = Desktop()
    for foreground, owner, minimized, visible, age, handles, expected in (
        (8, 42, False, True, .1, [], None),
        (14, 42, False, True, .2, [14], "already_active"),
        (9, 42, False, True, .2, [14], "foreground_changed"),
        (8, 99, False, True, .3, [14], "unavailable"),
        (8, 42, True, True, .4, [14], "unavailable"),
        (8, 42, False, False, .5, [14], "unavailable"),
        (8, 42, False, True, 4., [14], "expired"),
        (8, 42, False, True, .6, [14], "denied"),
    ):
        u.owner, u.foreground, u.minimized, u.visible = owner, foreground, minimized, visible
        if bench.activate_at_start(u, 8, 42, age, handles) != expected:
            return False
    return u.requests == 1


def summary(values):
    xs = sorted(x for x in values if x is not None and math.isfinite(x))
    if not xs:
        return None
    return dict(n=len(xs), mean=round(statistics.fmean(xs), 4),
                p95=round(xs[math.ceil(.95*len(xs))-1], 4),
                p99=round(xs[math.ceil(.99*len(xs))-1], 4), max=round(xs[-1], 4))


def device_times(path, warmup, trim):
    """PresentMon v1. Choose the main swap chain, ignoring blank timings."""
    if not path.is_file():
        return {}
    with path.open(encoding="utf-8-sig", errors="replace", newline="") as f:
        rows = [r for r in csv.DictReader(f) if r.get("SwapChainAddress") and r.get("TimeInSeconds")]
    if not rows:
        return {}
    chain = Counter(r["SwapChainAddress"] for r in rows).most_common(1)[0][0]
    rows = [r for r in rows if r["SwapChainAddress"] == chain]
    first = float(rows[0]["TimeInSeconds"]) + warmup
    last = float(rows[-1]["TimeInSeconds"]) - trim
    rows = [r for r in rows if first <= float(r["TimeInSeconds"]) <= last]

    def timing(r, k):
        try:
            x = float(r[k])
            return x if x >= 0 else None
        except (KeyError, ValueError, TypeError):
            return None

    return {k: summary(timing(r, k) for r in rows) for k in
            ("msGPUActive", "msUntilRenderStart", "msUntilRenderComplete", "msInPresentAPI")}


def internal(path, warmup, trim):
    with path.open(encoding="ascii", newline="") as f:
        rows = list(csv.DictReader(f))
    if len(rows) < 2:
        raise ValueError("Registro de apresentação incompleto")
    t0 = int(rows[0]["finish_ns"]) + round(warmup*1e9)
    t1 = int(rows[-1]["finish_ns"]) - round(trim*1e9)
    rows = [r for r in rows if t0 <= int(r["finish_ns"]) <= t1]
    if len(rows) < 2:
        raise ValueError("Não há intervalo útil depois de descontar a abertura e o encerramento")
    total = (int(rows[-1]["finish_ns"]) - int(rows[0]["finish_ns"]))/1e9
    reports = "interpolated" in rows[0]
    work = [int(r["finish_ns"]) - int(r["begin_ns"]) - int(r["sleep_ns"])
            - int(r.get("swap_ns", 0)) for r in rows]
    return dict(samples=len(rows), seconds=round(total, 5),
                swaps_fps=round((len(rows)-1)/total, 3),
                pictures_per_second=round((int(rows[-1]["picture"])-int(rows[0]["picture"]))/total, 3),
                interval_ms=summary((int(b["finish_ns"])-int(a["finish_ns"]))/1e6
                                    for a, b in zip(rows, rows[1:])),
                render_thread_ms=summary(max(0, x)/1e6 for x in work),
                swap_ms=summary(int(r["swap_ns"])/1e6 for r in rows) if reports else None,
                phase_ms=summary(int(r["phase_ns"])/1e6 for r in rows) if reports else None,
                targets=Counter(r["target_hz"] for r in rows) if reports else None,
                event_counts={k: sum(int(r[k]) for r in rows)
                              for k in ("interpolated", "repeated", "snapped")} if reports else None,
                fraction_counts=Counter(r["fraction"] for r in rows).most_common(5))


def inspect(folder):
    result = json.loads((folder/"report.json").read_text(encoding="utf-8"))
    log = (folder/"game.log").read_text(encoding="utf-8", errors="replace")
    warmup, trim = result["warmup"], .3
    desktop = re.findall(r"\[te\.gfx\] desktop: (\d+) Hz", log)
    rate = re.findall(r"\[te\.gfx\] presenter: frame rate (\w+)", log)
    mode = re.findall(r"\[te\.gfx\] display: .*?frame rate (\w+)", log)
    cpu = re.search(r"ticks: (\d+) measured, (\d+) over the field .*?max ([.\d]+) ms, mean ([.\d]+) ms, cpu mean ([.\d]+) ms", log)
    trace = internal(folder/"pacing.csv", warmup, trim)
    physical = bench.presentmon(folder/"present.csv", 1000/result["rate"], warmup, trim)
    screen = physical.get("displayed")
    audio = result.get("audio", {})
    checks = dict(finished=result.get("complete") and result.get("exit") == 0,
                  active=bool(result.get("audio_active") and result.get("video_active")),
                  focused=(result.get("focus_ratio") or 0) >= .95,
                  audio=all(audio.get(k) == 0 for k in ("dropped", "underruns", "overruns")),
                  desktop=bool(desktop and rate and mode),
                  field=audio.get("hz") in (50, 60) and
                        abs(trace["pictures_per_second"] - audio["hz"]) < audio["hz"]*.03,
                  displayed=result.get("monitor_exit") == 0 and bool(screen))
    if mode and rate and rate[0].isdigit():
        initial = int(rate[0])
        if mode[0].isdigit():
            checks["fixed"] = all(x == mode[0] for x in rate)
        elif mode[0] == "auto" and desktop:
            checks["ceiling"] = initial <= int(desktop[0])
        if initial > 60 and trace["event_counts"] and "between two pictures interpolated" in log:
            checks["interpolation"] = trace["event_counts"]["interpolated"] > 0
    return dict(ok=all(checks.values()), checks=checks, exe_sha256=result["exe_sha256"],
                startup_activation=result.get("startup_activation"),
                begin=result["begin"], frames=result["frames"], mode=mode, monitors=desktop, selected=rate,
                target=result["rate"], reaches_target=bool(checks["displayed"] and
                abs(screen["fps"] - result["rate"]) <= .02*result["rate"]),
                focus_ratio=result.get("focus_ratio"), audio=audio, pacing=trace, presentmon=physical,
                driver=device_times(folder/"present.csv", warmup, trim),
                game=dict(measured=int(cpu[1]), over_budget=int(cpu[2]), maximum_ms=float(cpu[3]),
                          mean_ms=float(cpu[4]), cpu_ms=float(cpu[5])) if cpu else None)


def unit(folder):
    base = bench.ROOT
    result = subprocess.run(["pwsh", "-NoProfile", "-File", str(base/"tools/check_cadence.ps1"),
                             "-Out", str((folder/"unit").relative_to(base))],
                            cwd=base, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    (folder/"unit.log").write_bytes(result.stdout)
    # Verify the three Windows templates without creating shortcuts or
    # accessing any existing profile under PC.
    script = (base/"tools/pc_profiles.ps1").read_text(encoding="utf-8")
    configs = re.findall(r"\$config = @\((.*?)\)", script, re.DOTALL)
    measured = re.search(rb"OK: vertex comparisons (\d+), groups (\d+), samples (\d+), scalar median ([\d.]+) us, batched median ([\d.]+) us",
                         result.stdout)
    checks = dict(native=result.returncode == 0 and b"OK: manual and auto" in result.stdout,
                  projection=bool(measured),
                  startup_guard=activation_test(),
                  automatic=len(configs) == 3 and all("'video.frame_rate = auto'" in x for x in configs),
                  interpolation=all("'video.interp = on'" in x for x in configs),
                  preserves_existing=all(f"if (!(Test-Path -LiteralPath ${key}))" in script
                                         for key in ("low", "localized", "remaster")))
    return dict(ok=all(checks.values()), checks=checks,
                synthetic=dict(vertices_compared=int(measured[1]), groups=int(measured[2]),
                               samples=int(measured[3]), scalar_us=float(measured[4]),
                               batched_us=float(measured[5])) if measured else None)


def play(a, folder):
    cfg = folder/"profile.ini"
    cfg.write_text("game.text_language = portuguese\ngame.speech_language = english\ngame.slide_steering = retail\n",
                   encoding="utf-8")
    params = [str(folder/"live"), "--exe", str(a.exe), "--config", str(cfg),
              "--rate", str(a.rate), "--begin", str(a.begin), "--frames", str(a.frames),
              "--set", "game.text_language=portuguese", "--set", "game.speech_language=english"]
    for key in ("save", "pad", "iso"):
        if getattr(a, key):
            params.extend(["--"+key, str(getattr(a, key))])
    if a.copy_test_card:
        params.append("--copy-test-card")
    if a.cpus:
        params.extend(["--cpus", *map(str, a.cpus)])
    for key in ("set", "env"):
        for option in getattr(a, key):
            params.extend(["--"+key, option])
    run = bench.parser().parse_args(params)
    bench.run(run, activate_once=True)
    return inspect(run.out)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--unit", action="store_true")
    mode.add_argument("--inspect", type=Path)
    mode.add_argument("--exe", type=Path)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--save", type=Path)
    p.add_argument("--pad", type=Path)
    p.add_argument("--iso", type=Path)
    p.add_argument("--begin", type=int, default=2668)
    p.add_argument("--frames", type=int, default=1140)
    p.add_argument("--rate", type=int, default=180, help="Meta para a análise, sem alterar a taxa no jogo")
    p.add_argument("--copy-test-card", action="store_true")
    p.add_argument("--cpus", type=int, nargs="+")
    p.add_argument("--set", action="append", default=[])
    p.add_argument("--env", action="append", default=[])
    p.add_argument("--require-target", action="store_true")
    a = p.parse_args()
    folder = a.out.resolve()
    analysis = (bench.ROOT/"analysis").resolve()
    if not folder.is_relative_to(analysis):
        p.error("Use uma pasta nova na árvore analysis")
    if a.exe and a.begin and not (a.save and a.save.resolve(strict=True).is_relative_to(analysis)):
        p.error("Informe --save com um estado de teste em analysis ou use --begin 0")
    folder.mkdir(exist_ok=False, parents=True)
    report = unit(folder) if a.unit else inspect(a.inspect) if a.inspect else play(a, folder)
    if a.require_target:
        report["ok"] &= bool(report.get("reaches_target"))
    bench.save_report(folder, report)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return int(not report["ok"])


if __name__ == "__main__":
    raise SystemExit(main())
