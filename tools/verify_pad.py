"""Compara src/pad.rs com código de SLUS_209.09 usando Unicorn MIPS64."""
from pathlib import Path
import random
import struct
import subprocess
import tempfile
import unicorn as uc
from unicorn import mips_const as reg

ROOT = Path(__file__).resolve().parents[1]
ELF = ROOT / "original/SLUS_209.09"
# Compilar a própria implementação, sem reescrever as fórmulas no oráculo.
HELPER = r'''
#[path = "src/pad.rs"]
mod pad;
use pad::{Buttons, Binding, Report, mapped};
use std::io::{Read, Write};
fn main() {
    let mut input = Vec::new();
    std::io::stdin().read_to_end(&mut input).unwrap();
    let mut out = std::io::BufWriter::new(std::io::stdout().lock());
    for row in input.chunks_exact(48) {
        let word = |i:usize| u32::from_le_bytes(row[i..i+4].try_into().unwrap());
        let packet = Report(row[0..20].try_into().unwrap());
        let state = Buttons { current: word(20), previous: word(24) };
        let binding = |i:usize| Binding {
            bits: row[i..i+4].try_into().unwrap(), flags: word(i+4)
        };
        let table = [binding(28), binding(36)];
        let edge = row[44] != 0;
        let filtered = row[45] != 0;
        let bit = u32::from(row[46]);
        let mut emit = |v:u32| out.write_all(&v.to_le_bytes()).unwrap();
        emit(state.active(bit,edge) as u32);
        emit(mapped(&table,0,state,edge).unwrap() as u32);
        let edges = packet.edges(state.previous as u16);
        emit(u32::from(edges.held));
        emit(u32::from(edges.pressed));
        emit(u32::from(edges.released));
        for axis in packet.integer_axes(filtered) {emit(axis as u32);}
        for id in 0..=24 {emit(packet.strength(id).to_bits());}
        for id in 0..=6 {emit(packet.axis(id).to_bits());}
        emit(packet.logical_mask());
        emit(pad::mapped_strength(&table,0,state,&packet).unwrap().to_bits());
        let axis = pad::AxisBinding{
            sources: Binding { bits: table[0].bits.map(|b| b%6), flags: table[0].flags },
            dead_zone: if filtered { 0.25 } else { 0.0 },
            scale: 1.5,
        };
        emit(axis.read(&table,state,&packet).unwrap().to_bits());
        let mut port = pad::Port {
            stage: u32::from(row[47] % 10),
            mode: 4,
            flags: row[47] / 10 % 2,
            ..pad::Port::default()
        };
        let mut wait = if row[47] % 31 == 30 { 5 } else { 0 };
        let mut replies = row[..3].iter();
        let status = port.poll(&mut wait, |_, _| *replies.next().unwrap() as i32);
        emit(port.stage);
        emit(port.mode as u32);
        emit(port.flags as u32);
        emit(wait as u32);
        emit(status as u32);
    }
}
'''

def vectors():
    rng = random.Random(20909)
    for i in range(512):
        packet = bytearray(rng.randbytes(20))
        if i < 256:
            # Todas as 256 possibilidades em cada byte de pressão e eixo.
            for j in range(4, 20):
                packet[j] = (i + j * 37) & 255
        elif i < 384:
            packet[8] = packet[10] = 0
        else:
            packet[8:12] = bytes(4)
        flags = (i % 5) | ((i // 5 % 4) << 4) | (1 << 6)
        packet[0] = 6 if i % 7 else (i//7)%8
        packet[1] = rng.choice([0, 1, 2, 4, 7])
        packet[2] = rng.choice([0, 1, 2, 4, 7])
        yield (bytes(packet) + rng.randbytes(8) + bytes(v%24 for v in rng.randbytes(4)) + struct.pack("<I", flags)
               + rng.randbytes(4) + struct.pack("<I", rng.randrange(5))
               + bytes((i % 2, (i >> 1) % 2, (i // 2) % 256, i%256)))

class Oracle:
    def __init__(self):
        elf = ELF.read_bytes()
        if elf[:6] != b"\x7fELF\x01\x01":
            raise ValueError("esperado um ELF32 little-endian")
        phoff = struct.unpack_from("<I", elf, 28)[0]
        kind, offset, base, _, size = struct.unpack_from("<5I", elf, phoff)
        if kind != 1 or base != 0x100000:
            raise ValueError("segmento inesperado")
        self.cpu = uc.Uc(uc.UC_ARCH_MIPS, uc.UC_MODE_MIPS64 | uc.UC_MODE_LITTLE_ENDIAN)
        self.cpu.mem_map(base, 0x400000)
        self.cpu.mem_write(base, elf[offset:offset + size])
        self.cpu.reg_write(reg.UC_MIPS_REG_RA, base)
        self.cpu.reg_write(reg.UC_MIPS_REG_S0, 0x410000)
        self.cpu.reg_write(reg.UC_MIPS_REG_SP, 0x480000)
        self.cpu.mem_write(0x420004, struct.pack("<2I", 0x430000, 0x440000))

        # Dublês locais de libpad para a fase de negociação. Apenas a memória
        # temporária do emulador muda. As funções em teste ficam intactas.
        self.cpu.reg_write(reg.UC_MIPS_REG_GP, 0x460000)
        for entry in (0x2C2C30, 0x2C2EE8, 0x2C3020, 0x2C2D68, 0x2C2DC8,
                      0x2C31A0, 0x2C33D8, 0x2C3438):
            # lw v0,0(t8) / jr ra / addiu t8,t8,4
            self.cpu.mem_write(entry, struct.pack("<III", 0x8f020000, 0x03e00008, 0x27180004))

    def call(self, function, *args, floating=False):
        regs = (reg.UC_MIPS_REG_A0, reg.UC_MIPS_REG_A1, reg.UC_MIPS_REG_A2, reg.UC_MIPS_REG_A3)
        for r, value in zip(regs, args):
            self.cpu.reg_write(r, value)
        self.cpu.emu_start(function, 0x100000, count=1024)
        if self.cpu.reg_read(reg.UC_MIPS_REG_PC) != 0x100000:
            raise RuntimeError(f"retorno incompleto em {function:#x}")
        result = reg.UC_MIPS_REG_F0 if floating else reg.UC_MIPS_REG_V0
        return self.cpu.reg_read(result) & 0xffffffff

    def outputs(self, row):
        edge, filtered, bit, scenario = row[44:48]
        self.cpu.mem_write(0x400000, row[20:28] + struct.pack("<I", 0x410000))
        self.cpu.mem_write(0x430000, row[28:44])
        yield self.call(0x2B3548, 0x400000, bit, edge)
        yield self.call(0x2B2FE8, 0x420000, 0x400000, 0, edge)

        self.cpu.mem_write(0x410574, row[:20])
        previous = int.from_bytes(row[24:26], 'little')
        self.cpu.mem_write(0x410560, struct.pack("<4I", previous, 0, 0, 1 | filtered << 3))
        # Trecho inteiro de sub_2B2558 após a leitura de um pacote válido.
        self.cpu.emu_start(0x2B29DC, 0x2B2B88, count=200)
        yield from struct.unpack("<3I", self.cpu.mem_read(0x410560, 12))
        yield from struct.unpack("<4I", self.cpu.mem_read(0x410510, 16))
        mask = 0
        for i in range(25):
            bits = self.call(0x2B19D0, 0x400000, i, floating=True)
            yield bits
            if bits > 0x3d4ccccd:
                mask |= 1 << i
        for i in range(7):
            yield self.call(0x2B1F50, 0x400000, i, floating=True)
        yield mask
        yield self.call(0x2B3128, 0x420000, 0x400000, 0, floating=True)
        axes = bytes(v%6 for v in row[28:32]) + row[32:36]
        self.cpu.mem_write(0x440000, axes + struct.pack("<2f", 0.25 if filtered else 0.0, 1.5))
        yield self.call(0x2B32C0, 0x420000, 0x400000, 0, floating=True)

        self.cpu.reg_write(reg.UC_MIPS_REG_T8, 0x450000)
        self.cpu.mem_write(0x450000, struct.pack("<3I", *row[:3]))
        self.cpu.mem_write(0x460000-0x6ddc, struct.pack("<I", 5 if scenario%31 == 30 else 0))
        self.cpu.mem_write(0x410508, struct.pack("<II", scenario%10, 4))
        self.cpu.mem_write(0x41056c, struct.pack("<I", scenario//10%2))
        status = self.call(0x2B2558, 0x410000)
        yield from struct.unpack("<II", self.cpu.mem_read(0x410508, 8))
        yield from struct.unpack("<I", self.cpu.mem_read(0x41056c, 4))
        yield from struct.unpack("<I", self.cpu.mem_read(0x460000-0x6ddc, 4))
        yield status

def main():
    rows = list(vectors())
    with tempfile.TemporaryDirectory() as temp:
        output = Path(temp) / "verify_pad.exe"
        subprocess.run(["rustc", "--edition=2024", "-Adead_code", "-", "-o", output],
                       cwd=ROOT, input=HELPER.encode(), check=True)
        result = subprocess.run([output], input=b"".join(rows), capture_output=True, check=True)
    oracle = Oracle()
    if len(result.stdout) != len(rows) * 49 * 4:
        raise RuntimeError("tamanho de saída inesperado")
    for n, row in enumerate(rows):
        reference = list(oracle.outputs(row))
        actual = struct.unpack_from("<49I", result.stdout, n * 49 * 4)
        for index, (expected, got) in enumerate(zip(reference, actual, strict=True)):
            if expected != got:
                raise AssertionError(f"vetor {n}, campo {index}, MIPS {expected:#x}, Rust {got:#x}")
    print(f"OK. {len(rows)} vetores, {len(rows)*49} comparações, Unicorn {uc.__version__}.")

if __name__ == "__main__":
    main()

