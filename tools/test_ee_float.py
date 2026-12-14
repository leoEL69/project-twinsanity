"""Compare complete COP1-bearing blocks through the existing checks.dll ABI.
Compile only the independent test oracle, never the EE translation itself.
"""
import argparse
import collections
import ctypes as ct
import hashlib
import json
import os
from pathlib import Path
import random
import shutil
import struct
import subprocess
import tempfile
import _ctypes

from ee_rust import ROOT, DB, DST, base, data, decode, read_table, word

# Standalone, test-only interpretation of the words from the US executable.
# The native project's reference arithmetic is in ps2_float.h and
# tests/ee/test_float_rounding.cpp. The control mode uses ordinary host floats.
CPP = r"""
#include "engine/ee/cpu/ps2_float.h"
#include <bit>
#include <cfenv>
#include <algorithm>
#include <cmath>
#include <cstring>
#include <cstdint>

using U = uint64_t;
using W = uint32_t;
using I = int64_t;
static U sx(W x) { return int32_t(x); }
static float f(W bits) { return std::bit_cast<float>(bits); }
static W b(float x) { return std::bit_cast<W>(x); }
struct Rounding {
    int original;
    Rounding(bool guest):original(fegetround()){ fesetround(guest?FE_TOWARDZERO:FE_TONEAREST); }
    ~Rounding() { fesetround(original); }
};

static W eval(W fun, W a, W d, bool guest) {
    float x=f(a), y=f(d);
    if (guest && fun<=2) {
        x=ps2_float_clamp(x);
        y=ps2_float_clamp(y);
    }
    volatile float z;
    switch(fun) {
        case 0: z=x+y; break;
        case 1: z=x-y; break;
        case 2: z=x*y; break;
        case 3: return b(guest ? ps2_div_s(x,y) : x/y);
        case 4: return b(guest ? ps2_sqrt_s(y) : std::sqrt(std::fabs(y)));
        case 5: return a & 0x7fffffff;
        case 6: return a;
        case 7: return a ^ 0x80000000;
        case 22:return b(guest ? ps2_rsqrt_s(x,y) : x/std::sqrt(std::fabs(y)));
        case 32:return b(float(int32_t(a)));
        case 36:
            if (std::isnan(x)) return 0;
            if (x >= 2147483648.0f) return 0x7fffffff;
            if (x <= -2147483648.0f) return 0x80000000;
            return W(int32_t(x));
        case 40:return b(std::max(x,y));
        case 41:return b(std::min(x,y));
        default:std::abort();
    }
    return b(guest?ps2_float_clamp(z):z);
}

extern "C" __declspec(dllexport) void samples(W op, W count, W* src, W* out) {
    Rounding policy(true);
    for(W j=0;j<count;++j) out[j]=eval(op,src[2*j],src[2*j+1],true);
}

// codes above the executable range identify test harness exclusions.
extern "C" __declspec(dllexport) W reference(W pc, W* words, W n, U* g, uint8_t* mem,
                                             W size, bool guest, W* written) {
    Rounding policy(guest);
    W writes=0;
    written[n+1]=n;
    U top[32]={}, *fr=g+32;
    W next=pc+n*4;
    bool cond=false;
    for(W k=0;k<n;++k) {
        W w=words[k], h=w>>26, s=w>>21&31,t=w>>16&31,d=w>>11&31,l=w>>6&31, sub=w&63;
        W at=pc+k*4;
        U x=g[s], y=g[t], imm=uint16_t(w);
        I off=int16_t(w);
        if (h==17 && s!=8) {
            if(s==0) g[t]=sx(W(fr[d]));
            else if(s==4) fr[d]=W(y);
            else if(s!=16 && s!=20) return 0xfffffff0;
            else if(sub==50) cond=f(W(fr[d]))==f(W(fr[t]));
            else if(sub==52) cond=f(W(fr[d]))<f(W(fr[t]));
            else if(sub==54) cond=f(W(fr[d]))<=f(W(fr[t]));
            else fr[l]=eval(sub,W(fr[d]),W(fr[t]),guest);
        } else if (h==0) {
            switch(sub) {
                case 0:g[d]=sx(W(y)<<l);break;
                case 2:g[d]=sx(W(y)>>l);break;
                case 3:g[d]=sx(int32_t(y)>>l);break;
                case 4:g[d]=sx(W(y)<<(x&31));break;
                case 6:g[d]=sx(W(y)>>(x&31));break;
                case 8:next=W(x);break;
                case 9:next=W(x);g[d]=at+8;break;
                case 10:if(y==0) g[d]=x;break;
                case 11:if(y!=0) g[d]=x;break;
                case 33:g[d]=sx(W(x+y));break;
                case 35:g[d]=sx(W(x-y));break;
                case 36:g[d]=x&y;break;
                case 37:g[d]=x|y;break;
                case 38:g[d]=x^y;break;
                case 39:g[d]=~(x|y);break;
                case 42:g[d]=I(x)<I(y);break;
                case 43:g[d]=x<y;break;
                case 45:g[d]=x+y;break;
                case 47:g[d]=x-y;break;
                case 56:g[d]=y<<l;break;
                case 58:g[d]=y>>l;break;
                case 60:g[d]=y<<(32+l);break;
                case 62:g[d]=y>>(32+l);break;
                case 63:g[d]=I(y)>>(32+l);break;
                default:return 0xfffffff0;
            }
        } else if (h==2 || h==3) {
            if(h==3) g[31]=at+8;
            next=((at+4)&0xf0000000)|((w&0x03ffffff)<<2);
        } else if (h==17 || h==1 || (4<=h && h<=7) || (20<=h && h<=23)) {
            bool likely=(h==1||h==17)?(t&2)!=0:h>=20;
            bool taken=h==17?cond==bool(t&1):h==1?bool(t&1)==(I(x)>=0):
                (h&7)==4?x==y:(h&7)==5?x!=y:(h&7)==6?I(x)<=0:I(x)>0;
            if(taken) next=at+4+W(4*off);
            else if(likely) { written[n+1]=k+1; break; }
        } else if (h==9) g[t]=sx(W(x+off));
        else if (h==10) g[t]=I(x)<off;
        else if (h==11) g[t]=x<U(off);
        else if (h==12) g[t]=x&imm;
        else if (h==13) g[t]=x|imm;
        else if (h==14) g[t]=x^imm;
        else if (h==15) g[t]=sx(W(imm<<16));
        else {
            W addr=W(x+off);
            bool store=h==31||h==40||h==41||h==43||h==57||h==63;
            W count=0;
            switch(h) {
                case 32:case 36:case 40:count=1;break;
                case 33:case 37:case 41:count=2;break;
                case 35:case 39:case 43:case 49:case 57:count=4;break;
                case 55:case 63:count=8;break;
                case 30:case 31:count=16;addr&=~15u;break;
                default:return 0xfffffff0;
            }
            if(addr>size-count) return 0xfffffff1;
            if(addr%count) return 0xfffffff2;
            U halves[2]={h==57?fr[t]:y,top[t]};
            if(store) {
                std::memcpy(mem+addr,halves,count);
                written[++writes]=addr;
                written[0]=writes;
            } else {
                halves[0]=0;
                std::memcpy(halves,mem+addr,count);
                U val=halves[0];
                if(h==49) fr[t]=val;
                else if(h==32) g[t]=int8_t(val);
                else if(h==33) g[t]=int16_t(val);
                else if(h==35) g[t]=sx(W(val));
                else g[t]=val;
                if(h==30) top[t]=halves[1];
            }
        }
        g[0]=top[0]=0;
    }
    return next;
}
"""


U32 = ct.c_uint32
U64 = ct.c_uint64
P32 = ct.POINTER(U32)
P64 = ct.POINTER(U64)
LIMIT = 4 << 20
SAMPLES = 4
MASK = 0xffffffff
SKIP = {0xfffffff0:"operation",0xfffffff1:"address",0xfffffff2:"alignment"}


def bind(tmp, dll):
    msvc = os.environ.get("VCVARS64",r"C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat")
    (tmp/"oracle.cpp").write_text(CPP)
    cmd = (f'call "{msvc}" >nul && cl /nologo /EHsc /MD /std:c++20 /O2 /fp:strict /LD '
           f'/I"{ROOT}/native/engine" oracle.cpp /Fe:oracle.dll')
    subprocess.run(cmd, shell=True, cwd=tmp, check=True)
    shutil.copyfile(dll,tmp/"under_test.dll")
    native=ct.CDLL(str(tmp/"under_test.dll"))
    ref=ct.CDLL(str(tmp/"oracle.dll"))
    native.play.argtypes=[ct.c_size_t,U32,U32,P64,ct.c_void_p,ct.c_size_t]
    native.play.restype=U32
    ref.reference.argtypes=[U32,P32,U32,P64,ct.c_void_p,U32,ct.c_bool,P32]
    ref.reference.restype=U32
    return native,ref


def selection():
    index = {int(r["pc"],16):(int(r["shard"]),int(r["entry"],16)) for r in read_table(DST/"blocks.tsv")}
    ends = {int(i.split("-")[1],16) for r in read_table(DB/"functions.tsv") for i in r["chunks"].split(",")}
    leaders = set(index)|ends|{0x2bed10}
    for pc in sorted(index):
        p=pc
        while True:
            w=word(p)
            h=w>>26
            if h in (1,2,3,4,5,6,7,20,21,22,23) or h==0 and w&63 in (8,9) or h in (16,17) and w>>21&31==8:
                p+=8
                break
            p+=4
            if p in leaders or w==0x42000018:
                break
        sites=[q for q in range(pc,p,4) if word(q)>>26 in (17,49,57)]
        if sites:
            words=(U32*((p-pc)//4)).from_buffer_copy(data[pc-base:p-base])
            yield pc,*index[pc],words,sites


def fbits(x):
    return struct.unpack("<I",struct.pack("<f",x))[0]


def inputs(k,pc):
    rng=random.Random(20909+pc+k*0x1000000)
    a=(U64*64)()
    for r in range(1,32):
        a[r]=0x10000+r*0x1000
    a[31]=0x1f0000
    for j in range(32):
        if k==0:
            a[j+32]=fbits((j-11)/8)
        elif k==1:
            a[j+32]=fbits(rng.uniform(-100,100))
        elif k==2:
            a[j+32]=fbits(rng.uniform(-0.01,0.01))
        else:
            a[j+32]=[0,0x80000000,0x3f800001,0xbfe00000,0x33c00000,0x7f7fffff,0x7fc00000,0xff800000][j%8]
    return a


def exercise(native,ref,work):
    compare_memory=ct.CDLL("msvcrt").memcmp
    compare_memory.restype=ct.c_int
    compare_memory.argtypes=[ct.c_void_p,ct.c_void_p,ct.c_size_t]
    report={}
    memory=(ct.c_uint8*LIMIT)
    selected=list(selection())
    print("Candidates",len(selected),flush=True)
    site_map={q:decode(q) for *_,sites in selected for q in sites}
    detail=["mode\tvector\tpc\tfunction\tstate\treference\trust"]
    count=collections.Counter()
    skipped=collections.Counter()
    coverage=collections.defaultdict(set)
    tested=collections.defaultdict(set)
    hashes={}
    for k in range(SAMPLES):
        rng=random.Random(20909+k)
        block = b"".join(struct.pack("<I",0x10000+16*j if k==0 else fbits(rng.uniform(-2,2)))
                         for j in range(2048))
        seed=memory.from_buffer_copy(block*(LIMIT//len(block)))
        ref_mem=memory.from_buffer_copy(seed)
        rust_mem=memory.from_buffer_copy(seed)
        origin=ct.addressof(seed)
        p,q=ct.addressof(ref_mem),ct.addressof(rust_mem)
        for guest in (False,True):
            policy="native" if guest else "ieee"
            digest=hashlib.sha256()
            for pc,shard,entry,words,sites in selected:
                initial=inputs(k,pc)
                g=(U64*64).from_buffer_copy(initial)
                writes=(U32*(len(words)+2))()
                target=ref.reference(pc,words,len(words),g,p,LIMIT,guest,writes)
                locations=writes[1:1+writes[0]]
                if target in SKIP:
                    skipped[policy,SKIP[target]]+=1
                    for addr in locations:
                        ct.memmove(p+addr,origin+addr,min(16,LIMIT-addr))
                    continue
                result=native.play(shard,entry,pc,initial,q,LIMIT)
                count[policy,k,"tested"]+=1
                tested[policy].add(pc)
                coverage[policy].update(q for q in sites if q < pc+4*writes[len(words)+1])
                diff=[]
                if result!=target:
                    diff.append(("pc",target,result))
                if bytes(initial)!=bytes(g):
                    diff.extend((("r" if j<32 else "f")+str(j%32),a,b)
                                for j,(a,b) in enumerate(zip(g,initial)) if a!=b)
                digest.update(struct.pack("<II",pc,result))
                digest.update(bytes(initial))
                for addr in locations:
                    size=min(LIMIT-addr,16)
                    a,b=ct.string_at(p+addr,size),ct.string_at(q+addr,size)
                    digest.update(b)
                    if a!=b:
                        diff.append((f"mem_{addr:08x}",int.from_bytes(a,"little"),int.from_bytes(b,"little")))
                for addr in locations:
                    ct.memmove(p+addr,origin+addr,min(16,LIMIT-addr))
                    ct.memmove(q+addr,origin+addr,min(16,LIMIT-addr))
                if diff:
                    # Rounding may change control flow or a store address. Restore any
                    # additional writes outside the reference's store list on these paths.
                    if compare_memory(q,origin,LIMIT)!=0:
                        ct.memmove(q,origin,LIMIT)
                        diff.append(("extra_write",0,1))
                    count[policy,k,"mismatch"]+=1
                    for state,a,b in diff:
                        detail.append(f"{policy}\t{k}\t{pc:08X}\t{entry:08X}\t{state}\t{a:08x}\t{b:08x}")
            if bytes(ref_mem)!=bytes(seed) or bytes(rust_mem)!=bytes(seed):
                raise RuntimeError("Store outside expected locations")
            hashes[policy,k]=digest.hexdigest()
            print(policy,k,count[policy,k,"tested"],count[policy,k,"mismatch"],flush=True)
    for policy in ("ieee","native"):
        report[policy]=dict(blocks=len(tested[policy]),sites=len(coverage[policy]),
                            opcodes=collections.Counter(site_map[q] for q in coverage[policy]),
                            exclusions={reason:skipped[policy,reason] for reason in SKIP.values()},
                            vectors=[dict(index=k,cases=count[policy,k,"tested"],mismatches=count[policy,k,"mismatch"],
                                          rust_sha256=hashes[policy,k]) for k in range(SAMPLES)])
    return dict(candidate_blocks=len(selected),candidate_sites=len(site_map),text_sha256=hashlib.sha256(data).hexdigest(),
                checks_sha256=hashlib.sha256((work/"under_test.dll").read_bytes()).hexdigest(),
                **report),detail


def helper_samples(ref,work):
    # Raw, random bit patterns plus a Cartesian product of selected boundary cases.
    names={0:"add",1:"sub",2:"mul",3:"div",4:"sqrt",22:"rsqrt",32:"cvt_s_w",40:"max",41:"min"}
    boundaries=[0,1,0x007fffff,0x00800000,0x33c00000,0x3f800000,0x3f800001,0x7f7fffff,
                0x7f800000,0x7f800001,0x7fc00000,0x7fffffff,0x40000000,0x4f000000,0x3fe00000,0x7e800000]
    boundaries += [x|0x80000000 for x in boundaries]
    inputs = [v for x in boundaries for y in boundaries for v in (x,y)]
    rng=random.Random(20909)
    inputs.extend(rng.getrandbits(32) for _ in range(2*(65536-len(inputs)//2)))
    count=len(inputs)//2
    args=(U32*len(inputs))(*inputs)
    results=(U32*count)()
    ref.samples.argtypes=[U32,U32,P32,P32]
    ref.samples.restype=None
    path=ROOT/"ee/fpu.rs"
    src=r'''
#[path=r"MODULE"] mod fpu;
use std::io::Write;
fn main() {
    let input=std::fs::read("in.bin").unwrap();
    let mut out=std::io::BufWriter::new(std::fs::File::create("out.bin").unwrap());
    let ops:[fn(f32,f32)->f32;9]=[fpu::add,fpu::sub,fpu::mul,fpu::div,|_,b|fpu::sqrt(b),fpu::rsqrt,|a,_|fpu::cvt_s_w(a),fpu::max,fpu::min];
    for op in ops {
        for pair in input.chunks_exact(8) {
            let x=f32::from_le_bytes(pair[..4].try_into().unwrap());
            let y=f32::from_le_bytes(pair[4..].try_into().unwrap());
            out.write_all(&op(x,y).to_le_bytes()).unwrap();
        }
    }
    out.flush().unwrap();
}
'''.replace("MODULE",str(path))
    (work/"compare.rs").write_text(src)
    (work/"in.bin").write_bytes(bytes(args))
    subprocess.run(["rustc","--edition=2021","-O","compare.rs"],cwd=work,check=True)
    subprocess.run([work/"compare.exe"],cwd=work,check=True)
    got=(work/"out.bin").read_bytes()
    assert len(got)==4*count*len(names)
    diffs=[]
    for idx,(kind,name) in enumerate(names.items()):
        ref.samples(kind,count,args,results)
        expected=bytes(results)
        actual=got[idx*4*count:(idx+1)*4*count]
        if actual!=expected:
            for i,(a,b) in enumerate(zip(results,(U32*count).from_buffer_copy(actual))):
                if a!=b:
                    diffs.append([name,*[f"{v:08x}" for v in (inputs[2*i],inputs[2*i+1],a,b)]])
    print("Primitive cases",count*len(names),"differences",len(diffs),diffs[:3])
    return dict(operations=list(names.values()),inputs_per_operation=count,count=count*len(names),mismatches=len(diffs),
                first_differences=diffs[:20],sha256=hashlib.sha256(got).hexdigest(),
                source_sha256=hashlib.sha256(path.read_bytes()).hexdigest())


def main():
    cli=argparse.ArgumentParser(description=__doc__)

    cli.add_argument("--out",type=Path,default=DST/"float-checks")
    args=cli.parse_args()
    if (DST/"checks.dll").stat().st_mtime < (DST/"blocks.tsv").stat().st_mtime:
        raise RuntimeError("The Rust checks.dll predates the block index. Relink before testing.")
    args.out.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.out) as tmp:
        work=Path(tmp).resolve()
        native,ref=bind(work,DST/"checks.dll")
        try:
            result,detail=exercise(native,ref,work)
            result["scalar_helpers"]=helper_samples(ref,work)
        finally:
            _ctypes.FreeLibrary(native._handle)
            _ctypes.FreeLibrary(ref._handle)
    (args.out/"checks.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf8")
    (args.out/"differences.tsv").write_text("\n".join(detail)+"\n",encoding="utf8")
    if result["scalar_helpers"]["mismatches"] or any(row["mismatches"] for row in result["native"]["vectors"]):
        raise RuntimeError("The native COP1 comparison failed. See checks.json and differences.tsv.")


if __name__=="__main__":
    main()
