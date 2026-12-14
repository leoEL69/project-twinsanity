"""Static Rust translation of the reviewed MIPS-I functions in 24 local IRX files."""
import argparse
from collections import Counter, defaultdict
import csv
from hashlib import sha256
from io import BytesIO
import json
import os
import random
from pathlib import Path
from struct import unpack_from
import subprocess
import tempfile

from elftools.elf.elffile import ELFFile
from iop_inventory import libraries

BASE = Path(__file__).resolve().parents[1]
SOURCE = BASE / "analysis/iop-reviewed"
OUT = BASE / "analysis/iop-rust"


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def read(path):
    with path.open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def write(path, entries):
    with (OUT / path).open("w", encoding="utf8", newline="") as f:
        w = csv.DictWriter(f, list(entries[0]), delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(entries)


def signed(n):
    return (n & 32767) - (n & 32768)


def location(p):
    return f"origin.wrapping_add({p:#x})"


def branch(n):
    return 1 <= n >> 26 <= 7 or n >> 26 == 0 and n & 63 in (8, 9)


def exception(n):
    return n >> 26 == 0 and n & 63 in (12, 13)


def absolute(n):
    return (n & 0x03ffffff) << 2


class Module:
    def __init__(self, row):
        self.name = Path(row["module"]).stem.lower()
        self.source = SOURCE / ("rom" if row["source"] == "ROM" else "disc") / self.name.upper()
        self.rows = read(self.source / "functions.tsv")
        raw = (BASE / row["elf"]).read_bytes()
        self.sha = sha256(raw).hexdigest()
        require(self.sha == row["sha256"], "SHA mismatch " + self.name)
        elf = ELFFile(BytesIO(raw))
        _, self.entry, self.gp, text_size, data, bss = unpack_from("<6I",elf.get_section_by_name(".iopmod").data())
        self.image = bytearray(text_size + data + bss)
        for s in elf.iter_sections():
            if s["sh_flags"] & 2 and s["sh_type"] != "SHT_NOBITS":
                a = s["sh_addr"]
                self.image[a:a + s["sh_size"]] = s.data()
        require(len(self.image) == text_size + data + bss and self.image[:text_size] ==
                elf.get_section_by_name(".text").data(), "ELF layout")
        self.code = {int(r["address"],16): int(r["end_exclusive"],16) for r in self.rows}
        self.words = {p for a, b in self.code.items() for p in range(a,b,4)}
        require(len(self.words)*4 == int(row["covered_bytes"]) and self.entry in self.code, "Intervals")
        self.starts = set(self.code)
        self.fixes = []
        self.fix = {}
        self.bindings = {}
        self.ops = {}
        self.blocks, self.functions, self.lines = [], [], []
        for sec in elf.iter_sections():
            if sec.name.startswith(".rel"):
                records = [(r["r_offset"],r["r_info_type"]) for r in sec.iter_relocations()]
                for i,(a, kind) in enumerate(records):
                    n = self.word(a)
                    if kind == 2:
                        full = n
                        if full in self.words:
                            self.starts.add(full)
                    elif kind == 4:
                        full = absolute(n)
                    elif kind == 5:
                        require(records[i+1][1] == 6, "HI16 without LO16")
                        low = self.word(records[i+1][0])
                        full = ((n & 65535) << 16) + signed(low)
                        if n >> 26 == 15 and low >> 26 == 9 and full in self.words:
                            self.starts.add(full)
                    elif kind == 6:
                        full = n & 65535
                    else:
                        raise ValueError(("unexpected relocation",kind))
                    self.fixes.append((a,kind,full & 0xffffffff))
                    if a in self.words:
                        require(a not in self.fix, "duplicate code relocation")
                        self.fix[a] = (kind,full & 0xffffffff)
        pointers = {a for a,k,_ in self.fixes if k == 2}
        for kind, lib, version, ordinal, target in libraries(self.image[:text_size],pointers):
            if kind == "import":
                require(self.code[target] == target+8, "stub size")
                self.bindings[target] = (lib,version,ordinal)
        require(len(self.bindings) == int(row["stubs"]), "stub count")
        for p in self.words:
            n = self.word(p)
            if branch(n):
                require(p+4 in self.words and not branch(self.word(p+4)), "unexpected delay slot")
                self.starts.add(p+8)
                if n >> 26 in (2,3):
                    require(self.fix[p] == (4,absolute(n)), "jump relocation")
                    self.starts.add(absolute(n))
                elif n >> 26:
                    self.starts.add(p+4+4*signed(n))
            if exception(n):
                self.starts.add(p+4)
        if self.name == "loadcore":
            for row in read(SOURCE / "aliases.tsv"):
                self.starts.add(int(row["alias"],16) & 0x1fffffff)
        self.starts &= self.words

    def word(self, p):
        return unpack_from("<I", self.image,p)[0]

    def imm(self, p):
        if p in self.fix:
            kind,value = self.fix[p]
            require(kind == 6, "expected LO16")
            return f"(c.base.wrapping_add({value:#x}) as i16 as u32)"
        return f"{signed(self.word(p)) & 0xffffffff:#x}"

    def stmt(self, p, delay=False):
        n = self.word(p)
        op, rs, rt, rd, sa, fn = n>>26, n>>21&31, n>>16&31, n>>11&31, n>>6&31, n&63
        s,t = f"c.r({rs})", f"c.r({rt})"
        flags = f"{location(p)}, {str(delay).lower()}"

        def emit(name,text):
            self.ops[p] = name
            return f"/* {p:05X} {name} */ {text}"

        def put(name,dest,value):
            return emit(name, f"c.put({dest}, {value});")

        if n == 0:
            return emit("nop","c.tick();")
        if op == 0:
            if fn in (0,2,3,4,6,7):
                amount = str(sa) if fn < 4 else f"({s} & 31)"
                text = {0:f"{t} << {amount}",2:f"{t} >> {amount}",3:f"(({t} as i32) >> {amount}) as u32"}
                return put({0:"sll",2:"srl",3:"sra",4:"sllv",6:"srlv",7:"srav"}[fn],rd,text[fn&3])
            if fn in (16,18):
                return put("mfhi" if fn==16 else "mflo",rd,"c.hi" if fn==16 else "c.lo")
            if fn in (17,19):
                r = "hi" if fn==17 else "lo"
                return emit("mt"+r, f"c.{r} = {s}; c.tick();")
            if fn == 24:
                return emit("mult",f"c.product((({s} as i32 as i64) * ({t} as i32 as i64)) as u64);")
            if fn == 25:
                return emit("multu",f"c.product(({s} as u64) * ({t} as u64));")
            if fn in (26,27):
                return emit("div" if fn==26 else "divu",f"c.divide({s}, {t}, {str(fn==26).lower()});")
            if fn == 32:
                return emit("add",f"c.checked_add({rd}, {s}, {t}, {flags})?;")
            alu = {33:("addu",f"{s}.wrapping_add({t})"), 35:("subu",f"{s}.wrapping_sub({t})"),
                   36:("and",f"{s} & {t}"),37:("or",f"{s} | {t}"),38:("xor",f"{s} ^ {t}"),
                   39:("nor",f"!({s} | {t})"),42:("slt",f"(({s} as i32) < ({t} as i32)) as u32"),
                   43:("sltu",f"({s} < {t}) as u32")}
            if fn in alu:
                name,expr = alu[fn]
                return put(name,rd,expr)
        if op == 15:
            value = f"{(n & 65535)<<16:#x}"
            if p in self.fix:
                kind,v = self.fix[p]
                require(kind==5,"expected HI16")
                value = f"c.base.wrapping_add({(v+32768)&0xffffffff:#x}) & 0xffff0000"
            return put("lui",rt,value)
        if op == 8:
            return emit("addi",f"c.checked_add({rt}, {s}, {self.imm(p)}, {flags})?;")
        if op == 9:
            return put("addiu",rt,f"{s}.wrapping_add({self.imm(p)})")
        if op == 10:
            return put("slti",rt,f"(({s} as i32) < {signed(n)}) as u32")
        if op == 11:
            return put("sltiu",rt,f"({s} < {self.imm(p)}) as u32")
        if op in (12,13,14):
            name,operator = {12:("andi","&"),13:("ori","|"),14:("xori","^")}[op]
            return put(name,rt,f"{s} {operator} {n & 65535:#x}")
        if op == 16 and rs in (0,4):
            if rs == 0:
                return emit("mfc0",f"c.mfc0({rt}, {rd});")
            return emit("mtc0",f"c.mtc0({rd}, {t});")
        if op in (32,33,34,35,36,37,38,40,41,42,43,46):
            address = f"{s}.wrapping_add({self.imm(p)})"
            if op in (34,38):
                return emit("lwl" if op==34 else "lwr",f"c.load_partial({rt}, {address}, {str(op==34).lower()});")
            if op in (42,46):
                return emit("swl" if op==42 else "swr",f"c.store_partial({address}, {t}, {str(op==42).lower()});")
            if op in (40,41,43):
                name,width = {40:("sb",1),41:("sh",2),43:("sw",4)}[op]
                return emit(name,f"c.write({address}, {width}, {t}, {flags})?;")
            name,width = {32:("lb",1),33:("lh",2),35:("lw",4),36:("lbu",1),37:("lhu",2)}[op]
            return emit(name,f"c.read({rt}, {address}, {width}, {str(op in (32,33)).lower()}, {flags})?;")
        raise ValueError((self.name,hex(p),hex(n)))

    def transfer(self,p):
        n = self.word(p)
        op,rs,rt,rd = n>>26, n>>21&31,n>>16&31,n>>11&31
        s,t = f"c.r({rs})",f"c.r({rt})"
        if op in (2,3):
            name = "j" if op == 2 else "jal"
            target = location(absolute(n))
        elif op == 0:
            name = "jr" if n&63 == 8 else "jalr"
            target = s
        else:
            conds = {4:("beq",f"{s} == {t}"),5:("bne",f"{s} != {t}"),
                     6:("blez",f"({s} as i32) <= 0"), 7:("bgtz",f"({s} as i32) > 0")}
            if op == 1:
                name,cond = {0:("bltz",f"({s} as i32) < 0"),1:("bgez",f"({s} as i32) >= 0")}[rt]
            else:
                name,cond = conds[op]
            target = f"if {cond} {{ {location(p+4+4*signed(n))} }} else {{ {location(p+8)} }}"
        self.ops[p] = name
        effect = f"c.put({31 if op==3 else rd}, {location(p+8)});" if name in ("jal","jalr") else "c.tick();"
        if p in self.bindings:
            lib,ver,ordinal = self.bindings[p]
            require(self.word(p) == 0x03e00008 and self.word(p+4) == 0x24000000 | ordinal,"import")
            outcome = f'Err(Step::Import {{ library: "{lib}", version: {ver}, ordinal: {ordinal}, return_pc: next }})'
        else:
            outcome = "Ok(next)"
        return [f"/* {p:05X} {name} */ let next = {target}; {effect}", self.stmt(p+4,True),outcome]

    def render(self):
        path = OUT / (self.name + ".rs")
        self.lines = ["// Generated by tools/iop_rust.py from the local IRX.",
                      "use crate::machine::{Cpu, Step, Image};",
                      'pub static IMAGE: Image = Image {',
                      f'    bytes: include_bytes!("{self.name}.bin"), entry: {self.entry:#x}, gp: {self.gp:#x},',
                      "    fixes: &["]
        self.lines.extend(f"        ({a:#x},{k},{v:#x})," for a,k,v in self.fixes)
        self.lines.extend(["    ],", "};", "", "pub fn block(c: &mut Cpu<'_>, pc: u32) -> Step {",
                           "    let offset = (pc & 0x1fff_ffff).wrapping_sub(c.base & 0x1fff_ffff);",
                           "    let origin = (pc & 0xe000_0000) | (c.base & 0x1fff_ffff);",
                           "    let result = match offset {"])
        self.lines.extend(f"        {a:#x}..={b-1:#x} => f_{a:05x}(c, offset, origin)," for a,b in self.code.items())
        self.lines.extend(["        _ => return Step::External(pc),","    };",
                           "    match result { Ok(n) => Step::Next(n), Err(service) => service }","}"])
        starts = defaultdict(list)
        for row in self.rows:
            a,b = int(row["address"],16),int(row["end_exclusive"],16)
            line = len(self.lines)+3
            self.lines.extend(["",f"// {self.name.upper()} {row['name']}",
                               f"pub fn f_{a:05x}(c: &mut Cpu<'_>, offset: u32, origin: u32) -> Result<u32, Step> {{",
                               "    match offset {"])
            for label in range(a,b,4):
                if label not in self.starts:
                    continue
                p = label
                ln = len(self.lines)+1
                self.lines.append(f"        {p:#x} => {{")
                while True:
                    n = self.word(p)
                    if branch(n):
                        self.lines.extend("            "+x for x in self.transfer(p))
                        p += 8
                        break
                    if exception(n):
                        kind = "Break" if n&63==13 else "Syscall"
                        self.ops[p] = kind.lower()
                        self.lines.append(f"            /* {p:05X} */ c.tick(); Err(Step::{kind} {{ pc: {location(p)}, code: {(n>>6)&0xfffff} }})")
                        p += 4
                        break
                    self.lines.append("            "+self.stmt(p))
                    p += 4
                    if p >= b or p in self.starts:
                        self.lines.append(f"            Ok({location(p)})")
                        break
                self.lines.append("        }")
                starts[a].append(label)
                self.blocks.append(dict(module=self.name, function=f"{a:08X}", start=f"{label:08X}",
                                        end_exclusive=f"{p:08X}", file=path.name, line=ln))
            self.lines.extend(["        _ => Err(Step::External(origin.wrapping_add(offset))),","    }","}"])
            self.functions.append(dict(module=self.name, address=f"{a:08X}",end_exclusive=f"{b:08X}",
                                       name=row["name"], words=(b-a)//4, blocks=len(starts[a]), file=path.name,
                                       line=line, rust_name=f"f_{a:05x}", import_stub=int(a in self.bindings),
                                       pseudo=row["file"], pseudo_line=row["line"]))
        require(set(self.ops)==self.words,"Missing instructions")
        path.write_text("\n".join(self.lines)+"\n",encoding="utf8")
        (OUT / (self.name+".bin")).write_bytes(self.image)
        self.lines.clear()



def generate():
    OUT.mkdir(parents=True,exist_ok=True)
    modules, funcs, blocks, opcounts = [], [], [], Counter()
    lines = ["#![no_std]", "#![allow(unused_variables,unused_parens,unused_comparisons)]",
             '#[path = "../../ee/iop_machine.rs"] pub mod machine;']
    for row in read(SOURCE / "coverage.tsv"):
        mod = Module(row)
        mod.render()
        funcs.extend(mod.functions)
        blocks.extend(mod.blocks)
        opcounts.update(mod.ops.values())
        modules.append(dict(module=mod.name, sha256=mod.sha, functions=len(mod.code), blocks=len(mod.blocks),
                            words=len(mod.words), imports=len(mod.bindings), relocations=len(mod.fixes),
                            source_hash=sha256((OUT / (mod.name+".rs")).read_bytes()).hexdigest()))
        lines.append(f"pub mod {mod.name};")
    lines += ["pub struct Module {", "    pub name: &'static str,", "    pub image: &'static machine::Image,",
              "    pub block: fn(&mut machine::Cpu<'_>,u32) -> machine::Step,", "}",
              "pub const MODULES: &[Module] = &["]
    for r in modules:
        name = r["module"]
        lines.append(f'    Module {{ name: "{name}", image: &{name}::IMAGE, block: {name}::block }},')
    lines.extend(["];", "#[cfg(test)] mod tests;"])
    (OUT / "lib.rs").write_text("\n".join(lines)+"\n",encoding="utf8")
    write("functions.tsv",funcs)
    write("blocks.tsv",blocks)
    write("modules.tsv",modules)
    write("operations.tsv",[dict(operation=k,words=v) for k,v in sorted(opcounts.items())])
    result = dict(modules=len(modules), functions=len(funcs), blocks=len(blocks), words=sum(opcounts.values()),
                  operations=len(opcounts), imports=sum(r["imports"] for r in modules),
                  relocations=sum(r["relocations"] for r in modules), bytes=sum(opcounts.values()) * 4)
    (OUT / "summary.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf8")
    print(result,flush=True)


def vectors(path):
    """Compare complete, memory-independent leaf functions against the ELF with Unicorn."""
    from unicorn import Uc, UC_ARCH_MIPS, UC_MODE_MIPS32, UC_MODE_LITTLE_ENDIAN
    from unicorn.mips_const import UC_MIPS_REG_0, UC_MIPS_REG_HI, UC_MIPS_REG_LO, UC_MIPS_REG_PC
    regs = [UC_MIPS_REG_0+i for i in range(32)] + [UC_MIPS_REG_HI,UC_MIPS_REG_LO]
    rng = random.Random(20909)
    stop = 0xf0000
    calls = Counter()
    with path.open("w",encoding="ascii") as fp:
        for i,row in enumerate(read(SOURCE / "coverage.tsv")):
            m = Module(row)
            uc = Uc(UC_ARCH_MIPS, UC_MODE_MIPS32 | UC_MODE_LITTLE_ENDIAN)
            uc.mem_map(0,0x100000)
            uc.mem_write(0,bytes(m.image))
            for a,b in m.code.items():
                if a in m.bindings or b-a>512:
                    continue
                words=[m.word(p) for p in range(a,b,4)]
                if 0x03e00008 not in words or any(
                        n>>26 in (3,8) or n>>26 >=16 or
                        n>>26==0 and (n&63 in (9,12,13,26,27,32) or n&63==8 and n!=0x03e00008)
                        for n in words):
                    continue
                for k in range(8):
                    start=[0]+[rng.getrandbits(32) if k>=2 else (0 if k==0 else 0xffffffff)
                               for _ in range(30)]+[stop,0,0]
                    for reg,val in zip(regs,start):
                        uc.reg_write(reg,val)
                    uc.emu_start(a,stop,count=512)
                    if uc.reg_read(UC_MIPS_REG_PC)!=stop:
                        continue
                    values=[uc.reg_read(reg) & 0xffffffff for reg in regs]
                    print(i,a,*start,*values,file=fp)
                    calls[m.name,a]+=1
    return dict(vectors=sum(calls.values()), functions=len(calls), modules=len({m for m,a in calls}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    args = parser.parse_args()
    generate()
    if args.check:
        with tempfile.TemporaryDirectory(dir=OUT) as tmp:
            exe = Path(tmp) / "verify.exe"
            path = Path(tmp) / "vectors.txt"
            checked = vectors(path)
            print(checked,flush=True)
            subprocess.run(["rustc","--edition=2024","--test","lib.rs","--crate-name","iop_us",
                            "-Ccodegen-units=16","-o",str(exe)],cwd=OUT,check=True)
            subprocess.run([str(exe),"--include-ignored"],cwd=OUT,check=True,env={**os.environ,"IOP_VECTORS":str(path)})
            checked["rustc"]=subprocess.check_output(["rustc","--version"],text=True).strip()
            (OUT / "checks.json").write_text(json.dumps(checked,indent=2)+"\n",encoding="utf8")


if __name__=="__main__":
    main()

