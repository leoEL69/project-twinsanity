"""Confronta a implementação Rust com o STREAM.IRX local em Unicorn."""
from pathlib import Path
from hashlib import sha256
from tempfile import TemporaryDirectory
from struct import pack, unpack, iter_unpack
import random
import subprocess
import sys

from unicorn import Uc, UC_ARCH_MIPS, UC_MODE_MIPS32, UC_MODE_LITTLE_ENDIAN, UC_HOOK_CODE
from unicorn.mips_const import (UC_MIPS_REG_A0, UC_MIPS_REG_A1, UC_MIPS_REG_A2,
                                 UC_MIPS_REG_A3, UC_MIPS_REG_V0, UC_MIPS_REG_SP,
                                 UC_MIPS_REG_RA, UC_MIPS_REG_PC)

BASE = Path(__file__).resolve().parents[1]
SOURCE = BASE / "src" / "iop.rs"
IRX = BASE / "original" / "CRASH6" / "SYS" / "STREAM.IRX"
HASH = "96ef95beac5173873c93073ea394b9dd245f1fae06cf18615dcb8d20efef6760"
STOP = 0xff000
STACK = 0x80000
REGS = [UC_MIPS_REG_A0, UC_MIPS_REG_A1, UC_MIPS_REG_A2, UC_MIPS_REG_A3]
RUNNER = r'''
#[path=r"@SOURCE@"] mod iop;
use iop::*;
struct Recorder;
impl Device for Recorder {
    fn call(&mut self, addr:u32, args:&[u32], tail:Option<&[u16]>) -> u32 {
        print!("{} {}", addr,tail.map_or(-1,|x| x.len() as i32));
        for x in args {print!(" {x}");}
        println!();
        0
    }
}
fn main(){
    let mut heap=SfxHeap::new(0x5010).unwrap();
    for line in std::io::stdin().lines() {
        let line=line.unwrap();
        let mut fields=line.split_whitespace();
        let cmd=fields.next().unwrap();
        let v:Vec<u32>=fields.map(|w| w.parse().unwrap()).collect();
        match cmd {
            "rpc"=>{
                let mut state=Streamer::default();
                let words:Vec<u16>=v.iter().map(|w|*w as u16).collect();
                state.rpc(0,&words,&mut Recorder).unwrap();
                print!("g {} {} {} {} {} {} {} {} {} {} {}",state.stream_count,state.next,
                         state.mode,state.next_arg,state.pending_size,state.globals[0],state.globals[1],
                         state.globals[2],state.globals[3],state.pending[0].unwrap_or(0),
                         state.pending[1].unwrap_or(0));
                for n in state.core_limits.into_iter().chain(state.core_masks){print!(" {n}");}
                for n in state.voice_param {print!(" {n}");}
                println!();
            }
            "abs"=>println!("{}",abs_iop(v[0] as i32) as u32),
            "pcm"=>{
                let src:Vec<u8>=v.iter().map(|w|*w as u8).collect();
                let mut out=vec![0;src.len()];
                assert!(split_stereo(&src,&mut out));
                for byte in out {print!("{byte:02x}");}
                println!();
            }
            "heap"=>{
                let id=v[1] as i32;
                let status=match v[0]{
                    0=>heap.allocate(v[2],id).map_or(-1,|b| i32::from(b.slot)),
                    1=>heap.release(id),
                    2=>heap.lock(id),
                    3=>heap.unlock(id),
                    4=>{heap.compact_one(&[]);0}
                    _=>unreachable!()
                };
                print!("{}",status as u32);
                for b in heap.blocks() {
                    print!(" {} {} {} {}",b.slot,b.address,b.size,b.owner.unwrap_or(-1));
                }
                println!();
                let mut report=[0;512];
                heap.write_report(&mut report,0,false);
                for n in report {print!("{n} ");}
                println!();
            }
            _=>unreachable!()
        }
        println!("#");
    }
}
'''


def mips(code):
    u = Uc(UC_ARCH_MIPS, UC_MODE_MIPS32 | UC_MODE_LITTLE_ENDIAN)
    u.mem_map(0, 0x100000)
    u.mem_write(0, code)
    return u


def run(u, entry, *arguments):
    u.reg_write(UC_MIPS_REG_SP, STACK)
    u.reg_write(UC_MIPS_REG_RA, STOP)
    for r, a in zip(REGS, arguments):
        u.reg_write(r, a)
    u.emu_start(entry, STOP, count=200000)
    assert u.reg_read(UC_MIPS_REG_PC) == STOP
    return u.reg_read(UC_MIPS_REG_V0)


def word(u, addr):
    return unpack("<I", u.mem_read(addr, 4))[0]


def rpc(code, words, result):
    u = mips(code)
    calls = []
    # Os destinos JAL do switch são substituídos por doubles de retorno 0.
    # Mantemos o interceptor 0x12504 e o alocador em MIPS.
    def trace(machine, pc, size, _):
        args = [machine.reg_read(r) for r in REGS]
        sp = machine.reg_read(UC_MIPS_REG_SP)
        args.extend(unpack("<3I", machine.mem_read(sp+16, 12)))
        calls.append((pc, args, sp + 32))
        machine.reg_write(UC_MIPS_REG_V0, 0)
        machine.reg_write(UC_MIPS_REG_PC, machine.reg_read(UC_MIPS_REG_RA))
    targets = {(x & 0x3ffffff) << 2 for x, in
               iter_unpack("<I", code[0x8d28:0x9bcc]) if x >> 26 == 3}
    translated = {0x12504, 0x8bf4, 0xa078, 0xa0a0, 0xb7ec, 0xb80c, 0xb840, 0x64c4, 0xb87c,
                  0x108bc, 0x1090c, 0x1095c, 0x109ac, 0x109fc, 0x11030, 0x11144, 0x111c4, 0x117c4}
    targets |= {0x129d8, 0x12b60, 0x12ae4, 0x12b04, 0x12ac4, 0x12a94, 0x12ab4, 0x12adc}
    for addr in targets - translated:
        u.hook_add(UC_HOOK_CODE, trace, begin=addr, end=addr)
    u.mem_write(0x30000, pack(f"<{len(words)}H", *words))
    assert run(u, 0x64cc, 0, 0x30000, len(words)*2) == 0x14a90
    assert len(calls) == len(result)-1, (words, calls, result)
    for observed, expected in zip(calls, result[:-1]):
        addr, args, buf = observed
        target, tail, *values = map(int, expected.split())
        assert (addr, args[:len(values)]) == (target, values), (words, observed, expected)
        if tail >= 0:
            assert args[len(values)] == buf + (len(words)-4-tail)*2
    addresses = (0x12ef4, 0x12f38, 0x12f30, 0x12ef8, 0x13390, 0x132ac,
                 0x132b8, 0x132e0, 0x13314, 0x1337c, 0x133cc, 0x12e84, 0x12e88, 0x12e3c, 0x12e40)
    actual = [word(u, a) for a in addresses] + list(unpack("<48H", u.mem_read(0x13110, 96)))
    expected = list(map(int, result[-1].split()[1:]))
    assert actual == expected, (words, actual, expected)


def check_heap(u, params, result):
    op, owner, size = params
    if op == 0:
        status = run(u, 0x11b6c, size, owner)
    elif op == 4:
        run(u, 0x12014)
        status = 0
    else:
        status = run(u, (0, 0x124ac, 0x12414, 0x12478)[op], owner)
    observed = [status]
    cursor = word(u, 0x13404)
    for _ in range(512):
        addr, count, key, nxt, prev, used = unpack("<IIihhh", u.mem_read(0x1e460+cursor*20, 18))
        observed.extend([cursor, addr, count, key if used else -1])
        if nxt == -1:
            break
        cursor = nxt
    expected = list(map(int, result[0].split()))
    assert expected == observed, (params, expected, observed)
    u.mem_write(0x14a90, bytes(2048))
    run(u, 0x126b4, 0)
    assert unpack("<512I", u.mem_read(0x14a90, 2048)) == tuple(map(int, result[1].split()))


def main():
    raw = IRX.read_bytes()
    if sha256(raw).hexdigest() != HASH:
        raise ValueError("Esta verificação requer a edição USA de STREAM.IRX.")
    code = raw[0xa0:0xa0+0x13328]
    rng = random.Random(20909)
    cases = []
    for opcode in [*range(116), 0x101, 0x102, 0x103, 0x104, 0x105, 0xffff]:
        for n in range(2):
            args = [rng.randrange(65536) for _ in range(9)]
            args[0] = (5, 25)[n]
            if opcode in {65, 91, 92, 93, 94, 95}:
                args[0] = {65:[0,1], 91:[0x1300,0x1c00], 92:[0x1200,0x1300],
                           93:[0x2200,0x2300], 94:[0x14,0x16], 95:[0xffff,123]}[opcode][n]
            if opcode == 14:
                args[:2] = [0, 0x5010]
            if opcode == 19 and n == 1:
                args[1] = 0
            cases.append(("rpc", [0, 1, opcode, len(args), *args]))
    for value in [0, 1, 0xffffffff, 0x80000000, 0x7fffffff, *[rng.getrandbits(32) for _ in range(64)]]:
        cases.append(("abs", [value]))
    for blocks in (1, 2, 5, 16):
        cases.append(("pcm", list(rng.randbytes(1024*blocks))))
    for op in [[0, 2, 128], [0, 3, 9000], [1, 2, 0], [4, 0, 0], [2, 3, 0], [3, 3, 0]]:
        cases.append(("heap", op))
    for i in range(250):
        cases.append(("heap", [rng.choice([0, 0, 1, 1, 2, 3, 4]), rng.randint(1, 20), rng.randint(1, 100000)]))
    with TemporaryDirectory() as output:
        temp = Path(output)
        src = temp / "test.rs"
        exe = temp / ("test.exe" if sys.platform == "win32" else "test")
        src.write_text(RUNNER.replace("@SOURCE@", str(SOURCE)), encoding="utf-8")
        subprocess.run(["rustc", "--edition=2024", "-Adead_code", str(src), "-o", str(exe)], check=True)
        commands = "".join(name+" "+" ".join(map(str, params))+"\n" for name, params in cases)
        out = subprocess.run([str(exe)], input=commands, text=True, stdout=subprocess.PIPE, check=True)
        results = out.stdout.split("#\n")[:-1]
    machine = mips(code)
    machine.mem_write(0x13324, b"\x65")
    machine.mem_write(0x13348, b"\xff"*4)
    run(machine, 0x11aec)
    # A transferência de hardware é externa ao gerenciamento de blocos.
    def skip_copy(cpu, pc, size, _):
        cpu.reg_write(UC_MIPS_REG_PC, cpu.reg_read(UC_MIPS_REG_RA))
    machine.hook_add(UC_HOOK_CODE, skip_copy, begin=0x11f24, end=0x11f24)
    for (name, params), rows in zip(cases, results, strict=True):
        lines = rows.splitlines()
        if name == "rpc":
            rpc(code, params, lines)
        elif name == "abs":
            assert run(machine, 0x1c4, *params) == int(rows)
        elif name == "pcm":
            machine.mem_write(0x30000, bytes(params))
            run(machine, 0, 0x30000, 0x40000, len(params)//1024)
            assert machine.mem_read(0x40000, len(params)) == bytes.fromhex(rows)
        elif name == "heap":
            check_heap(machine, params, lines)
    for name in ("rpc", "abs", "pcm", "heap"):
        print(name, sum(k == name for k, _ in cases), "OK")
    print(len(cases), "OK")


if __name__ == "__main__":
    main()
