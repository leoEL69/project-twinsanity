"""Recria o inventário dos módulos locais e resolve ligações por biblioteca e ordinal."""
from pathlib import Path
from hashlib import sha256
from io import BytesIO
from struct import unpack_from
import csv
import re

from elftools.elf.elffile import ELFFile

BASE = Path(__file__).resolve().parents[1]
SYS = BASE / "original" / "CRASH6" / "SYS"
OUT = BASE / "analysis" / "iop"
ROM = OUT / "rom"


def cstr(data):
    return data.split(b"\x00", 1)[0].decode("ascii")


def dump(name, fields, records):
    with (OUT / name).open("w", newline="", encoding="utf-8") as file:
        w = csv.writer(file, delimiter="\t", lineterminator="\n")
        w.writerow(fields.split())
        w.writerows(records)


def extract_image():
    image = (SYS / "IOPRP300.IMG").read_bytes()
    size = unpack_from("<I", image, 28)[0]
    if image[:5] != b"RESET" or image[16:22] != b"ROMDIR" or not 0 < size <= len(image):
        raise ValueError("ROMDIR desconhecido")
    offset = 0
    records, files = [], []
    for i in range(0, size, 16):
        raw, ext, length = unpack_from("<10sHI", image, i)
        name = cstr(raw)
        if not name:
            break
        if not re.fullmatch("[A-Z0-9_]+", name) or offset + length > len(image):
            raise ValueError(f"ROMDIR inválido em {i:#x}")
        data = image[offset:offset + length]
        records.append((name, offset, length, ext, sha256(data).hexdigest()))
        if data.startswith(b"\x7fELF"):
            path = ROM / f"{name}.IRX"
            if not path.exists() or path.read_bytes() != data:
                path.write_bytes(data)
            files.append(path)
        offset = (offset + length + 15) & ~15
    dump("romdir.tsv", "nome posicao bytes extinfo_bytes sha256", records)
    return files


def libraries(code, pointers):
    for i in range(0, len(code)-20, 4):
        magic, _, version, raw = unpack_from("<III8s", code, i)
        if magic not in (0x41E00000, 0x41C00000):
            continue
        name = cstr(raw)
        if not re.fullmatch("[a-zA-Z0-9_]+", name):
            continue
        pos = i + 20
        if magic == 0x41E00000:
            while pos + 8 <= len(code):
                jr, index = unpack_from("<II", code, pos)
                if jr != 0x03E00008 or index >> 16 != 0x2400:
                    break
                yield "import", name, version, index & 0xffff, pos
                pos += 8
        else:
            # Um destino 0 ainda aponta para código se há uma relocação R_MIPS_32.
            while pos in pointers:
                addr = unpack_from("<I", code, pos)[0]
                yield "export", name, version, (pos-i-20)//4, addr
                pos += 4


def main():
    ROM.mkdir(exist_ok=True, parents=True)
    records, imports, exports = [], [], {}
    for path in [*sorted(SYS.glob("*.IRX")), *extract_image()]:
        raw = path.read_bytes()
        elf = ELFFile(BytesIO(raw))
        info = elf.get_section_by_name(".iopmod").data()
        _, entry, gp, text, data, bss, version = unpack_from("<6IH", info)
        code = elf.get_section_by_name(".text").data()
        if len(code) != text or elf.header["e_entry"] != entry:
            raise ValueError(path)
        records.append((path.relative_to(BASE).as_posix(), cstr(info[26:]), f"{version:#06x}",
                        f"{entry:#x}", f"{gp:#x}", text, data, bss, sha256(raw).hexdigest()))
        pointers = {r["r_offset"] for r in elf.get_section_by_name(".rel.text").iter_relocations()
                    if r["r_info_type"] == 2}
        for kind, lib, ver, index, addr in libraries(code, pointers):
            if kind == "export":
                exports.setdefault((lib, index), []).append((path.stem, f"{ver:#06x}", f"{addr:#x}"))
            else:
                imports.append((path.stem, f"{addr:#x}", lib, f"{ver:#06x}", index))
    dump("modules.tsv", "arquivo nome versao entrada gp texto dados bss sha256", records)
    dump("exports.tsv", "biblioteca ordinal modulo versao destino",
         ((lib, idx, *v) for (lib, idx), rows in sorted(exports.items()) for v in rows))
    links = []
    for row in imports:
        matches = exports.get((row[2], row[4]), [("", "", "")])
        links.append((*row, *("|".join(vals) for vals in zip(*matches))))
    dump("imports.tsv", "modulo stub biblioteca versao ordinal candidato versao_candidato destino", links)
    print(f"{len(records)} módulos, {sum(map(len, exports.values()))} exportações, {len(links)} importações, "
          f"{sum(bool(row[-1]) for row in links)} com candidato")


if __name__ == "__main__":
    main()
