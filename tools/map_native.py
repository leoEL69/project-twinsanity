"""Confere a cadeia de referências USA -> PAL -> tabela WASM -> fonte Rust."""
from collections import Counter, defaultdict
from pathlib import Path
from io import BytesIO
from hashlib import sha256
from struct import unpack_from
import argparse
import re
import json
import csv
from elftools.elf.elffile import ELFFile


def require(condition, info):
    if not condition:
        raise ValueError(info)


class Reader(BytesIO):
    def u32(self):
        value = 0
        for shift in range(0,35,7):
            c = self.read(1)[0]
            value |= (c & 127) << shift
            if c < 128:
                return value
        raise ValueError("LEB128 inválido")

    def chunk(self):
        return self.read(self.u32())

    def const(self):
        require(self.read(1) == b'A', "esperado i32.const")
        n = self.u32()
        require(self.read(1) == b'\x0b', "esperado end")
        return n


def parse_wasm(raw):
    """Lê os formatos usados neste build e recusa extensões inesperadas."""
    f = Reader(raw)
    require(f.read(8) == b'\0asm\1\0\0\0', "esperado WebAssembly v1")
    sections, names = {}, {}
    while tag := f.read(1):
        sec = Reader(f.chunk())
        if tag[0]:
            sections[tag[0]] = sec
        elif sec.chunk() == b"name":
            while sub := sec.read(1):
                block = Reader(sec.chunk())
                if sub == b'\x01':
                    for _ in range(block.u32()):
                        idx = block.u32()
                        names[idx] = block.chunk().decode()
    imp, gl, ex, el, ds = (sections[i] for i in (2,6,7,9,11))
    imported = 0
    for _ in range(imp.u32()):
        imp.chunk()
        imp.chunk()
        kind = imp.u32()
        if kind == 0:
            imp.u32()
            imported += 1
        elif kind == 2:
            require(imp.u32() == 1, "memória sem limite")
            imp.u32()
            imp.u32()
        else:
            raise ValueError("importação desconhecida")
    globals_ = []
    for _ in range(gl.u32()):
        require(gl.read(2) in (b'\x7f\0',b'\x7f\1'), "global não inteiro")
        globals_.append(gl.const())
    exports = {}
    for _ in range(ex.u32()):
        n, kind, idx = ex.chunk().decode(), ex.u32(), ex.u32()
        if kind == 3:
            exports[n] = globals_[idx]
    slots, chunks = {}, {}
    for _ in range(el.u32()):
        require(el.u32() == 0, "segmento de elementos inesperado")
        start = el.const()
        for i in range(el.u32()):
            slots[start+i] = el.u32()
    for _ in range(ds.u32()):
        require(ds.u32() == 0, "segmento de dados inesperado")
        start = ds.const()
        chunks[start] = ds.chunk()

    def value(addr):
        for base, data in chunks.items():
            if base <= addr and addr + 4 <= base + len(data):
                return unpack_from("<I",data,addr-base)[0]
        raise ValueError(f"endereço sem dados {addr:#x}")

    count = value(exports["te_retail_function_count"])
    entries = {}
    for i in range(count):
        addr = exports["te_retail_functions"] + 8*i
        pal, slot = value(addr), value(addr + 4)
        idx = slots[slot]
        entries[pal] = (slot, idx, names[idx])
    require(count == len(entries), "endereços PAL duplicados")
    return entries, imported, sections[3].u32()

ROOT = Path(__file__).resolve().parents[1]
NATIVE = ROOT/"native"
BUILD = NATIVE/"build-pc"
RUST = BUILD/"rsgen"
EE = ROOT/"analysis"/"ee"
OUTPUT = ROOT/"analysis"/"native-map"
ELF = ROOT/"original"/"SLUS_209.09"
REGION = NATIVE/"launcher"/"discs"/"region_map_SLUS-20909.json"
WASM = BUILD/"wasm"/"game.wasm"


def read_table(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def write_table(directory, name, rows):
    with (directory/name).open("w",encoding="utf-8",newline="") as f:
        writer = csv.DictWriter(f,fieldnames=list(rows[0]),delimiter="\t",lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def hx(n):
    return f"{n:08X}"


def file_hash(path):
    return sha256(path.read_bytes()).hexdigest()


def cpp_markers():
    """Registra apenas macros textuais exatas. Uma declaração não garante um corpo."""
    marks = defaultdict(list)
    for directory in ("include", "src"):
        for path in sorted((NATIVE/"game"/directory).rglob("*")):
            if path.suffix not in (".h",".hpp",".cpp",".c",".cc"):
                continue
            text = path.read_text(encoding="utf8")
            text = re.sub(r"/\*.*?\*/",lambda m:"\n"*m[0].count("\n"),text,flags=re.S)
            for ln, line in enumerate(text.splitlines(),1):
                line = line.partition("//")[0]
                for token in re.findall(r"\bRETAIL(?:_N32)?\((\w+)\)",line):
                    marks[token].append(f"{path.relative_to(ROOT).as_posix()}:{ln}")
    return marks


def evidence(region, code, ee=EE):
    """Confere os ponteiros físicos antes da tradução. Usa a ordem do carregador."""
    raw = ELF.read_bytes()
    elf = ELFFile(BytesIO(raw))
    require(region["serial"] == "SLUS-20909" and region["schema"] == 2, "edição incompatível")
    require(sha256(raw).hexdigest() == region["elf"]["sha256"] ==
            json.loads((ee/"meta.json").read_text(encoding="utf-8-sig"))["sha256"], "ELF, IDA e mapa não correspondem")
    require(elf.header.e_entry == int(region["elf"]["entry"],16), "entrada ELF divergente")
    load, = (s for s in elf.iter_segments() if s["p_type"] == "PT_LOAD")
    base, data = load["p_vaddr"], load.data()
    src = {}
    for seg in region["segments"]:
        pal, us = (int(seg[k],16) for k in ("pal","other"))
        for k in range(seg["bytes"]):
            src[pal+k] = us+k
    exception = {int(a,16) for a,v in region["fills"]}
    exception.update(int(r[0],16) for r in region["code_pointers_to_another_function"])
    exception.update(int(r[0],16) for r in region["code_without_pal_function"])
    hits = defaultdict(list)
    for pointer in region["pointers"]:
        p = int(pointer,16)
        if p in exception or p not in src:
            continue
        source = src[p]
        if not all(src.get(p+n) == source+n for n in range(4)):
            continue
        require(base <= source <= base+len(data)-4,"ponteiro fora do PT_LOAD")
        usa = unpack_from("<I",data,source-base)[0]
        if usa in code:
            hits[usa].append((source,source-base+load["p_offset"],p))
    return hits


def rust_index(imported, count):
    symbols = json.loads((RUST/"symbols.json").read_text())
    funcs = read_table(RUST/"functions.tsv")
    index = {int(row["wasm_index"]):row for row in funcs}
    require(len(funcs)==count and set(index)==set(range(imported,imported+count)), "rsgen parcial ou desatualizado")
    files = {}
    for i,r in index.items():
        require(symbols[str(i)] == r["symbol"], "símbolo diferente do índice de ABI")
        if r["file"] not in files:
            files[r["file"]] = (RUST / r["file"]).read_text(encoding="utf8").splitlines()
        lines = files[r["file"]]
        first = int(r["line"])-1
        pattern = "fn "+r["symbol"]+"("
        if any(pattern in lines[j] for j in (first,first+1) if 0<=j<len(lines)):
            r["def_line"] = first+1 if pattern in lines[first] else first+2
        else:
            raise ValueError(f"função divergente em {r['file']} linha {first+1}")
    return index


def checked_ida(ee=EE):
    rows = read_table(ee/"functions.tsv")
    meta = json.loads((ee/"meta.json").read_text(encoding="utf-8-sig"))
    require(len(rows) == len({r["address"] for r in rows}) == meta["functions"]
            and sum(r["result"] == "pseudo" for r in rows) == meta.get("pseudocode"),
            "exportação do IDA incompleta ou divergente")
    cache = {}
    for row in rows:
        if row["file"] not in cache:
            cache[row["file"]] = (ee/"pseudo"/row["file"]).read_text(encoding="utf8").splitlines()
        line = cache[row["file"]][int(row["line"])-1]
        require(line.startswith("// "+row["address"]+" "), "índice IDA divergente")
    return {int(row["address"],16):row for row in rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ee-dir", type=Path, default=EE, help="Exportação IDA com meta.json, functions.tsv e pseudo/")
    parser.add_argument("--out-dir", type=Path, default=OUTPUT, help="Pasta para as tabelas TSV e o resumo")
    args = parser.parse_args()
    ee, output = args.ee_dir.resolve(), args.out_dir.resolve()
    ee_prefix = ee.relative_to(ROOT).as_posix() if ee.is_relative_to(ROOT) else ee.as_posix()
    manifest = REGION.read_text(encoding="utf8").strip()
    require(manifest in (BUILD/"gen"/"disc"/"retail_lists.cpp").read_text(encoding="utf8"),
            "a compilação não contém o mapa esperado")
    region = json.loads(manifest)
    code = {int(a,16):int(b,16) for a,b in region["code"]}
    require(len(set(code.values())) == len(code) == len(region["code"]), "relação regional ambígua")
    hits = evidence(region,code,ee)
    ida = checked_ida(ee)
    compiled, imported, defined = parse_wasm(WASM.read_bytes())
    names = {int(a,16):v for a,v in json.loads((BUILD/"wasm"/"retail_table.json").read_text())["entries"].items()}
    require(set(compiled)==set(names),"tabela de símbolos PAL divergente")
    marks = cpp_markers()
    index_hash = file_hash(RUST/"functions.tsv")
    rust = rust_index(imported,defined)
    pal_rows = {}
    for pal,(slot,idx,linked) in sorted(compiled.items()):
        label = names[pal]
        require(linked in (label,label+"_n32"), f"alvo divergente em {pal:#x}")
        r = rust[idx]
        # wasm2c escapa caracteres como 0x5F e desambigua o símbolo exportado entry.
        require(r["symbol"].startswith("w2c_game_"), "prefixo Rust inesperado")
        decoded = re.sub(r"0x([0-9A-F]{2})", lambda m: chr(int(m[1],16)),
                         r["symbol"].removeprefix("w2c_game_"))
        require(decoded == linked or (linked,decoded) == ("entry","entry_0"),
                f"símbolo Rust divergente em {pal:#x}")
        cpp = marks.get(label,[]) or marks.get(label.removesuffix("_n32"),[])
        pal_rows[pal] = dict(pal_addr=hx(pal), retail_name=label, wasm_table_slot=slot, wasm_index=idx,
                             wasm_name=linked, rust_symbol=r["symbol"], rust_path="native/build-pc/rsgen/"+r["file"],
                             rust_line=r["def_line"], cpp_retail_markers="|".join(cpp))
    verified, witnesses = [], []
    status = Counter()
    for us, pal in sorted(code.items()):
        flags = (us in ida,pal in compiled,us in hits)
        status[flags] += 1
        if not all(flags):
            continue
        r = ida[us]
        verified.append(dict(usa_addr=hx(us), ida_name=r["name"], ida_bytes=int(r["size"]),
                             pseudo_path=ee_prefix+"/pseudo/"+r["file"], pseudo_line=int(r["line"]),
                             references=len(hits[us]), **pal_rows[pal]))
        for source,offset,ptr in hits[us]:
            witnesses.append(dict(usa_addr=hx(us),pal_addr=hx(pal),usa_pointer_addr=hx(source),
                                  usa_elf_file_offset=hx(offset),pal_pointer_addr=hx(ptr)))
    counts = [dict(ida_start=int(a),pal_registered=int(b),pointer_confirmed=int(c),pairs=n)
              for (a,b,c),n in sorted(status.items(),reverse=True)]
    require(index_hash==file_hash(RUST/"functions.tsv"),"índice alterado durante leitura")
    output.mkdir(exist_ok=True,parents=True)
    write_table(output,"usa.tsv",verified)
    write_table(output,"pointers.tsv",witnesses)
    write_table(output,"pal.tsv",list(pal_rows.values()))
    write_table(output,"counts.tsv",counts)
    summary = dict(usa_elf_sha256=file_hash(ELF),region_sha256=file_hash(REGION),wasm_sha256=file_hash(WASM),
                   rust_index_sha256=index_hash,functions_usa=len(ida),pal_registered=len(compiled),
                   rust_defined=defined,imports=imported,region_pairs=len(code),strict_matches=len(verified),
                   accepted_pointers=len(witnesses),unique_rust_targets=len({r["wasm_index"] for r in verified}),
                   with_cpp_markers=sum(bool(r["cpp_retail_markers"]) for r in verified))
    (output/"summary.json").write_text(json.dumps(summary,indent=2)+"\n",encoding="utf8")
    print(summary)
    print(counts)


if __name__ == "__main__":
    main()

