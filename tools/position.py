"""Inspeção offline de SLUS_209.09. Aceita eeMemory.bin (32 MiB) ou um .p2s.

Exemplos
    python tools/position.py game/Titulo.p2s
    python tools/position.py caminho/eeMemory.bin

O título já carrega um ator na praia. Uma posição válida não prova que os
controles estejam ativos. Compare o modo e o deslocamento em duas capturas.
"""
import argparse
import ctypes
import json
import math
from pathlib import Path
import struct
import zipfile
import zlib

SIZE = 32 * 1024 * 1024


def load(path):
    """Nenhum arquivo do ZIP é extraído no disco."""
    if path.stat().st_size == SIZE and path.suffix.lower() != ".p2s":
        return path.read_bytes()
    if not zipfile.is_zipfile(path):
        raise ValueError("Esperado eeMemory.bin com 32 MiB ou um estado PCSX2.")
    with zipfile.ZipFile(path) as archive:
        info = archive.getinfo("eeMemory.bin")
        if info.file_size != SIZE or info.compress_size > SIZE * 2 or info.flag_bits & 1:
            raise ValueError("Entrada eeMemory.bin incompatível.")
        if info.compress_type != 93 or hasattr(zipfile, "ZIP_ZSTANDARD"):
            return archive.read(info)
        # Python 3.11 não lê ZIP Zstandard. Use somente a DLL do projeto.
        with path.open("rb") as source:
            source.seek(info.header_offset)
            header = source.read(30)
            if len(header) != 30 or header[:4] != b"PK\x03\x04":
                raise ValueError("Cabeçalho ZIP inválido.")
            source.seek(sum(struct.unpack_from("<HH", header, 26)), 1)
            data = source.read(info.compress_size)
        if len(data) != info.compress_size:
            raise ValueError("Estado truncado.")
        dll = Path(__file__).resolve().parents[1] / "runtime/zstd.dll"
        fn = ctypes.CDLL(str(dll)).ZSTD_decompress
        fn.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t]
        fn.restype = ctypes.c_size_t
        out = ctypes.create_string_buffer(SIZE)
        if fn(out, SIZE, data, len(data)) != SIZE or zlib.crc32(out) != info.CRC:
            raise ValueError("Falha na descompressão ou no CRC de eeMemory.bin.")
        return out.raw


def analyze(mem):
    if len(mem) != SIZE:
        raise ValueError("O tamanho da RAM EE deve ser 32 MiB.")
    if (mem[0x306600:0x30660C] != b"SLUS_209.09\0"
            or mem[0x118310:0x11831C] != bytes.fromhex("f0ffbd273100023ca8a5428c")):
        raise ValueError("A RAM não corresponde ao layout de SLUS_209.09.")

    def word(addr):
        return struct.unpack_from("<I", mem, addr)[0]

    def ptr(slot, size):
        if slot is None:
            return None
        address = word(slot)
        if address and not (address & 3) and address <= SIZE - size:
            return address
        return None

    def link(base, offset, size):
        return ptr(base + offset, size) if base else None

    def location(base):
        if not base:
            return None
        vector = struct.unpack_from("<4f", mem, base)
        return list(vector[:3]) if all(map(math.isfinite, vector)) else None

    def level(base, offset):
        if not base:
            return None
        size = word(base + offset + 4)
        if not 8 <= size <= 240:
            return None
        address = ptr(base + offset, size)
        if not address:
            return None
        name = mem[address:address+size]
        if name.isascii() and name.lower().startswith(b"levels\\") and name.decode().isprintable():
            return name.decode()
        return None

    # sub_177A90 atribui o handle, o contexto e o registro de HP em conjunto.
    handle = ptr(0x30A5A8, 8)
    actor = ptr(handle, 0xB4)
    context = ptr(0x30957C, 0xE0)
    stats = ptr(0x309580, 0x18)
    pose = link(actor, 8, 0x68)
    global_state = ptr(0x30950C, 8)
    # sub_117070 isola os bits 44..49 do estado global.
    mode = (word(global_state + 4) >> 12) & 63 if global_state else None
    # sub_117268 copia +0x30 para +0x40 quando o bit 2 está marcado.
    pose_flags = word(pose + 0x60) if pose else None
    offset = 0x30 if pose_flags is not None and pose_flags & 4 else 0x40
    pos = pose + offset if pose else None
    xyz = location(pos)
    # Duas strings do objeto da área. Inferência a partir do estado do título.
    area = link(actor, 0xA0, 0x144)
    names = [level(area, o) for o in (0x12C, 0x138)]
    checks = {
        "actor_backlink": bool(actor and word(actor + 0xB0) == handle),
        "context_actor": bool(context and actor and word(context) == actor),
        "context_stats": bool(context and stats and word(context + 0x10) == stats),
        "level_strings_agree": bool(names[0] and names[0] == names[1]),
    }
    return {
        "game": "SLUS_209.09",
        "mode": mode,
        "same_mode_as_title": mode == 7 if mode is not None else None,
        "hp": (word(stats + 0x14) >> 6) & 255 if stats else None,
        "invincibility_bit": bool(word(stats + 0x10) & 0x400) if stats else None,
        "level_hint": names[0] or names[1],
        "xyz": xyz,
        "position_valid": bool(xyz and checks["actor_backlink"] and checks["context_actor"]),
        "pose_flags": pose_flags,
        "entity_flags": word(actor + 4) if actor else None,
        "addresses": {k: f"0x{v:08X}" if v else None for k, v in {
            "handle": handle, "actor": actor, "pose": pose, "xyz": pos,
            "context": context, "stats": stats, "global": global_state,
        }.items()},
        "checks": checks,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path, help="eeMemory.bin ou estado .p2s")
    args = parser.parse_args()
    try:
        print(json.dumps(analyze(load(args.file)), allow_nan=False, indent=2))
    except (OSError, KeyError, ValueError, zipfile.BadZipFile, NotImplementedError,
            zlib.error, struct.error, AttributeError, RuntimeError) as exc:
        print(json.dumps({"error": str(exc)}))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
