"""Compara cada função emulada no ELF original e na imagem candidata."""
from pathlib import Path
import hashlib, struct, random, sys, io
import unicorn as u
from unicorn import mips_const as m
from elftools.elf.elffile import ELFFile
from build_ee import IMAGE, DEST, EXPECTED, ADDR, require

DATA=0x400000
EXIT=0x500000
def machine(path,original):
    raw=path.read_bytes()
    if original:
        require(hashlib.sha256(raw).hexdigest()==EXPECTED, 'Hash incorreto')
    cpu=u.Uc(u.UC_ARCH_MIPS,u.UC_MODE_MIPS64 | u.UC_MODE_LITTLE_ENDIAN)
    cpu.ctl_set_cpu_model(m.UC_CPU_MIPS64_MIPS64R2_GENERIC)
    cpu.mem_map(0x100000,0x500000)
    seg=ELFFile(io.BytesIO(raw)).get_segment(0)
    cpu.mem_write(seg['p_vaddr'],seg.data())
    if original:
        # No EE o MULT de três operandos também escreve rd. Unicorn emula só o MULT MIPS.
        addr=ADDR['audio_entry']+24
        word=int.from_bytes(cpu.mem_read(addr,4),'little')
        require(word & 0xfc00003f==24 and (word>>11)&31==3,'MULT do EE inesperado')
        cpu.mem_write(addr,bytes(4)) # NOP apenas na RAM isolada, MULT calculado no callback
        def mult(uc,site,size,_):
            x=uc.reg_read(m.UC_MIPS_REG_V1)
            y=uc.reg_read(m.UC_MIPS_REG_A2)
            uc.reg_write(m.UC_MIPS_REG_V1,(x*y)&0xffffffff)
        cpu.hook_add(u.UC_HOOK_CODE,mult,begin=addr,end=addr)
    return cpu

def call(cpu,name,args,ram):
    cpu.mem_write(DATA,ram)
    cpu.reg_write(m.UC_MIPS_REG_RA,EXIT)
    cpu.reg_write(m.UC_MIPS_REG_V0,0x12345678)
    for j,v in enumerate(args):
        cpu.reg_write(m.UC_MIPS_REG_A0+j,v)
    try: cpu.emu_start(ADDR[name],EXIT,count=1024)
    except u.UcError:
        print(name,args,hex(cpu.reg_read(m.UC_MIPS_REG_PC)),flush=True)
        raise
    require(cpu.reg_read(m.UC_MIPS_REG_PC)==EXIT,'Retorno inválido em '+name)
    return cpu.reg_read(m.UC_MIPS_REG_V0),cpu.mem_read(DATA,len(ram))

def verify(path):
    gen=random.Random(20909)
    orig=machine(IMAGE,True)
    new=machine(path,False)
    n=0
    for i in range(1024):
        ram=bytearray(gen.randbytes(4096))
        obj=DATA
        tab=DATA+64
        pad=DATA+2048
        struct.pack_into('<III',ram,0,tab,tab,0 if i%4==0 else pad)
        struct.pack_into('<I',ram,64,143)
        for j in range(1,12):
            flags=gen.randrange(5) | (gen.randrange(4)<<4) | (gen.randrange(1,12)<<6)
            struct.pack_into('<4BI',ram,64+8*j,*[gen.randrange(32) for _ in range(4)],flags)
        ram=bytes(ram)
        for name,args in {
            'pad_action':(obj,pad,gen.randrange(1,12),i%2),
            'pad_button':(pad,i%128,(i//128)%2),
            'pad_ready':(obj,), 'component_at':(tab,i), 'id_copy':(pad,tab),
            'matrix_row':(tab,i), 'audio_entry':(obj,i%256),
            'sample_pitch':([0,22050,44100,48000,0x7fffffff,0x80000000,0xffffffff][i] if i<7 else gen.getrandbits(32),)
        }.items():
            a=call(orig,name,args,ram)
            b=call(new,name,args,ram)
            require(a==b,f'{name}, caso {i}, {args}: {a[0]:#x} != {b[0]:#x} ou RAM diferente')
            n+=1
    print(f'{n} casos OK. V0 e bloco de dados idênticos.')
if __name__=='__main__':verify(Path(sys.argv[1]) if len(sys.argv)>1 else DEST)

