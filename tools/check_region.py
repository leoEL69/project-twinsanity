"""Compara a ISO NTSC-U com o mapa e os construtores nativos. Somente leitura."""
import argparse
import collections
import hashlib
import json
from pathlib import Path
import re
import struct
import sys

ROOT = Path(__file__).resolve().parents[1]
NATIVE = ROOT / "native"
DISCS = NATIVE / "launcher/discs"
sys.path.insert(0, str(NATIVE / "tools/discs"))
import elf_region_map as region
import manifest

ELF_SHA = "8d114879fb704d328394771aec6276136bdb4ecf4c5f8de06139b7b42974038f"
MAP_SHA = "b8b2622389d92a04098c9a596affc8cb7a8f5498e61bf19e50265d4f5b867af1"
EXPECTED_SHA = "1449557d9bab717b890286f4837767700acfd9bd3c444ea9c19fe2c7266473e4"


def check(ok, reason):
    if not ok:
        raise SystemExit("check_region: " + reason)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def file_data(path):
    disc = manifest.Image(str(path))
    try:
        files, cnf, name, _ = manifest.describe(disc, str(path))
        check((name, cnf.get("VER"), cnf.get("VMODE")) == ("SLUS_209.09", "2.00", "NTSC"),
              "SYSTEM.CNF não corresponde à revisão americana")
        data = read_json(DISCS / "ntsc_u.json")["image"]
        check(disc.image_hashes() == (data["bytes"], data["crc32"], data["sha1"]),
              "o tamanho, CRC-32 ou SHA-1 do disco diverge do manifesto")
        movies = {}
        raw = b""
        for filename, sector, size in files:
            if filename == name:
                raw = disc.read(sector * manifest.SECTOR, size)
            if filename.endswith(".PSS"):
                header = disc.read(sector * manifest.SECTOR, min(size, 65536))
                i = header.find(b"\x00\x00\x01\xb3")
                check(0 <= i <= len(header) - 8, "sequência MPEG ausente em " + filename)
                bits = int.from_bytes(header[i + 4:i + 8], "big")
                movies[filename] = (bits >> 20, bits >> 8 & 4095, bits >> 4 & 15, bits & 15)
        check(hashlib.sha256(raw).hexdigest() == ELF_SHA, "SHA-256 de SLUS_209.09")
        return raw, movies, data["sha1"]
    finally:
        disc.f.close()


def mapped_address(doc, pal):
    for row in doc["segments"]:
        delta = pal - int(row["pal"], 16)
        if 0 <= delta < row["bytes"]:
            return int(row["other"], 16) + delta
    raise SystemExit(f"check_region: endereço sem segmento {pal:#x}")


def audit_image(doc, us, raw, movies):
    image, stats = region.apply_map(doc, us)
    check(hashlib.sha256(image).hexdigest() == MAP_SHA, "dados do mapa de origem")
    start = int(doc["image"]["pal_start"], 16)

    def read(a, n):
        return image[a - start:a - start + n]

    def string(a):
        return read(a, 64).split(b"\0", 1)[0].decode("ascii")

    check(read(0x2D9D90, 53568) == us.read(0x2D9A10, 53568), ".vutext")
    check(struct.unpack("<III", read(0x309AE4, 12)) == (512, 448, 0), "largura, altura ou PAL")
    language = struct.unpack("<5I", read(0x2E6F00, 20))
    check(string(language[0]) == "American" and not any(language[1:]), "bancos do disco")
    check([string(x) for x in (0x2F4840, 0x306240, 0x30A350)] ==
          ["BASLUS-20909", "SLUS-20909", "BA"], "constantes do cartão")
    remaining = dict(movies)
    formats = collections.Counter()
    for i in range(20):
        pointer, bits = struct.unpack("<II", read(0x2E70F8 + i * 8, 8))
        name = string(pointer).replace("\\", "/").upper() + ".PSS"
        width, height = bits >> 4 & 4095, bits >> 16 & 4095
        # MPEG-2 DAR 2/3 = 4:3/16:9. Rate 5 = 30 fps.
        check(remaining.pop(name, None) == (width, height, 2 + (bits & 1), 5), name)
        check(bits >> 1 & 7 == 1, "trilhas declaradas em " + name)
        formats[f"{width}x{height}"] += 1
    check(set(remaining) == {"FMV/SPYRO.PSS", "FMV/H04_A.PSS"}, "PSS fora da tabela")

    # Modelo independente do pós-processamento de te::region::LoadImage.
    # O hash completo esperado veio do ensaio C++ isolado com o carregador real.
    off = 0x3069B0 - start
    src = raw[0x207600:0x20760C]
    check(src == us.read(0x306600, 12) == b"SLUS_209.09\0", "literal do disco")
    check(read(0x3069B0, 12) == b"SLUS_209.68\0", "literal antes do ajuste")
    corrected = bytearray(image)
    corrected[off:off + 12] = src
    delta = [hex(start + i) for i, (a, b) in enumerate(zip(image, corrected)) if a != b]
    check(delta == ["0x3069b9", "0x3069ba"], "alcance do ajuste")
    check(hashlib.sha256(corrected).hexdigest() == EXPECTED_SHA, "imagem esperada")
    return {"map": dict(stats), "expected_changed_bytes": delta,
            "movie_formats": dict(formats), "outside_table": sorted(remaining)}


def vtable_store(us, pc, offset, delegated):
    """Rastreia constantes LUI/ADDIU até SW, incluindo o atraso do desvio.

    Percorre somente os caminhos de construção desta revisão. Omite chamadas
    auxiliares, entra no construtor delegado e para na primeira bifurcação.
    """
    regs = [None] * 32
    target = result = None
    after_call = False
    for _ in range(512):
        word = int.from_bytes(us.read(pc, 4), "little")
        op, rs, rt, rd = word >> 26, word >> 21 & 31, word >> 16 & 31, word >> 11 & 31
        signed = (word & 65535) - ((word & 32768) << 1)
        regs[0] = 0
        jump = None
        if op == 15:
            regs[rt] = (word & 65535) << 16
        elif op == 9:
            regs[rt] = None if regs[rs] is None else regs[rs] + signed
        elif op == 43 and signed == offset and regs[rt] and 0x2D9A10 <= regs[rt] < 0x30A480:
            result = regs[rt]  # A classe derivada pode substituir a tabela inicial.
        elif op in (2, 3):
            jump = (word & 0x3FFFFFF) << 2
            if op == 3:
                after_call = True
                if jump == 0x181560 or not delegated:
                    jump = pc + 8
                else:
                    delegated = False
        elif op == 4 and rs == rt:
            jump = pc + 4 + 4 * signed
        elif op in (1, 4, 5, 6, 7, 20, 21, 22, 23) or (op == 0 and (word & 63) in (8, 9)):
            jump = -1 if op == 0 else -2
        elif op == 0:
            regs[rd] = None
        elif op in (8, 10, 11, 12, 13, 14, 24, 25, 32, 33, 34, 35, 36, 37, 38, 39, 55):
            regs[rt] = None
        if target is not None:
            check(jump is None, "novo desvio em instrução de atraso")
            if target < 0:
                return result, target == -2
            pc = target
            if after_call:
                regs = [None] * 32
                after_call = False
        else:
            pc += 4
        target = jump
    raise SystemExit("check_region: construtor excedeu o limite de instruções")


def audit_builder(us, doc, kind, table, count, default, shift):
    # Esses endereços e limites vêm de 0x1017C8 e 0x106CE8 no ELF autenticado.
    entries = struct.unpack(f"<{count}I", us.read(table, 4 * count))
    accepted = {i - shift: pc for i, pc in enumerate(entries) if pc != default}
    game = NATIVE / "game"
    base = kind.lower() + "s"
    source = (game / f"src/game/{base}.cpp").read_text(encoding="utf-8")
    header = (game / f"include/game/{base}.h").read_text(encoding="utf-8")
    decls = (game / "symbol_addrs.txt").read_text(encoding="utf-8")
    addresses = dict(re.findall(r"(?m)^(\w+)\s*=\s*(0x[\da-fA-F]+);", decls))
    symbols = dict(re.findall(r"(g_\w+VTable)\[\]\s*RETAIL\((\w+)\)", header))
    builder = source.split("void* BuildScript" + kind + "(", 1)[1].split("\n}", 1)[0]
    parts = re.split(r"\bcase (\d+):", builder)
    native = {int(k): v for k, v in zip(parts[1::2], parts[2::2])}
    extra = sorted(native.keys() - accepted.keys())
    check(len(accepted) == (293 if shift else 348) and accepted.keys() <= native.keys(),
          kind + " IDs ausentes " + str(sorted(accepted.keys() - native.keys())))
    check(extra == ([177] if shift else []), kind + " IDs extras " + str(extra))
    targets, branches = set(), []
    for key, pc in accepted.items():
        block = native[key]
        constructor = re.search(r"(\w+::Construct)\(", block)
        if constructor:
            block = source.split(constructor[0], 1)[1].split("\n}", 1)[0]
        names = re.findall(r"\b(g_\w+VTable)\b", block)
        check(len(names) == 1 and names[0] in symbols, f"{kind} {key} sem símbolo único")
        symbol = symbols[names[0]]
        addr = int(symbol[2:] if symbol.startswith("D_") else addresses[symbol], 16)
        expected = mapped_address(doc, addr)
        ptr, stopped = vtable_store(us, pc, 16 if shift else 8, bool(constructor))
        check(ptr == expected, f"{kind} {key} em {pc:#x}, tabela {ptr}, esperada {expected:#x}")
        targets.add(ptr)
        if stopped:
            branches.append(key)
    return {"matched": len(accepted), "vtables": len(targets), "native_only": extra,
            "stopped_at_branch": branches}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--iso", required=True, type=Path)
    args = parser.parse_args()
    doc = read_json(DISCS / "region_map_SLUS-20909.json")
    raw, movies, sha = file_data(args.iso)
    us = region.Elf(raw, "SLUS_209.09")
    result = {"iso_sha1": sha, "elf_sha256": ELF_SHA, **audit_image(doc, us, raw, movies)}
    result["commands"] = audit_builder(us, doc, "Command", 0x2EC1E0, 663, 0x106CC8, 0)
    result["conditions"] = audit_builder(us, doc, "Condition", 0x2ECC40, 646, 0x108DEC, 1)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
