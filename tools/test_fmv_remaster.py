"""Teste isolado da conversão de cores. --iso adiciona medições em memória."""
import argparse
import ctypes
import json
import os
from pathlib import Path
import re
import statistics
import subprocess
import tempfile
import time

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
NATIVE = ROOT / "native"
TOOLS = NATIVE / "build-tools"
SAMPLE = (24, 49, 74, 99)
WRAPPER = r"""
#include "fmv_chroma.h"
extern "C" __declspec(dllexport)
int test_left(int w, int h, const uint8_t* y, int ys, const uint8_t* u, int us,
              const uint8_t* v, int vs, uint8_t* dst) {
    return ps2r::ipu::fmv::Left420ToRgba(w, h, y, ys, u, us, v, vs, dst);
}
"""


def build(directory):
    # Somente o cabeçalho e a função de teste. Nem o jogo nem o executor são vinculados.
    source = directory / "check.cpp"
    source.write_text(WRAPPER, encoding="ascii")
    cmd = [TOOLS / "llvm/bin/clang-cl.exe", "/nologo", "/std:c++17", "/O2", "/EHsc",
           "/LD", "/MD", "/I" + str(NATIVE / "engine/engine/ipu/hle"), "/Fe:check.dll", source]
    subprocess.run(cmd, check=True, cwd=directory, stdout=subprocess.DEVNULL,
                   env=dict(os.environ, TEMP=str(directory), TMP=str(directory)),
                   creationflags=subprocess.CREATE_NO_WINDOW)
    lib = ctypes.CDLL(str(directory / "check.dll"))
    p, i = ctypes.c_void_p, ctypes.c_int
    lib.test_left.argtypes = [i, i, p, i, p, i, p, i, p]
    lib.test_left.restype = i
    return lib


def reference(y, u, v):
    # BT.601 em precisão dupla, com o coeficiente de verde derivado de Kr e Kb.
    def midpoint(plane):
        full = plane.astype(np.float64).repeat(2, axis=0).repeat(2, axis=1)
        full[:, 1:-1:2] = (full[:, :-2:2] + full[:, 2::2]) * 0.5
        return (full - 128) * 255 / 224
    kr, kb = 0.299, 0.114
    light = (y.astype(np.float64) - 16) * 255 / 219
    red = light + 2 * (1 - kr) * midpoint(v)
    blue = light + 2 * (1 - kb) * midpoint(u)
    green = (light - kr * red - kb * blue) / (1 - kr - kb)
    return np.stack([red, green, blue], axis=-1).round().clip(0, 255).astype(np.int16)


def original_path(ffmpeg):
    # Mesmo sws_getContext do caminho anterior, sem redimensionamento.
    w, h = 512, 288
    y = np.full((h, w), 128, np.uint8)
    u = np.tile(np.array([96, 112, 128, 144], np.uint8), (h // 2, w // 8))
    v = np.full_like(u, 128)
    rgb = np.empty((h, w, 4), np.uint8)
    p, i = ctypes.c_void_p, ctypes.c_int
    with os.add_dll_directory(str(ffmpeg.parent)):
        av = ctypes.CDLL(str(next(ffmpeg.parent.glob("avutil-*.dll"))))
        sw = ctypes.CDLL(str(next(ffmpeg.parent.glob("swscale-*.dll"))))
    av.av_get_pix_fmt.argtypes = [ctypes.c_char_p]
    av.av_get_pix_fmt.restype = i
    sw.sws_getContext.argtypes = [i] * 7 + [p] * 3
    sw.sws_getContext.restype = p
    sw.sws_scale.argtypes = [p, p, p, i, i, p, p]
    sw.sws_scale.restype = i
    sw.sws_freeContext.argtypes = [p]
    sw.sws_freeContext.restype = None
    context = sw.sws_getContext(w, h, av.av_get_pix_fmt(b"yuv420p"), w, h, av.av_get_pix_fmt(b"rgba"),
                                2, None, None, None)  # SWS_BILINEAR
    if not context:
        raise RuntimeError("Conversor de referência indisponível")
    try:
        lines = sw.sws_scale(context, (p * 4)(y.ctypes.data, u.ctypes.data, v.ctypes.data, None),
                             (i * 4)(w, w // 2, w // 2, 0), 0, h, (p * 4)(rgb.ctypes.data, None, None, None),
                             (i * 4)(4 * w, 0, 0, 0))
    finally:
        sw.sws_freeContext(context)
    if lines != h or not np.array_equal(rgb[:, ::2], rgb[:, 1::2]) or rgb[0, 0, 2] == rgb[0, 2, 2]:
        raise AssertionError("A referência não repetiu as cores em pares. Rever a comparação.")
    return rgb[0, :8, 2].tolist()


def check_kernel(fn):
    rng = np.random.default_rng(20909)
    timing, max_error = {}, 0
    for w, h in ((2, 2), (66, 8), (512, 288), (512, 448), (640, 480)):
        # Larguras pares, bordas, preto/branco, bytes fora da faixa e passos diferentes.
        y = rng.integers(0, 256, (h, w + 7), dtype=np.uint8)[:, :w]
        u = rng.integers(0, 256, (h // 2, w // 2 + 3), dtype=np.uint8)[:, :w // 2]
        v = rng.integers(0, 256, (h // 2, w // 2 + 5), dtype=np.uint8)[:, :w // 2]
        y[:2, :2] = [16, 235]
        u[0, :2] = v[0, :2] = 128
        raw = np.full(w * h * 4 + 32, 0xCA, np.uint8)
        dst = raw[16:-16].reshape(h, w, 4)
        args = [w, h, y.ctypes.data, y.strides[0], u.ctypes.data, u.strides[0],
                v.ctypes.data, v.strides[0], dst.ctypes.data]
        for index, invalid in ((0, w - 1), (1, h - 1), (2, None), (3, w - 1), (4, None),
                               (5, -1), (6, None), (7, 0), (8, None)):
            bad = args.copy()
            bad[index] = invalid
            if fn(*bad) or not np.all(raw == 0xCA):
                raise AssertionError("Saída alterada com entrada inválida")
        if not fn(*args) or not np.all(dst[:, :, 3] == 255):
            raise AssertionError("Conversão ou canal alfa inválido")
        if not np.all(raw[:16] == 0xCA) or not np.all(raw[-16:] == 0xCA):
            raise AssertionError("Escrita fora do quadro")
        max_error = max(max_error, int(np.abs(reference(y, u, v) - dst[:, :, :3]).max()))
        if w >= 512:
            elapsed = []
            for _ in range(5):
                start = time.perf_counter()
                for _ in range(32):
                    fn(*args)
                elapsed.append((time.perf_counter() - start) * 1000 / 32)
            timing[f"{w}x{h}"] = round(statistics.median(elapsed), 4)
    if max_error > 1:
        raise AssertionError(f"Erro de {max_error} níveis na matriz BT.601")
    return dict(max_rgb_error=max_error, median_ms=timing)


def frames(ffmpeg, v, data):
    name = v["name"]
    w, h = v["video"]["width"], v["video"]["height"]
    probe = [ffmpeg.with_name("ffprobe.exe"), "-v", "error", "-f", "mpeg", "-select_streams", "v:0",
             "-show_frames", "-read_intervals", "%+#4", "-show_entries",
             "frame=width,height,pix_fmt,color_space,color_range,chroma_location", "-of", "json", "pipe:0"]
    info = subprocess.run(probe, input=data[:1 << 20], capture_output=True, timeout=15, check=True,
                          creationflags=subprocess.CREATE_NO_WINDOW)
    first = json.loads(info.stdout)["frames"][0]
    if (first["width"], first["height"], first["pix_fmt"], first["color_space"],
            first["color_range"], first["chroma_location"]) != (w, h, "yuv420p", "bt470bg", "tv", "left"):
        raise ValueError(f"{name} formato incompatível com a conversão")
    filters = "trim=end_frame=120,idet,select=" + "+".join(f"eq(n\\,{x})" for x in SAMPLE)
    cmd = [ffmpeg, "-hide_banner", "-nostdin", "-nostats", "-threads", "1", "-filter_threads", "1",
           "-f", "mpeg", "-i", "pipe:0", "-map", "0:v:0", "-an", "-vf", filters,
           "-fps_mode", "passthrough", "-pix_fmt", "yuv420p", "-f", "rawvideo", "pipe:1"]
    run = subprocess.run(cmd, input=data, capture_output=True, timeout=30, check=True,
                         creationflags=subprocess.CREATE_NO_WINDOW)
    stderr = run.stderr.decode(errors="replace")
    counts = re.findall(r"Single frame detection:\s*TFF:\s*(\d+)\s+BFF:\s*(\d+)\s+"
                        r"Progressive:\s*(\d+)\s+Undetermined:\s*(\d+)", stderr)
    if not counts or sum(map(int, counts[-1])) != 120:
        raise ValueError(f"{name} unexpected idet count {counts}")
    array = np.frombuffer(run.stdout, np.uint8).reshape(len(SAMPLE), h * 3 // 2, w)
    return array, list(map(int, counts[-1]))


def audit_source(iso, fn):
    from audit_movies import iso_videos
    ffmpeg = next(TOOLS.rglob("ffmpeg.exe"))
    inventory = json.loads((ROOT / "analysis/fmv.json").read_text())
    videos = {item["name"]: item for item in inventory["videos"]}
    results, sums = {}, np.zeros(3, np.int64)
    with iso.open("rb") as handle:
        for name, sector, size in iso_videos(handle):
            if not name.endswith(".PSS"):
                continue
            item = videos[name]
            if (sector, size) != (item["sector"], item["size"]):
                raise ValueError("A ISO difere do inventário de FMVs")
            handle.seek(sector * 2048)
            pictures, counts = frames(ffmpeg, item, handle.read(min(size, 8 << 20)))
            w, h = item["video"]["width"], item["video"]["height"]
            err = np.zeros(3, np.int64)
            dst = np.empty((h, w, 4), np.uint8)
            max_error = 0
            for image in pictures:
                y = image[:h]
                uv = image[h:].reshape(2, h // 2, w // 2)
                u, v = uv
                if not fn(w, h, y.ctypes.data, w, u.ctypes.data, w // 2, v.ctypes.data, w // 2, dst.ctypes.data):
                    raise AssertionError("Entrada válida recusada")
                max_error = max(max_error, int(np.abs(dst[:, :, :3] - reference(y, u, v)).max()))
                # Ocultar crominâncias ímpares conhecidas para testar os dois estimadores.
                chroma = uv.astype(np.int16)
                left, truth, right = chroma[:, :, :-2:2], chroma[:, :, 1:-1:2], chroma[:, :, 2::2]
                err += [2 * np.abs(left - truth).sum(), np.abs(left + right - 2 * truth).sum(), 2 * truth.size]
            if max_error > 1:
                raise AssertionError(f"{name} excedeu um nível de erro")
            sums += err
            results[name] = dict(idet=counts, max_rgb_error=max_error,
                                 mae=[round(int(e) / int(err[2]), 5) for e in err[:2]])
    if len(results) != len(videos) or not 0 < sums[1] < sums[0]:
        raise AssertionError("Conjunto incompleto ou sem melhoria mensurável")
    return dict(sample=list(SAMPLE), original_blue_ramp=original_path(ffmpeg), files=results,
                hidden_chroma_values=int(sums[2] // 2),
                mae=[round(int(e) / int(sums[2]), 6) for e in sums[:2]],
                reduction_percent=round(100 * (1 - int(sums[1]) / int(sums[0])), 3))


def main():
    import _ctypes
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scratch", type=Path, required=True, help="Pasta de trabalho para o teste isolado")
    parser.add_argument("--iso", type=Path, help="ISO local do inventário analysis/fmv.json")
    args = parser.parse_args()
    args.scratch.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.scratch.resolve()) as directory:
        lib = build(Path(directory))
        try:
            result = dict(kernel=check_kernel(lib.test_left))
            if args.iso:
                result["source"] = audit_source(args.iso, lib.test_left)
        finally:
            _ctypes.FreeLibrary(lib._handle)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
