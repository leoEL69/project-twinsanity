"""Verify resolution tiers, authored levels and sprite coverage in the native texture decoder."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

from test_interface_detail import DISC, NATIVE, HOST, PLATFORM, locations
from test_material_detail import unique_resources

TOTEM = "58cfc8d131e25c1b"
GROUPS = ["other", "font", "title", "icon", "scenery", "actors"]


def check(out, font):
    listing = out / "locations.txt"
    records = list(locations(font)) + [(0, p, n, 4) for p, n in unique_resources()]
    listing.write_text("".join("%d %d %d %d\n" % row for row in records), encoding="ascii")
    engine = NATIVE / "engine"
    compiler = [NATIVE / "build-tools/llvm/bin/clang-cl.exe", "/nologo", "/std:c++17", "/EHsc", "/O2", "/MD",
                "/DNDEBUG", "/DNOMINMAX", "/D_CRT_SECURE_NO_WARNINGS", "/DPS2R_SIMD_DISPATCH=1",
                "/clang:-ffp-contract=off", f"-I{engine}", f"-I{PLATFORM}", f"-I{HOST}",
                HOST / "texture_remaster.cpp", HOST / "gs_texture.cpp", PLATFORM / "tests/test_texture_resolution.cpp"]
    libs = [p for p in (NATIVE / "build-pc/engine").rglob("*.lib")
            if re.fullmatch(r"ps2r_(title_vu1_library|vu|gs.*|core|host|platform)\.lib", p.name)]
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("TE_")}
    env.update(TMP=str(out), TEMP=str(out))
    raw = out / "chains.txt"
    with (out / "tests.log").open("wb") as log, raw.open("wb") as rows:
        def run(cmd, stdout):
            subprocess.run(cmd, cwd=out, env=env, check=True, stdout=stdout, stderr=log, timeout=180,
                           creationflags=subprocess.CREATE_NO_WINDOW)
        run([*compiler, *libs, "/Fetest_resolution.exe"], log)
        run([out / "test_resolution.exe", DISC, font, listing], rows)
    return raw


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--font", type=Path, default=NATIVE / "build-pc/language/portuguese/data/ptbr.font")
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    font = args.font.resolve(strict=True)
    raw = check(out, font)
    passes = [[] for _ in range(5)]
    for line in raw.read_text(encoding="ascii").splitlines():
        i, key, k, w, h, factor, mips, size, err, us, cache, digest = line.split()
        passes[int(i)].append((key, GROUPS[int(k)], int(w), int(h), int(factor), int(mips), int(size), float(err),
                               int(us), int(cache), digest))
    if not all(len(rows) == 1524 for rows in passes):
        raise ValueError("Missing results")
    result = passes[-1]
    counts = Counter(row[1] for row in result)
    factors = {k: Counter(row[4] for row in result if row[1] == k) for k in GROUPS}
    _, _, w, h, factor, _, size, err, us, *_ = next(row for row in result if row[0] == TOTEM)
    peak = max(row[9] for rows in passes for row in rows)
    log = (out / "tests.log").read_text(encoding="utf8", errors="replace")
    edges = [dict(scale=int(s), rise=int(r), before=float(a), after=float(b))
             for s, r, a, b in re.findall(r"^\[check\.edge\] (\d+) (\d+) ([.\d]+) ([.\d]+)", log, re.M)]
    report = dict(entries=len(result), pages=sum(counts[k] for k in ("font", "title", "icon")), **counts, factors=factors,
                  edges=edges, selector="[check.selector] passed" in log,
                  contours_sha256=hashlib.sha256((HOST / "interface_contours.h").read_bytes()).hexdigest(),
                  scales=Counter(row[4] for row in result),
                  maximum_scale=max(row[4] for row in result), totem=[w*factor, h*factor], totem_key=TOTEM,
                  totem_bytes=size, totem_us=us, totem_alpha_error=err, cache_peak=peak,
                  max_alpha_area_error=max(row[7] for row in result), authored_mips=sum(row[5] for row in result),
                  worker_us=[sum(row[8] for row in rows) for rows in passes],
                  source={path.name: hashlib.sha256(path.read_bytes()).hexdigest()
                          for path in (HOST / "interface_detail.h", HOST / "texture_detail.h",
                                       HOST / "texture_remaster.cpp", HOST / "surface_detail.h", font)})
    report["ok"] = (counts == Counter(font=5, title=18, icon=40, scenery=571, actors=34, other=856)
                    and report["selector"] and len(edges) == 6
                    and report["totem"] == [2048, 2048] and (w, h) == (128, 128)
                    and factors["other"] == {2: 856} and factors["title"] == {16: 17, 8: 1}
                    and factors["actors"] == {16: 20, 8: 13, 2: 1}
                    and factors["scenery"] == {16: 89, 8: 460, 2: 22}
                    and factors["font"] == {8: 5} and factors["icon"] == {16: 5, 8: 35}
                    and report["authored_mips"] == 3933
                    and peak <= 24 << 20)
    (out / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="ascii")
    print(json.dumps(report))
    if not report["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
