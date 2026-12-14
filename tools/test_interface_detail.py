"""Decode and check original UI pages and Portuguese accents without launching the game."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import subprocess

ROOT = Path(__file__).resolve().parents[1]
NATIVE = ROOT / "native"
PLATFORM = NATIVE / "platform/nativeee"
HOST = PLATFORM / "host"
DISC = ROOT / "original/CRASH6/CRASH.BD"


def locations(portuguese):
    pattern = re.compile(rb"\xcc\xbb[\x05-\x08]\x00[\x05-\x08]\x00\x01\x13")
    with (ROOT / "analysis/archive.tsv").open(encoding="utf-8-sig") as index, DISC.open("rb") as disc:
        for entry in csv.DictReader(index, delimiter="\t"):
            name = entry["nome"].replace("\\", "/")
            if name.startswith("Startup/Fonts/") and name.endswith(".psf"):
                kind = 1
            elif name.startswith("Language/Titles/American/") and name.endswith(".psm"):
                kind = 2
            elif name == "Startup/Icons.psm":
                kind = 3
            elif name == "Language/Legal/American.psm":
                kind = 0
            else:
                continue
            offset = int(entry["offset"])
            disc.seek(offset)
            data = disc.read(int(entry["bytes"]))
            for found in pattern.finditer(data):
                p = found.start() - 2
                size, = struct.unpack_from("<I", data, p + 80)
                if p < 0 or size <= 128 or p + size > len(data):
                    raise ValueError(name)
                yield 0, offset + p, size, kind
    # The language pack stores a single generated PSF page with the size
    # immediately before its texture header. No original artwork is written.
    raw = portuguese.read_bytes()
    size, = struct.unpack_from("<I", raw, 12)
    if size <= 128 or size + 16 > len(raw):
        raise ValueError(portuguese)
    yield 1, 16, size, 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--font", type=Path, default=NATIVE / "build-pc/language/portuguese/data/ptbr.font")
    args = parser.parse_args()
    out = args.out.resolve()
    font = args.font.resolve(strict=True)
    out.mkdir(parents=True, exist_ok=False)
    listing = out / "locations.txt"
    listing.write_text("".join("%d %d %d %d\n" % row for row in locations(font)), encoding="ascii")
    engine = NATIVE / "engine"
    compiler = [NATIVE / "build-tools/llvm/bin/clang-cl.exe", "/nologo", "/std:c++17", "/EHsc", "/O2", "/MD",
                "/DNDEBUG", "/DNOMINMAX", "/D_CRT_SECURE_NO_WARNINGS", "/DPS2R_SIMD_DISPATCH=1",
                "/clang:-ffp-contract=off", f"-I{engine}", f"-I{PLATFORM}", f"-I{HOST}", HOST / "texture_remaster.cpp"]
    libs = [p for p in (NATIVE / "build-pc/engine").rglob("*.lib")
            if re.fullmatch(r"ps2r_(title_vu1_library|vu|gs.*|core|host|platform)\.lib", p.name)]
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("TE_")}
    env.update(TMP=str(out), TEMP=str(out))
    with (out / "tests.log").open("wb") as log:
        def run(command, stream=log):
            return subprocess.run(command, cwd=out, env=env, check=True, stdout=stream, stderr=log, timeout=120,
                                  creationflags=subprocess.CREATE_NO_WINDOW)
        tests = PLATFORM / "tests"
        run([*compiler, tests / "test_texture_remaster.cpp", "/Fetest_texture.exe"])
        run([out / "test_texture.exe"])
        run([*compiler, HOST / "gs_texture.cpp", tests / "test_interface_detail.cpp", *libs, "/Fetest_interface.exe"])
        result = run([out / "test_interface.exe", DISC, font, listing], subprocess.PIPE)
    rows = {}
    for line in result.stdout.decode("ascii").splitlines():
        display, untouched, fonts, titles, icons, unique, coverage, cache, usec = line.split()
        rows[display] = dict(max_alpha_area_error=float(coverage), cache_bytes=int(cache), elapsed_us=int(usec))
    if set(rows) != {"2", "3", "4"}:
        raise ValueError(rows)
    report = dict(ok=True, pages=int(fonts)+int(titles)+int(icons), unique=int(unique), fonts=int(fonts),
                  titles=int(titles), icons=int(icons), unchanged=int(untouched), legacy=True, scales=rows,
                  source={path.name: hashlib.sha256(path.read_bytes()).hexdigest()
                          for path in (HOST / "interface_detail.h", HOST / "texture_remaster.cpp", font)})
    (out / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="ascii")
    print(json.dumps(report))


if __name__ == "__main__":
    main()
