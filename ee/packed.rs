//! R5900 MMI operations used by SLUS_209.09. Each register is passed by value.
//! Lane zero occupies the least significant bits, regardless of host endianness.
//! Operand order follows rs, rt in the EE encoding.

#[inline]
fn halfwords(s: u128, t: u128, op: impl Fn(i16, i16) -> i16) -> u128 {
    let mut result = 0;
    for i in 0..8 {
        let shift = 16 * i;
        let x = (s >> shift) as i16;
        let y = (t >> shift) as i16;
        result |= (op(x, y) as u16 as u128) << shift;
    }
    result
}

#[inline]
pub fn psubw(s: u128, t: u128) -> u128 {
    let mut result = 0;
    for i in 0..4 {
        let shift = 32 * i;
        let x = (s >> shift) as u32;
        let y = (t >> shift) as u32;
        result |= (x.wrapping_sub(y) as u128) << shift;
    }
    result
}

#[inline]
pub fn paddh(s: u128, t: u128) -> u128 {
    halfwords(s, t, i16::wrapping_add)
}

#[inline]
pub fn pcgth(s: u128, t: u128) -> u128 {
    halfwords(s, t, |x, y| if x > y { -1 } else { 0 })
}

#[inline]
pub fn pmaxh(s: u128, t: u128) -> u128 {
    halfwords(s, t, i16::max)
}

#[inline]
pub fn pminh(s: u128, t: u128) -> u128 {
    halfwords(s, t, i16::min)
}

#[inline]
pub fn psubb(s: u128, t: u128) -> u128 {
    let x = s.to_le_bytes();
    let y = t.to_le_bytes();
    u128::from_le_bytes(core::array::from_fn(|i| x[i].wrapping_sub(y[i])))
}

#[inline]
pub fn pextlw(s: u128, t: u128) -> u128 {
    let low = (t as u32 as u128) | ((s as u32 as u128) << 32);
    let high = ((t >> 32) as u32 as u128) | (((s >> 32) as u32 as u128) << 32);
    low | (high << 64)
}

#[inline]
pub fn pextuw(s: u128, t: u128) -> u128 {
    pextlw(s >> 64, t >> 64)
}

#[inline]
pub fn pextlb(s: u128, t: u128) -> u128 {
    let x = s.to_le_bytes();
    let y = t.to_le_bytes();
    let mut bytes = [0; 16];
    for i in 0..8 {
        bytes[2 * i] = y[i];
        bytes[2 * i + 1] = x[i];
    }
    u128::from_le_bytes(bytes)
}

#[inline]
pub fn pextub(s: u128, t: u128) -> u128 {
    pextlb(s >> 64, t >> 64)
}

#[inline]
pub fn ppacb(s: u128, t: u128) -> u128 {
    // Extract the low byte of each halfword, with no saturation.
    let x = s.to_le_bytes();
    let y = t.to_le_bytes();
    let mut bytes = [0; 16];
    for i in 0..8 {
        bytes[i] = y[2 * i];
        bytes[i + 8] = x[2 * i];
    }
    u128::from_le_bytes(bytes)
}

#[inline]
pub fn pcpyld(s: u128, t: u128) -> u128 {
    (s << 64) | (t as u64 as u128)
}

#[inline]
pub fn pcpyud(s: u128, t: u128) -> u128 {
    (s >> 64) | (t & (u128::MAX << 64))
}

#[inline]
pub fn pcpyh(t: u128) -> u128 {
    // Broadcast lane 0 in the lower doubleword and lane 4 in the upper.
    (t & 0x0000_0000_0000_ffff_0000_0000_0000_ffff) * 0x0001_0001_0001_0001
}

#[inline]
pub fn qfsrv(s: u128, t: u128, shift_in_bytes: u32) -> u128 {
    let bits = (shift_in_bytes & 15) * 8;
    if bits == 0 {
        t
    } else {
        (t >> bits) | (s << (128 - bits))
    }
}

// Widen first to match the local recompiler's integer promotions for the
// five-bit immediate. SLUS_209.09 uses shift counts 1, 2 and 15.
#[inline]
pub fn psllh(t: u128, sh: u32) -> u128 {
    halfwords(t, 0, |x, _| ((x as u16 as u32) << (sh & 31)) as i16)
}

#[inline]
pub fn psrah(t: u128, sh: u32) -> u128 {
    halfwords(t, 0, |x, _| ((x as i32) >> (sh & 31)) as i16)
}

#[inline]
pub fn psrlh(t: u128, sh: u32) -> u128 {
    halfwords(t, 0, |x, _| ((x as u16 as u32) >> (sh & 31)) as i16)
}

#[cfg(test)]
mod tests {
    use super::*;

    const S: u128 = 0x1f1e1d1c_1b1a1918_17161514_13121110;
    const T: u128 = 0x0f0e0d0c_0b0a0908_07060504_03020100;

    #[test]
    fn wrapping_does_not_cross_lanes() {
        assert_eq!(psubb(0, 1), 0xff);
        assert_eq!(psubw(0, 1), 0xffff_ffff);
        assert_eq!(psubw(0, 1 << 96), 0xffff_ffff << 96);
        assert_eq!(paddh(u128::MAX, 1), u128::MAX << 16);
        assert_eq!(paddh(0x7fff, 1), 0x8000);
    }

    #[test]
    fn signed_comparison_and_equality() {
        let s = 0x8000_0000_0001_ffff;
        let t = 0x7fff_0000_ffff_8000;
        assert_eq!(pcgth(s, t), 0xffff_ffff);
        assert_eq!(pcgth(s, s), 0);
        assert_eq!(pmaxh(s, t), 0x7fff_0000_0001_ffff);
        assert_eq!(pminh(s, t), 0x8000_0000_ffff_8000);
    }

    #[test]
    fn extend_and_pack_order() {
        assert_eq!(pextlw(S, T), 0x17161514_07060504_13121110_03020100);
        assert_eq!(pextuw(S, T), 0x1f1e1d1c_0f0e0d0c_1b1a1918_0b0a0908);
        assert_eq!(pextlb(S, T), 0x17071606_15051404_13031202_11011000);
        assert_eq!(pextub(S, T), 0x1f0f1e0e_1d0d1c0c_1b0b1a0a_19091808);
        assert_eq!(ppacb(S, T), 0x1e1c1a18_16141210_0e0c0a08_06040200);
        assert_eq!(ppacb(pextub(S, T), pextlb(S, T)), T);
    }

    #[test]
    fn doublewords_and_broadcast() {
        assert_eq!(pcpyld(S, T), 0x17161514_13121110_07060504_03020100);
        assert_eq!(pcpyud(S, T), 0x0f0e0d0c_0b0a0908_1f1e1d1c_1b1a1918);
        assert_eq!(pcpyh(T), 0x09080908_09080908_01000100_01000100);
        assert_eq!(pcpyh(u128::MAX), u128::MAX);
    }

    #[test]
    fn byte_windows_include_zero_and_doubleword_boundaries() {
        for n in 0..64 {
            let bytes = core::array::from_fn(|i| (n % 16) as u8 + i as u8);
            assert_eq!(qfsrv(S, T, n).to_le_bytes(), bytes);
        }
    }

    #[test]
    fn signed_and_logical_shifts() {
        let t = 0x8000_7fff_ffff_0001;
        assert_eq!(psllh(t, 1), 0x0000_fffe_fffe_0002);
        assert_eq!(psrlh(t, 2), 0x2000_1fff_3fff_0000);
        assert_eq!(psrah(t, 15), 0xffff_0000_ffff_0000);
        assert_eq!(psrlh(t, 15), 0x0001_0000_0001_0000);
        assert_eq!(psllh(t, 16), 0);
        assert_eq!(psrah(t, 31), 0xffff_0000_ffff_0000);
        assert_eq!(psrlh(t, 0), t);
    }
}
