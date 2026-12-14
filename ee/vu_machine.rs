//! Shared register and write-back state for the generated vector programs.
//! Program counters count 64-bit pairs. Data addresses count 128-bit vectors.

pub type Quad = [u32; 4];
pub type Slot = (usize, u16);

#[derive(Debug, Clone, Copy, Default, PartialEq, Eq)]
pub struct Events {
    pub kick: Option<u16>,
    pub sync: bool,
    pub stopped: bool,
}

#[derive(Clone, Copy)]
enum Delay {
    End,
    Branch(u16),
}

#[derive(Clone)]
pub struct Vu {
    pub vf: [Quad; 32],
    pub vi: [u16; 16],
    pub acc: Quad,
    pub mem: [Quad; 1024],
    pub q: u32,
    pub i: u32,
    pub r: u32,
    pub mac: u16,
    pub status: u16,
    pub clip: u32,
    pub top: u16,
    pub pc: u16,
    pub cycle: u64,
    pub events: Events,
    pub unit: u8,
    vf_ready: [[u64; 4]; 32],
    vi_ready: [u64; 16],
    next_q: Option<(u64, u32, u16)>,
    next_mac: [Option<(u64, u16)>; 4],
    next_clip: [Option<(u64, u32)>; 4],
    delay: Option<Delay>,
    target: Option<u16>,
}

impl Default for Vu {
    fn default() -> Self {
        let mut state = Self {
            vf: [[0; 4]; 32],
            vi: [0; 16],
            acc: [0; 4],
            mem: [[0; 4]; 1024],
            q: 0,
            i: 0,
            r: 0x3f800000,
            mac: 0,
            status: 0,
            clip: 0,
            top: 0,
            pc: 0,
            cycle: 0,
            events: Events::default(),
            unit: 1,
            vf_ready: [[0; 4]; 32],
            vi_ready: [0; 16],
            next_q: None,
            next_mac: [None; 4],
            next_clip: [None; 4],
            delay: None,
            target: None,
        };
        state.vf[0][3] = 1.0f32.to_bits();
        state
    }
}

pub fn clamp(v: u32) -> u32 {
    let sign = v & 0x80000000;
    match v & 0x7f800000 {
        0 => sign,
        0x7f800000 => sign | 0x7f7fffff,
        _ => v,
    }
}

fn float(v: u32) -> f64 {
    f32::from_bits(clamp(v)) as f64
}

// FMAC results use a widened intermediate and round the narrowing conversion
// toward zero. This approximates the hardware's finite arithmetic.
// Recover a tiny term lost during binary64 addition before chopping to single precision.
// A product of two binary32 operands fits exactly in binary64.
pub fn chop_add(a: f64, b: f64) -> u32 {
    let sum = a + b;
    let virt = sum - a;
    let error = (a - (sum - virt)) + (b - virt);
    let rounded = narrow(sum);
    if sum != 0.
        && (f32::from_bits(rounded) as f64) == sum
        && error != 0.
        && (error.is_sign_negative() != sum.is_sign_negative())
    {
        rounded - 1
    } else {
        rounded
    }
}

pub fn narrow(n: f64) -> u32 {
    let x = n as f32;
    if (x as f64).abs() > n.abs() {
        x.to_bits() - 1
    } else {
        x.to_bits()
    }
}

pub fn itof(v: Quad, bits: u32) -> Quad {
    v.map(|x| narrow((x as i32 as f64) / (1u32 << bits) as f64))
}
pub fn ftoi(v: Quad, bits: u32) -> Quad {
    v.map(|x| (float(x) * (1u32 << bits) as f64) as i32 as u32)
}
pub fn extrema(a: Quad, b: Quad, max: bool) -> Quad {
    core::array::from_fn(|k| {
        let (a, b) = (a[k] as i32, b[k] as i32);
        if max ^ (a < 0 && b < 0) {
            a.max(b) as u32
        } else {
            a.min(b) as u32
        }
    })
}

impl Vu {
    pub fn pc_mask(&self) -> u16 {
        if self.unit == 0 { 511 } else { 2047 }
    }
    pub fn addr(&self, reg: usize, offset: i16) -> usize {
        (self.vi[reg].wrapping_add_signed(offset) & (self.pc_mask() >> 1)) as usize
    }
    pub fn put_vi(&mut self, d: usize, value: u16) {
        if d != 0 {
            self.vi[d] = value;
        }
    }
    pub fn ilw(&mut self, d: usize, p: usize, lane: usize) {
        self.put_vi(d, self.mem[p][lane] as u16);
        if d != 0 {
            self.vi_ready[d] = self.cycle + 4;
        }
    }
    pub fn write(&mut self, d: usize, mask: u8, value: Quad) {
        if d == 0 {
            return;
        }
        for (k, &v) in value.iter().enumerate() {
            if (mask & (8 >> k)) != 0 {
                if d == 32 {
                    self.acc[k] = v;
                } else {
                    self.vf[d][k] = v;
                    self.vf_ready[d][k] = self.cycle + 4;
                }
            }
        }
    }
    pub fn store(&mut self, p: usize, mask: u8, value: Quad) {
        for (k, &x) in value.iter().enumerate() {
            if mask & (8 >> k) != 0 {
                self.mem[p][k] = x;
            }
        }
    }
    pub fn branch(&mut self, cond: bool, offset: i16) {
        if cond {
            self.target =
                Some(self.pc.wrapping_add(1).wrapping_add_signed(offset) & self.pc_mask());
        }
    }
    pub fn jump(&mut self, target: u16) {
        self.target = Some(target & self.pc_mask());
    }
    pub fn link(&mut self, d: usize) {
        self.put_vi(d, self.pc.wrapping_add(2) & 2047);
    }

    pub fn begin(&mut self, reads: &[(usize, u8)], branches: &[usize], wait_q: bool) {
        self.events = Events::default();
        self.vf[0] = [0, 0, 0, 0x3f800000];
        self.vi[0] = 0;
        self.acc = self.acc.map(clamp);
        self.cycle += 1;
        for &(r, mask) in reads {
            for k in 0..4 {
                if mask & (8 >> k) != 0 {
                    self.cycle = self.cycle.max(self.vf_ready[r][k]);
                }
            }
        }
        for &r in branches {
            self.cycle = self.cycle.max(self.vi_ready[r]);
        }
        if wait_q && let Some((due, _, _)) = self.next_q {
            self.cycle = self.cycle.max(due);
        }
        self.retire(self.cycle);
    }

    pub fn end(&mut self, stop: bool, sync: bool) -> Events {
        self.events.sync = sync;
        let mut next = self.pc.wrapping_add(1) & self.pc_mask();
        let proposed = self.target.take();
        match self.delay.take() {
            Some(Delay::End) => {
                self.events.stopped = true;
                self.flush();
            }
            Some(Delay::Branch(to)) => next = to,
            None if stop => self.delay = Some(Delay::End),
            None => self.delay = proposed.map(Delay::Branch),
        }
        self.pc = next;
        self.events
    }
    pub fn flush(&mut self) {
        self.retire(u64::MAX);
        self.vi_ready = [0; 16];
        self.vf_ready = [[0; 4]; 32];
    }

    fn retire(&mut self, until: u64) {
        if let Some((due, value, flags)) = self.next_q
            && due <= until
        {
            self.q = value;
            self.status = (self.status & !0x30) | flags;
            self.next_q = None;
        }
        while let Some((index, (_, mac))) = self
            .next_mac
            .iter()
            .enumerate()
            .filter_map(|(k, row)| row.map(|x| (k, x)))
            .filter(|(_, x)| x.0 <= until)
            .min_by_key(|(_, x)| x.0)
        {
            self.next_mac[index] = None;
            self.mac = mac;
            let mut flags = 0;
            for k in 0..4 {
                if mac & (15 << (4 * k)) != 0 {
                    flags |= 1 << k;
                }
            }
            self.status = (self.status & 0xff0) | flags | (flags << 6);
        }
        while let Some((index, (_, clip))) = self
            .next_clip
            .iter()
            .enumerate()
            .filter_map(|(k, row)| row.map(|x| (k, x)))
            .filter(|(_, x)| x.0 <= until)
            .min_by_key(|(_, x)| x.0)
        {
            self.next_clip[index] = None;
            self.clip = clip;
        }
    }

    pub fn calc(&mut self, a: Quad, b: Quad, mask: u8, op: fn(f64, f64, f64) -> u32) -> Quad {
        let mut mac = 0;
        let result = core::array::from_fn(|k| {
            let bits = op(float(a[k]), float(b[k]), float(self.acc[k]));
            let lane = 8 >> k;
            if mask & lane != 0 {
                let lane = lane as u16;
                if bits >> 31 != 0 {
                    mac |= lane << 4;
                }
                match bits & 0x7f800000 {
                    0 => {
                        mac |= lane;
                        if bits & 0x7fffff != 0 {
                            mac |= lane << 8;
                        }
                    }
                    0x7f800000 => mac |= lane << 12,
                    _ => {}
                }
            }
            clamp(bits)
        });
        self.next_mac[self.cycle as usize & 3] = Some((self.cycle + 4, mac));
        result
    }

    pub fn push_clip(&mut self, v: Quad, w: u32) {
        let limit = if w & 0x7f800000 == 0 {
            0x007fffff
        } else {
            w & 0x7fffffff
        } as i32;
        let mut bits = 0;
        for (k, &x) in v[..3].iter().enumerate() {
            if (x as i32) > limit {
                bits |= 1 << (2 * k);
            }
            if ((x ^ 0x80000000) as i32) > limit {
                bits |= 2 << (2 * k);
            }
        }
        let old = self
            .next_clip
            .iter()
            .flatten()
            .max_by_key(|x| x.0)
            .map_or(self.clip, |x| x.1);
        self.next_clip[self.cycle as usize & 3] =
            Some((self.cycle + 4, ((old << 6) | bits) & 0xffffff));
    }

    fn issue_q(&mut self, value: u32, latency: u64, flags: u16) {
        self.next_q = Some((self.cycle + latency, clamp(value), flags | (flags << 6)));
    }
    pub fn divide(&mut self, a: u32, b: u32, root: bool) {
        let x = float(a);
        let y = float(b);
        let delay = if root { 13 } else { 7 };
        if y == 0.0 {
            let flag = if x != 0.0 {
                32
            } else if root {
                48
            } else {
                16
            };
            let mag = if root && x == 0.0 { 0 } else { 0x7f7fffff };
            self.issue_q(((a ^ b) & 0x80000000) | mag, delay, flag);
        } else {
            let denom = if root {
                float(narrow(y.abs().sqrt()))
            } else {
                y
            };
            self.issue_q(
                narrow(x / denom),
                delay,
                if root && y < 0.0 { 16 } else { 0 },
            );
        }
    }
    pub fn sqrt(&mut self, b: u32) {
        let y = float(b);
        self.issue_q(narrow(y.abs().sqrt()), 7, if y < 0.0 { 16 } else { 0 });
    }
}
