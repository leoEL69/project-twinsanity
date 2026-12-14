//! Operações do ELF americano, reconstruídas na ordem dos cálculos MIPS.
//! Veja docs/math.md para limites da aritmética e validação diferencial.

pub use crate::routines::inverse_length;

/// Limiar do quadrado do comprimento em 0x109214 e 0x185AB0.
pub const MIN_SQUARED: f32 = f32::from_bits(0x312b_cc76);

/// Modo usado na conversão final de ponto flutuante para inteiro.
/// As operações precedentes usam a aritmética f32 do host.
#[derive(Debug, Clone, Copy, Eq, PartialEq)]
pub enum Conversion {
    NearestEven,
    TowardZero,
}

impl Conversion {
    fn word(self, value: f32) -> i32 {
        match self {
            Self::NearestEven => value.round_ties_even() as i32,
            Self::TowardZero => value as i32,
        }
    }
}

/// O campo original é assinado e tem quatro bytes. Não se reduz a 16 bits.
#[derive(Debug, Default, Clone, Copy, Eq, PartialEq)]
#[repr(transparent)]
pub struct Angle(pub i32);

impl Angle {
    /// 0x11BFA0. O seletor padrão também abrange valores desconhecidos.
    pub fn from_unit(value: f32, selector: u32, mode: Conversion) -> Self {
        let factor = match selector {
            1 => f32::from_bits(0x4336_0b61), // graus
            2 => 65536.0,                     // voltas
            _ => f32::from_bits(0x4622_f983), // radianos
        };
        Self(mode.word(value * factor))
    }

    /// 0x11C008. A divisão intermediária é em ponto flutuante.
    pub fn divided(self, divisor: f32, mode: Conversion) -> Self {
        Self(mode.word(self.0 as f32 / divisor))
    }

    /// Primeira etapa de 0x18B918, antes da chamada à unidade vetorial.
    pub fn radians(self) -> f32 {
        self.0 as f32 * f32::from_bits(0x38c9_0fdb)
    }

    /// 0x18B738. Aproximação do jogo, inclusive para valores no limite.
    pub fn acos(value: f32, mode: Conversion) -> Self {
        let a = arc_polynomial(value.abs());
        let angle = if value < 0.0 {
            std::f32::consts::PI - a
        } else {
            a
        };
        Self::from_unit(angle, 0, mode)
    }

    /// 0x18B7F8. Usa o mesmo polinômio de 0x18B738.
    pub fn asin(value: f32, mode: Conversion) -> Self {
        let a = std::f32::consts::FRAC_PI_2 - arc_polynomial(value.abs());
        Self::from_unit(if value < 0.0 { -a } else { a }, 0, mode)
    }
}

fn arc_polynomial(x: f32) -> f32 {
    let p = x * f32::from_bits(0xbc99_6e30) + f32::from_bits(0x3d98_1627);
    let p = p * x - f32::from_bits(0x3e59_3484);
    let p = p * x + f32::from_bits(0x3fc9_0da4);
    (1.0 - x).max(0.0).sqrt() * p
}

/// Valores de 0x2E6FA8 a 0x2E7000 em ordem little-endian.
pub const PALETTE: [u32; 23] = [
    0x0000_0000,
    0x0000_00c0,
    0x0000_c000,
    0x00c0_0000,
    0x0000_c0c0,
    0x00c0_c000,
    0x00c0_00c0,
    0x00c0_c0c0,
    0x8000_0000,
    0x8000_00c0,
    0x8000_c000,
    0x80c0_0000,
    0x8000_c0c0,
    0x80c0_c000,
    0x80c0_00c0,
    0x80c0_c0c0,
    0x80b8_b8b8,
    0x80a0_a0a0,
    0x8078_7878,
    0x8060_6060,
    0x8048_4848,
    0x8030_3030,
    0x8018_1818,
];

/// 0x11BF10. Restringe a leitura à região de cores reconhecida.
pub fn color(index: usize) -> Option<[u8; 4]> {
    PALETTE.get(index).copied().map(u32::to_le_bytes)
}

/// 0x101218 e auxiliares em 0x101728–0x1017A4. SB grava só o byte baixo.
pub fn rgba([r, g, b, a]: [f32; 4], mode: Conversion) -> [u8; 4] {
    [
        mode.word(r * 192.0) as u8,
        mode.word(g * 192.0) as u8,
        mode.word(b * 192.0) as u8,
        mode.word(a * 128.0) as u8,
    ]
}

/// 0x11BF30.
pub fn rgb([r, g, b]: [f32; 3], mode: Conversion) -> [u8; 4] {
    rgba([r, g, b, 1.0], mode)
}

#[derive(Debug, Default, Clone, Copy, PartialEq)]
#[repr(C, align(16))]
pub struct Vec4(pub [f32; 4]);

impl Vec4 {
    /// 0x11C098. LQ/SQ preservam os 128 bits, inclusive W.
    pub fn copy_from(&mut self, source: Self) -> &mut Self {
        *self = source;
        self
    }

    /// 0x11C0A8. Retém somente a soma de endereço do PS2, sem desreferenciar.
    pub fn address(base: u32, index: u32) -> u32 {
        base.wrapping_add(index.wrapping_shl(4))
    }

    pub fn xyz(self) -> [f32; 3] {
        let [x, y, z, _] = self.0;
        [x, y, z]
    }

    /// 0x11C0B8. Diferentemente de 0x11C030, eleva o limite ao quadrado e
    /// inclui W. O último passo é uma aproximação de RSQRT.S no host.
    pub fn inverse_length4(self, fallback: f32, threshold: f32) -> f32 {
        let [x, y, z, w] = self.0;
        let sum = ((x * x + y * y) + z * z) + w * w;
        if threshold * threshold < sum {
            1.0 / sum.sqrt()
        } else {
            fallback
        }
    }

    /// 0x1861A0. Dois quaternions com sinais opostos representam a mesma rotação.
    pub fn same_rotation(self, other: Self, tolerance: f32) -> bool {
        let a = self.0;
        let b = other.0;
        (0..4).all(|i| (a[i] - b[i]).abs() <= tolerance)
            || (0..4).all(|i| (a[i] + b[i]).abs() <= tolerance)
    }

    /// Bloco 0x109200–0x1092C0. A componente W é herdada de source.
    pub fn direction_from(self, source: Self, speed: f32) -> Self {
        let delta = std::array::from_fn(|i| -(source.0[i] - self.0[i]));
        let v = normalize(delta).map(|c| c * speed);
        Self([v[0], v[1], v[2], source.0[3]])
    }
}

fn normalize(v: [f32; 3]) -> [f32; 3] {
    let scale = inverse_length(v, MIN_SQUARED);
    v.map(|c| c * scale)
}

#[derive(Debug, Default, Clone, Copy, PartialEq)]
#[repr(C, align(16))]
pub struct Matrix(pub [Vec4; 4]);

impl Matrix {
    /// 0x18BA58. Transpõe os quatro vetores passados como colunas.
    pub fn from_columns(columns: [Vec4; 4]) -> Self {
        Self(std::array::from_fn(|i| {
            Vec4(columns.map(|column| column.0[i]))
        }))
    }

    /// 0x185A40. A terceira linha é a direção fornecida pelo chamador.
    pub fn facing([x, y, z]: [f32; 3]) -> Self {
        let h = 1.0 - y * y;
        let (right, up) = if h == 0.0 {
            let sign = if y > 0.0 { 1.0 } else { -1.0 };
            ([0.0, 0.0, sign], [sign, 0.0, 0.0])
        } else {
            let [u, v, w] = normalize([-x * y, h, -y * z]);
            let right = normalize([v * z - w * y, w * x - u * z, u * y - v * x]);
            (right, [u, v, w])
        };
        Self([
            Vec4([right[0], right[1], right[2], 0.0]),
            Vec4([up[0], up[1], up[2], 0.0]),
            Vec4([x, y, z, 0.0]),
            Vec4([0.0, 0.0, 0.0, 1.0]),
        ])
    }

    /// 0x186900. Mantém a ordem das comparações em caso de empate.
    pub fn quaternion(self) -> Vec4 {
        let m = self.0.map(|row| row.0);
        let trace = (m[0][0] + m[1][1]) + m[2][2];
        if trace > 0.0 {
            let root = (trace + 1.0).sqrt();
            let factor = 0.5 / root;
            return Vec4([
                (m[1][2] - m[2][1]) * factor,
                (m[2][0] - m[0][2]) * factor,
                (m[0][1] - m[1][0]) * factor,
                root * 0.5,
            ]);
        }
        let mut i = usize::from(m[0][0] < m[1][1]);
        if m[i][i] < m[2][2] {
            i = 2;
        }
        let next = [1, 2, 0]; // 0x2F5820
        let j = next[i];
        let k = next[j];
        let root = ((m[i][i] - (m[j][j] + m[k][k])) + 1.0).sqrt();
        let factor = if root == 0.0 { root } else { 0.5 / root };
        let mut q = [0.0; 4];
        q[i] = root * 0.5;
        q[j] = (m[i][j] + m[j][i]) * factor;
        q[k] = (m[i][k] + m[k][i]) * factor;
        q[3] = (m[j][k] - m[k][j]) * factor;
        Vec4(q)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use Conversion::*;

    #[test]
    fn full_turn_keeps_all_bits() {
        assert_eq!(Angle::from_unit(360., 1, NearestEven), Angle(65536));
        assert_eq!(Angle::from_unit(-0.25, 2, TowardZero), Angle(-16384));
        assert_eq!(
            Angle::from_unit(std::f32::consts::PI, 0, NearestEven),
            Angle(32768)
        );
        assert_eq!(Angle(7).divided(2., NearestEven), Angle(4));
        assert_eq!(Angle(7).divided(2., TowardZero), Angle(3));
    }

    #[test]
    fn vertical_and_forward() {
        assert_eq!(Matrix::facing([0., -1., 0.]).0[0], Vec4([0., 0., -1., 0.]));
        let q = Matrix::facing([0., 0., 1.]).quaternion();
        assert_eq!(q, Vec4([0., 0., 0., 1.]));
        assert!(q.same_rotation(Vec4([0., 0., 0., -1.]), 0.));
    }

    #[test]
    fn aligned_stride_and_copy() {
        assert_eq!(std::mem::size_of::<Vec4>(), 16);
        assert_eq!(std::mem::align_of::<Vec4>(), 16);
        assert_eq!(std::mem::size_of::<Matrix>(), 64);
        assert_eq!(Vec4::address(0x2000, 3), 0x2030);
        assert_eq!(Vec4::address(0xffff_fff0, 1), 0);
        let mut a = Vec4::default();
        let b = Vec4([0., 1., 2., 3.]);
        assert_eq!(*a.copy_from(b), b);
    }

    #[test]
    fn colors_keep_low_byte() {
        assert_eq!(rgb([1.; 3], NearestEven), color(15).unwrap());
        assert_eq!(rgba([2., -1., 0., 1.], TowardZero), [128, 64, 0, 128]);
        assert!(color(PALETTE.len()).is_none());
    }

    #[test]
    fn direction_and_fallback() {
        let target = Vec4([3., 4., 0., 1.]);
        let origin = Vec4([0., 0., 0., 7.]);
        assert_eq!(target.direction_from(origin, 5.), Vec4([3., 4., 0., 7.]));
        assert_eq!(target.direction_from(target, 5.), Vec4([0., 0., 0., 1.]));
        assert_eq!(origin.inverse_length4(9., 7.), 9.);
    }
}
