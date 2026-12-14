"""Validação diferencial do movimento de SLUS_209.09. Não inicia o jogo."""
import sys
from random import Random
from struct import pack, unpack_from
from subprocess import run
from tempfile import TemporaryDirectory
from pathlib import Path
from hashlib import sha256
import unicorn as u
from unicorn import mips_const as r

sys.dont_write_bytecode = True
from position import load, analyze
from verify_math import Machine, ROOT, ELF, HASH, bits

DRIVER = r'''
#![allow(dead_code)]
#[path = "__SRC__/routines.rs"] mod routines;
#[path = "__SRC__/math.rs"] mod math;
#[path = "__SRC__/player.rs"] mod player;
use player::*;
use math::{Angle, Conversion};
use std::io::{self, BufRead};
fn main() {
    let mut snapshots = std::env::args_os().skip(1);
    for line in io::stdin().lock().lines() {
        let w:Vec<u32> = line.unwrap().split_whitespace().map(|s| s.parse().unwrap()).collect();
        let f = |i:usize| f32::from_bits(w[i]);
        let v = |i| [f(i), f(i+1), f(i+2)];
        let c = Commands {
            flags: (w[1] as u64)<<32 | w[0] as u64, turn_rate: Angle(w[2] as i32),
            forward: f(3), strafe: f(4), impulse: f(5), scale: f(6),
        };
        let initial = Player {
            velocity: v(7), previous: v(10), jump_bias: f(13),
            last_grip: (w[14] != u32::MAX).then_some(f(14)), status: w[15], state: w[16] as u8,
        };
        let frame = Frame {
            dt: f(17), previous_dt: f(18), grounded_before: w[19] != 0,
            position: v(20), y_offset: f(23), right: v(24), forward: v(27),
            gravity_direction: v(30), air_mode: (w[33]!=u32::MAX).then_some(w[33]),
            normal: v(34),
            surface: (w[37] != 0).then_some(Surface {
                acceleration:f(38), grip:f(39), slope_push:f(40), normal_limit:f(41),
                drift:v(42), id:w[45] as u16,
            })
        };
        if let Some(path) = snapshots.next() {
            let mem = std::fs::read(path).unwrap();
            assert_eq!(from_ram(&mem), Some((initial,c,frame)));
        }
        let mut out = vec![];
        for conversion in [Conversion::NearestEven, Conversion::TowardZero] {
            let mut p = initial;
            let m = p.step(c, frame, conversion).unwrap();
            for xyz in [p.velocity, p.previous, m.displacement] { out.extend(xyz.map(f32::to_bits)); }
            out.extend([p.jump_bias.to_bits(), p.last_grip.map_or(u32::MAX, f32::to_bits), p.status,
                m.yaw_radians.to_bits(), m.contact_code as u32, m.surface_id.map_or(u32::MAX,u32::from)]);
        }
        let mut p = initial;
        p.cap_speed();
        out.extend(p.velocity.map(f32::to_bits));
        let mut keyed = c;
        out.extend([
            keyed.set_turn_rate(Angle(412)) as u32,
            keyed.set_forward(4.) as u32,
            keyed.set_strafe(-8.) as u32,
            keyed.set_impulse(12.) as u32,
            keyed.set_scale(0.25) as u32,
            keyed.flags as u32, (keyed.flags >> 32) as u32,
            keyed.turn_rate.0 as u32, keyed.forward.to_bits(), keyed.strafe.to_bits(),
            keyed.impulse.to_bits(), keyed.scale.to_bits()
        ]);
        keyed.reset_axes();
        out.extend([keyed.flags as u32, (keyed.flags >> 32) as u32]);
        keyed.reset_turn();
        out.extend([keyed.flags as u32, (keyed.flags >> 32) as u32]);
        println!("{}", out.iter().map(u32::to_string).collect::<Vec<_>>().join(" "));
    }
}
'''

CTX, STATS, ACTOR, POSE, CLOCK, EFFECT, MODE, LAST, SURFACE = range(0x410000, 0x419000, 0x1000)
NONE = 0xffffffff


class Movement(Machine):
    def __init__(self, truncate):
        super().__init__(truncate)
        uc = self.cpu
        for start, end in [(0x1302F8, 0x130954), (0x12E3B8, 0x12E504),
                           (0x13F8C8, 0x13F940), (0x1408C0, 0x140958), (0x27E2E8, 0x27E5CC)]:
            for pc in range(start, end, 4):
                w = self.word(pc)
                if w >> 26 in (30, 31):
                    self.quads[pc] = (w >> 26, w >> 21 & 31, w >> 16 & 31, w & 0xffff)
                    self.put(pc, 0)
                    uc.hook_add(u.UC_HOOK_CODE, self.vector, begin=pc, end=pc)
        for pc in (0x27E3C4, 0x27E500):
            w = self.word(pc)
            assert w & 63 == 4
            self.put(pc, (w & ~0x1ff800) | ((w >> 16 & 31) << 11))
        if truncate:
            for pc in (0x130388, 0x1305B4):
                w = self.word(pc)
                assert w & 63 == 0x24
                self.put(pc, (w & ~63) | 0x0d)

        # Pose já resolvida, material resolvido, vínculo secundário sem efeito.
        for pc in (0x18AFA8, 0x1356E0, 0x15FE98, 0x13F658, 0x12FD98):
            uc.mem_write(pc, pack("<II", 0x03E00008, 0))
        uc.hook_add(u.UC_HOOK_CODE, self.external, begin=0x1356E0, end=0x1356E0)
        uc.hook_add(u.UC_HOOK_CODE, self.external, begin=0x12FD98, end=0x12FD98)
        for addr, value in [(CTX, ACTOR), (CTX+16, STATS), (ACTOR+8, POSE),
                            (ACTOR+0xd8, CLOCK), (ACTOR+0xdc, EFFECT), (CLOCK+0x1c, 2),
                            (0x3234dc, bits(1.))]:
            self.put(addr, value)

    def external(self, uc, pc, size, _):
        if pc == 0x1356E0:
            uc.reg_write(r.UC_MIPS_REG_V0, self.contact)
        else:
            self.displacement = self.xyz(uc.reg_read(r.UC_MIPS_REG_A2))
            self.yaw = uc.reg_read(r.UC_MIPS_REG_F13) & NONE
            self.code = uc.reg_read(r.UC_MIPS_REG_8) & NONE
            self.put(uc.reg_read(r.UC_MIPS_REG_A3), 0)

    def xyz(self, addr):
        return list(unpack_from("<3I", self.cpu.mem_read(addr, 12)))

    def evaluate(self, w):
        for offset, count, addr in [
            (0, 7, STATS+0x18), (7, 3, CTX+0x60), (10, 3, CTX+0x280), (13, 1, CTX+0x94),
            (14, 1, LAST+0x10), (15, 1, STATS+0x14), (16, 1, STATS+0x10),
            (18, 1, CLOCK+0x18), (20, 3, POSE+0x40), (23, 1, CTX+0x278),
            (24, 3, POSE), (27, 3, POSE+0x20), (30, 3, 0x30b760), (33, 1, MODE),
            (34, 3, CTX+0x260), (38, 2, SURFACE+0xc), (40, 2, SURFACE+0x20),
            (42, 3, SURFACE+0x30), (45, 1, SURFACE+0x60)
        ]:
            self.cpu.mem_write(addr, pack(f"<{count}I", *w[offset:offset+count]))
        self.contact = SURFACE if w[37] else 0
        self.put(CTX+0x1b0, LAST if w[14] != NONE else 0)
        self.put(CTX+0xac, MODE if w[33] != NONE else 0)
        self.put(EFFECT+0x130, NONE)
        self.displacement = None
        self.call(0x1302F8, [CTX, STATS, w[19]], [w[17]])
        assert self.displacement is not None and not self.quad_reg
        last = self.word(CTX+0x1b0)
        return self.xyz(CTX+0x60) + self.xyz(CTX+0x280) + self.displacement + [
            self.word(CTX+0x94), self.word(last+0x10) if last else NONE, self.word(STATS+20),
            self.yaw, self.code, self.word(EFFECT+0x130)]


    def cap_and_commands(self, w):
        self.cpu.mem_write(CTX+0x60, pack("<3I", *w[7:10]))
        self.cpu.reg_write(r.UC_MIPS_REG_S0, STATS+0x40)
        self.cpu.reg_write(r.UC_MIPS_REG_S1, CTX)
        self.cpu.reg_write(r.UC_MIPS_REG_S2, CTX+0x60)
        self.call(0x137f44, end=0x13800c)
        out = self.xyz(CTX+0x60)
        self.cpu.mem_write(STATS+0x18, pack("<7I", *w[:7]))
        self.put(STATS+0x80, 412)
        out.append(self.call(0x1402C8, [STATS, STATS+0x80]))
        for pc, value in zip((0x140308, 0x140338, 0x140368, 0x140398), (4., -8., 12., 0.25)):
            out.append(self.call(pc, [STATS], [bits(value)]))
        out.extend(unpack_from("<7I", self.cpu.mem_read(STATS+0x18, 28)))
        for pc in (0x140170, 0x140200):
            self.call(pc, [STATS])
            out.extend([self.word(STATS+0x18), self.word(STATS+0x1c)])
        return out


def snapshot(path):
    mem = load(path)
    analyze(mem)

    def word(a):
        return unpack_from("<I", mem, a)[0]

    def vec(a):
        return unpack_from("<3I", mem, a)

    ctx, stats = word(0x30957c), word(0x309580)
    actor = word(ctx)
    pose, clock = word(actor+8), word(actor+0xd8)
    assert word(ctx+16) == stats and actor == word(word(0x30a5a8))
    previous, mode = word(ctx+0x1b0), word(ctx+0xac)
    status = word(stats+0x14)
    ground = bool(status & 4)
    dt = word(clock+0x18)
    kind = word(ctx+0x70) & 0xf00
    assert kind in (0, 0x100)
    material = 0x3bd890 + (word(ctx+0x1f0) & 65535)*0x90 if kind == 0x100 else 0x3bd890
    pos = pose + (0x30 if word(pose+0x60) & 4 else 0x40)
    return [*unpack_from("<7I", mem, stats+0x18), *vec(ctx+0x60), *vec(ctx+0x280),
            word(ctx+0x94), word(previous+0x10) if previous else NONE, status, word(stats+16)&255,
            dt, dt, int(ground), *vec(pos), word(ctx+0x278), *vec(pose), *vec(pose+0x20),
            *vec(0x30b760), word(mode) if mode else NONE, *vec(ctx+0x260),
            int(kind == 0x100 or ground), word(material+12), word(material+16),
            word(material+32), word(material+36), *vec(material+48), word(material+96)&65535]


def samples():
    for name in ("Titulo", "Menu", "Praia"):
        yield name, snapshot(ROOT / f"game/{name}.p2s")
    rng = Random(0x1302F8)

    def f(n=1.):
        return bits(rng.uniform(-n, n))

    def v(n=1.):
        return [f(n) for _ in range(3)]

    for i in range(1024):
        yield i, [bits(50.), (i & 63) << 16, rng.randint(-80000, 80000) & NONE,
                  f(8), f(8), f(20), f(2), *v(40 if i%3 else 5), *v(5), f(8),
                  NONE if i%5 == 0 else f(2), rng.getrandbits(16), rng.randrange(16),
                  bits(1/60), bits(1/55), i >> 6 & 1, *v(5), f(2), *v(), *v(), *v(),
                  rng.choice([NONE, 9, 2]), *v(), i >> 7 & 1, bits(rng.choice([0., 20., 1e6])),
                  f(2), f(50), f(), *v(5), rng.getrandbits(16)]


def main():
    assert sha256(ELF.read_bytes()).hexdigest() == HASH
    cases = list(samples())
    with TemporaryDirectory() as tmp:
        driver, exe = Path(tmp)/"driver.rs", Path(tmp)/"driver.exe"
        driver.write_text(DRIVER.replace("__SRC__", (ROOT/"src").as_posix()), encoding="utf8")
        run(["rustc", "--edition", "2024", "-O", str(driver), "-o", str(exe)], check=True)
        inputs = "".join(" ".join(map(str, w)) + "\n" for _, w in cases)
        files = []
        for name, _ in cases[:3]:
            ram = Path(tmp)/f"{name}.bin"
            ram.write_bytes(load(ROOT / f"game/{name}.p2s"))
            files.append(str(ram))
        lines = run([str(exe), *files], input=inputs, text=True, stdout=-1, check=True).stdout.splitlines()
    nearest, trunc = Movement(False), Movement(True)
    for (name, w), line in zip(cases, lines, strict=True):
        expected = nearest.evaluate(w) + trunc.evaluate(w) + nearest.cap_and_commands(w)
        observed = list(map(int, line.split()))
        if expected != observed:
            diff = [(i, hex(a), hex(b)) for i, (a, b) in enumerate(zip(expected, observed)) if a != b]
            raise AssertionError((name, diff, w))
        if isinstance(name, str):
            print(name, "velocidade", unpack_from("<3f", pack("<3I", *observed[:3])))
    print(f"OK. {len(cases)} entradas x 49 palavras bit a bit (movimento em dois modos, limite e comandos).")


if __name__ == "__main__":
    main()
