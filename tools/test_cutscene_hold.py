"""Options nas cenas. Por padrão testa só o contador C++ isolado.

Com --exe, executa o replay de NEW GAME em cartões vazios separados.
Exemplo de QA em um terminal na raiz do projeto
    python tools/test_cutscene_hold.py --exe analysis/rc06/TwinsanityRust.exe --suite all
O teste de filme usa H01_A real. O de cenário usa --skip-movies até a praia.
O teste automático confere flags e música da simulação. Som e legenda exigem
conferência em reprodução normal.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
NATIVE = ROOT / "native"
QA = ROOT / "analysis/rc06/skip"

UNIT = r"""
#include "game/cutscenehold.h"
constexpr bool threshold(int dt, int n) {
    CutsceneHold h{};
    unsigned prev = 0;
    for (int i = 1; i < n; ++i) {
        h.Step(true, true, i == 1, true, dt);
        if (h.permille <= prev || h.Confirmed()) return false;
        prev = h.permille;
    }
    h.Step(true, true, false, true, dt);
    if (!h.Confirmed()) return false;
    h.Finish();
    h.Step(true, true, true, true, dt);
    if (h.permille || !h.consumed) return false;
    h.Step(false, true, false, true, dt);
    h.Step(true, true, false, true, dt);
    return h.permille && !h.Confirmed() && !h.consumed;
}
constexpr bool cancel() {
    CutsceneHold h{};
    for (int i = 0; i < 44; ++i) h.Step(true, true, false, true, 150);
    h.Step(false, true, false, true, 150);
    if (h.permille || h.ticks || h.consumed) return false;
    h.Step(true, true, false, true, 9000);
    if (h.Confirmed() || h.ticks != 450) return false;
    h.Finish();
    if (h.permille || !h.consumed) return false;
    h.Step(false, false, false, false, 150);
    h.Step(true, false, false, false, 150);
    h.Step(true, true, true, true, 150);
    if (!h.consumed || h.permille) return false;
    h.Step(false, true, false, false, 150);
    for (int i = 0; i < 80; ++i) h.Step(true, true, false, false, 150);
    if (h.permille) return false;
    h.Step(true, true, true, true, 150);
    return !h.permille && h.consumed;
}
static_assert(sizeof(CutsceneHold) == 12);
static_assert(threshold(150,45) && threshold(180,38));
static_assert(threshold(300,23) && threshold(360,19));
static_assert(cancel());
"""


def unit():
    cc = NATIVE / "tools/toolchain/wasi-sdk/bin/clang++.exe"
    subprocess.run([cc, "-std=c++17", "-fsyntax-only", "-I", NATIVE / "game/include", "-x", "c++", "-"],
                   check=True, input=UNIT, text=True)
    print("Contador de Options validado a 25, 30, 50 e 60 Hz.")


def prefix(source, until, delay=0):
    rows = []
    with source.open(encoding="ascii") as f:
        for line in f:
            if line.strip() and not line.startswith("#") and int(line.split()[0]) >= until:
                break
            if line[:1].isdigit() and int(line.split()[0]) > 1:
                tick, values = line.split(maxsplit=1)
                line = f"{int(tick) + delay} {values}"
            rows.append(line.rstrip())
    if "# text-language=portuguese" not in rows or "# speech-language=english" not in rows:
        raise ValueError("É necessário o padlog PT-BR com áudio EN")
    return rows


def run(a, kind, name, begin, end, button, stop):
    script = kind == "script"
    folder = a.out / kind / name
    folder.mkdir(parents=True)
    for sub in ("mc", "mods"):
        (folder / sub).mkdir()
    # --deterministic uses the console DVD model. Playing both studio logos
    # moves Title from 1280 to 2408, without changing the menu inputs.
    pad = prefix(a.script_pad, 3139 if script else 2432, 0 if script else 1128)
    pad.append(f"{3139 if script else 3560} 0000 128 128 128 128")
    if begin:
        pad.extend([f"{begin} {button} 128 128 128 128", f"{end} 0000 128 128 128 128"])
    (folder / "test.padlog").write_text("\n".join(pad) + "\n", encoding="ascii")
    cmd = [str(a.exe.resolve()), "--config", "none",
           "--mc-dir", "mc", "--mods-dir", "mods", "--no-kbm", "--no-sdl-input",
           "--deterministic", "--trace-state", "--trace-player", "1",
           "--text-language", "portuguese", "--speech-language", "english",
           "--play-pad", "test.padlog", "--stop-at", str(stop), "--no-audio"]
    if a.iso:
        cmd.extend(["--iso", str(a.iso.resolve())])
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("TE_")}
    env.update(TE_GFX_HEADLESS="1", TE_GFX_NO_DRAW="1", TE_SKIP_TRACE="1")
    if script:
        cmd.append("--skip-movies")
        env["TE_CUTSCENE_STATE"] = f"7@3100-{stop}"
    log = folder / "game.log"
    with log.open("wb") as f:
        subprocess.run(cmd, cwd=folder, env=env, check=True, timeout=150,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), stderr=f, stdout=f)
    text = log.read_text(encoding="utf8", errors="replace")
    states = [(int(t), s) for t, s in re.findall(r"game state @ boundary (\d+): (\w+)", text)]
    start = next((t for t, s in states if s == ("Watching" if script else "Movie")), None)
    play = next((t for t, s in states if start and t > start and s == "Playing"), None)
    if not play:
        raise RuntimeError(f"Não houve retorno ao jogo em {log}. Últimos estados {states[-5:]}")
    progress = [(int(p), int(x)) for p, x in re.findall(r"\[te.skip\] progress=(\d+) accelerating=(\d+)", text)]
    pause = next((t for t, s in states if t > start and s == "Paused"), None)
    return dict(start=start, play=play, pause=pause, progress=progress,
                commits=sum(p == 1000 for p, _ in progress), accelerated=any(x for _, x in progress),
                max_progress=max((p for p, _ in progress), default=0),
                finished=not progress or progress[-1] == (0, 0),
                gave_back="skip given back" in text, movie_open="H01_A.PSS;1 opened" in text,
                movie_clean=bool(re.search(r"movie: constructs=\d+ opens=3 failed=0 skipped=0 closes=3 unknown=0", text)),
                traps_zero="0 traps)" in text)


def samples(log):
    """Todas as linhas do juiz, incluindo relógio, instâncias e câmera."""
    with log.open("rb") as f:
        for line in f:
            if line.startswith(b"[cs.state] {"):
                yield line


def fingerprint(log):
    digest = hashlib.sha256()
    count = 0
    for line in samples(log):
        digest.update(line)
        count += 1
    return count, digest.hexdigest()


def check_return(out, name, row, watch):
    """Não altera o veredito nem o relatório original do comparador PAL."""
    def gameplay(leg, play):
        for line in samples(out / leg / "game.log"):
            frame = json.loads(line[11:])
            offset = frame["b"] - play
            if 0 <= offset <= 300:
                yield offset, frame

    play = row["play"]
    control = dict(gameplay("watch", watch["play"]))
    current = dict(gameplay(name, play))
    if sorted(current) != list(range(0, 301, 7)) or current.keys() != control.keys():
        return False
    row["playback_samples"] = len(current)
    values = ["counts", "play", "levels", "music", "counters", "gs"]
    row["progress_equal"] = all(f[k] == control[n][k] for n, f in current.items() for k in values)
    row["return_equal"] = all(f[k] == control[n][k] for n, f in current.items() if n <= 120
                              for k in ("camera", "player"))
    for k in ("camera", "player"):
        def vector(x):
            return x[k] if k == "camera" else x[k]["p"]
        deltas = {n: math.dist(vector(f), vector(control[n])) for n, f in current.items()}
        row[k + "_first_delta"] = next((n for n, d in deltas.items() if d), None)
        row[k + "_max_delta"] = max(deltas.values())
    report = json.loads((out / name / "compare.json").read_text(encoding="utf8"))
    row["strict_status"] = report["status"]
    row["later_difference"] = report.get("later_difference")
    if not (row["progress_equal"] and row["return_equal"] and report["trace_equal"] and report["plays_on"]):
        return False
    if report["status"] == "equal":
        return True
    # The five butterflies have no agent ID. compare.py pairs them by X, so
    # their #1 and #2 labels exchange as one flies across the other. Verify
    # the full group retains its flag multiset (ignoring only the two renderer
    # bits) and require a matching original CROSS run at this very boundary.
    butterfly = "|Beach|g_Actors_Beach|act_GLOBAL_BUTTERFLY_BLUE"
    prefix = f"beach {butterfly} #1: "
    def group(frame):
        return sorted((i.get("a"), i["f"] & ~0x600) for c in frame["chunks"] if c["c"].endswith("\\beach")
                      for i in c["i"] if i["n"] == butterfly)

    fails = [f for point in report["points"] for f in point["fails"]]
    if not (fails and row.get("same_as_cross") and row["player_max_delta"] == row["camera_max_delta"] == 0
            and all(group(f) == group(control[n]) and len(group(f)) == 5 for n, f in current.items())
            and all(f.startswith(prefix) and all(x.startswith(("place ", "behaviours ", "flags "))
                    for x in f[len(prefix):].split("; ")) for f in fails)):
        return False
    row["ambient_only"] = prefix[:-2]
    return True


def suite(a, kind):
    script = kind == "script"
    out = a.out / kind
    watched = run(a, kind, "watch", None, None, None, 4400 if script else 9000)
    first, last = watched["start"], watched["play"]
    if first != (3138 if script else 3559) or last <= first + 200:
        raise RuntimeError(f"Cronologia inesperada na referência {kind} {first}..{last}")
    if script:
        fixture = json.loads((NATIVE / "fixtures/judges/cutscene_skip_pal.json").read_text(encoding="utf8"))
        rule = out / "rule.json"
        rule.write_text(json.dumps(fixture["rule"]), encoding="utf8")
    early = first + (3 if script else 80)
    tests = {"cancel": (early, 40), "begin": (early, 175),
             "middle": ((first + last)//2, 175), "end": (last - 90, 175),
             "too_late": (last - 17, 60), "cross": (early, 5)}
    if script:
        tests["pause"] = (last + 65, 5)
    rows = {"watch": watched}
    for name, (tick, duration) in tests.items():
        rows[name] = run(a, kind, name, tick, tick + duration,
                         "4000" if name == "cross" else "0008", last + 335)
        if script and name in ("begin", "middle", "end"):
            x = name + "_paired"
            pair = run(a, kind, x, tick + 44, tick + 45, "4000", last + 335)
            first_log = fingerprint(out / name / "game.log")
            cross_log = fingerprint(out / x / "game.log")
            rows[name].update(same_as_cross=first_log[0] > 0 and first_log == cross_log
                              and pair["play"] == rows[name]["play"],
                              state_digest=first_log, cross_digest=cross_log)
    for name, row in rows.items():
        skip = name in ("begin", "middle", "end", "cross")
        commit = skip and name != "cross"
        checks = dict(start=row["start"] == first, progress_cleared=row["finished"],
                      traps_zero=row["traps_zero"], once=row["commits"] == int(commit),
                      accelerated=row["accelerated"] == (skip and script), no_stall=not row["gave_back"],
                      duration=row["play"] < last if skip else row["play"] == last)
        if name in ("cancel", "too_late"):
            checks["partial"] = 0 < row["max_progress"] < 1000
        if commit:
            checks["hold_time"] = sum(p > 0 for p, _ in row["progress"]) == (45 if script else 23)
        if script:
            if commit:
                checks["same_as_cross"] = row["same_as_cross"]
            checks["pause"] = (row["pause"] is not None and row["pause"] >= last + 65
                               if name == "pause" else row["pause"] is None)
            if name not in ("watch", "pause"):
                report = out / name / "compare.json"
                cmd = [sys.executable, "-B", NATIVE / "tools/cutscenes/compare.py", out / "watch/game.log",
                       out / name / "game.log", "--span", "300", "--rule", rule, "--json", report]
                with (out / name / "compare.txt").open("wb") as f:
                    cmp = subprocess.run(cmd, stdout=f, stderr=f)
                checks["post_state"] = (cmp.returncode in (0, 1) and report.exists()
                                        and check_return(out, name, row, watched))
        else:
            checks["movie"] = row["movie_open"] and row["movie_clean"]
            # The mandatory autosave notice follows NEW GAME even with no input.
            checks["notice"] = (row["pause"] or row["play"]) - row["play"] == (
                watched["pause"] or last) - last
        row["checks"] = checks
        print(kind, name, first, row["play"], [k for k, v in checks.items() if not v] or "OK",
              row.get("ambient_only", ""), row.get("later_difference") or "", flush=True)
    (out / "report.json").write_text(json.dumps(rows, indent=2), encoding="utf8")
    return all(all(r["checks"].values()) for r in rows.values())


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--exe", type=Path, help="Autoriza executar esta build em pastas novas de QA")
    p.add_argument("--iso", type=Path, default=os.getenv("TWINSANITY_ISO"),
                   help="Informe a ISO para uma build sem disco embutido.")
    p.add_argument("--script-pad", type=Path, default=ROOT / "analysis/rc05/campanha-pt/campaign.padlog")
    p.add_argument("--suite", choices=["script", "movie", "all"], default="all")
    p.add_argument("--out", type=Path, default=QA / "test")
    args = p.parse_args()
    unit()
    if args.exe:
        kinds = ["script", "movie"] if args.suite == "all" else [args.suite]
        if any((args.out / kind).exists() for kind in kinds):
            p.error("Escolha uma saída vazia para manter os registros anteriores.")
        results = [suite(args, kind) for kind in kinds]
        sys.exit(0 if all(results) else 1)
