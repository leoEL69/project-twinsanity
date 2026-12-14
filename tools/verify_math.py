"""Compara as funções de src/math.rs com o ELF original de SLUS_209.09."""
from hashlib import sha256
from pathlib import Path
from random import Random
from struct import pack, unpack
from subprocess import run
from tempfile import TemporaryDirectory

from elftools.elf.elffile import ELFFile
import unicorn as u
from unicorn import mips_const as r

ROOT = Path(__file__).resolve().parents[1]
ELF = ROOT / "original/SLUS_209.09"
HASH = "8d114879fb704d328394771aec6276136bdb4ecf4c5f8de06139b7b42974038f"
DRIVER = r'''
#![allow(dead_code)]
#[path = "__SRC__/routines.rs"]
mod routines;
#[path = "__SRC__/math.rs"]
mod math;
use math::*;
use std::io::{self, BufRead};
fn main() {
    for line in io::stdin().lock().lines() {
        let line = line.unwrap();
        let mut words = line.split_whitespace().map(|s| s.parse::<u32>().unwrap());
        let mut n = || words.next().unwrap();
        let (index, selector, address) = (n(), n(), n());
        let mut f = || f32::from_bits(n());
        let (value, divisor, threshold) = (f(), f(), f());
        let mut vec4 = || Vec4(std::array::from_fn(|_| f()));
        let columns = [vec4(), vec4(), vec4(), vec4()];
        let [a,b,_,_] = columns;
        let mut out = vec![u32::from_le_bytes(color(index as usize).unwrap())];
        for mode in [Conversion::NearestEven, Conversion::TowardZero] {
            let angle = Angle::from_unit(value, selector, mode);
            out.extend([angle.0 as u32, angle.divided(divisor, mode).0 as u32,
                angle.radians().to_bits(), Angle::acos(a.0[0],mode).0 as u32,
                Angle::asin(a.0[0],mode).0 as u32, u32::from_le_bytes(rgb(a.xyz(),mode)),
                u32::from_le_bytes(rgba(a.0,mode))]);
        }
        out.extend([inverse_length(a.xyz(), threshold).to_bits(),
            a.inverse_length4(value, threshold).to_bits(),
            u32::from(a.same_rotation(b,threshold)),
            Vec4::address(address,selector)]);
        let mut copied = Vec4::default();
        copied.copy_from(a);
        let orientation = Matrix::facing(a.xyz());
        for v in [copied, a.direction_from(b, value), orientation.quaternion(),
                  Matrix(columns).quaternion()].into_iter().chain(orientation.0)
                  .chain(Matrix::from_columns(columns).0) {
            out.extend(v.0.map(f32::to_bits));
        }
        println!("{}", out.iter().map(u32::to_string).collect::<Vec<_>>().join(" "));
    }
}
'''

BASE, DATA, OUT, TEMP, STACK, END = (0x400000, 0x401000, 0x402000, 0x403000, 0x480000, 0x490000)


def bits(value):
    return unpack("<I", pack("<f", value))[0]


def samples():
    random = Random(0x11BFA0)
    rand = random.uniform
    special = [[0., 0., 0., 0.], [1., 0., 0., 0.], [0., -1., 0., 1.],
               [0., 1., 0., 1.], [0., 0., 1., 1.], [0., 0., -1., 1.]]
    for i in range(1024):
        selector = i % 4
        a = special[i] if i < len(special) else [rand(-1.25, 1.25) for _ in range(4)]
        if i % 7 == 0:
            b = a
        elif i % 7 == 1:
            b = [-x for x in a]
        else:
            b = [rand(-2., 2.) for _ in range(4)]
        value = rand(-360., 360.)
        divisor = random.choice([1.5, 2., -2., 3., 6., 0.25])
        eps = random.choice([0., 0.0001, 0.01, 1., 2.])
        rest = [rand(-2., 2.) for _ in range(8)]
        yield [i % 23, selector, random.getrandbits(32),
               *map(bits, [value, divisor, eps, *a, *b, *rest])]


class Machine:
    def __init__(self, truncate):
        self.cpu = uc = u.Uc(u.UC_ARCH_MIPS, u.UC_MODE_MIPS64 | u.UC_MODE_LITTLE_ENDIAN)
        uc.mem_map(0x100000, 0x500000)
        with ELF.open("rb") as f:
            seg = ELFFile(f).get_segment(0)
            uc.mem_write(seg["p_vaddr"], seg.data())
        # Delimita os dois trechos internos com retorno ao chamador.
        uc.mem_write(0x18B938, pack("<II", 0x03E00008, 0x27BD0010))
        uc.mem_write(0x1092D0, pack("<II", 0x08000000 | (END >> 2), 0))
        # A segunda máquina muda só a conversão final para trunc.w.s.
        if truncate:
            for pc in (0x11BFF4, 0x11C01C, 0x18B7E4, 0x18B8A4,
                       0x101738, 0x101758, 0x101778, 0x101798):
                w = self.word(pc)
                assert w & 63 == 0x24
                self.put(pc, (w & ~63) | 0x0D)

        # SQRT.S do EE codifica o operando em ft. Adapta para fs do MIPS64.
        assert self.word(0x186A74) == 0x46020144
        self.put(0x186A74, 0x46001144)
        # Expande RSQRT.S em raiz e divisão com arredondamentos separados.
        assert self.word(0x11C108) == 0x46010016
        self.put(0x11C100, 0x46000884)  # sqrt.s f2, f1
        self.put(0x11C108, 0x46020003)  # div.s f0, f0, f2

        # LQ/SQ na entrada, na saída e em blocos internos. Para os três
        # pares abaixo a transferência de 128 bits é o único uso do GPR.
        self.quads = {}
        for pc in (0x11C098, 0x11C0A4, 0x109200, 0x109210, 0x185A70, 0x185A88):
            w = self.word(pc)
            assert w >> 26 in (30, 31)
            self.quads[pc] = (w >> 26, (w >> 21) & 31, (w >> 16) & 31, w & 0xffff)
            self.put(pc, 0)
            uc.hook_add(u.UC_HOOK_CODE, self.vector, begin=pc, end=pc)
        self.quad_reg = {}

    def vector(self, uc, pc, size, _):
        op, base, rt, off = self.quads[pc]
        address = uc.reg_read(r.UC_MIPS_REG_0 + base) + off
        assert address % 16 == 0
        if op == 30:
            self.quad_reg[rt] = bytes(uc.mem_read(address, 16))
        else:
            uc.mem_write(address, self.quad_reg.pop(rt))

    def word(self, address):
        return unpack("<I", self.cpu.mem_read(address, 4))[0]

    def put(self, address, value):
        self.cpu.mem_write(address, pack("<I", value))

    def call(self, pc, args=(), floats=(), end=END):
        uc = self.cpu
        uc.reg_write(r.UC_MIPS_REG_RA, END)
        uc.reg_write(r.UC_MIPS_REG_SP, STACK)
        for i, val in enumerate(args):
            uc.reg_write(r.UC_MIPS_REG_A0 + i, val)
        for i, val in enumerate(floats):
            uc.reg_write(r.UC_MIPS_REG_F12 + i, val)
        uc.emu_start(pc, end, count=1024)
        if uc.reg_read(r.UC_MIPS_REG_PC) != end:
            raise RuntimeError(f"Interrupção em {pc:#x}, PC final {uc.reg_read(r.UC_MIPS_REG_PC):#x}, esperado {end:#x}")
        if end == END:
            assert uc.reg_read(r.UC_MIPS_REG_SP) == STACK
        return uc.reg_read(r.UC_MIPS_REG_V0) & 0xffffffff

    def float_result(self):
        return self.cpu.reg_read(r.UC_MIPS_REG_F0) & 0xffffffff

    def colors_angles(self, row):
        _, selector, _, value, divisor, _, *vectors = row
        self.call(0x11BFA0, [OUT, selector], [value])
        angle = self.word(OUT)
        self.call(0x18B918, [OUT])  # para antes de LQC2
        radians = self.float_result()
        assert self.call(0x11C008, [OUT], [divisor]) == OUT
        result = [angle, self.word(OUT), radians]
        for pc in (0x18B738, 0x18B7F8, 0x11BF30, 0x101218):
            self.call(pc, [OUT], vectors[:4])
            result.append(self.word(OUT))
        return result

    def vectors(self, row):
        _, selector, address, speed, _, eps, *vectors = row
        uc = self.cpu
        uc.mem_write(DATA, pack("<16I", *vectors))
        self.call(0x11C030, [DATA], [eps])
        result = [self.float_result()]
        self.call(0x11C0B8, [DATA], [speed, eps])
        result.append(self.float_result())
        result.append(self.call(0x1861A0, [DATA, DATA+16], [eps]))
        result.append(self.call(0x11C0A8, [address, selector]))
        assert self.call(0x11C098, [OUT, DATA]) == OUT
        result.extend(unpack("<4I", uc.mem_read(OUT, 16)))
        uc.mem_write(BASE + 0x50, pack("<4I", *vectors[:4]))
        uc.mem_write(TEMP + 0x40, pack("<4I", *vectors[4:8]))
        self.put(OUT + 12, speed)
        for reg, value in [(r.UC_MIPS_REG_S0, BASE + 0xB0), (r.UC_MIPS_REG_S1, BASE),
                           (r.UC_MIPS_REG_S4, OUT), (r.UC_MIPS_REG_A2, TEMP)]:
            uc.reg_write(reg, value)
        self.call(0x109200)
        result.extend(unpack("<4I", uc.mem_read(BASE + 0xB0, 16)))
        self.call(0x185A40, [TEMP, DATA])
        for src in (TEMP, DATA):
            self.call(0x186900, [OUT, src])
            result.extend(unpack("<4I", uc.mem_read(OUT, 16)))
        result.extend(unpack("<16I", uc.mem_read(TEMP, 64)))
        self.call(0x18BA58, [OUT, DATA, DATA+16, DATA+32, DATA+48])
        result.extend(unpack("<16I", uc.mem_read(OUT, 64)))
        return result


def main():
    if sha256(ELF.read_bytes()).hexdigest() != HASH:
        raise ValueError("O ELF difere da versão validada SLUS_209.09.")
    rows = list(samples())
    with TemporaryDirectory() as temp:
        src = Path(temp) / "driver.rs"
        exe = Path(temp) / "driver.exe"
        src.write_text(DRIVER.replace("__SRC__", (ROOT / "src").as_posix()), encoding="utf8")
        run(["rustc", "-O", "--edition=2024", str(src), "-o", str(exe)], check=True)
        data = "\n".join(" ".join(map(str, row)) for row in rows)
        lines = run([str(exe)], text=True, input=data, capture_output=True, check=True).stdout.splitlines()
    native, truncated = Machine(False), Machine(True)
    for i, (line, row) in enumerate(zip(lines, rows, strict=True)):
        rust = list(map(int, line.split()))
        native.call(0x11BF10, [OUT, row[0]])
        mips = [native.word(OUT), *native.colors_angles(row), *truncated.colors_angles(row),
                *native.vectors(row)]
        for j, (actual, expected) in enumerate(zip(rust, mips, strict=True)):
            if actual != expected:
                raise AssertionError(f"Caso {i}, palavra {j}, Rust {actual:#x}, MIPS {expected:#x}\n{row}")
    print(f"{len(rows)} casos, {len(rust)} palavras por caso. Todos os bits conferem.")


if __name__ == "__main__":
    main()
