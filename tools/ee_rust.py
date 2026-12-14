"""Translate the actual US EE instructions to explicit Rust expressions and flow.
No assembly fallback. Fail on unsupported operations or on a hole in the address index.
Host effects are explicit services. The runtime is separate from the Windows game.
"""
import re,sys,collections,csv,json,hashlib,struct,os,subprocess,concurrent.futures
from pathlib import Path
from elftools.elf.elffile import ELFFile
from map_native import read_table,write_table,ROOT
sys.path.insert(0,str(ROOT/'tools/deps'))
import rabbitizer as rz

DB=ROOT/'analysis/ee-final'
DST=ROOT/'analysis/ee-rust'
N=72
ELF=ROOT/'original/SLUS_209.09'
with ELF.open('rb') as f:
    sec=ELFFile(f).get_section_by_name('.text')
    data=sec.data()
    base=sec['sh_addr']
def word(pc):
    return struct.unpack_from('<I',data,pc-base)[0]
def decode(pc):
    w=word(pc)
    inst=rz.Instruction(w,pc,category=rz.InstrCategory.R5900)
    assert inst.isValid(),(hex(pc),str(inst))
    op=inst.getOpcodeName()
    if op=='c1':
        assert w & 0xffe0f83f==0x46000004
        op='sqrt.s'
    return op
def sext(n):return n-65536 if n>=32768 else n
def address(p):return f'0x{p:08x}'
def flow(w):
    op=w>>26
    if op==0 and w&63 in (8,9):return 'reg'
    if op in (2,3):return 'abs'
    if op in (4,5,6,7,20,21,22,23) or op==1 and (w>>16&31)<4 or op in (16,17) and w>>21&31==8:return 'branch'
    return ''
def vector(w,op):
    mask=w>>21&15
    t,s,d=w>>16&31,w>>11&31,w>>6&31
    a,b=f'm.vu.get({s})',f'm.vu.get({t})'
    if op.startswith('vcallms'):
        target=f'm.vu.control({s})' if op=='vcallmsr' else str((w>>6)&0x7fff)
        return f'm.dev.service(CallMicro({target}));'
    if op=='vnop':return ''
    if op=='vwaitq':return 'm.dev.service(Interlock);'
    if op=='vclipw':return f'm.vu.clip({a}, {b}[3]);'
    if op in ('vdiv','vsqrt'):
        x,y=(w>>21)&3,(w>>23)&3
        val=f'{a}[{x}] / {b}[{y}]' if op=='vdiv' else f'{b}[{y}].abs().sqrt()'
        return f'm.vu.set_control(22, ({val}).to_bits());'
    broadcast=op[-1]
    if op in ('vmove','vmr32'):
        expr=a+'[i]' if op=='vmove' else a+'[(i+1)%4]'
        return f'm.vu.put({t},{mask},core::array::from_fn(|i| {expr}));'
    if op in ('vopmula','vopmsub'):
        expr=(f'{a}[(i+1)%3] * {b}[(i+2)%3]' if op=='vopmula'
              else f'm.vu.acc[i] - {a}[(i+1)%3] * {b}[(i+2)%3]')
        target='m.vu.set_acc(' if op=='vopmula' else f'm.vu.put({d},'
        return target+f'{mask},core::array::from_fn(|i| {expr}));'
    if op in ('vmuli','vmulq','vaddq'):
        right=f'f32::from_bits(m.vu.control({21 if op=="vmuli" else 22}))'
        op=op[:-1]
    elif broadcast in 'xyzw' and op!='vmax':
        right=b+f'[{"xyzw".index(broadcast)}]'
        op=op[:-1]
    else:
        right=b+'[i]'
    acc=op in ('vadda','vsuba','vmula','vmadda','vmsuba')
    if acc:op=op[:-1]
    x=a+'[i]'
    expr={'vadd':f'{x}+{right}','vsub':f'{x}-{right}','vmul':f'{x}*{right}',
          'vmadd':f'm.vu.acc[i]+{x}*{right}','vmsub':f'm.vu.acc[i]-{x}*{right}',
          'vmax':f'{x}.max({right})','vmini':f'{x}.min({right})'}[op]
    target='m.vu.set_acc(' if acc else f'm.vu.put({d},'
    return target+f'{mask},core::array::from_fn(|i| {expr}));'

def expr(pc,op):
    w=word(pc)
    s,t,d,l=(w>>21)&31,(w>>16)&31,(w>>11)&31,(w>>6)&31
    x,y=f'm.r({s})',f'm.r({t})'
    a,b=f'm.q({s})',f'm.q({t})'
    imm=w&65535
    i=sext(imm)
    addr=f'm.addr({s},{i})'
    if op=='nop':return ''
    def reg(r,val):return f'm.put({r}, {val});'
    def quad(r,val):return f'm.putq({r}, {val});'
    def load(r,val):return f'let v = {val}; m.put({r},v);'
    def extend(val):return f'({val}) as i32 as u64'
    if op=='lui':return reg(t,extend(str(imm<<16)+'u32'))
    if op in ('ori','andi','xori'):return reg(t,x+{'ori':' | ','andi':' & ','xori':' ^ '}[op]+str(imm))
    if op=='addi':return f'if let Some(z)=({x} as i32).checked_add({i}) {{ m.put({t},z as u64); }} else {{ m.dev.service(Overflow({address(pc)})); }}'
    if op in ('addiu','daddiu'):
        val=x+f'.wrapping_add_signed({i})'
        return reg(t,extend(val) if op=='addiu' else val)
    if op in ('addu','daddu','subu','dsubu','negu'):
        method='sub' if op in ('subu','dsubu','negu') else 'add'
        val=f'{x}.wrapping_{method}({y})'
        return reg(d,val if op.startswith('d') else extend(val))
    if op in ('slt','sltu','slti','sltiu'):
        signed=not op.endswith('u')
        typ='i64' if signed else 'u64'
        rhs=f'({i}i64 as {typ})' if 'i' in op else f'({y} as {typ})'
        return reg(t if 'i' in op else d,f'(({x} as {typ}) < {rhs}) as u64')
    if op in ('and','or','xor','nor'):
        return reg(d,('!' if op=='nor' else '')+f'({x} '+{'and':'&','or':'|','xor':'^','nor':'|'}[op]+f' {y})')
    if op in ('movn','movz'):
        return 'if '+y+(' != 0' if op=='movn' else ' == 0')+' { '+reg(d,x)+' }'
    if re.fullmatch(r'd?s(ll|rl|ra)(v|32)?',op):
        bits=64 if op.startswith('d') else 32
        typ=('i' if 'ra' in op else 'u')+str(bits)
        sh=f'({x} & {bits-1})' if op.endswith('v') else str(l+(32 if op.endswith('32') else 0))
        val=f'({y} as {typ}) '+('<<' if 'll' in op else '>>')+' '+sh
        return reg(d,extend(val) if bits==32 else f'({val}) as u64')
    if op in ('mult','multu','mult1','multu1','madd'):
        typ='u32' if 'u' in op and 'multu' in op else 'i32'
        val=f'({x} as {typ} as u64).wrapping_mul({y} as {typ} as u64)'
        if op=='madd':val+='.wrapping_add((m.hi[0]<<32)|(m.lo[0]&0xffffffff))'
        return f'm.product({int(op.endswith("1"))},{d},{val});'
    if op in ('div','divu'):return f'm.divide({x} as u32,{y} as u32,{str(op=="div").lower()});'
    if re.fullmatch('m[ft](hi|lo)1?',op):
        q=f'm.{op[2:4]}[{int(op.endswith("1"))}]'
        return reg(d,q) if op.startswith('mf') else q+f' = {x};'
    if op=='mtsa':return f'm.sa={x} as u32;'
    if op=='mtsab':return f'm.sa=({x} as u32 ^ {imm}) & 15;'
    if op in ('lw','lwu','lb','lbu','lh','lhu','ld','lq'):
        size={'b':1,'h':2,'w':4,'d':8,'q':16}[op[1]]
        if size==16:return f'let v=m.read({addr}&!15,16); m.putq({t},v);'
        typ=('u' if op.endswith('u') else 'i')+str(size*8)
        return load(t,f'm.read({addr},{size}) as {typ} as u64')
    if op in ('sb','sh','sw','sd','sq'):
        sz={'b':1,'h':2,'w':4,'d':8,'q':16}[op[1]]
        return f'm.write({addr}'+('&!15' if sz==16 else '')+f',{sz},{b});'
    if op in ('lwl','lwr','ldl','ldr','swl','swr','sdl','sdr'):
        sz=8 if op[1]=='d' else 4
        args=f'{addr},{sz},{str(op[-1]=="l").lower()}'
        return f'm.merge_read({t},{args});' if op[0]=='l' else f'm.merge_store({args},{b});'
    if op in ('mfc1','mtc1','lwc1','swc1'):
        return {'mfc1':reg(t,f'm.f[{d}].to_bits() as i32 as u64'),
                'mtc1':f'm.f[{d}]=f32::from_bits({y} as u32);',
                'lwc1':f'm.f[{t}]=f32::from_bits(m.read({addr},4) as u32);',
                'swc1':f'm.write({addr},4,m.f[{t}].to_bits() as u128);'}[op]
    if op.endswith('.s') or op=='cvt.s.w':
        u,v=f'm.f[{d}]',f'm.f[{t}]'
        if op.startswith('c.'):
            return f'm.fpcond = {u} '+{'c.eq.s':'==','c.le.s':'<=','c.lt.s':'<'}[op]+f' {v};'
        if op in ('add.s','sub.s','mul.s','div.s','rsqrt.s','min.s','max.s'):
            val=f'fpu::{op[:-2]}({u},{v})'
        else:
            val={'sqrt.s':f'fpu::sqrt({v})','neg.s':'-'+u,'mov.s':u,
                 'abs.s':u+'.abs()','cvt.s.w':f'fpu::cvt_s_w({u})',
                 'cvt.w.s':'f32::from_bits('+u+' as i32 as u32)'}[op]
        return f'm.f[{l}] = {val};'
    if op in ('por','pxor','pand','pnor'):
        val=f'({a} '+{'por':'|','pxor':'^','pand':'&','pnor':'|'}[op]+f' {b})'
        return quad(d,'!'+val if op=='pnor' else val)
    if op in ('pcpyh','qfsrv','psllh','psrah','psrlh','psubw','paddh','pcgth','pmaxh','psubb','pextlw','pextlb','ppacb','pcpyld','pminh','pextuw','pextub','pcpyud'):
        args=b if op=='pcpyh' else (f'{b},{l}' if op.startswith('ps') and op[2] in 'lr' else f'{a},{b}'+(',m.sa' if op=='qfsrv' else ''))
        return quad(d,f'packed::{op}({args})')
    if op.startswith('v'):return vector(w,op)
    if op=='lqc2':return f'let v=m.read({addr}&!15,16); m.vu.put({t},15,lanes(v));'
    if op=='sqc2':return f'm.write({addr}&!15,16,bits(m.vu.get({t})));'
    if op.split('.')[0] in ('cfc2','ctc2','qmfc2','qmtc2'):
        extra='m.dev.service(Interlock); ' if op.endswith('.i') else ''
        return extra+{'cfc2':reg(t,f'm.vu.control({d}) as i32 as u64'),'ctc2':f'm.vu.set_control({d},{y} as u32);',
                      'qmfc2':quad(t,f'bits(m.vu.get({d}))'),'qmtc2':f'm.vu.put({d},15,lanes({b}));'}[op.split('.')[0]]
    if op=='mfc0':return load(t,f'm.dev.service(ReadControl({d})) as i32 as u64')
    if op=='mtc0':return f'm.dev.service(WriteControl({d},{y} as u32));'
    if op in ('ei','di'):return f'm.dev.service(Interrupts({str(op=="ei").lower()}));'
    if op=='cache':return f'm.dev.service(Cache({t},{addr}));'
    if op in ('sync','sync.p'):return f'm.dev.service(Barrier({str(op.endswith(".p")).lower()}));'
    if op in ('syscall','break'):return f'm.dev.service({"Syscall" if op=="syscall" else "Break"}({w>>6 & 0xfffff}));'
    if op=='eret':return 'return m.dev.service(ExceptionReturn);'
    raise ValueError((address(pc),op,hex(w)))

def branch(pc,w):
    s,t=w>>21&31,w>>16&31
    op=w>>26
    x,y=f'm.r({s})',f'm.r({t})'
    if op in (16,17):
        cond='m.fpcond' if op==17 else '(m.dev.service(BranchControl)!=0)'
        return ('' if t&1 else '!')+cond,bool(t&2)
    signed=f'({x} as i64)'
    if op==1:
        return signed+(' >= 0' if t&1 else ' < 0'),bool(t&2)
    return {4:f'{x} == {y}',5:f'{x} != {y}',6:f'{signed} <= 0',7:f'{signed} > 0'}[op&7],bool(op&16)

def control(p,w,kind):
    # Evaluate the branch/register before the delay slot; apply link before the slot.
    x=w>>26
    target=(p+4+4*sext(w&65535)) if kind=='branch' else (w&0x3ffffff)*4
    if kind=='branch':
        cond,likely=branch(p,w)
        return f'let take = {cond};',likely,f'if take {{ {address(target)} }} else {{ {address(p+8)} }}'
    if kind=='reg':
        code=f'let target=m.r({w>>21&31}) as u32;'
        if w&63==9:code+=f' m.put({w>>11&31},{address(p+8)});'
        return code,False,'target'
    return (f'm.put(31,{address(p+8)});' if x==3 else ''),False,address(target)

def chunks(row):
    return [(int(a,16),int(b,16)) for a,b in (part.split('-') for part in row['chunks'].split(','))]
def lid(p):return f'{p:08X}'
def translate(row,name,leaders):
    start=int(row['address'],16)
    output=[f'pub fn {name}(m: &mut Machine, pc: u32) -> u32 {{','    match pc {']
    blocks=[]
    visited=set()
    def line(p,stmt):
        visited.add(p)
        if stmt:output.append(f'            {stmt} // {lid(p)}')
    for lo,hi in chunks(row):
        p=lo
        while p<hi:
            if p in literals:
                p+=4
                continue
            begin=p
            blocks.append(begin)
            output.append(f'        {address(p)} => {{')
            while True:
                w=word(p)
                kind=flow(w)
                if kind:
                    pre,likely,target=control(p,w,kind)
                    line(p,pre)
                    slot=p+4
                    assert not flow(word(slot)) and slot not in literals,hex(slot)
                    st=expr(slot,operations[slot])
                    line(slot,('if take { '+st+' }') if likely and st else st)
                    output.append('            '+target)
                    p+=4 if slot in leaders or slot>=hi else 8
                    break
                line(p,expr(p,operations[p]))
                p+=4
                if w==0x42000018:break
                if p>=hi or p in literals or p in leaders:
                    output.append('            '+address(p))
                    break
            output.append('        }')
    output+=['        _ => unreachable!("address outside this function"),','    }','}\n']
    return '\n'.join(output),blocks,visited

def compile_one(i):
    file=DST/f'code_{i:02}.rs'
    obj=file.with_suffix('.obj')
    log=file.with_suffix('.log')
    stamp=file.with_suffix('.buildhash')
    digest=hashlib.sha256(file.read_bytes()+base_hash).hexdigest()
    if stamp.exists() and stamp.read_text()==digest and obj.exists():return
    cmd=['rustc','--edition=2021','--crate-type=lib','--emit=obj','--extern','us_machine='+str(DST/'libus_machine.rlib'),
         '-Cpanic=abort','-Copt-level=0','-Cdebug-assertions=no','-Coverflow-checks=no','-Ccodegen-units=1',
         '-o',str(obj),str(file)]
    with log.open('w') as out:
        p=subprocess.run(cmd,stdout=out,stderr=out,env={**os.environ,'RUST_MIN_STACK':'33554432'})
    if p.returncode:
        raise ValueError(log.name+': '+log.read_text(errors='replace')[:600])
    stamp.write_text(digest)
    print('compiled',obj.name,flush=True)

def generate():
    global operations,literals
    rows=read_table(DB/'functions.tsv')
    mapping={int(r['usa_addr'],16):r['retail_name'] for r in read_table(ROOT/'analysis/native-map-final/usa.tsv')}
    symbols=ROOT/'native/engine/games/slus_20909_crash_twinsanity/symbols/symbols.tsv'
    with symbols.open(encoding='utf-8-sig') as f:
        for r in csv.DictReader((s for s in f if not s.startswith('#')),delimiter='\t'):
            if r['adjudicated_name']!='-':mapping[int(r['address'],16)]=r['adjudicated_name']
    literals=set(range(0x2bed10,0x2bed20,4))
    assert all(word(a)==0x00ff00ff for a in literals)
    operations={p:decode(p) for p in range(base,base+len(data),4) if p not in literals}
    leaders={a for r in rows for a,b in chunks(r)}
    # Static targets; addresses in data include switch labels.
    for p in operations:
        w=word(p)
        kind=flow(w)
        if kind=='branch':leaders.add(p+4+4*sext(w&65535))
        if kind=='abs':leaders.add((w&0x3ffffff)*4)
        if kind:leaders.add(p+8)
    with ELF.open('rb') as f:
        elf=ELFFile(f)
        for section in ('.data','.rodata','.sdata'):
            contents=elf.get_section_by_name(section).data()
            leaders.update(v[0] for v in struct.iter_unpack('<I',contents[:len(contents)//4*4]) if v[0] in operations)
    pieces=[[] for _ in range(N)]
    covered=set()
    weights=[0]*N
    for r in rows:
        ea=int(r['address'],16)
        symbol=mapping.get(ea,r['name'])
        name=f'us_{ea:08X}_'+re.sub(r'[^A-Za-z_0-9]','_',symbol)
        code,blocks,seen=translate(r,name,leaders)
        covered.update(seen)
        idx=min(range(N),key=weights.__getitem__)
        pieces[idx].append((ea,name,code,blocks))
        weights[idx]+=len(code)
    residue={int(r['address'],16):r['kind'] for r in read_table(DB/'residue.tsv')}
    assert not set(residue)&covered
    assert set(operations)==set(residue)|covered, [hex(p) for p in sorted(set(operations)-set(residue)-covered)[:20]]
    fragments=[]
    for pc,kind in sorted(residue.items()):
        if kind=='zero':continue
        w=word(pc)
        st=expr(pc,operations[pc]) if not flow(w) else 'return m.r(31) as u32;'
        fragments.append((pc,st))
    header='#![allow(non_snake_case,unused_parens,unused_imports,unused_variables,unreachable_code)]\nuse us_machine::{*,Service::*};\n'
    table=[]
    lookup=[]
    for idx,group in enumerate(pieces):
        path=DST/f'code_{idx:02}.rs'
        with path.open('w',encoding='utf8',newline='\n') as out:
            out.write(header)
            line=header.count('\n')+1
            for p,name,code,blocks in group:
                table.append(dict(usa=lid(p),symbol=name,file=path.name,line=line,blocks=len(blocks)))
                out.write(code+'\n')
                line+=code.count('\n')+1
                lookup.extend((p,q,name,idx) for q in blocks)
            out.write(f'#[no_mangle]\npub unsafe extern "C" fn ee_dispatch_{idx:02}(ptr: *mut Machine, entry: u32, pc: u32) -> u32 {{\n    match entry {{\n')
            for p,name,_,_ in group:
                out.write(f'        {address(p)} => {name}(&mut *ptr,pc),\n')
            out.write('        _=>unreachable!(),\n    }\n}\n')
            if idx==0:
                out.write('// Unreferenced fragments kept apart from the functions.\n')
                out.write('pub fn fragment(m:&mut Machine,pc:u32)->u32 { match pc {\n')
                for p,st in fragments:
                    out.write(f'    {address(p)}=>{{ {st} }},\n')
                out.write('    _=>unreachable!(),\n} pc+4 }\n')
    table.sort(key=lambda r:r['usa'])
    write_table(DST,'functions.tsv',table)
    with (DST/'blocks.tsv').open('w',encoding='utf8') as f:
        f.write('pc\tentry\tsymbol\tshard\n')
        for p,q,name,idx in sorted(lookup,key=lambda x:x[1]):
            f.write(f'{lid(q)}\t{lid(p)}\t{name}\t{idx}\n')
    stats=dict(functions=len(rows),rust_files=N,blocks=len(lookup),code_words=len(covered),
               literal_words=len(literals),unreferenced_code_words=len(fragments),zero_fill_words=len(residue)-len(fragments),
               bytes=len(data),sha256=hashlib.sha256(data).hexdigest(),opcodes=collections.Counter(operations.values()))
    (DST/'translation.json').write_text(json.dumps(stats,indent=2),encoding='utf8')
    print({k:v for k,v in stats.items() if k!='opcodes'},flush=True)
def main():
    global base_hash
    DST.mkdir(parents=True,exist_ok=True)
    if '--build-only' not in sys.argv:generate()
    if '--source-only' in sys.argv:return
    runtime=ROOT/'ee/us_machine.rs'
    base_hash=runtime.read_bytes()+(ROOT/'ee/packed.rs').read_bytes()+(ROOT/'ee/fpu.rs').read_bytes()+subprocess.check_output(['rustc','-vV'])
    subprocess.run(['rustc','--edition=2021','--crate-type=rlib','-Cpanic=abort','-Copt-level=2',str(runtime),
                    '-o',str(DST/'libus_machine.rlib')],check=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
        list(pool.map(compile_one,range(N)))
if __name__=='__main__':main()

