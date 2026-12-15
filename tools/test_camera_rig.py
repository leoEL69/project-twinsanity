"""Capture the game's unmodified camera as an independent reference for the log tests."""
import argparse
import json
from pathlib import Path
from campaign_start import sha256
from test_camera_log import KEYS, VARIANTS, play, compare_trace
from test_remaster_stages import require


def record(args):
    args.exe = args.exe.resolve(strict=True)
    args.out = args.out.resolve()
    args.variants = True
    exe_hash = sha256(args.exe)
    for case in (None, *VARIANTS):
        play(args, case, remaster=False)
        path = args.out / case if case else args.out
        keys = VARIANTS[case][0] if case else KEYS
        text = (path / "game.log").read_text(encoding="latin1")
        require(f"--stop-at {keys[-1]+1} reached" in text and "--stop-at: exit 0" in text,
                "Reprodução original incompleta")
        require("[camera.framing]" not in text, "Enquadramento do remaster ativo na referência")
        data = dict(exe_sha256=exe_hash, pad_sha256=sha256(path / "run.padlog"),
                    remaster=False, metrics=None, first=keys[0], last=keys[-1])
        if args.against:
            before = args.against / case if case else args.against
            require(data["pad_sha256"] == sha256(before / "run.padlog"), "Comandos diferentes")
            data["simulation"] = compare_trace(path, before, keys)
        (path / "report.json").write_text(json.dumps(data, indent=2), encoding="utf8")
        print(case or "main", data, flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--exe", type=Path, required=True)
    p.add_argument("--save", type=Path, required=True)
    p.add_argument("--iso", type=Path)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--against", type=Path)
    record(p.parse_args())
