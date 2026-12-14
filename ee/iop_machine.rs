//! Interfaces for the generated IOP Rust modules. Addresses include the
//! module load base. An external host owns RAM, MMIO, COP0 and library links.

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Step {
    Next(u32),
    External(u32),
    Import {
        library: &'static str,
        version: u16,
        ordinal: u16,
        return_pc: u32,
    },
    Syscall {
        pc: u32,
        code: u32,
    },
    Break {
        pc: u32,
        code: u32,
    },
    Overflow {
        pc: u32,
        delay: bool,
    },
    Misaligned {
        pc: u32,
        address: u32,
        store: bool,
        delay: bool,
    },
}

pub trait Bus {
    /// Native widths 1, 2, 4, in little-endian order. Values are zero extended.
    fn read(&mut self, address: u32, bytes: u8) -> u32;
    fn write(&mut self, address: u32, bytes: u8, value: u32);
    fn read_control(&mut self, register: u8) -> u32;
    fn write_control(&mut self, register: u8, value: u32);
}

pub struct Cpu<'a> {
    pub g: [u32; 32],
    pub hi: u32,
    pub lo: u32,
    pub base: u32,
    pub bus: &'a mut dyn Bus,
    /// The immediately following instruction still reads the old value.
    pub pending: Option<(usize, u32)>,
}

impl<'a> Cpu<'a> {
    pub fn new(bus: &'a mut dyn Bus, base: u32) -> Self {
        Self {
            g: [0; 32],
            hi: 0,
            lo: 0,
            base,
            bus,
            pending: None,
        }
    }

    pub fn r(&self, r: usize) -> u32 {
        if r == 0 { 0 } else { self.g[r] }
    }

    pub fn tick(&mut self) {
        if let Some((r, value)) = self.pending.take() {
            if r != 0 {
                self.g[r] = value;
            }
        }
    }

    pub fn put(&mut self, r: usize, value: u32) {
        self.tick();
        if r != 0 {
            self.g[r] = value;
        }
    }

    pub fn checked_add(
        &mut self,
        r: usize,
        x: u32,
        y: u32,
        pc: u32,
        delay: bool,
    ) -> Result<(), Step> {
        match (x as i32).checked_add(y as i32) {
            Some(v) => {
                self.put(r, v as u32);
                Ok(())
            }
            None => {
                self.tick();
                Err(Step::Overflow { pc, delay })
            }
        }
    }

    pub fn read(
        &mut self,
        r: usize,
        address: u32,
        bytes: u8,
        signed: bool,
        pc: u32,
        delay: bool,
    ) -> Result<(), Step> {
        if address & (bytes as u32 - 1) != 0 {
            self.tick();
            return Err(Step::Misaligned {
                pc,
                address,
                store: false,
                delay,
            });
        }
        self.load(r, address, bytes, signed);
        Ok(())
    }

    pub fn write(
        &mut self,
        address: u32,
        bytes: u8,
        value: u32,
        pc: u32,
        delay: bool,
    ) -> Result<(), Step> {
        if address & (bytes as u32 - 1) != 0 {
            self.tick();
            return Err(Step::Misaligned {
                pc,
                address,
                store: true,
                delay,
            });
        }
        self.store(address, bytes, value);
        Ok(())
    }

    fn queue(&mut self, r: usize, value: u32) {
        self.tick();
        if r != 0 {
            self.pending = Some((r, value));
        }
    }

    pub fn load(&mut self, r: usize, address: u32, bytes: u8, signed: bool) {
        let value = self.bus.read(address, bytes);
        self.queue(
            r,
            match (bytes, signed) {
                (1, true) => value as i8 as u32,
                (2, true) => value as i16 as u32,
                (1, false) => value & 255,
                (2, false) => value & 65535,
                _ => value,
            },
        );
    }

    pub fn store(&mut self, address: u32, bytes: u8, value: u32) {
        self.tick();
        self.bus.write(
            address,
            bytes,
            match bytes {
                1 => value & 255,
                2 => value & 65535,
                _ => value,
            },
        );
    }

    pub fn load_partial(&mut self, r: usize, a: u32, left: bool) {
        let offset = a & 3;
        let word = self.bus.read(a & !3, 4);
        // Consecutive LWL/LWR merge the pending value of the same register.
        let prev = match self.pending {
            Some((dst, v)) if dst == r => v,
            _ => self.r(r),
        };
        let v = if left {
            let sh = (3 - offset) * 8;
            (word << sh) | (prev & !(u32::MAX << sh))
        } else {
            let sh = offset * 8;
            (word >> sh) | (prev & !(u32::MAX >> sh))
        };
        self.queue(r, v);
    }

    pub fn store_partial(&mut self, a: u32, v: u32, left: bool) {
        self.tick();
        let k = a & 3;
        if left {
            for i in 0..=k {
                self.bus
                    .write((a & !3) + i, 1, (v >> ((3 - k + i) * 8)) & 255);
            }
        } else {
            for i in k..4 {
                self.bus.write((a & !3) + i, 1, (v >> ((i - k) * 8)) & 255);
            }
        }
    }

    pub fn mfc0(&mut self, dst: usize, cr: u8) {
        let value = self.bus.read_control(cr);
        self.queue(dst, value);
    }
    pub fn mtc0(&mut self, cr: u8, value: u32) {
        self.tick();
        self.bus.write_control(cr, value);
    }

    pub fn product(&mut self, value: u64) {
        self.tick();
        self.lo = value as u32;
        self.hi = (value >> 32) as u32;
    }
    pub fn divide(&mut self, a: u32, b: u32, signed: bool) {
        self.tick();
        (self.lo, self.hi) = if b == 0 {
            (
                if signed && (a as i32) < 0 {
                    1
                } else {
                    u32::MAX
                },
                a,
            )
        } else if signed {
            let (a, b) = (a as i32, b as i32);
            (a.wrapping_div(b) as u32, a.wrapping_rem(b) as u32)
        } else {
            (a / b, a % b)
        };
    }
}

/// Linker fixups are computed from the untouched ELF, including HI16/LO16
/// carry and auxiliary relocation slots used by STREAM. Data includes BSS.
pub struct Image {
    pub bytes: &'static [u8],
    pub entry: u32,
    pub gp: u32,
    pub fixes: &'static [(u32, u8, u32)],
}

impl Image {
    pub fn relocate(&self, base: u32, dest: &mut [u8]) {
        assert_eq!(base & 3, 0);
        dest[..self.bytes.len()].copy_from_slice(self.bytes);
        for &(offset, kind, value) in self.fixes {
            let i = offset as usize;
            let val = value.wrapping_add(base);
            match kind {
                2 | 4 => {
                    let v = if kind == 4 {
                        let op = u32::from_le_bytes(self.bytes[i..i + 4].try_into().unwrap())
                            & 0xfc00_0000;
                        op | ((val >> 2) & 0x03ff_ffff)
                    } else {
                        val
                    };
                    dest[i..i + 4].copy_from_slice(&v.to_le_bytes());
                }
                5 | 6 => {
                    let v = if kind == 5 {
                        val.wrapping_add(0x8000) >> 16
                    } else {
                        val
                    };
                    dest[i..i + 2].copy_from_slice(&(v as u16).to_le_bytes());
                }
                _ => unreachable!("unknown linker fixup"),
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    struct Ram([u8; 32]);
    impl Bus for Ram {
        fn read(&mut self, a: u32, n: u8) -> u32 {
            (0..n).fold(0, |v, i| {
                v | ((self.0[a as usize + i as usize] as u32) << (8 * i))
            })
        }
        fn write(&mut self, a: u32, n: u8, v: u32) {
            for i in 0..n {
                self.0[a as usize + i as usize] = (v >> (8 * i)) as u8;
            }
        }
        fn read_control(&mut self, _: u8) -> u32 {
            0x1234
        }
        fn write_control(&mut self, _: u8, _: u32) {}
    }
    #[test]
    fn full_load_delay_and_overwrite() {
        let mut ram = Ram([0xff; 32]);
        let mut c = Cpu::new(&mut ram, 0);
        c.load(2, 0, 2, true);
        c.put(3, c.r(2));
        assert_eq!((c.r(2), c.r(3)), (u32::MAX, 0));
        c.load(2, 0, 1, false);
        c.put(2, 1);
        assert_eq!(c.r(2), 1);
        c.mfc0(3, 12);
        assert_eq!(c.r(3), 0);
        c.tick();
        assert_eq!(c.r(3), 0x1234);
    }
    #[test]
    fn unaligned_pairs() {
        for i in 0..4 {
            let mut ram = Ram([0xaa; 32]);
            let mut c = Cpu::new(&mut ram, 0);
            let a = 8 + i;
            c.store_partial(a + 3, 0x80706050, true);
            c.store_partial(a, 0x80706050, false);
            c.load_partial(2, a + 3, true);
            c.load_partial(2, a, false);
            c.tick();
            assert_eq!(c.r(2), 0x80706050);
            assert_eq!(c.bus.read(a - 1, 1), 0xaa);
            assert_eq!(c.bus.read(a + 4, 1), 0xaa);
        }
    }
    #[test]
    fn divide_edges() {
        let mut ram = Ram([0; 32]);
        let mut c = Cpu::new(&mut ram, 0);
        c.divide(i32::MIN as u32, u32::MAX, true);
        assert_eq!((c.lo, c.hi), (0x80000000, 0));
        c.divide(0x80000000, 0, true);
        assert_eq!((c.lo, c.hi), (1, 0x80000000));
        c.divide(9, 0, false);
        assert_eq!((c.lo, c.hi), (u32::MAX, 9));
    }
}
