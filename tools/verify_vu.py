"""Reconstrói as palavras da listagem VU e confere o ELF com pyelftools."""
from pathlib import Path
import csv
import hashlib
import re
import struct
from elftools.elf.elffile import ELFFile

ROOT = Path(__file__).resolve().parents[1]
VU = ROOT / "analysis" / "vu"
ELF = ROOT / "original" / "SLUS_209.09"
XY = "xyzw"


def rows(name):
    with (VU / name).open(encoding="utf8") as fp:
        return list(csv.DictReader(fp, delimiter="\t"))


def fields(text):
    name, _, rest = text.partition(" ")
    op, _, lanes = name.partition(".")
    mask = sum(1 << (24-XY.index(c)) for c in lanes if c != "-")
    return op, mask, rest.split(", ")


def reg(name):
    return int(re.search(r"v[if](\d+)", name)[1])


def upper(text):
    if text == "ZERO":
        return 0
    if text == "NOP":
        return 0x2ff
    op, w, args = fields(text)
    simple = "MULq MAXi MULi MINIi ADDq MADDq ADDi MADDi SUBq MSUBq SUBi MSUBi ADD MADD MUL MAX SUB MSUB OPMSUB MINI".split()
    special = "MULAq ABS MULAi CLIPw ADDAq MADDAq ADDAi MADDAi SUBAq MSUBAq SUBAi MSUBAi ADDA MADDA MULA - SUBA MSUBA OPMULA".split()
    convert = "ITOF0 ITOF4 ITOF12 ITOF15 FTOI0 FTOI4 FTOI12 FTOI15".split()
    if op in convert or op == "ABS":
        selector = 29 if op == "ABS" else convert.index(op)+16
        w |= reg(args[0]) << 16 | reg(args[1]) << 11
    else:
        if op == "CLIPw":
            args.insert(0, "ACC")
        w |= reg(args[1]) << 11
        if args[2] not in ("I", "Q"):
            w |= reg(args[2]) << 16
        if args[0] != "ACC":
            w |= reg(args[0]) << 6
            if op in simple:
                return w | (28+simple.index(op))
            return w | ("ADD SUB MADD MSUB MAX MINI MUL".split().index(op[:-1]) << 2) | XY.index(op[-1])
        if op in special:
            selector = special.index(op)+28
        else:
            selector = "ADDA SUBA MADDA MSUBA - - MULA".split().index(op[:-1])*4 + XY.index(op[-1])
    return w | 60 | (selector//4 << 6) | (selector % 4)


def lower(text):
    if text == "ZERO":
        return 0
    if text == "NOP":
        return 0x8000033c
    op, w, a = fields(text)
    if op == "LOI":
        return int(a[0],16)
    if op in ("LQ", "SQ", "ILW", "ISW"):
        w |= {"LQ":0, "SQ":1, "ILW":4, "ISW":5}[op] << 25
        t, s = reg(a[0]), reg(a[1])
        if op == "SQ":
            s, t = t, s
        return w | t << 16 | s << 11 | (int(a[1].split("(")[0]) & 2047)
    if op in ("IADDIU", "ISUBIU"):
        n = int(a[2])
        return (8 + (op == "ISUBIU")) << 25 | reg(a[0]) << 16 | reg(a[1]) << 11 | (n & 2047) | (n >> 11) << 21
    if op == "FCAND":
        return 0x24000000 | int(a[1],16)
    if op == "FCGET":
        return 0x38000000 | reg(a[0]) << 16
    if op == "FSAND":
        n = int(a[1],16)
        return 0x2c000000 | reg(a[0]) << 16 | (n & 2047) | (n >> 11) << 21
    if op == "FMAND":
        return 0x34000000 | reg(a[0]) << 16 | reg(a[1]) << 11
    if op in ("B", "BAL", "JR", "JALR", "IBEQ", "IBNE", "IBGTZ"):
        w = {"B":32,"BAL":33,"JR":36,"JALR":37,"IBEQ":40,"IBNE":41,"IBGTZ":45}[op] << 25
        if op not in ("JR", "JALR"):
            w |= int(a.pop()) & 2047
        if op in ("BAL", "JALR", "IBEQ", "IBNE"):
            w |= reg(a.pop(0)) << 16
        return w | (reg(a[0]) << 11 if a else 0)
    w |= 1 << 31
    if op in ("IADD", "ISUB", "IAND", "IOR"):
        return w | {"IADD":48, "ISUB":49, "IAND":52, "IOR":53}[op] | reg(a[0]) << 6 | reg(a[1]) << 11 | reg(a[2]) << 16
    if op == "IADDI":
        return w | 50 | reg(a[0]) << 16 | reg(a[1]) << 11 | (int(a[2]) & 31) << 6
    opcodes = {"MOVE":0x33c,"MR32":0x33d,"LQI":0x37c,"SQI":0x37d,"DIV":0x3bc,
               "SQRT":0x3bd,"RSQRT":0x3be,"WAITQ":0x3bf,"MTIR":0x3fc,"MFIR":0x3fd,
               "RGET":0x43d,"RINIT":0x43e,"XTOP":0x6bc,"XGKICK":0x6fc}
    w |= opcodes[op]
    if op in ("MOVE","MR32","LQI","MFIR","MTIR"):
        w |= reg(a[0]) << 16 | reg(a[1]) << 11
        if op == "MTIR":
            w |= XY.index(a[1][-1]) << 21
    elif op == "SQI":
        w |= reg(a[0]) << 11 | reg(a[1]) << 16
    elif op in ("RGET", "XTOP"):
        w |= reg(a[0]) << 16
    elif op == "XGKICK":
        w |= reg(a[0]) << 11
    elif op == "RINIT":
        w |= reg(a[1]) << 11 | XY.index(a[1][-1]) << 21
    elif op in ("DIV", "RSQRT", "SQRT"):
        w |= reg(a[-1]) << 16 | XY.index(a[-1][-1]) << 23
        if op != "SQRT":
            w |= reg(a[1]) << 11 | XY.index(a[1][-1]) << 21
    return w


def cross_references(regions):
    """Registra evidências textuais da associação entre ponteiros e tamanhos."""
    funcs = {}
    for file in sorted((ROOT / "analysis" / "ee" / "pseudo").glob("*.c")):
        text = file.read_text(encoding="utf8")
        for m in re.finditer(r"^// ([A-F0-9]{8})  .*?\n(.*?)(?=\n// [A-F0-9]{8}  |\Z)", text, re.M | re.S):
            refs = set(re.findall(r"\b(?:dword|word|unk)_([0-9A-F]{6})\b", m[2]))
            funcs[m[1]] = refs
    with (VU/"xrefs.tsv").open("w",encoding="utf8",newline="") as fh:
        writer = csv.writer(fh,delimiter="\t",lineterminator="\n")
        writer.writerow(["region","ee_pointer","size_pointer","functions_with_both"])
        found = 0
        for row in regions:
            if not row["region"].startswith("raw"):
                continue
            a = row["ee_addr"][-6:]
            b = row["origin"].split("@")[-1][-6:]
            addresses = [k for k, refs in funcs.items() if a in refs and b in refs]
            writer.writerow([row["region"], a, b, ",".join(addresses)])
            found += bool(addresses)
        print("EE references", found, "/ 35")


def main():
    digest = hashlib.sha256(ELF.read_bytes()).hexdigest()
    assert digest == "8d114879fb704d328394771aec6276136bdb4ecf4c5f8de06139b7b42974038f"
    with ELF.open("rb") as f:
        elf = ELFFile(f)
        v = elf.get_section_by_name(".vutext")
        blob, start = v.data(), v["sh_addr"]
        tab = elf.get_section_by_name(".DVP.ovlytab").data()
    regions = rows("programs.tsv")
    code = rows("pairs.tsv")
    ctl = rows("framing.tsv")
    words = {}
    for row in code:
        addr = int(row["ee_addr"], 16)
        assert addr not in words
        lo = lower(row["lower"])
        hi = upper(row["upper"]) | sum(1 << (31-"IEMDT".index(c)) for c in row["flags"])
        assert lo == int(row["lo"], 16) and hi == int(row["hi"],16), (row, hex(lo), hex(hi))
        if row["relative_target_slot"]:
            target = int(row["slot"]) + 1 + int(row["lower"].split()[-1])
            assert target == int(row["relative_target_slot"])
        words[addr] = struct.pack("<II", lo, hi)
    for row in ctl:
        addr = int(row["ee_addr"],16)
        assert addr not in words
        words[addr] = struct.pack("<II", int(row["lo"],16), int(row["hi"],16))
    assert sorted(words) == list(range(start, start+len(blob), 8))
    assert b"".join(words[k] for k in sorted(words)) == blob
    for i, (_, addr, target) in enumerate(struct.iter_unpack("<III",tab)):
        region = regions[35+i]
        assert int(region["ee_addr"],16) == addr and 8*int(region["first_slot"]) == target
        mpg = struct.unpack_from("<I",blob,addr-start-4)[0]
        assert mpg >> 24 == 74 and int(region["pairs"]) == ((mpg >> 16) & 255 or 256)
    print("Round-trip", len(blob), "bytes,", len(code), "pairs,", len(ctl), "control records")
    print("XGKICK",sum(int(r["xgkick"]) for r in regions),
          "branches",sum(int(r["relative_branches"]) for r in regions),
          "E",sum(int(r["end_flags"]) for r in regions))
    cross_references(regions)


if __name__ == "__main__":
    main()

