"""Teste NTSC-U das 21 entradas de fase. Rode tools/test_native.py para gerar a referência primeiro."""
import argparse
import hashlib
import json
import os
import re
import runpy
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NATIVE = ROOT / "native"
WARP = runpy.run_path(str(NATIVE / "tools/warp_save.py"))
ISO = Path(os.environ.get("TWINSANITY_ISO", ROOT / "original" / "Crash Twinsanity (USA).iso"))
CARD = ROOT / "analysis/native-baseline/mc-SLUS-20909"
LAUNCH = r"""
$ErrorActionPreference = 'Stop'
$cmd = '--iso "' + $env:QA_ISO + '" --deterministic --config none --no-audio --skip-movies --no-sdl-input --no-kbm --trace-state --trace-player 1 --mc-dir mc --mods-dir mods --play-pad entry.padlog --stop-at 4200'
$p = Start-Process -FilePath $env:QA_EXE -WindowStyle Hidden -WorkingDirectory $env:QA_OUT -ArgumentList $cmd -RedirectStandardError "$env:QA_OUT\stderr.log" -RedirectStandardOutput "$env:QA_OUT\stdout.log" -PassThru
if (-not $p.WaitForExit(90000)) {
    $p.Kill()
    throw 'Limite de 90 s'
}
$p.WaitForExit()
exit $p.ExitCode
"""


def run(job):
    root, name, exe, iso, path = job
    out = root / path.stem / name
    out.mkdir(parents=True)
    (out / "mods").mkdir()
    source = path.read_text(encoding="utf8")
    options = dict(re.findall(r"^# (character|chunk)=(\S+)", source, re.M))
    chunk = options["chunk"]
    # O executável NTSC-U adiciona o sufixo à pasta de cartões.
    mc = out / "mc-SLUS-20909"
    shutil.copytree(CARD, mc)
    bank = mc / "mc0/BESLES-52568/Bank0.bin"
    character = WARP["CHARACTERS"].get(options.get("character"))
    bank.write_bytes(WARP["warp"](bank.read_bytes(), chunk, 0xffff, character))
    pad = re.sub(r"^(\d{3,}) ", lambda m: f"{int(m[1]) + 18} ", source, flags=re.M)
    # Nessas duas entradas a janela do aviso de salvamento abre mais tarde nos EUA.
    if path.stem in {"ice_highseas_gpa01", "ice_slipslide_l05start"}:
        pad = re.sub(r"^([23]\d{3}) ", lambda m: f"{int(m[1]) + 40} ", pad, flags=re.M)
    (out / "entry.padlog").write_text(pad, encoding="utf8")
    env = {k: v for k, v in os.environ.items() if not k.startswith("TE_")}
    env.update(QA_ISO=str(iso), QA_EXE=str(exe), QA_OUT=str(out),
               TE_GFX_HEADLESS="1", TE_GFX_NO_DRAW="1")
    result = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", LAUNCH],
                            env=env, creationflags=subprocess.CREATE_NO_WINDOW)
    (out / "exit.txt").write_text(str(result.returncode))
    print(path.stem, name, result.returncode, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--iso", type=Path, default=ISO)
    parser.add_argument("--out", type=Path, default=ROOT / "analysis/stages")
    parser.add_argument("--baseline", type=Path, default=NATIVE / "build-pc/baseline.exe")
    parser.add_argument("--rust", type=Path, default=NATIVE / "build-pc/TwinsanityRust.exe")
    parser.add_argument("--jobs", type=int, choices=range(1, 7), default=4)
    parser.add_argument("--report-only", action="store_true")
    args = parser.parse_args()
    out = args.out.resolve()
    paths = sorted((NATIVE / "fixtures/padlogs/entries").glob("*.padlog"))
    if not args.report_only:
        out.mkdir(parents=True, exist_ok=True)
        if any(out.iterdir()):
            parser.error("Escolha --out com diretório novo ou vazio")
        exes = {"baseline": args.baseline.resolve(), "rust": args.rust.resolve()}
        build = {k: {"path": str(p), "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
                 for k, p in exes.items()}
        (out / "builds.json").write_text(json.dumps(build, indent=2))
        jobs = [(out, name, exe, args.iso.resolve(), path)
                for path in paths for name, exe in exes.items()]
        with ThreadPoolExecutor(max_workers=args.jobs) as pool:
            list(pool.map(run, jobs))
    return report(paths, out)


def inspect(folder, chunk):
    log_path = folder / "stderr.log"
    text = log_path.read_text(encoding="utf8", errors="replace") if log_path.exists() else ""
    status = folder / "exit.txt"
    rc = int(status.read_text()) if status.exists() else None
    trace = [line for line in text.splitlines()
             if line.startswith("[probe]") or "game state @ boundary" in line]
    states = re.findall(r"game state @ boundary (\d+): (\w+) \(\d+\) <-", text)
    last_state = states[-1][1] if states else None
    direct = re.findall(r"@(\d+) pos .*? gstate 12 chunk " + re.escape(chunk) + r" clock", text)
    linked = re.search(r"-> " + re.escape(chunk) + r" \(flags [^,]+, linked 0x0*[1-9a-fA-F]", text)
    entrance = "direct" if direct else "linked" if linked else "absent"
    playing = [int(k) for k, state in states if state == "Playing"]
    traps = re.findall(r"wasm trap|trap:|invalid call_indirect|SIGBUS|SIGSEGV|abort|[1-9]\d* traps", text, re.I)
    completed = "clock: 4200 boundaries" in text and "0 timeouts" in text
    samples = re.findall(r"@(\d+) pos .*? gstate 12 chunk (\S+) clock", text)
    ok = (rc == 0 and completed and not traps and bool(playing) and last_state == "Playing"
          and entrance != "absent" and "GameOver" not in text and bool(samples))
    details = dict(ok=ok, exit=rc, completed=completed, entrance=entrance, playing_at=playing,
                   last_state=last_state, traps=traps, game_over="GameOver" in text,
                   last_playing_chunk=samples[-1][1] if samples else None,
                   samples_in_target=len(direct), samples_playing=len(samples),
                   trace_lines=len(trace),
                   trace_sha256=hashlib.sha256("\n".join(trace).encode()).hexdigest())
    return details, trace


def report(paths, out):
    results = []
    for path in paths:
        chunk = re.search(r"^# chunk=(\S+)", path.read_text(), re.M)[1]
        base, a = inspect(out / path.stem / "baseline", chunk)
        rust, b = inspect(out / path.stem / "rust", chunk)
        ok = base["ok"] and rust["ok"] and a == b
        row = dict(stage=path.stem, chunk=chunk, ok=ok, equal_trace=a == b and bool(a),
                   baseline=base, rust=rust)
        if a != b:
            i = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
            row["first_difference"] = dict(line=i + 1, baseline=a[i:i+1], rust=b[i:i+1])
        results.append(row)
        print("OK" if ok else "FAIL", path.stem, rust["entrance"], rust["last_state"],
              rust["samples_playing"], "equal" if row["equal_trace"] else "different")
    summary = dict(total=len(paths), passed=sum(r["ok"] for r in results),
                   matched_traces=sum(r["equal_trace"] for r in results),
                   direct=sum(r["rust"]["entrance"] == "direct" for r in results),
                   linked=sum(r["rust"]["entrance"] == "linked" for r in results),
                   playing_samples=sum(r["rust"]["samples_playing"] for r in results),
                   trace_lines=sum(r["rust"]["trace_lines"] for r in results))
    print(summary)
    info = dict(summary=summary, builds=json.loads((out / "builds.json").read_text()),
                scope="NTSC-U, entrada via LOAD GAME com cartão de teste, 4200 ciclos por execução. "
                      "Compara estados e telemetria textual. Sem validação de renderização, som, "
                      "combate, conclusão das fases ou percurso normal entre mapas.",
                entries=results)
    (out / "summary.json").write_text(json.dumps(info, indent=2, ensure_ascii=False) + "\n", encoding="utf8")
    return int(not results or summary["passed"] != len(results))


if __name__ == "__main__":
    raise SystemExit(main())
