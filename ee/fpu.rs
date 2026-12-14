//! Scalar R5900 arithmetic for the US translation. Match the local native
//! project's ps2_float.h helper rules without changing the host rounding mode.
//! Raw transfers and conversions can carry integer bits in float registers.

#[inline]
fn finite(x: f32) -> f32 {
    if x.is_finite() {
        x
    } else {
        f32::MAX.copysign(x)
    }
}

// Single-precision narrowing toward zero from an exact or widened value.
// For a nonzero nearest result that overshot, one step toward zero suffices.
#[inline]
fn chop(n: f64) -> f32 {
    let x = n as f32;
    if (x as f64).abs() > n.abs() {
        f32::from_bits(x.to_bits() - 1)
    } else {
        x
    }
}

pub fn add(a: f32, b: f32) -> f32 {
    let x = finite(a) as f64;
    let y = finite(b) as f64;
    let sum = x + y;
    // A very small term with opposite sign can change the chopped result,
    // even when binary64 addition rounded it away. Recover the signed error.
    let y_rounded = sum - x;
    let error = (x - (sum - y_rounded)) + (y - y_rounded);
    let result = chop(sum);
    if sum != 0.0
        && result as f64 == sum
        && error != 0.0
        && error.is_sign_negative() != sum.is_sign_negative()
    {
        f32::from_bits(result.to_bits() - 1)
    } else {
        result
    }
}

pub fn sub(a: f32, b: f32) -> f32 {
    add(a, -b)
}

pub fn mul(a: f32, b: f32) -> f32 {
    // A product of two finite binary32 numbers fits exactly into binary64.
    chop(finite(a) as f64 * finite(b) as f64)
}

pub fn cvt_s_w(a: f32) -> f32 {
    chop(a.to_bits() as i32 as f64)
}

// The native divide / root helpers round in single precision to nearest.
pub fn div(a: f32, b: f32) -> f32 {
    if a == 0.0 && b == 0.0 {
        // Explicit negative indefinite, as observed on the local MSVC target.
        -f32::MAX
    } else {
        finite(finite(a) / finite(b))
    }
}
pub fn sqrt(b: f32) -> f32 {
    finite(b).abs().sqrt()
}
pub fn rsqrt(a: f32, b: f32) -> f32 {
    div(a, sqrt(b))
}

// std::min and std::max preserve the first operand for equal or unordered pairs.
pub fn min(a: f32, b: f32) -> f32 {
    if b < a {
        b
    } else {
        a
    }
}
pub fn max(a: f32, b: f32) -> f32 {
    if a < b {
        b
    } else {
        a
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn truncates_operations_without_changing_divide() {
        for sign in [-1.0, 1.0] {
            let tiny = f32::from_bits(0x33c0_0000);
            assert_eq!(add(sign, sign * tiny), sign);
            assert_eq!(
                mul(sign * 1.75, f32::from_bits(0x3f80_0001)).to_bits(),
                (sign * 1.75).to_bits() + 1
            );
            assert_eq!(div(sign, 3.0), sign * (1.0 / 3.0));
            assert_eq!(
                sub(sign, sign * 2f32.powi(-100)).to_bits(),
                sign.to_bits() - 1
            );
        }
        assert_eq!(sqrt(-2.0).to_bits(), 0x3fb5_04f3);
        assert_eq!(rsqrt(1.0, 2.0).to_bits(), 0x3f35_04f3);
    }
    #[test]
    fn clamp_and_integer_bit_patterns() {
        assert_eq!(mul(f32::NAN, 0.0), 0.0);
        assert_eq!(mul(f32::MAX, 2.0), f32::MAX);
        assert_eq!(div(-1.0, 0.0), -f32::MAX);
        assert_eq!(div(0.0, 0.0), -f32::MAX);
        assert_eq!(rsqrt(3.0, -9.0), 1.0);
        assert_eq!(cvt_s_w(f32::from_bits(i32::MAX as u32)), 2147483520.0);
        assert_eq!(cvt_s_w(f32::from_bits(u32::MAX)), -1.0);
        assert_eq!(max(-0.0, 0.0).to_bits(), (-0f32).to_bits());
        assert_eq!(min(0.0, -0.0).to_bits(), 0);
        assert_eq!(min(f32::NAN, 1.0).to_bits(), f32::NAN.to_bits());
    }
}
