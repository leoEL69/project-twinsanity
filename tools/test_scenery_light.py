"""Run the isolated scenery and character light checks, without launching a game."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import tempfile
from campaign_start import ROOT, sha256

NATIVE = ROOT / "native"
HOST = NATIVE / "platform/nativeee"
GAME = NATIVE / "engine/games/slus_20909_crash_twinsanity/hle/graphics"
SOURCES = (HOST / "host/scenery_light.h", GAME / "portrait_light.h", HOST / "tests/test_scenery_light.cpp")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    folder = parser.parse_args().out.resolve()
    folder.mkdir(parents=True)
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        exe = Path(tmp) / "light.exe"
        subprocess.run([NATIVE / "build-tools/llvm/bin/clang-cl.exe", "/nologo", "/std:c++17", "/EHsc",
                        "/O2", "/MD", "/DNDEBUG", "/DNOMINMAX", "/D_CRT_SECURE_NO_WARNINGS",
                        f"/I{NATIVE / 'engine'}", f"/I{HOST}", SOURCES[-1], f"/Fe:{exe}"],
                       cwd=tmp, check=True, timeout=90, creationflags=subprocess.CREATE_NO_WINDOW)
        result = subprocess.run([exe], cwd=tmp, capture_output=True, text=True, check=True,
                                timeout=30, creationflags=subprocess.CREATE_NO_WINDOW)
    match = re.fullmatch(r"Lighting: (\d+) checks passed", result.stdout.strip())
    if not match:
        raise ValueError(result.stdout)
    report = dict(ok=True, checks=int(match[1]), sources={p.name: sha256(p) for p in SOURCES})
    (folder / "report.json").write_text(json.dumps(report,indent=2),encoding="utf8")
    print(result.stdout.strip())


if __name__ == "__main__":
    main()
