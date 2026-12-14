"""Valida as decisões de menu contra o ELF original em cópias locais dos estados."""
from pathlib import Path
import ctypes
import struct
import subprocess
import tempfile
import zipfile
import unicorn as uc
from unicorn import mips_const as reg

ROOT = Path(__file__).resolve().parents[1]
ELF = (ROOT / "original/SLUS_209.09").read_bytes()
TIME = 0x323534
RETURN = 0x100000

def snapshot(name):
    file = ROOT / f"game/{name}.p2s"
    with zipfile.ZipFile(file) as z:
        info = z.getinfo("eeMemory.bin")
        if info.compress_type != 93:
            return z.read(info)
    lib = ctypes.CDLL(str(ROOT / "runtime/zstd.dll"))
    decompress = lib.ZSTD_decompress
    decompress.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t]
    decompress.restype = ctypes.c_size_t
    with file.open("rb") as src:
        src.seek(info.header_offset + 26)
        src.seek(sum(struct.unpack("<HH", src.read(4))), 1)
        data = src.read(info.compress_size)
    out = ctypes.create_string_buffer(info.file_size)
    if decompress(out, info.file_size, data, len(data)) != 32*1024*1024:
        raise ValueError("Tamanho inesperado da RAM EE")
    return out.raw

class Machine:
    def __init__(self, name):
        ram = snapshot(name)
        self.cpu = uc.Uc(uc.UC_ARCH_MIPS, uc.UC_MODE_MIPS64 | uc.UC_MODE_LITTLE_ENDIAN)
        self.cpu.ctl_set_cpu_model(reg.UC_CPU_MIPS64_5KF)
        self.cpu.mem_map(0, len(ram))
        self.cpu.mem_write(0, ram)
        # Usar as instruções da mídia mesmo em saves gerados com funções recompiladas.
        self.cpu.mem_write(0x100000, ELF[0x1000:0x1daa08])
        self.cpu.reg_write(reg.UC_MIPS_REG_GP, 0x3114f0)
        self.cpu.hook_add(uc.UC_HOOK_CODE,lambda cpu, addr, size, data: cpu.emu_stop(),begin=0x17774C,end=0x17774C)
        self.root = self.read(0x30950c)
        self.pad = self.read(self.root + 0x34)
        self.manager = self.root + 1488
        self.panel = self.manager + 1861*4
        self.menu = self.read(self.panel + 164)
        self.flags = self.read(self.root, 8)
        self.now = self.read(TIME)
        print(name, hex(self.root), "estado", (self.flags>>44)&63, "anterior", (self.flags>>38)&63, "pendente", (self.flags>>50)&63)
        if self.read(0x3097dc) != 0x460ca000:
            raise ValueError("Frequência diferente de 9.000")
    def read(self, addr, size=4):
        return int.from_bytes(self.cpu.mem_read(addr, size), 'little')
    def put(self, addr, value, size=4):
        self.cpu.mem_write(addr, (value % (1 << (size*8))).to_bytes(size, 'little'))
    def external(self, address, answer=0):
        # JR RA / ADDIU V0, ZERO, resposta. Só em memória temporária do Unicorn.
        self.cpu.mem_write(address, struct.pack("<II", 0x03e00008, 0x24020000 | (answer & 65535)))
    def call(self, address, *args, stop=RETURN):
        regs = (reg.UC_MIPS_REG_A0, reg.UC_MIPS_REG_A1, reg.UC_MIPS_REG_A2, reg.UC_MIPS_REG_A3)
        for register, value in zip(regs, args):
            self.cpu.reg_write(register, value)
        self.cpu.reg_write(reg.UC_MIPS_REG_RA, RETURN)
        self.cpu.reg_write(reg.UC_MIPS_REG_SP, 0x1ff0000)
        self.cpu.emu_start(address, RETURN, count=10000)
        pc = self.cpu.reg_read(reg.UC_MIPS_REG_PC)
        if pc != stop:
            raise RuntimeError(f"{address:#x} interrompida em {pc:#x}")
        return self.cpu.reg_read(reg.UC_MIPS_REG_V0) & 0xffffffff

def setup(m):
    for address in (
         0x177f28,0x259bc0,0x259b20,0x167d38,0x168810,0x177a90,0x17c0c8,
         0x181438,0x181400,0x18c0b8,0x2a11d0,0x1685c0,0x173040,
         0x11bf10,0x192118,0x1e5e70,0x27dec0,0x203f88,0x2afbc8,0x176260,
    ): m.external(address)
    m.external(0x1f0e68,0)
    m.put(0,0)
    m.external(0x259af0,0)
    m.external(0x2afb18,1)
    m.put(m.root+1408,0)

HELPER = r'''
#[path="src/pad.rs"]
mod pad;
#[path="src/menu.rs"]
mod menu;
use menu::*;
use pad::Buttons;
use std::io::{self, BufRead};
fn main(){
    for line in io::stdin().lock().lines(){
        let values:Vec<u64> = line.unwrap().split_whitespace().map(|s|s.parse().unwrap()).collect();
        let v = |i:usize| values[i] as u32;
        let b = Buttons {current:v(1), previous:v(2)};
        match v(0) {
            0 => {
                let cmd=Commands::read(b,v(3)!=0);
                let mut pos=v(4) as u8;
                let code=match choose(&mut pos,cmd){
                    None=>0,Some(Choice::New)=>1,Some(Choice::Load)=>2,Some(Choice::Options)=>3,Some(Choice::Back)=>4
                };
                println!("{} {} {} {}",cmd.pressed,cmd.held,pos,code);
            }
            1 => println!("{}",pause_page(v(3) as u8,v(4) as u8,v(5)!=0,b)),
            2 => {
                let mut state=Menu{flags:values[3],frame:v(4),entered_frame:v(5),entered_at:v(6) as i32,
                    hud_delay:v(7) as i32,movie_delay:v(8) as i32,movie_id:v(9) as i32,movie_frame:v(10),
                    ..Menu::default()};
                let signal=Signals{buttons:b,now:v(11) as i32,new_game_panel_ready:v(12)!=0,
                    movie:if v(13)!=0 {MovieStatus::Playing} else {MovieStatus::Finished},
                    ..Signals::default()};
                state.leaving_menu=v(14)!=0;
                state.step(signal);
                println!("{} {} {} {} {} {} {} {}",state.flags,state.frame,state.entered_frame,
                    state.entered_at as u32,state.hud_delay as u32,state.movie_delay as u32,
                    state.movie_id as u32,state.movie_frame);
            }
            3 => {
                let mut words=[0u32;3408];
                for (i,offset) in PANEL_ORDER.into_iter().enumerate(){words[offset]=v(i+3);}
                println!("{}",active_panel(&words).unwrap_or(0));
            }
            4 => {
                let mut state=Menu{flags:values[3],cursor:v(4) as u8,..Menu::default()};
                state.step(Signals{buttons:b,main_panel:true,..Signals::default()});
                println!("{}",state.flags);
            }
            5 => {
                let mut state=Menu{flags:values[3],..Menu::default()};
                let result = match v(4) {
                     0 => Transfer::Busy,
                     1 => Transfer::Failed,
                     n => Transfer::Success { retry: n == 3 },
                };
                state.step(Signals{transfer:result,..Signals::default()});
                println!("{}",state.flags);
            }
            _ => unreachable!()
        }
    }
}
'''
def cases():
    for name in ("Titulo", "Menu", "Praia"):
        m=Machine(name)
        setup(m)
        root=m.root
        order=[1781,3407,1861,3161,3204,3247,3290,1701,1951,1994,2074,2503,2339,2583]
        fields=[m.read(m.manager+4*i) for i in order]
        for combination in [fields]+[[3 if i>=j else 1 for i in range(14)] for j in range(15)]:
            for i,val in zip(order,combination):
                m.put(m.manager+4*i,val)
            address=m.call(0x171740,m.manager)
            yield [3,0,0]+combination,[(address-m.manager)//4 if address else 0]
        for i,val in zip(order,fields):
            m.put(m.manager+4*i,val)

        if name=="Menu":
            cmd=m.read(m.panel+152)
            cursor=m.read(m.menu+12)
            m.external(0x1639a8,0x5555)
            for key in range(128):
                for old in (0,key):
                    mask=lambda k: sum(((k>>j)&1)<<bit for j,bit in enumerate([5,4,22,8,1,2,11]))
                    current,previous=mask(key),mask(old)
                    m.put(m.pad,current)
                    m.put(m.pad+4,previous)
                    m.put(cmd+4,0)
                    m.call(0x257cc0,cmd,m.pad,1)
                    for i in range(3):
                        m.put(cursor,i,1)
                        m.put(m.menu+20,0x9f7c3000)
                        # Ação Opções fica no subsistema de configuração. Apenas registrar o despacho.
                        result=m.call(0x257778,m.menu,cmd,0,0)
                        code={0:0,m.menu+0x50:1,m.menu+0xa4:2,0x5555:3,0x3b6b50:4}[result]
                        yield [0,current,previous,1,i],[m.read(cmd+4,1),m.read(cmd+5,1),m.read(cursor,1),code]
            for i,address in enumerate([0x1664a0,0x166430]):
                m.put(root,m.flags,8)
                m.call(address,m.menu)
                yield [4,1<<5,0,m.flags,i],[m.read(root,8)]

            # Fases da operação assíncrona em 0x173238 e 0x175E20.
            manager=m.read(0x309724)
            for status in range(4):
                flags=m.flags | 5<<59
                m.put(root,flags,8)
                m.put(m.pad,0)
                m.put(m.pad+4,0)
                m.put(manager, [3,0,0,1<<28][status])
                m.put(manager+4,16 if status>=2 else 0)
                m.call(0x177168,root,0,stop=0x17774c)
                yield [5,0,0,flags,status],[m.read(root,8)]
            m.put(manager,0)
            m.put(manager+4,16)

        if name=="Praia":
            for progress in range(32):
                m.put(root+1268,progress<<26)
                for page in [1,2,7,8,9,10,11,12]:
                    m.put(root,page<<27)
                    for bits in (0,1<<16,1<<17,1<<19,1<<20,9<<16):
                        m.put(m.pad,bits)
                        m.put(m.pad+4,0)
                        yield [1,bits,0,page,progress,0],[m.call(0x176470,root)]

        states={"Titulo":[7,10,11,14],"Menu":[8],"Praia":[12,17]}[name]
        for state in states:
            for i in range(32):
                current=[0,1<<22,1<<5,1<<22][i%4]
                previous=current if i%4==3 else 0
                entering=i>=28
                elapsed=[0,2249,2250,5400,5401,449999,450000,450001][i//4]
                flags=(m.flags & ~(63<<44)) | state<<44
                if entering:
                    flags=(flags & ~(63<<50)) | state<<50
                if state==11:
                    flags=(flags & ~(63<<38)) | 14<<38
                if state==14:
                    flags=(flags & ~(63<<38)) | (7 if i%2 else 10)<<38
                playing=int(i%3==0)
                active=state==14 and i%3!=1
                leaving=state==8 and i%3==1
                if state==8: m.put(m.panel+164,0x3b6b50 if leaving else m.menu)
                m.put(m.pad,current)
                m.put(m.pad+4,previous)
                m.put(root,flags,8)
                m.put(root+2008,0x11a0000)
                m.put(0x11a0000,3 if i%2==1 else 1)
                if state==14: m.put(m.read(0x309720),playing<<13)
                offsets=[16,24,28,12,84,88,20]
                values=[100,24,5000,2250,4500,1,60 if active else 0]
                for off,value in zip(offsets,values):m.put(root+off,value)
                m.put(TIME,5000+elapsed)
                m.call(0x177168,root,0,stop=0x17774c)
                yield [2,current,previous,flags,*values,5000+elapsed,i%2,playing,int(leaving)],[m.read(root,8)]+[m.read(root+off) for off in offsets]

def main():
    vectors=list(cases())
    data="".join(" ".join(map(str,row))+"\n" for row,_ in vectors)
    with tempfile.TemporaryDirectory() as folder:
        exe=Path(folder)/"verify_menu.exe"
        subprocess.run(["rustc","--edition=2024","-Adead_code","-","-o",exe],input=HELPER,text=True,cwd=ROOT,check=True)
        output=subprocess.check_output([exe],input=data,text=True).splitlines()
    errors=[]
    for (row,expected),line in zip(vectors,output,strict=True):
        got=list(map(int,line.split()))
        if got!=expected: errors.append((row,expected,got))
    if errors:
        raise AssertionError(f"{len(errors)} divergências, primeiras {errors[:6]}")
    print(f"OK. {len(vectors)} vetores, {sum(len(r) for _,r in vectors)} campos.")

if __name__ == "__main__":
    main()

