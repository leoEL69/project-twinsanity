"""Compare isolated basic blocks in the US Rust translation against Unicorn MIPS64."""
import sys, csv, struct, json, ctypes as ct, subprocess, random, collections, hashlib
from pathlib import Path
import unicorn as u
from unicorn import mips_const as reg
from ee_rust import DST,ROOT,ELF,DB,read_table,N,flow,word,decode

def compile_lib():
    lib=DST/'checks.dll'
    us=DST/'checks.rs'
    declarations='\n'.join(f'fn ee_dispatch_{i:02}(ptr:*mut Machine, entry:u32, pc:u32)->u32;' for i in range(N))
    array=',\n'.join(f'ee_dispatch_{i:02}' for i in range(N))
    src=r'''
#![allow(improper_ctypes)]
use us_machine::{Machine,Devices,Service};
struct Memory<'a>{data:&'a mut [u8],error:bool}
impl Devices for Memory<'_> {
    fn service(&mut self,_:Service)->u32 {self.error=true;0}
    fn load(&mut self,a:u32,n:usize)->u128 {
        let offset=a as usize;
        if offset+n>self.data.len(){self.error=true;return 0;}
        let mut b=[0;16];b[..n].copy_from_slice(&self.data[offset..offset+n]);u128::from_le_bytes(b)
    }
    fn store(&mut self,a:u32,n:usize,val:u128) {
        let offset=a as usize;
        if offset+n>self.data.len(){self.error=true;return}
        self.data[offset..offset+n].copy_from_slice(&val.to_le_bytes()[..n]);
    }
}
extern "C" {DECLARATIONS}
#[no_mangle]
pub unsafe extern "C" fn play(shard:usize,entry:u32,pc:u32,regs:*mut u64,mem:*mut u8,sz:usize)->u32 {
    let table:[unsafe extern "C" fn(*mut Machine,u32,u32)->u32;COUNT]=[FUNCS];
    let mut bus=Memory{data:core::slice::from_raw_parts_mut(mem,sz),error:false};
    let mut m=Machine::new(&mut bus);
    for n in 0..32 {
        m.put(n,*regs.add(n));
        m.f[n]=f32::from_bits(*regs.add(32+n) as u32);
    }
    let next=table[shard](&mut m,entry,pc);
    for n in 0..32 {
        *regs.add(n)=m.r(n);
        *regs.add(32+n)=m.f[n].to_bits() as u64;
    }
    if bus.error{0xffffffff}else{next}
}
'''.replace('DECLARATIONS',declarations).replace('FUNCS',array).replace('COUNT',str(N))
    us.write_text(src)
    cmd=['rustc','--edition=2021','--crate-type=cdylib','--extern','us_machine='+str(DST/'libus_machine.rlib'),
         '-Cpanic=abort','-Copt-level=1',str(us),'-o',str(lib)]
    for i in range(N):
        cmd+=['-Clink-arg='+str(DST/f'code_{i:02}.obj')]
    subprocess.run(cmd,check=True)
    return lib

def run():
    path=compile_lib()
    native=ct.CDLL(str(path))
    native.play.argtypes=[ct.c_size_t,ct.c_uint32,ct.c_uint32,ct.POINTER(ct.c_uint64),ct.c_void_p,ct.c_size_t]
    native.play.restype=ct.c_uint32
    rows=read_table(DST/'blocks.tsv')
    blocks={int(r['pc'],16):(int(r['shard']),int(r['entry'],16)) for r in rows}
    ends={int(k.split('-')[1],16) for r in read_table(DB/'functions.tsv') for k in r['chunks'].split(',')}
    leaders=set(blocks)|ends|{0x2bed10}
    uc=u.Uc(u.UC_ARCH_MIPS,u.UC_MODE_MIPS64|u.UC_MODE_LITTLE_ENDIAN)
    uc.ctl_set_cpu_model(reg.UC_CPU_MIPS64_MIPS64R2_GENERIC)
    uc.mem_map(0x100000,0x500000)
    data=ELF.read_bytes()[0x1000:0x1000+1939976]
    uc.mem_write(0x100000,data)
    regs=[reg.UC_MIPS_REG_0+i for i in range(32)]
    buf=(ct.c_uint8 * (6<<20))()
    ptr=ct.addressof(buf)
    ct.memmove(ptr+0x100000,data,len(data))
    def step(pc,a):
        shard,entry=blocks[pc]
        return native.play(shard,entry,pc,a,ptr,len(buf))
    rng=random.Random(20909)
    # Select all arithmetic, integer compare, logic, shift and aligned return blocks.
    allowed=set('nop nor and xor or ori xori andi movn movz addiu daddiu addu daddu subu dsubu negu lui slt slti sltu sltiu sll srl sra sllv srlv srav dsll dsll32 dsllv dsrl dsrl32 dsrlv dsra dsra32 jr'.split())
    chosen=[]
    for pc in sorted(blocks):
        p=pc
        while True:
            op=decode(p)
            if op not in allowed:break
            if op=='jr':
                if word(p)==0x03e00008 and decode(p+4) in allowed-{'jr'}:
                    chosen.append((pc,0x4fff00))
                break
            p+=4
            if p in leaders:
                chosen.append((pc,p))
                break
    class Observer:
        goal=0
        hit=None
    def observe(cpu,at,size,userdata):
        if at==Observer.goal:
            Observer.hit=at
            cpu.emu_stop()
    hook=uc.hook_add(u.UC_HOOK_CODE,observe)
    original_context=uc.context_save()
    sampled=collections.Counter()
    tested=set()
    failures=[]
    sra_oracle=0
    for pc,expected in chosen:
        # Unicorn MIPS64 uses a 64-bit arithmetic shift on non-sign-extended
        # SRA sources. The EE shifts the signed 32-bit word. Keep all vectors.
        # Supply both engines the sign-extended operand for the paired check.
        sra=set()
        pos=pc
        while True:
            if decode(pos) in ('sra','srav'):sra.add(word(pos)>>16&31)
            if word(pos)==0x03e00008:
                if decode(pos+4) in ('sra','srav'):sra.add(word(pos+4)>>16&31)
                break
            pos+=4
            if pos==expected:break
        for v in range(3):
            a=(ct.c_uint64*64)()
            for i in range(1,32):
                n=(rng.getrandbits(32) if v==0 else rng.getrandbits(64)) if v!=2 else (0 if i%2 else 0xffffffffffffffff)
                if v==0 and n&0x80000000:n|=0xffffffff00000000
                if i==31:n=0x4fff00
                a[i]=n
            uc.context_restore(original_context)
            state=list(a)[:32]
            if v==1 and sra:
                for idx in sra:
                    # Width of input only. Same initial state in both engines.
                    a[idx]=state[idx]=ct.c_uint64(ct.c_int32(state[idx]).value).value
                sra_oracle+=1
            uc.reg_write_batch(list(zip(regs,state)))
            try:
                Observer.goal=expected
                Observer.hit=None
                uc.emu_start(pc,0,count=1024)
            except u.UcError as e:
                failures.append((hex(pc),'unicorn',str(e)))
                break
            actual_pc=step(pc,a)
            actual=uc.reg_read_batch(regs)
            observed_pc=Observer.hit or uc.reg_read(reg.UC_MIPS_REG_PC)
            if list(actual)!=list(a)[:32] or actual_pc!=observed_pc:
                diff=[(i,hex(z),hex(a[i])) for i,z in enumerate(actual) if z!=a[i]]
                failures.append((hex(pc),hex(observed_pc),hex(actual_pc),diff[:2]))
                break
            tested.add(blocks[pc][1]);sampled['integer']+=1
    uc.hook_del(hook)
    # Independent wide-source test per actual single SRA block, retaining the
    # high bits of the original input and checking the signed low-word result.
    for pc in sorted(blocks):
        if decode(pc) not in ('sra','srav') or pc+4 not in leaders:continue
        op=word(pc)
        d,t,k=op>>11&31,op>>16&31,op>>6&31
        for wide in [0xdeadbeef80000010,0x012345677fffffff,0xaaaaaaaa00000004]:
            a=(ct.c_uint64*64)()
            if decode(pc)=="srav":
                a[op>>21&31]=k=11
            a[t]=wide
            result=step(pc,a)
            expected=(ct.c_int32(wide).value>>k)&((1<<64)-1)
            if a[d]!=expected or result!=pc+4:
                failures.append((hex(pc),'wide-sra',hex(a[d]),hex(expected)))
            sampled['wide_sra']+=1
    # Two full game predicates with global data pointed at a synthetic player.
    # Exercise the jump, spin and missing-player paths for every status byte.
    for entry in [0x12c4c8,0x12c520]:
        for mode in range(-1,256):
            a=(ct.c_uint64*64)()
            a[28]=0x400000;a[31]=0x4fff00
            for addr,val in [(0x400000-32624,0 if mode<0 else 0x405000),(0x405010,mode&255)]:
                ct.c_uint32.from_address(ptr+addr).value=val
                uc.mem_write(addr,struct.pack('<I',val))
            uc.context_restore(original_context)
            uc.reg_write_batch(list(zip(regs,list(a)[:32])))
            uc.emu_start(entry,0x4fff00,count=200)
            pc=entry
            for n in range(50):
                if pc==0x4fff00:break
                pc=step(pc,a)
            ref=uc.reg_read(reg.UC_MIPS_REG_F0)&0xffffffff
            oracle=0x3f800000 if mode in ((6,10) if entry==0x12c4c8 else (8,12)) else 0
            if ref!=a[32] or pc!=0x4fff00 or ref!=oracle:
                failures.append((hex(entry),mode,hex(ref),hex(a[32]),hex(oracle)));break
            sampled['predicates']+=1
    report=dict(elf=hashlib.sha256(ELF.read_bytes()).hexdigest(),integer_blocks=len(chosen),
                functions_with_integer_blocks=len(tested),normalized_sra_inputs=sra_oracle,cases=sampled,failures=len(failures),first=failures[:10])
    print(report,flush=True)
    (DST/'differential.json').write_text(json.dumps(report,indent=2))
    if failures:raise SystemExit(1)
if __name__=='__main__':run()

