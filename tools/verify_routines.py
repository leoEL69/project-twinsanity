"""Comparação da lógica Rust com os blocos MIPS de SLUS_209.09.

Execute com Python 3.11, unicorn 2.1.4, pyelftools e rustc.
Não altera o ELF. Cria uma máquina MIPS64 isolada em memória.
"""
from hashlib import sha256
from pathlib import Path
from random import Random
from struct import pack, unpack_from
from subprocess import run
from tempfile import TemporaryDirectory

from elftools.elf.elffile import ELFFile
import unicorn as u
from unicorn import mips_const as r

ROOT = Path(__file__).resolve().parents[1]
ELF = ROOT / "original" / "SLUS_209.09"
HASH = "8d114879fb704d328394771aec6276136bdb4ecf4c5f8de06139b7b42974038f"

# O processo Rust lê um caso por linha. Floats circulam como bits de u32.
DRIVER = r'''
#[path = "__PATH__"]
mod routines;
use routines::*;
use std::io::{self, BufRead};

fn main() {
    for line in io::stdin().lock().lines() {
        let line = line.unwrap();
        let mut nums = line.split_whitespace().map(|s| s.parse::<u32>().unwrap());
        let mut n = || nums.next().unwrap();
        if line.starts_with("999 ") {
            n();
            let (actor, tag, flags) = (n(), n() as u8, n());
            let mut raw = [0u8; MASK_BYTES];
            for word in raw.chunks_exact_mut(4) { word.copy_from_slice(&n().to_le_bytes()); }
            construct_mask(&mut raw, actor, tag);
            for x in raw { print!("{x:02x}"); }
            let free = destruct_mask(&mut raw, flags);
            for x in raw { print!("{x:02x}"); }
            println!("{}", u8::from(free));
            continue;
        }
        let mut m = Mask {
            state: MaskState::from(n() as u8), control: n() as u8, entity_flags: n(),
            phase: f32::from_bits(n()), distance: f32::from_bits(n()), ..Mask::default()
        };
        let mut f = Frame {
            same_owner: n()!=0, packed_hp:n(), player_flags:n(), global_flags:(n() as u64)<<32,
            owner_flags:n(), dt:f32::from_bits(n()), ..Frame::default()
        };
        let kind = n();
        let alternate = n()!=0;
        f.has_component_one = n()!=0;
        let mut xyz = || std::array::from_fn(|_| f32::from_bits(n()));
        m.position = xyz(); m.offset = xyz(); m.leave_target = xyz(); m.attach_target = xyz();
        f.owner_position = xyz(); f.follow_target = xyz(); f.anchor = xyz(); f.axis = xyz();
        if alternate { f.follow_pair = Some([xyz(),xyz()]); }
        let status = m.state.status(f.packed_hp);
        m.set_owner_kind(kind);
        let mut events = Vec::new();
        m.tick(&f, |ev| events.push(match ev {
            Event::Call211D30(i) => 10+i,
            Event::Call21E310(i) => 20+i,
            Event::VirtualC4 => 30,
            Event::VirtualBC => 31,
            Event::Attach195C78 => 32,
            Event::Detach1965F8 => 33,
            Event::ComponentOneC4 => 34,
            Event::Turn22CD68 => 35,
        }));
        print!("{}|{} {} {} {} {}",status,m.state.id(),m.control,m.entity_flags,m.phase.to_bits(),m.distance.to_bits());
        for v in [m.position,m.offset,m.leave_target,m.attach_target] {
            for c in v { print!(" {}",c.to_bits()); }
        }
        for ev in events { print!(" {ev}"); }
        println!();
    }
}
'''

# Endereços sintéticos dos objetos para o ensaio.
MASK, ACTOR, ENTITY, OWNER, PLAYER = 0x410000, 0x411000, 0x412000, 0x413000, 0x414000
POSE, OWNER_POSE, MATRIX = 0x415000, 0x416000, 0x417000
MODE, ACTIVE, CLOCK, COMPONENT, TABLE, VTABLE = (0x418000, 0x419000, 0x41A000,
                                              0x41B000, 0x41C000, 0x41D000)
VC4, VBC, EXIT = 0x420000, 0x421000, 0x422000
SP = 0x500000


def bits(value):
    return unpack_from("<I", pack("<f", value))[0]


def cases():
    rng = Random(20909)
    # Inclui IDs inválidos, HP fora da faixa normal, transições no limite,
    # alternância de dono e de modo, controle de encaixe e vetores nulos.
    for state in [*range(6), 6, 255]:
        for same in [0, 1]:
            for hp in [0, 1, 2, 3, 4, 5, 255]:
                for invincible in [0, 1]:
                    for mode in [0, 7, 13, 63]:
                        for phase in [0.0, 0.9375, 1.0]:
                            hp_word = (rng.getrandbits(32) & ~(255 << 6)) | (hp << 6)
                            player = (rng.getrandbits(32) & ~0x400) | (invincible << 10)
                            global_hi = (rng.getrandbits(32) & ~(63 << 12)) | (mode << 12)
                            dt = rng.choice([0, 1/60, 0.0625, 0.25, 1.0])
                            data = [state, rng.getrandbits(8), rng.getrandbits(32),
                                    bits(phase), bits(rng.uniform(0, 50)), same, hp_word,
                                    player, global_hi, rng.getrandbits(32), bits(dt), rng.randrange(8),
                                    rng.randrange(2), rng.randrange(2)]
                            data.extend(bits(rng.uniform(-64, 64)) for _ in range(30))
                            if rng.randrange(5) == 0:
                                data[20:23] = data[29:32] = data[14:17]
                            yield data


def layout_cases():
    rng = Random(0x116D48)
    for index in range(128):
        words = [rng.getrandbits(32) for _ in range(0x6E0 // 4)]
        if index < 2:
            words = [index * 0xFFFFFFFF] * len(words)
        yield [999, rng.getrandbits(32), rng.getrandbits(8), rng.getrandbits(32), *words]


class Reference:
    def __init__(self):
        if sha256(ELF.read_bytes()).hexdigest() != HASH:
            raise ValueError("O ELF difere da versão validada SLUS_209.09.")
        self.cpu = uc = u.Uc(u.UC_ARCH_MIPS, u.UC_MODE_MIPS64 | u.UC_MODE_LITTLE_ENDIAN)
        uc.mem_map(0x100000, 0x500000)
        with ELF.open("rb") as f:
            elf = ELFFile(f)
            seg = elf.get_segment(0)
            uc.mem_write(seg["p_vaddr"], seg.data())
            self.gp = unpack_from("<I", elf.get_section_by_name(".reginfo").data(), 20)[0]

        # LQ/SQ de 128 bits do R5900 não fazem parte do MIPS64 do Unicorn.
        # No espaço virtual do ensaio, substituímos apenas esses opcodes por
        # NOP e executamos a cópia correspondente antes de cada NOP.
        self.vectors = {}
        for pc in range(0x117268, 0x118E48, 4):
            w = self.word(pc)
            if w >> 26 in (30, 31):
                self.vectors[pc] = (w >> 26, (w >> 21) & 31, (w >> 16) & 31,
                                    unpack_from("<h", pack("<I", w))[0])
                uc.mem_write(pc, bytes(4))
                uc.hook_add(u.UC_HOOK_CODE, self.vector, begin=pc, end=pc)

        # Delimitam a lógica testada. Todas as chamadas internas entre os
        # manipuladores da máscara e o cálculo de norma são executadas no ELF.
        self.events = {VC4: 30, VBC: 31, 0x195C78: 32, 0x1965F8: 33, 0x22CD68: 35}
        calls = [*self.events, 0x181590, 0x211D30, 0x21E310, 0x197048, 0x197618, 0x18AFA8,
                 0x18E4F0, 0x186900, 0x192118, 0x293B70, 0x23E8F8, 0x23EB00,
                 0x2619D8, 0x203F88, 0x204060, 0x203D08, 0x203BA8]
        for pc in calls:
            uc.mem_write(pc, pack("<II", 0x03E00008, 0))  # jr ra; nop
            uc.hook_add(u.UC_HOOK_CODE, self.external, begin=pc, end=pc)

        pointers = {
            MASK + 4: ACTOR, MASK + 0x670: OWNER, ACTOR: ENTITY, ACTOR + 0x14: VTABLE,
            VTABLE + 0xC4: VC4, VTABLE + 0xBC: VBC, COMPONENT + 0x14: VTABLE,
            ENTITY + 8: POSE, OWNER + 8: OWNER_POSE, 0x30A5A8: ACTIVE,
            0x309580: PLAYER, 0x30950C: MODE, 0x30957C: MODE,
            CLOCK + 8: 1, self.gp - 0x7D04: TABLE, TABLE + 4: OWNER,
            COMPONENT + 0x18: COMPONENT, COMPONENT + 0x24: COMPONENT,
        }
        for addr, value in pointers.items():
            self.put(addr, value)

    def word(self, addr):
        return unpack_from("<I", self.cpu.mem_read(addr, 4))[0]

    def put(self, addr, value):
        self.cpu.mem_write(addr, pack("<I", value))

    def vector(self, uc, pc, size, _):
        opcode, base, rt, offset = self.vectors[pc]
        addr = uc.reg_read(r.UC_MIPS_REG_0 + base) + offset
        if addr % 16:
            raise ValueError(f"LQ/SQ desalinhado em {pc:#x}")
        reg = r.UC_MIPS_REG_0 + rt
        if opcode == 30:
            pair = uc.mem_read(addr, 16)
            uc.reg_write(reg, unpack_from("<Q", pair)[0])
            self.high[rt] = bytes(pair[8:])
        else:
            uc.mem_write(addr, pack("<Q", uc.reg_read(reg)) + self.high[rt])

    def external(self, uc, pc, size, _):
        a0, a1, a2 = [uc.reg_read(n) for n in (r.UC_MIPS_REG_A0, r.UC_MIPS_REG_A1, r.UC_MIPS_REG_A2)]
        if pc == 0x181590:
            if a0 != MASK:
                raise ValueError("Endereço de liberação inesperado")
            self.free = True
        elif pc == VC4 and a0 == COMPONENT:
            self.trace.append(34)
        elif pc in self.events:
            self.trace.append(self.events[pc])
        elif pc in (0x211D30, 0x21E310):
            self.trace.append((10 if pc == 0x211D30 else 20) + a1)
        elif pc == 0x197618:
            uc.reg_write(r.UC_MIPS_REG_V0, CLOCK)
        elif pc == 0x18E4F0:
            uc.mem_write(a2, self.target)
        elif pc == 0x186900:
            uc.mem_write(a0, bytes(16))
        elif pc == 0x192118:
            uc.reg_write(r.UC_MIPS_REG_V0, 0 if a1 == 1 and not self.has_component else COMPONENT)
        elif pc == 0x293B70:
            uc.reg_write(r.UC_MIPS_REG_V0, MATRIX)
        elif pc == 0x2619D8:
            uc.reg_write(r.UC_MIPS_REG_V0, self.kind)
        elif pc in (0x203F88, 0x204060):
            self.label += bytes(uc.mem_read(a1, 32)).split(b"\0")[0].decode("ascii")
        elif pc == 0x203D08:
            self.put(a0, SP + 0x100)
            uc.mem_write(SP + 0x100, str(a1).encode() + b"\0")

    def layout(self, data):
        _, actor, tag, flags, *words = data
        uc = self.cpu
        uc.mem_write(MASK, pack(f"<{len(words)}I", *words))
        self.free = False
        result = ""
        for entry, a1 in ((0x116D48, actor), (0x11E018, flags)):
            uc.reg_write(r.UC_MIPS_REG_SP, SP)
            uc.reg_write(r.UC_MIPS_REG_RA, EXIT)
            uc.reg_write(r.UC_MIPS_REG_A0, MASK)
            uc.reg_write(r.UC_MIPS_REG_A1, a1)
            uc.reg_write(r.UC_MIPS_REG_A2, tag)
            uc.emu_start(entry, EXIT, count=10000)
            if uc.reg_read(r.UC_MIPS_REG_PC) != EXIT or uc.reg_read(r.UC_MIPS_REG_SP) != SP:
                raise RuntimeError(f"Retorno inválido em {entry:#x}")
            result += uc.mem_read(MASK, 0x6E0).hex()
        return result + str(int(self.free))

    def evaluate(self, data):
        if data[0] == 999:
            return self.layout(data)
        uc = self.cpu
        state, control, flags, phase, distance, same, hp, player, mode, owner, dt, self.kind = data[:12]
        self.trace, self.high, self.label = [], {}, ""
        self.put(MODE + 0xB8, data[12])
        self.has_component = data[13]
        self.put(MASK + 0xC, state | (control << 8))
        self.put(ENTITY + 4, flags)
        self.put(MASK + 0x674, phase)
        self.put(MASK + 0x678, distance)
        self.put(ACTIVE, OWNER if same else 0)
        self.put(PLAYER + 0x14, hp)
        self.put(PLAYER + 0x10, player)
        self.put(MODE + 4, mode)
        self.put(OWNER + 4, owner)
        self.put(0x3097E0, dt)
        self.put(POSE + 0x60, 0)
        vectors = [POSE + 0x40, MASK + 0x680, MASK + 0x690, MASK + 0x6D0,
                   OWNER_POSE + 0x40, None, MATRIX + 0x30, MATRIX + 0x20,
                   OWNER + 0x40, OWNER + 0x50]
        for index, addr in enumerate(vectors):
            off = 14 + 3 * index
            vec = pack("<III", *data[off:off+3])
            if addr is None:
                self.target = vec
            else:
                uc.mem_write(addr, vec)

        for entry in (0x116F38, 0x116E70, 0x117070):
            uc.reg_write(r.UC_MIPS_REG_GP, self.gp)
            uc.reg_write(r.UC_MIPS_REG_SP, SP)
            uc.reg_write(r.UC_MIPS_REG_RA, EXIT)
            uc.reg_write(r.UC_MIPS_REG_A0, MASK)
            uc.reg_write(r.UC_MIPS_REG_A1, SP + 0x200)
            uc.emu_start(entry, EXIT, count=2000)
            if uc.reg_read(r.UC_MIPS_REG_PC) != EXIT or uc.reg_read(r.UC_MIPS_REG_SP) != SP:
                raise RuntimeError(f"Retorno inválido em {entry:#x}")
        result = [*uc.mem_read(MASK + 0xC, 2), self.word(ENTITY + 4),
                  self.word(MASK + 0x674), self.word(MASK + 0x678)]
        for addr in vectors[:4]:
            result.extend(unpack_from("<III", uc.mem_read(addr, 12)))
        result.extend(self.trace)
        return self.label + "|" + " ".join(map(str, result))


def main():
    motion = list(cases())
    layout = list(layout_cases())
    samples = motion + layout
    with TemporaryDirectory() as temp:
        driver = Path(temp) / "driver.rs"
        binary = Path(temp) / "driver.exe"
        driver.write_text(DRIVER.replace("__PATH__", (ROOT / "src/routines.rs").as_posix()), encoding="utf8")
        run(["rustc", "--edition=2024", "-O", str(driver), "-o", str(binary)], check=True)
        data = "\n".join(" ".join(map(str, row)) for row in samples)
        results = run([str(binary)], text=True, input=data, capture_output=True, check=True).stdout.splitlines()
    reference = Reference()
    for i, (sample, rust) in enumerate(zip(samples, results, strict=True)):
        try:
            mips = reference.evaluate(sample)
        except Exception:
            print("Caso", i, sample, "PC", hex(reference.cpu.reg_read(r.UC_MIPS_REG_PC)))
            raise
        if rust != mips:
            raise AssertionError(f"Caso {i} {sample}\nRust {rust}\nMIPS {mips}")
    print(f"{len(motion)} casos equivalentes, incluindo XYZ e fases em bits de f32.")
    print(f"{len(layout)} construções e destruições equivalentes em todos os bytes.")


if __name__ == "__main__":
    main()
