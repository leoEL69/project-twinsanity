"""Check the Win32 scanout on actual frames of all locally supplied movies."""
import argparse
import ctypes
import _ctypes
import hashlib
import json
from pathlib import Path
import statistics
import subprocess
import tempfile
import time

import numpy as np
from PIL import Image

from campaign_start import ROOT, sha256
from audit_movies import iso_videos
import test_fmv_remaster as fmv

HEADER = ROOT / "native/platform/nativeee/host/movie_scaler.h"
WRAPPER = r"""
#include "movie_scaler.h"
extern "C" __declspec(dllexport)
const unsigned char* process(const unsigned char* rgba, int w, int h, int* scale, int legacy) {
    static std::vector<uint8_t> data;
    data.assign(rgba,rgba+4*w*h);
    static te::movie::MovieRestorer restore;
    static te::movie::MovieScaler regular;
    if (legacy) { *scale=2; return regular.Enlarge(data,w,h); }
    return restore.Present(data,w,h,true,*scale);
}
"""


def check(folder, iso, convert, fn):
    fn.argtypes = (ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.POINTER(ctypes.c_int), ctypes.c_int)
    fn.restype = ctypes.POINTER(ctypes.c_uint8)
    def apply(rgb, legacy=False):
        h,w,_ = rgb.shape
        factor = ctypes.c_int()
        address = fn(rgb.ctypes.data, w, h, ctypes.byref(factor), int(legacy))
        s = factor.value
        if not address or s != (4 if not legacy and w<=512 and h<=288 else 2):
            raise ValueError("Unexpected movie resolution")
        return np.ctypeslib.as_array(address, shape=(h*s, w*s, 4))

    for size in [(2, 3), (513, 37), (13, 63), (512, 288), (640, 480)]:
        src = np.full((*size,4), [3,22,170,255], dtype=np.uint8)
        if not np.all(apply(src) == [3,22,170,255]):
            raise ValueError("A flat colour changed")
    # An 8x8 boundary on a flat field must soften, while a crisp black
    # outline and the outer silhouette must not develop extra extrema.
    a = np.full((16,16,4), [40,40,40,255], dtype=np.uint8)
    a[:,8:,:3] = 50
    out = apply(a)
    if not (40 <= out[:,:,0].min() and out[:,:,0].max() <= 50 and out[32,32,0]-int(out[32,31,0]) < 4):
        raise ValueError("Block edge failure")
    before = apply(a).copy()
    a[:,8:,:3] = 255
    if list(apply(a)[32,[1,-2],0]) != [40,255]:
        raise ValueError("Contrast loss")
    a[:,8:,:3] = 50
    if not np.array_equal(before,apply(a)):
        raise ValueError("Picture history leaked across a cut")

    report = dict(ok=False, sources={HEADER.name:sha256(HEADER)}, frames=0, movies={})
    ffmpeg = next(fmv.TOOLS.rglob("ffmpeg.exe"))
    videos = {v["name"]:v for v in json.loads((ROOT/"analysis/fmv.json").read_text())["videos"]}
    times = {}
    with iso.open("rb") as f:
        for name, sector, size in iso_videos(f):
            if not name.endswith(".PSS"):
                continue
            meta = videos[name]
            if (sector,size) != (meta["sector"],meta["size"]):
                raise ValueError(name)
            f.seek(sector*2048)
            samples,_ = fmv.frames(ffmpeg,meta,f.read(min(size,8<<20)))
            w,h = meta["video"]["width"],meta["video"]["height"]
            rgba = np.empty((h,w,4),np.uint8)
            times.setdefault(f"{w}x{h}",[])
            digest = hashlib.sha256()
            for tick,img in zip(fmv.SAMPLE,samples):
                y = img[:h]
                u,v = img[h:].reshape(2,h//2,w//2)
                if not convert(w,h,y.ctypes.data,w,u.ctypes.data,w//2,v.ctypes.data,w//2,rgba.ctypes.data):
                    raise ValueError("Invalid FMV frame")
                t = time.perf_counter()
                result = apply(rgba)
                times[f"{w}x{h}"].append((time.perf_counter()-t)*1000)
                if not np.all(result[:,:,3] == 255):
                    raise ValueError("Opacity lost")
                digest.update(result)
                if name in ("H01_A.PSS","B01_A.PSS","TTIDENT.PSS") and tick in (49,99):
                    for label,pic in (("after",result),("before",apply(rgba,True))):
                        Image.fromarray(pic).save(folder/f"{name[:-4]}-{tick}-{label}.png")
                report["frames"] += 1
            report["movies"][name] = dict(original=[w,h], output=list(result.shape[1::-1]),sha256=digest.hexdigest())
    report["median_ms"] = {k:round(statistics.median(v),3) for k,v in times.items()}
    report["ok"] = len(report["movies"]) == 22 and report["frames"] == 88
    (folder/"report.json").write_text(json.dumps(report,indent=2), encoding="utf8")
    print(report["ok"],report["frames"],report["median_ms"],flush=True)
    return report["ok"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--iso", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True)
    with tempfile.TemporaryDirectory(dir=args.out.resolve()) as tmp:
        p = Path(tmp)
        converter = fmv.build(p)
        try:
            (p/"viewer.cpp").write_text(WRAPPER, encoding="ascii")
            subprocess.run([fmv.TOOLS/"llvm/bin/clang-cl.exe","/nologo","/O2","/std:c++17","/EHsc","/LD","/MD",
                            "/I"+str(HEADER.parent),"/Fe:viewer.dll","viewer.cpp"],cwd=p,check=True,
                           creationflags=subprocess.CREATE_NO_WINDOW)
            lib = ctypes.CDLL(str(p/"viewer.dll"))
            try:
                return check(args.out,args.iso,converter.test_left,lib.process)
            finally:
                _ctypes.FreeLibrary(lib._handle)
        finally:
            _ctypes.FreeLibrary(converter._handle)


if __name__ == "__main__":
    raise SystemExit(int(not main()))
