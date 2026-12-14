"""Run integer branches with delays and memory on real US basic blocks in Unicorn and native Rust."""
import ctypes as ct
import collections, json, random, struct, sys
import unicorn as u
from unicorn import mips_const as reg
from ee_rust import DST,DB,read_table,word,decode,flow,ELF,data,sext
def run():
    lib=ct.CDLL(str(DST/'checks.dll'))
    lib.play.argtypes=[ct.c_size_t,ct.c_uint32,ct.c_uint32,ct.POINTER(ct.c_uint64),ct.c_void_p,ct.c_size_t]
    lib.play.restype=ct.c_uint32
    blocks={int(r['pc'],16):(int(r['shard']),int(r['entry'],16)) for r in read_table(DST/'blocks.tsv')}
    ends={int(k.split('-')[1],16) for r in read_table(DB/'functions.tsv') for k in r['chunks'].split(',')}
    leaders=set(blocks)|ends|{0x2bed10}
    uc=u.Uc(u.UC_ARCH_MIPS,u.UC_MODE_MIPS64|u.UC_MODE_LITTLE_ENDIAN)
    uc.ctl_set_cpu_model(reg.UC_CPU_MIPS64_MIPS64R2_GENERIC)
    size=0x800000
    uc.mem_map(0,size)
    regs=[reg.UC_MIPS_REG_0+i for i in range(32)]
    buf=(ct.c_uint8*size)()
    ptr=ct.addressof(buf)
    def init(n,blob):
        uc.mem_write(n,blob)
        ct.memmove(ptr+n,blob,len(blob))
    init(0x100000,data)
    init(0x400000,b''.join(struct.pack('<Q',0x4a0000+((i*137)%32000)*16) for i in range(0x200000//8)))
    original=bytes(buf)
    rng=random.Random(20909)
    arith=set('nop nor and xor or ori xori andi movn movz addiu daddiu addu daddu subu dsubu negu lui slt slti sltu sltiu sll srl sra sllv srlv srav dsll dsll32 dsllv dsrl dsrl32 dsrlv dsra dsra32'.split())
    memory=set('lb lbu lh lhu lw lwu ld sb sh sw sd lwl lwr ldl ldr swl swr sdl sdr'.split())
    allowed=arith|memory
    candidates=[]
    for pc in sorted(blocks):
        p=pc;ops=[];control=None;memops=[]
        while True:
            w=word(p);op=decode(p)
            if flow(w) and w>>26 not in (16,17):
                control=p;ops.append(op)
                p+=4;w=word(p);op=decode(p)
            if op not in allowed:break
            ops.append(op)
            if op in memory:memops.append((p,op,w))
            p+=4
            if control or p in leaders:
                if control or memops:candidates.append((pc,p,control,memops,ops))
                break
    print('candidates',len(candidates),flush=True)
    class O:
        prev=None
        end=None
        hit=None
        writes=[]
    def observe(cpu,at,size,userdata):
        if at!=O.prev+4 or at==O.end:
            if O.hit is None:
                O.hit=at
                O.expected=list(cpu.reg_read_batch(regs))
                O.before=[(a,n,bytes(cpu.mem_read(a,n))) for a,n in O.writes if a+n<=size]
            cpu.emu_stop()
        O.prev=at
    def touched(cpu,kind,addr,width,value,userdata):
        O.writes.append((addr,width))
    uc.hook_add(u.UC_HOOK_CODE,observe)
    uc.hook_add(u.UC_HOOK_MEM_WRITE,touched)
    ctx=uc.context_save()
    excluded=collections.Counter();failures=[];passed={};hits=collections.Counter()
    tallies=collections.Counter()
    for pc,end,c,memops,ops in candidates:
        shard,entry=blocks[pc]
        for variant in range(2):
            a=(ct.c_uint64*64)()
            for i in range(1,32):
                a[i]=(0x410000+i*8192) if variant==0 else ((-1 if i%3==1 else 0) if i%3 else rng.randrange(1,256))
            for p,op,w in memops:
                idx=w>>21&31
                if idx:a[idx]=0x420000+idx*8192+(variant*128)
            if c and flow(word(c))=='reg':
                idx=word(c)>>21&31
                if idx:a[idx]=0x4fff00
            O.prev=pc-4;O.end=end;O.hit=None;O.writes=[]
            uc.context_restore(ctx)
            uc.reg_write_batch(list(zip(regs,list(a)[:32])))
            try:
                uc.emu_start(pc,0,count=(end-pc)//4+2)
                if O.hit is None:excluded['no_next_pc']+=1;continue
                if any(addr<0x300000 or addr+width>size for addr,width in O.writes):
                    excluded['outside_data_scratch']+=1;continue
                got=lib.play(shard,entry,pc,a,ptr,size)
                expected=O.expected
                diff=[(i,hex(z),hex(a[i])) for i,z in enumerate(expected) if z!=a[i]]
                mismatch=[hex(addr) for addr,width,value in O.before if value!=bytes(buf[addr:addr+width])]
                if diff or got!=O.hit or mismatch:
                    failures.append((hex(pc),variant,hex(got),hex(O.hit),diff[:2],mismatch[:2],ops))
                else:
                    hits[pc]+=1;passed[pc]=entry
                    if memops:tallies['memory']+=1
                    if O.writes:tallies['write']+=1
                    if c:
                        tallies['delayed_control']+=1
                        tallies['control_'+flow(word(c))]+=1
                        if flow(word(c))=='branch':tallies['fallthrough' if O.hit==end else 'taken']+=1
            except u.UcError as e:
                excluded[str(e)]+=1
            finally:
                for addr,width in O.writes:
                    if addr+width<=size:init(addr,original[addr:addr+width])
    report=dict(candidates=len(candidates),variants=2,cases=sum(hits.values()),blocks=len(hits),
                functions=len(set(passed.values())),both=sum(v==2 for v in hits.values()),operations=tallies,
                excluded=excluded,failures=len(failures),first=failures[:12])
    (DST/'branch-memory.json').write_text(json.dumps(report,indent=2))
    (DST/'branch-memory.tsv').write_text('block\tfunction\tpassed_vectors\n'+''.join(f'{k:08X}\t{passed[k]:08X}\t{hits[k]}\n' for k in sorted(hits)))
    print(json.dumps(report)[:900],flush=True)
    assert report['cases']+sum(excluded.values())+len(failures)==len(candidates)*2
    assert not failures
if __name__=='__main__':run()

