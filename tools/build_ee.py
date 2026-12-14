"""Compila as funções Rust sem libc e gera um novo ELF sem alterar o original."""
from pathlib import Path
from elftools.elf.elffile import ELFFile
from elftools.elf.relocation import RelocationSection
import sys, os, csv, struct, json, hashlib, subprocess as sp, shutil, io

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT/'target/ee'
IMAGE = ROOT/'original/SLUS_209.09'
EXPECTED = '8d114879fb704d328394771aec6276136bdb4ecf4c5f8de06139b7b42974038f'
DEST = ROOT/'game/Twinsanity.elf'
# Entradas de funções confirmadas em analysis/ee/functions.tsv, para este hash exato.
ADDR = {
    'pad_action': 0x2B2FE8, 'pad_button': 0x2B3548, 'component_at': 0x192118,
    'matrix_row': 0x11C0A8, 'id_copy': 0x11C258, 'audio_entry': 0x2AD530,
    'sample_pitch': 0x1E7480, 'pad_ready': 0x2B35A0,
}
def require(cond, msg):
    if not cond:
        raise RuntimeError(msg)

def compile_ee():
    TARGET.mkdir(exist_ok=True,parents=True)
    sysroot=Path(sp.check_output(['rustc','--print','sysroot'],text=True).strip())
    src=Path(os.getenv('RUST_LIBRARY',sysroot/'lib/rustlib/src/rust/library'))
    # O núcleo pode ser recompilado localmente com rust-src, sem trocar a toolchain padrão.
    flags=['rustc','--target','mipsel-unknown-none','-Ctarget-cpu=mips2',
           '-Ctarget-feature=-mips32r2,+soft-float,+noabicalls','-Copt-level=z',
           '-Cpanic=abort','--crate-type','rlib','--edition=2024','--cap-lints','allow']
    def rust(*args):
        sp.run(flags+list(args),cwd=ROOT,env=dict(os.environ,RUSTC_BOOTSTRAP='1'),check=True)
    core=TARGET/'libcore.rlib'
    stamp=TARGET/'rustc.txt'
    version=sp.check_output(['rustc','-vV'],text=True) + ' '.join(flags)
    if not (core.exists() and stamp.exists() and stamp.read_text()==version):
        require((src/'core/src/lib.rs').exists(),'Instale rust-src ou defina RUST_LIBRARY para a pasta library da mesma versão do rustc.')
        rust('--crate-name','core',src/'core/src/lib.rs','-o',core)
        stamp.write_text(version)
    flags.extend(['--extern','core='+str(core)])
    builtins=TARGET/'libcompiler_builtins.rlib'
    rust('--crate-name','compiler_builtins','ee/builtins.rs','-o',builtins)
    rust('--crate-name','twinsanity_ee','ee/lib.rs','--extern','compiler_builtins='+str(builtins),
         '-L',TARGET,'--emit=obj=target/ee/routines.o,asm=target/ee/routines.s')
    with (TARGET/'routines.o').open('rb') as fp:
        obj=ELFFile(fp)
        require(obj.little_endian and obj['e_machine']=='EM_MIPS','Objeto não é MIPS LE')
        for s in obj.iter_sections():
            if isinstance(s,RelocationSection):
                require(not obj.get_section(s['sh_info']).name.startswith('.text'),'Referência externa em código')
        code={name:obj.get_section_by_name('.text.'+name).data() for name in ADDR}
    return code

def build():
    raw=bytearray(IMAGE.read_bytes())
    require(hashlib.sha256(raw).hexdigest()==EXPECTED,'ELF de outra revisão. Nenhuma substituição feita.')
    elf=ELFFile(io.BytesIO(raw))
    seg=elf.get_section_by_name('.text')
    def offset(ea):return ea-seg['sh_addr']+seg['sh_offset']
    with (ROOT/'analysis/ee/functions.tsv').open(encoding='utf-8',newline='') as fp:
        functions={int(r['address'],16):r for r in csv.DictReader(fp,delimiter='\t')}
    code=compile_ee()
    spans={}
    for name,ea in ADDR.items():
        r=functions[ea]; end=int(r['end_exclusive'],16)
        require(r['chunks']==f'{ea:08X}-{end:08X}', 'As funções devem ser contíguas')
        spans[name]=end-ea
    # As versões que excedem a função original ficam no espaço liberado dentro de pad_action.
    free=ADDR['pad_action']+len(code['pad_action'])
    limit=ADDR['pad_action']+spans['pad_action']
    require(free<=limit,'pad_action não cabe')
    manifest=[]
    for name,ea in ADDR.items():
        slot=spans[name]; body=code[name]
        site=ea
        require(len(body)>0 and len(body)%4==0 and slot>=8,'Tamanho inválido')
        at=offset(ea)
        raw[at:at+slot]=bytes(slot)
        if len(body)>slot:
            require(free+len(body)<=limit and ea>>28==free>>28,'Sem espaço MIPS para '+name)
            site=free
            raw[at:at+8]=struct.pack('<II',0x08000000|(site>>2),0) # j + nop
            free+=len(body)
        raw[offset(site):offset(site)+len(body)]=body
        manifest.append(dict(name=name,entry=f'{ea:08X}',location=f'{site:08X}',original_size=slot,
                             size=len(body),sha256=hashlib.sha256(body).hexdigest()))
        print(name, f'{ea:08X} -> {site:08X}',len(body), 'bytes')
    require(len(raw)==IMAGE.stat().st_size,'Tamanho do executável alterado')
    DEST.parent.mkdir(exist_ok=True)
    out=TARGET/'candidate.elf'
    out.write_bytes(raw)
    sp.run([sys.executable,ROOT/'tools/verify_ee.py',out],cwd=ROOT,check=True)
    out.replace(DEST)
    info=dict(source=EXPECTED,sha256=hashlib.sha256(raw).hexdigest(),functions=manifest)
    (DEST.parent/'build.json').write_text(json.dumps(info,indent=2)+'\n')
    shutil.copyfile(TARGET/'routines.s',DEST.parent/'routines.s')
    print('OK',DEST)
if __name__=='__main__': build()
