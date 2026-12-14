"""Repete a saída da abertura em PT-BR com renderização, legendas e som SDL virtual."""
import argparse
import json
from pathlib import Path
import re
from types import SimpleNamespace

from campaign_start import ROOT, sha256
from test_audio_sync import play, inspect


def check_run(folder, iso):
    result = inspect(folder, iso, "skip")
    log = (folder / "stderr.log").read_text(encoding="utf8", errors="replace")
    waits = [int(n) for n in re.findall(r"reset: finished (\d+) deferred builds before recycling", log)]
    checks = result["checks"].copy()
    checks.update(
        one_hold=log.count("[te.skip] progress=1000 ") == 1,
        rendered=bool(re.search(r"summary: presents \d+ \(with draws [1-9]\d*\)", log)),
        complete="--stop-at 4400 reached" in log and "clock: 4400 boundaries" in log,
        beach=bool(re.search(r"\[probe\] @4400 .* dead 0 .* chunk levels\\earth\\hub\\beach ", log)),
    )
    return dict(ok=all(checks.values()), checks=checks, waits=waits,
                pad_sha256=result["meta"]["pad_sha256"], log_sha256=sha256(folder / "stderr.log"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, default=ROOT / "PC/Crash Twinsanity.exe")
    parser.add_argument("--iso", type=Path, help="Para a versão sem disco embutido")
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--repeat", type=int, default=12)
    args = parser.parse_args()
    if args.repeat < 1:
        parser.error("A contagem deve ser positiva")
    args.out.mkdir(parents=True, exist_ok=False)
    report = dict(exe_sha256=sha256(args.exe), embedded=args.iso is None, repeat=args.repeat,
                  runs=[], ok=False)
    for i in range(1, args.repeat + 1):
        dest = args.out / f"run-{i:02d}"
        play("skip", SimpleNamespace(exe=args.exe, iso=args.iso, pad=None, stop=None,
                                     text="portuguese", out=dest))
        trial = check_run(dest / "skip", args.iso)
        report["runs"].append(trial)
        print(i, trial["ok"], trial["waits"], [k for k, v in trial["checks"].items() if not v], flush=True)
        if not trial["ok"]:
            break
    rows = report["runs"]
    report["resets"] = sum(len(r["waits"]) for r in rows)
    report["ok"] = (len(rows) == args.repeat and all(r["ok"] for r in rows)
                    and len({r["pad_sha256"] for r in rows}) == 1
                    and report["resets"] > 0 and sha256(args.exe) == report["exe_sha256"])
    (args.out / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
    return int(not report["ok"])


if __name__ == "__main__":
    raise SystemExit(main())
