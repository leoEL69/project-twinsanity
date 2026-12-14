"""Test the material catalogue against local level data, without opening a game window."""
import argparse
from collections import Counter
import csv
import hashlib
import json
import mmap
from pathlib import Path
import re
import struct
import subprocess

ROOT = Path(__file__).resolve().parents[1]
NATIVE = ROOT / "native"
PLATFORM = NATIVE / "platform/nativeee"


def unique_resources():
    pattern = re.compile(rb"\xcc\xbb[\x03-\x0a]\x00[\x03-\x0a]\x00[\x01-\x07][\x00\x02\x13\x14]")
    seen = set()
    with (ROOT / "analysis/archive.tsv").open(encoding="utf-8-sig") as index, \
            (ROOT / "original/CRASH6/CRASH.BD").open("rb") as file, \
            mmap.mmap(file.fileno(), 0, access=mmap.ACCESS_READ) as disc:
        for entry in csv.DictReader(index, delimiter="\t"):
            if not entry["nome"].lower().startswith("levels\\"):
                continue
            start, length = int(entry["offset"]), int(entry["bytes"])
            end = start + length
            for found in pattern.finditer(disc, start + 2, end):
                pos = found.start() - 2
                if pos + 132 > end:
                    continue
                size, = struct.unpack_from("<I", disc, pos + 80)
                if not 128 < size <= 1 << 22 or pos + size > end or disc[pos+131] not in (0x60, 0x10, 0x70):
                    continue
                packet = hashlib.sha256(disc[pos+128:pos+size]).digest()
                if packet not in seen:
                    seen.add(packet)
                    yield pos, size


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--reference", type=Path, help="Optional RC09 materials.txt for a byte-for-byte comparison")
    parser.add_argument("--rc10", type=Path, help="Optional RC10 materials.txt for a second byte-for-byte comparison")
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    listing = out / "locations.txt"
    listing.write_text("".join(f"{p} {size}\n" for p, size in unique_resources()), encoding="ascii")
    engine = NATIVE / "engine"
    cmd = [NATIVE / "build-tools/llvm/bin/clang-cl.exe", "/nologo", "/std:c++17", "/EHsc", "/O2", "/MD",
           "/DNDEBUG", "/DNOMINMAX", "/D_CRT_SECURE_NO_WARNINGS", "/DPS2R_SIMD_DISPATCH=1", "/clang:-ffp-contract=off",
           f"-I{engine}", f"-I{PLATFORM}", f"-I{PLATFORM}/host", PLATFORM / "host/texture_remaster.cpp"]
    libs = [p for p in (NATIVE / "build-pc/engine").rglob("*.lib")
            if re.fullmatch(r"ps2r_(title_vu1_library|vu|gs.*|core|host|platform)\.lib", p.name)]
    with (out / "tests.log").open("wb") as log:
        def run(parts, stream=log):
            subprocess.run(parts, cwd=out, check=True, stdout=stream, stderr=log, timeout=180,
                           creationflags=subprocess.CREATE_NO_WINDOW)
        run([*cmd, PLATFORM / "tests/test_texture_remaster.cpp", "/Fetest_texture.exe"])
        run([out / "test_texture.exe"])
        run([*cmd, PLATFORM / "host/gs_texture.cpp", PLATFORM / "tests/test_surface_detail.cpp", *libs,
             "/Fetest_materials.exe"])
        with (out / "chains.txt").open("wb") as output:
            run([out / "test_materials.exe", ROOT / "original/CRASH6/CRASH.BD", listing], output)
    lines = (out / "chains.txt").read_bytes().splitlines(keepends=True)
    if len(lines) != 3 * 1453:
        raise RuntimeError("Incomplete chain census")
    detailed, baseline, prior = (b"".join(lines[i:i+1453]) for i in range(0, len(lines), 1453))
    (out / "materials.txt").write_bytes(detailed)
    (out / "rc09.txt").write_bytes(baseline)
    (out / "rc10.txt").write_bytes(prior)
    rows = [r.split() for r in (out / "materials.txt").read_text().splitlines()]
    counts = Counter(r[1] for r in rows)
    names = {"outfit", "iris", "alt_outfit", "ice_outfit", "compact", "doctor", "pupil",
             "stitched", "academy", "hardware", "boots", "nina", "nina_eye", "gauntlet", "costume_trim", "doctor_close"}
    actors = [r for r in rows if r[1] in names]
    scenery = [r for r in rows if r[1] not in names and r[1] != "original"]
    old = [line.split() for line in baseline.decode("ascii").splitlines()]
    only_actors = all(a[0] == b[0] and (a[3] != b[3]) == (a[1] in names) for a, b in zip(rows, old))
    rc10 = [line.split() for line in prior.decode("ascii").splitlines()]
    changed = Counter(a[1] for a, b in zip(rows, rc10) if a[3] != b[3])
    expected = Counter(iris=2, doctor=2, outfit=2, compact=1, doctor_close=1, costume_trim=3,
                       nina_eye=1, nina=1, gauntlet=1, alt_outfit=1)
    matched = all(a[0] == b[0] for a, b in zip(rows, rc10))
    report = dict(entries=len(rows), materials=counts, scenery=len(scenery), actor=len(actors),
                  actor_hd=sum(r[2] == "4" for r in actors), actor_masked=sum(r[2] == "2" for r in actors),
                  only_actors=only_actors, rc09_matches=baseline == args.reference.read_bytes() if args.reference else None,
                  since_rc10=changed, rc10_matches=prior == args.rc10.read_bytes() if args.rc10 else None,
                  hd=sum(r[2] == "4" for r in scenery), masked=sum(r[2] == "2" for r in scenery),
                  actor_source=hashlib.sha256((PLATFORM / "host/surface_detail.h").read_bytes()).hexdigest(),
                  pixel_chains=hashlib.sha256(detailed).hexdigest(),
                  catalogue=hashlib.sha256((PLATFORM / "host/surface_catalog.h").read_bytes()).hexdigest())
    report["ok"] = (len(rows) == len(set(r[0] for r in rows)) == 1453 and len(scenery) == 571
                    and counts["original"] == 848 and counts["outfit"] == counts["iris"] == 2
                    and len(actors) == 34 and only_actors and report["rc09_matches"] is not False
                    and matched and changed == expected and report["rc10_matches"] is not False
                    and report["actor_hd"] == 33 and report["actor_masked"] == 1
                    and report["hd"] == 549 and report["masked"] == 22)
    (out / "report.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    print(report)
    return int(not report["ok"])


if __name__ == "__main__":
    raise SystemExit(main())
