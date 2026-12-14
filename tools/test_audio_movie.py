"""Compara o PCM do leitor de PSS com o da mídia. Mantém som e imagens só em memória."""
import argparse
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
NATIVE = ROOT / "native"
sys.dont_write_bytecode = True
sys.path.insert(0, str(NATIVE / "tools/text"))
from twin_disc import Disc


def build(directory):
    engine = NATIVE / "engine"
    ipu = engine / "engine/ipu/hle"
    tools = NATIVE / "build-tools"
    ff = next(x for x in tools.glob("ffmpeg*") if (x / "lib/avcodec.lib").exists())
    env = dict(os.environ, TEMP=str(directory), TMP=str(directory),
               PATH=str(ff / "bin") + os.pathsep + os.environ["PATH"])
    args = [tools / "llvm/bin/clang-cl.exe", "/nologo", "/std:c++17", "/O2", "/EHsc", "/MD",
            "/DPS2R_LOG_CATEGORY_MASK=0", "/I" + str(engine), "/I" + str(ff / "include"), "/D_CRT_SECURE_NO_WARNINGS",
            ipu / "pss_demux.cpp", ipu / "fmv_audio_capture.cpp", ipu / "ffmpeg_video_decoder.cpp",
            engine / "engine/platform/ps2e/ps2e_movie.cpp", engine / "tests/ipu/recording_pss_listener.cpp"]
    libs = [ff / "lib" / (lib + ".lib") for lib in ("avcodec", "avutil", "swscale")]
    test = directory / "probe.exe"
    flags = dict(cwd=directory, env=env, check=True)
    subprocess.run([*args, "/c"], stdout=subprocess.DEVNULL, **flags)
    for case in ("test_pss_demux", "test_ps2e_movie", "test_audio_movie"):
        source = Path(__file__).with_suffix(".cpp") if case == "test_audio_movie" else engine / "tests/ipu" / (case + ".cpp")
        subprocess.run([*args[:10], source, *sorted(directory.glob("*.obj")), "/Fe:probe.exe", *libs], **flags)
        if case != "test_audio_movie":
            subprocess.run([test], **flags)
    return test, flags


def reference(data):
    """Percorre o multiplex da edição USA por comprimento PES, sem respeitar B7 de vídeo."""
    payload = bytearray()
    p = 0
    while p < len(data):
        if data[p:p+3] != b"\0\0\1":
            raise ValueError(f"Prefixo MPEG inválido em {p}")
        sid = data[p + 3]
        if sid == 0xB9:
            break
        if sid == 0xBA:
            p += 14 + (data[p+13] & 7)
            continue
        end = p + 6 + int.from_bytes(data[p+4:p+6], "big")
        if sid == 0xBD:
            start = p + 9 + data[p+8]
            if data[start:start+4] == b"\xff\xa0\0\0":
                payload.extend(data[start+4:end])
        p = end
    if p + 4 != len(data) or payload[:4] != b"SShd" or payload[32:36] != b"SSbd":
        raise ValueError("Formato PSS/ADS inesperado")
    size = struct.unpack_from("<I", payload, 36)[0]
    if size % 1024 or len(payload) < 40 + size:
        raise ValueError("PCM incompleto ou desalinhado")
    blocks = np.frombuffer(payload, dtype="<i2", offset=40, count=size // 2).reshape(-1, 2, 256)
    return blocks.transpose(0, 2, 1).reshape(-1, 2)


def compare(data, film, exe, flags, chunk):
    pcm = reference(data)
    result = subprocess.run([exe, str(chunk)], input=data, stdout=subprocess.PIPE,
                            timeout=90, **flags).stdout
    images, before, now, end = struct.unpack_from("<4Q", result)
    if images != int(film["video"]["nb_read_frames"]) or now != len(pcm) or result[32:] != pcm.tobytes():
        raise AssertionError(f"{film['name']}: quadros ou amostras divergentes")
    nominal = images * 1600
    recovered = pcm[before:nominal].astype(np.float64)
    return dict(name=film["name"], pictures=images, old=before, pcm=now, video_ended_at=end,
                restored_in_video=len(recovered), restored_peak=int(np.abs(recovered).max(initial=0)),
                restored_rms=round(np.sqrt(np.mean(recovered ** 2)) / 32768, 7) if len(recovered) else 0,
                extra_after_video=max(0, now-nominal),
                extra_peak=int(np.abs(pcm[nominal:].astype(np.int32)).max(initial=0)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--iso", required=True, type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--chunk", type=int, default=64 * 2048)
    args = parser.parse_args()
    if not 1 <= args.chunk <= 1024 * 1024 or args.out.exists():
        parser.error("Escolha um tamanho de bloco válido e um JSON novo")
    args.out.parent.mkdir(exist_ok=True, parents=True)
    films = json.loads((ROOT / "analysis/fmv.json").read_text(encoding="utf-8"))["videos"]
    rows = []
    disc = Disc(args.iso)
    try:
        with tempfile.TemporaryDirectory(dir=args.out.resolve().parent) as tmp:
            exe, flags = build(Path(tmp))
            for film in films:
                data = disc.disc_file("FMV/" + film["name"])
                if not data or len(data) != film["size"]:
                    raise ValueError("Disco diferente da edição NTSC-U esperada")
                rows.append(compare(data, film, exe, flags, args.chunk))
                print(f"{film['name']}: {rows[-1]['pictures']} quadros, +{rows[-1]['restored_in_video']} pares", flush=True)
    finally:
        disc.close()
    totals = {k: sum(row[k] for row in rows) for k in ("pictures", "old", "pcm", "restored_in_video")}
    if len(rows) != 22 or totals["pictures"] != 27032:
        raise AssertionError("Inventário incompleto")
    with args.out.open("x", encoding="utf8") as out:
        json.dump(dict(chunk=args.chunk, totals=totals, movies=rows), out, indent=2)
    print(totals)


if __name__ == "__main__":
    main()
