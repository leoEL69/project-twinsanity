"""Compile the verified vector-pair listing into standalone Rust source."""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import tempfile

from elftools.elf.elffile import ELFFile
from verify_vu import ELF, ROOT, XY, fields, rows, reg, upper, lower

OUT = ROOT / "analysis/vu-rust"
SOURCE = ROOT / "analysis/vu"


def check(valid,msg):
    if not valid:
        raise ValueError(msg)


def write(name, items):
    with (OUT / name).open("w",encoding="utf8",newline="") as fp:
        w=csv.DictWriter(fp,list(items[0]),delimiter="\t",lineterminator="\n")
        w.writeheader()
        w.writerows(items)


def mask(text):
    op, dest, args = fields(text)
    return op,dest>>21,args


def tf(x):
    return "true" if x else "false"


def verified():
    with ELF.open("rb") as f:
        text=ELFFile(f).get_section_by_name(".vutext")
        data=text.data()
        start=text["sh_addr"]
    check(hashlib.sha256(ELF.read_bytes()).hexdigest()==json.loads((ROOT/"analysis/ee/meta.json").read_text())["sha256"],"ELF mismatch")
    packed={}
    programs=defaultdict(list)
    for row in rows("pairs.tsv"):
        hi=upper(row["upper"])
        for i,flag in enumerate("IEMDT"):
            if flag in row["flags"]:
                hi |= 1<<(31-i)
        words=(lower(row["lower"]),hi)
        check(words==(int(row["lo"],16),int(row["hi"],16)),row)
        packed[int(row["ee_addr"],16)]=struct.pack("<II",*words)
        programs[row["region"]].append(row)
    for row in rows("framing.tsv"):
        packed[int(row["ee_addr"],16)]=struct.pack("<II",int(row["lo"],16),int(row["hi"],16))
    check(sorted(packed)==list(range(start,start+len(data),8)), "Incomplete coverage")
    check(b"".join(packed[k] for k in sorted(packed))==data,"Section mismatch")
    return programs,data


class Pair:
    def __init__(self,row):
        self.row=row
        self.reads=[]
        self.vi=[]
        self.busy=False
        self.dest=None
        self.lower_dest=None
        self.upper=[]
        self.commit=[]
        self.lower=[]
        self.emit_upper()
        self.emit_lower()
        self.discard = self.dest not in (None,0,32) and self.dest == self.lower_dest

    def vf(self,arg,lane_mask):
        r=reg(arg)
        if arg[-1] in XY:
            lane=XY.index(arg[-1])
            lane_mask=8>>lane
            text=f"v.vf[{r}][{lane}]"
        else:
            text=f"v.vf[{r}]"
        if r and lane_mask:
            self.reads.append((r,lane_mask))
        return text

    def emit_upper(self):
        op,dest,a=mask(self.row["upper"])
        if op in ("NOP","ZERO"):
            return
        if op=="CLIPw":
            self.upper.append(f"v.push_clip({self.vf(a[0],14)},{self.vf(a[1],1)});")
            return
        self.dest=32 if a[0]=="ACC" else reg(a[0])
        x=self.vf(a[1],dest)
        if op.startswith(("ITOF","FTOI")):
            value=f"{op[:4].lower()}({x},{op[4:]})"
        elif op=="ABS":
            value=f"{x}.map(|bits|bits&0x7fff_ffff)"
        else:
            if a[2] in ("I","Q"):
                y=f"[v.{a[2].lower()};4]"
            elif a[2][-1] in XY:
                y=f"[{self.vf(a[2],dest)};4]"
            else:
                y=self.vf(a[2],dest)
            action=op.rstrip("xyzwiq")
            if action in ("MINI","MAX"):
                value=f"extrema({x},{y},{tf(action=='MAX')})"
            else:
                if action in ("OPMULA","OPMSUB"):
                    x=f"[{x}[1],{x}[2],{x}[0],0]"
                    y=f"[{y}[2],{y}[0],{y}[1],0]"
                fn={"ADD":"chop_add(a,b)","ADDA":"chop_add(a,b)","SUB":"chop_add(a,-b)","SUBA":"chop_add(a,-b)",
                    "MUL":"narrow(a*b)","MULA":"narrow(a*b)","MADD":"chop_add(acc,a*b)","MADDA":"chop_add(acc,a*b)",
                    "MSUB":"chop_add(acc,-a*b)","MSUBA":"chop_add(acc,-a*b)","OPMULA":"narrow(a*b)","OPMSUB":"chop_add(acc,-a*b)"}[action]
                value=f"v.calc({x},{y},{dest},|a,b,acc|{fn})"
        self.upper.append(f"let result={value};")
        self.commit.append(f"v.write({self.dest},{dest},result);")

    def emit_lower(self):
        op,dest,a=mask(self.row["lower"])
        def vi(arg):
            return f"v.vi[{reg(arg)}]"
        def put(val):
            self.lower.append(f"v.put_vi({reg(a[0])},{val});")
        if op in ("NOP","ZERO"):
            return
        if op in ("IADD","ISUB","IAND","IOR","IADDI","IADDIU","ISUBIU"):
            x=vi(a[1])
            y=vi(a[2]) if a[2].startswith("vi") else str(int(a[2]) & 65535)
            if op=="IOR":
                put(f"{x} | {y}")
            elif op=="IAND":
                put(f"{x} & {y}")
            else:
                put(f"{x}.wrapping_{'sub' if 'SUB' in op else 'add'}({y})")
            return
        if op in ("LQ","LQI","SQ","SQI","ILW","ISW"):
            d=reg(a[0])
            index=reg(a[1])
            offset=a[1].split("(")[0] or "0"
            addr=f"v.addr({index},{offset})"
            if op in ("LQ","LQI"):
                self.lower_dest=d
                self.lower.append(f"v.write({d},{dest},v.mem[{addr}]);")
            elif op in ("SQ","SQI"):
                self.lower.append(f"v.store({addr},{dest},{self.vf(a[0],dest)});")
            elif op=="ILW":
                self.lower.append(f"v.ilw({d},{addr},{[8,4,2,1].index(dest)});")
            else:
                self.lower.append(f"v.store({addr},{dest},[{vi(a[0])} as u32;4]);")
            if op in ("LQI","SQI"):
                self.lower.append(f"v.put_vi({index},v.vi[{index}].wrapping_add(1));")
            return
        if op in ("MFIR","MOVE","MR32","RGET"):
            self.lower_dest=reg(a[0])
            if op=="RGET":
                value="[v.r;4]"
            elif op=="MFIR":
                value=f"[{vi(a[1])} as i16 as u32;4]"
            elif op=="MR32":
                x=self.vf(a[1],((dest>>1)|(dest<<3))&15)
                value=f"[{x}[1],{x}[2],{x}[3],{x}[0]]"
            else:
                value=self.vf(a[1],dest)
            self.lower.append(f"v.write({self.lower_dest},{dest},{value});")
            return
        if op in ("B","BAL","JR","JALR","IBEQ","IBNE","IBGTZ"):
            if op in ("JR","JALR"):
                self.vi=[reg(a[-1])]
                self.lower.append(f"v.jump({vi(a[-1])});")
            else:
                cond="true"
                if op in ("IBEQ","IBNE"):
                    self.vi=[reg(a[0]),reg(a[1])]
                    cond=f"{vi(a[0])} {'==' if op=='IBEQ' else '!='} {vi(a[1])}"
                elif op=="IBGTZ":
                    self.vi=[reg(a[0])]
                    cond=f"({vi(a[0])} as i16)>0"
                self.lower.append(f"v.branch({cond},{int(a[-1])});")
            if op in ("JALR","BAL"):
                self.lower.append(f"v.link({reg(a[0])});")
            return
        if op in ("DIV","RSQRT","SQRT","WAITQ"):
            self.busy=True
            if op=="WAITQ":
                return
            if op=="SQRT":
                self.lower.append(f"v.sqrt({self.vf(a[1],0)});")
            else:
                self.lower.append(f"v.divide({self.vf(a[1],0)},{self.vf(a[2],0)},{tf(op=='RSQRT')});")
            return
        if op=="LOI":
            self.lower.append(f"v.i={a[0]};")
        elif op=="XGKICK":
            self.lower.append(f"v.events.kick=Some({vi(a[0])}&1023);")
        elif op=="RINIT":
            self.lower.append(f"v.r=({self.vf(a[1],0)}&0x7fffff)|0x3f800000;")
        elif op=="XTOP":
            put("v.top")
        elif op=="MTIR":
            put(self.vf(a[1],0)+" as u16")
        elif op=="FMAND":
            put(f"v.mac & {vi(a[1])}")
        elif op=="FSAND":
            put(f"v.status & {a[1]}")
        elif op=="FCAND":
            put(f"((v.clip & {a[1]})!=0) as u16")
        elif op=="FCGET":
            put("(v.clip & 0xfff) as u16")
        else:
            raise ValueError(self.row)

    def body(self):
        start=f"v.begin(&{self.reads},&{self.vi},{tf(self.busy)});"
        flags=self.row["flags"]
        end=f'v.end({tf("E" in flags)},{tf("M" in flags)})'
        return [start]+self.upper+([] if self.discard else self.lower)+self.commit+[end]


def generate():
    OUT.mkdir(exist_ok=True)
    programs, data=verified()
    heading=['// Generated by tools/vu_rust.py from the local SLUS_209.09.',
             '#![allow(unused_variables,unused_imports)]',
             '#[path="../../ee/vu_machine.rs"] pub mod machine;',
             'use machine::{Vu,Events,Slot};']
    catalog=[]
    index=[]
    upper_counts,lower_counts=Counter(),Counter()
    for number,meta in enumerate(rows("programs.tsv")):
        name=meta["region"]
        slots=programs[name]
        first=int(meta["first_slot"])
        heading.append(f"pub mod {name};")
        lines=["use crate::machine::*;",f"pub fn execute(v:&mut Vu, local:u16)->Events {{","    match local {"]
        check(int(meta["pairs"])==len(slots),name)
        for i,r in enumerate(slots):
            check(int(r["slot"])==first+i,name)
            pair=Pair(r)
            upper_counts[mask(r["upper"])[0]]+=1
            lower_counts[mask(r["lower"])[0]]+=1
            index.append(dict(region=name, region_index=number, slot=r["slot"],local=i,ee_addr=r["ee_addr"],
                              file=name+".rs",line=len(lines)+1,flags=r["flags"],upper=r["upper"],
                              lower=r["lower"], discard_lower=int(pair.discard)))
            lines.append(f"        {i} => {{ // {r['ee_addr']}   {r['upper']} | {r['lower']} [{r['flags']}]")
            lines.extend("            "+stmt for stmt in pair.body())
            lines.append("        }")
        lines.extend(['        _ => unreachable!("slot outside selected segment"),','    }','}'])
        (OUT/(name+".rs")).write_text("\n".join(lines)+"\n",encoding="utf8")
        catalog.append(f'    Segment {{ name: "{name}", first: {first}, count: {len(slots)}, execute: {name}::execute }},')
    heading+=['pub struct Segment { pub name: &\'static str, pub first: u16, pub count: u16, pub execute: fn(&mut Vu,u16)->Events }',
              "pub static PROGRAMS:&[Segment]=&["]+catalog+["];",LAYOUT]
    (OUT/"lib.rs").write_text("\n".join(heading)+"\n",encoding="utf8")
    write("pairs.tsv",index)
    write("operations.tsv",[dict(unit=u,operation=k,count=v) for u,c in (("upper",upper_counts),("lower",lower_counts))
                            for k,v in sorted(c.items())])
    summary=dict(regions=len(catalog), pairs=len(index), zero_pairs=upper_counts["ZERO"],framing_words=len(rows("framing.tsv")),
                 section_bytes=len(data), upper_forms=len(upper_counts),lower_forms=len(lower_counts),
                 lower_discard=sum(r["discard_lower"] for r in index),section_hash=hashlib.sha256(data).hexdigest())
    print(summary,flush=True)
    (OUT/"summary.json").write_text(json.dumps(summary,indent=2)+"\n",encoding="utf8")
    return programs


LAYOUT="""
pub struct Layout(pub [Option<Slot>;2048]);

impl Default for Layout {
    fn default()->Self { Self([None;2048]) }
}
impl Layout {
    pub fn install(&mut self,index:usize,base:u16) {
        let seg=&PROGRAMS[index];
        for n in 0..seg.count {
            self.0[((base+n)&2047) as usize]=Some((index,n));
        }
    }
    pub fn step(&self,v:&mut Vu)->Option<Events> {
        let (idx,local)=self.0[(v.pc & v.pc_mask()) as usize]?;
        Some((PROGRAMS[idx].execute)(v,local))
    }
}

#[cfg(test)] mod tests;
"""



BRANCHES = {"B", "BAL", "JALR", "JR", "IBEQ", "IBNE", "IBGTZ"}


def compile_reference(tmp):
    vcvars = os.environ.get("VCVARS64",r"C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat")
    libs = sorted((ROOT/"native/build-pc/engine/engine").rglob("*.lib"))
    dependency = next((p for p in libs if p.name == "ps2r_vu.lib"), None)
    check(dependency is not None,"Compile native/build-pc first")
    lib_args = " ".join(f'"{p}"' for p in libs)
    cmd = (f'call "{vcvars}" >nul && cl /EHsc /nologo /DNDEBUG /O2 /MD /std:c++20 '
           f'/I"{ROOT}/native/engine" "{ROOT}/tools/vu_reference.cpp" {lib_args} /Fe:reference.exe')
    subprocess.run(cmd, shell=True, check=True, cwd=tmp)
    return hashlib.sha256(dependency.read_bytes()).hexdigest()


def compare(tmp, tests, programs):
    lib_hash = compile_reference(tmp)
    cases = []
    with (tmp/"request.bin").open("wb") as f:
        for index, meta in enumerate(rows("programs.tsv")):
            seq = programs[meta["region"]]
            first = int(meta["first_slot"])
            data = b"".join(struct.pack("<II",int(r["lo"],16),int(r["hi"],16)) for r in seq)

            def request(k, steps, kind, clear_vi=0):
                pc = first+k
                if kind == "isolated":
                    f.write(struct.pack("<5I",pc,1,pc,1,clear_vi)+data[k*8:k*8+8])
                else:
                    f.write(struct.pack("<5I",first,len(seq),pc,steps,clear_vi)+data)
                cases.append((index,pc,steps,clear_vi,kind))

            for k, row in enumerate(seq):
                request(k,1,"isolated")
                if mask(row["lower"])[0] in BRANCHES:
                    request(k,3,"branch")
                    request(k,3,"branch",1)
            for k in range(0,len(seq),7):
                for n, row in enumerate(seq[k:k+64],1):
                    if "E" in row["flags"] or mask(row["lower"])[0] in BRANCHES:
                        n = min(n+1,len(seq)-k)
                        break
                request(k,n,"window")
    (tmp/"cases.txt").write_text("".join(f"{i} {pc} {n} {z} {int(kind=='branch')}\n"
                                          for i,pc,n,z,kind in cases))
    subprocess.run([tmp/"reference.exe","request.bin","reference.bin"], cwd=tmp, check=True)
    env = dict(os.environ, VU_CASES="cases.txt", VU_OUT="rust.bin")
    subprocess.run([tests,"--ignored"], env=env, cwd=tmp, check=True)
    ref = (tmp/"reference.bin").read_bytes()
    rust = (tmp/"rust.bin").read_bytes()
    size = 588
    check(len(rust) == len(ref) == size*len(cases), "Truncated snapshots")
    failures = []
    for i,(idx,pc,n,z,kind) in enumerate(cases):
        a,b = [x[size*i:size*(i+1)] for x in (ref,rust)]
        if a != b:
            failures.append(dict(region=idx,slot=pc,steps=n,clear_vi=z,kind=kind,
                                 differences=[(j,a[j:j+4].hex(),b[j:j+4].hex())
                                              for j in range(0,size,4) if a[j:j+4]!=b[j:j+4]]))
    return dict(reference="native VuInterpreterTier on VU1, synthetic data",
                library_sha256=lib_hash, reference_sha256=hashlib.sha256(ref).hexdigest(),
                rust_sha256=hashlib.sha256(rust).hexdigest(), snapshot_bytes=size,
                cases=Counter(kind for *_,kind in cases), total=len(cases),
                mismatches=len(failures), differences=failures)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check",action="store_true",help="Compile and run Rust tests")
    p.add_argument("--reference",action="store_true",help="Also compare to local native VU interpreter using MSVC")
    args = p.parse_args()
    programs = generate()
    if args.check or args.reference:
        with tempfile.TemporaryDirectory(dir=OUT) as temp:
            tmp = Path(temp)
            tests = tmp/("tests.exe" if os.name=="nt" else "tests")
            subprocess.run(["rustc","--edition=2024","--test","lib.rs","--crate-name=vu_us",
                            "-Ccodegen-units=16","-o",tests],cwd=OUT,check=True)
            subprocess.run([tests],cwd=tmp,check=True)
            if args.reference:
                result = compare(tmp,tests,programs)
                result["compiler"] = subprocess.check_output(["rustc","--version"],text=True).strip()
                result["section_hash"] = json.loads((OUT/"summary.json").read_text())["section_hash"]
                (OUT/"checks.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf8")
                print(result["cases"], "differences", result["mismatches"])
                check(not result["differences"], "See analysis/vu-rust/checks.json")


if __name__ == "__main__":
    main()
