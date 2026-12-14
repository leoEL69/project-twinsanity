"""Confere as vozes curtas, os efeitos e as faixas mono em memória com os leitores do port."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
NATIVE = ROOT / "native"
sys.dont_write_bytecode = True
sys.path.insert(0, str(NATIVE / "tools/text"))
from twin_disc import Disc


def require(check, item):
    if not check:
        raise ValueError(f"Divergência em {item}")


def section(data):
    typ, count, size = struct.unpack_from("<3I", data)
    require(typ == 0x10001 and 12 + count * 12 + size <= len(data), "cabeçalho RM2")
    for i in range(count):
        offset, length, key = struct.unpack_from("<3I", data, 12 + 12*i)
        require(offset + length <= len(data), key)
        yield key, data[offset:offset+length]


def resources(disc):
    # CodeItemGetReader e SoundTableQueueSamples em game/src/game/resourcetables.cpp.
    # Cabeçalhos de amostra em GameSound::Read (sound.cpp).
    clips, rm2 = {}, 0
    for path in disc.index():
        if not path.lower().endswith(".rm2"):
            continue
        rm2 += 1
        level = dict(section(disc.archive_file(path)))
        if 10 not in level:
            continue
        code = dict(section(level[10]))
        for kind in range(6, 13):
            data = code.get(kind)
            if not data or len(data) == 12:
                continue
            headers = list(section(data))
            head = 12 + len(headers)*12 + struct.unpack_from("<I", data, 8)[0]
            for key, hdr in headers:
                _, pitch, _, _, _, _, size, offset = struct.unpack("<I5H2I", hdr)
                raw = data[head+offset:head+offset+size]
                require(len(raw) == size and size % 16 == 0 and size and pitch, (path, key))
                if (kind, key) in clips:
                    clip = clips[kind, key]
                    require(clip["raw"] == raw and clip["pitch"] == pitch, (path, key))
                    clip["levels"].append(path)
                    continue
                blocks = next(i+1 for i, flags in enumerate(raw[1::16]) if flags & 1)
                if kind == 7:
                    require(blocks + 1 == size // 16 and raw[16*(blocks-1)+1] == 1, ("fim de voz", key))
                clips[kind, key] = dict(raw=raw, pitch=pitch, samples=blocks*28, levels=[path])
    ids = {key for (kind, key) in clips if kind == 7}
    require(rm2 == 135 and len(clips) == 837 and len(ids) == 33 and len({i for k,i in clips}) == 837, "edição USA")
    source = (NATIVE / "platform/nativeee/host/audio_service.cpp").read_text(encoding="utf8")
    table = source.split("static constexpr Clip clips[] = {")[1].split("};")[0]
    entries = [tuple(map(int, m)) for m in re.findall(r"\{\s*(\d+),\s*(\d+),\s*(\d+)\s*\}", table)]
    require(entries == [(key, clips[7,key]["pitch"], len(clips[7,key]["raw"]) // 16) for key in sorted(ids)],
            "SpeechEffectPosition")
    return clips


def streams(disc):
    # Kind 0 (mono), 1 (música intercalada), 2 (remissão ao banco de vozes).
    clips = {}
    for bank in ("AMERICAN", "MUSIC"):
        header = disc.disc_file(f"CRASH6/{bank}.MH")
        sector, length, _ = disc.find(f"CRASH6/{bank}.MB")
        for index, (kind, size, offset, _, _) in enumerate(struct.iter_unpack("<5I", header[8:])):
            if kind != 0:
                continue
            require(offset + size <= length, (bank, index))
            raw = disc.read(sector*2048 + offset, size)
            declared, rate = struct.unpack_from(">II", raw, 12)
            require(raw[:4] in (b"MSVp", b"VAGp") and declared + 48 == size and not declared % 16, (bank,index))
            key = 0, offset
            if key in clips:
                require(clips[key]["raw"] == raw, key)
                continue
            clips[key] = dict(raw=raw, pitch=rate*4096//48000, samples=declared//16*28, rate=rate, bank=bank)
    require(len(clips) == 72, "bancos de voz e música")
    return clips


def native(clips, folder):
    engine = NATIVE / "engine"
    lib = engine / "games/slus_20909_crash_twinsanity/hle/audio"
    exe = folder / "voices.exe"
    cmd = [NATIVE / "build-tools/llvm/bin/clang-cl.exe", "/nologo", "/std:c++17", "/O2", "/EHsc", "/MD",
           "/I" + str(engine), Path(__file__).with_suffix(".cpp"), engine / "engine/sound/vag_decoder.cpp",
           lib / "sample_voice.cpp", lib / "volume_ramp.cpp", lib / "music_asset.cpp", "/Fe:voices.exe"]
    subprocess.run(cmd, cwd=folder, env=dict(os.environ, TMP=str(folder), TEMP=str(folder)), check=True)
    request = bytearray()
    for (kind, key), r in sorted(clips.items()):
        raw = r.pop("raw")
        r.update(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
        request += struct.pack("<5I", kind, key, r["pitch"], len(raw), r["samples"])
        request += raw
    result = subprocess.run([exe], cwd=folder, input=request, stdout=subprocess.PIPE, check=True, timeout=120)
    for row in result.stdout.splitlines():
        kind, key, frames, active = map(int, row.split())
        r = clips[kind, key]
        require(frames == (r["samples"]*4096 + r["pitch"]-1) // r["pitch"], (kind, key))
        r.update(frames=frames, nonzero=active)
    require(all("frames" in r for r in clips.values()), "saída truncada")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--iso", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        parser.error("Use um caminho novo para o relatório JSON")
    args.out.parent.mkdir(exist_ok=True, parents=True)
    disc = Disc(args.iso)
    try:
        clips = resources(disc) | streams(disc)
    finally:
        disc.close()
    with tempfile.TemporaryDirectory(dir=args.out.resolve().parent) as directory:
        native(clips, Path(directory))
    summary = dict(entries=dict(Counter(k for k,i in clips)), samples=sum(r["frames"] for r in clips.values()),
                   silent=[list(key) for key,r in clips.items() if not r["nonzero"]],
                   short_voices=sum(len(r["levels"]) for (k,i),r in clips.items() if k==7))
    with args.out.open("x", encoding="utf8") as f:
        json.dump(dict(summary=summary, clips=[dict(kind=k, id=i, **r) for (k,i),r in sorted(clips.items())]), f, indent=2)
    print(summary)


if __name__ == "__main__":
    main()
