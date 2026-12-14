//! Movimento de SLUS_209.09 até a entrega do deslocamento à colisão.
//! Os endereços, entradas externas e ramos ainda ausentes estão em docs/player.md.

use crate::math::{Angle, Conversion, MIN_SQUARED, inverse_length};

type Xyz = [f32; 3];
const TURN: u64 = 1 << 48;
const FORWARD: u64 = 1 << 49;
const STRAFE: u64 = 1 << 50;
const IMPULSE: u64 = 1 << 51;
const SCALE: u64 = 1 << 52;
const REDUCED_TURN: u64 = 1 << 53;
const ATTACHED: u64 = 1 << 54;

#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct Commands {
    /// Palavra de 64 bits em +0x18. A metade baixa é a gravidade em f32.
    pub flags: u64,
    pub turn_rate: Angle,
    pub forward: f32,
    pub strafe: f32,
    pub impulse: f32,
    pub scale: f32,
}

impl Commands {
    /// 0x140170. Mantém o giro e os valores dos campos.
    pub fn reset_axes(&mut self) {
        self.flags &= !(FORWARD | STRAFE | IMPULSE | SCALE);
    }

    /// 0x140200.
    pub fn reset_turn(&mut self) {
        self.flags &= !TURN;
    }

    /// 0x1402C8 a 0x1403C4. O primeiro comando de cada tipo vence.
    fn set<T>(flags: &mut u64, bit: u64, field: &mut T, value: T) -> bool {
        if *flags & bit != 0 {
            return false;
        }
        *flags |= bit;
        *field = value;
        true
    }

    pub fn set_turn_rate(&mut self, value: Angle) -> bool {
        Self::set(&mut self.flags, TURN, &mut self.turn_rate, value)
    }

    pub fn set_forward(&mut self, value: f32) -> bool {
        Self::set(&mut self.flags, FORWARD, &mut self.forward, value)
    }

    pub fn set_strafe(&mut self, value: f32) -> bool {
        Self::set(&mut self.flags, STRAFE, &mut self.strafe, value)
    }

    pub fn set_impulse(&mut self, value: f32) -> bool {
        Self::set(&mut self.flags, IMPULSE, &mut self.impulse, value)
    }

    pub fn set_scale(&mut self, value: f32) -> bool {
        Self::set(&mut self.flags, SCALE, &mut self.scale, value)
    }
}

/// Registro de 0x90 bytes na tabela em 0x3BD890, apenas os campos usados.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct Surface {
    pub acceleration: f32,
    pub grip: f32,
    pub slope_push: f32,
    pub normal_limit: f32,
    pub drift: Xyz,
    pub id: u16,
}

fn squared([x, y, z]: Xyz) -> f32 {
    (x * x + y * y) + z * z
}

impl Surface {
    /// 0x27E2E8. A projeção horizontal da normal governa o deslizamento.
    pub fn accelerate(self, velocity: &mut Xyz, target: Xyz, normal: Xyz, dt: f32) {
        let mut push = [0.; 3];
        if self.slope_push > 0. && normal[1] < self.normal_limit {
            let plane = [normal[0], 0., normal[2]];
            let inv = inverse_length(plane, MIN_SQUARED);
            let slope = squared(plane).sqrt();
            let factor = (slope + slope).min(1.);
            push = plane.map(|v| ((v * inv) * self.slope_push) * factor);
        }
        let mut delta = [0.; 3];
        for i in [0, 2] {
            velocity[i] += push[i] * dt;
            delta[i] = (target[i] - velocity[i]) + self.drift[i];
        }
        let length = squared(delta).sqrt();
        if length != 0. {
            let inv = inverse_length(delta, MIN_SQUARED);
            let limit = (self.acceleration * dt).min(length);
            for i in [0, 2] {
                velocity[i] += (delta[i] * inv) * limit;
            }
        }
        velocity[1] = target[1];
    }
}

#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct Player {
    pub velocity: Xyz,
    pub previous: Xyz,
    pub jump_bias: f32,
    pub last_grip: Option<f32>,
    /// Palavra +0x14 do bloco de estado.
    pub status: u32,
    /// Byte +0x10 do bloco de estado.
    pub state: u8,
}

#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct Frame {
    pub dt: f32,
    /// Deve ser positivo quando o impulso parte do chão.
    pub previous_dt: f32,
    pub grounded_before: bool,
    pub position: Xyz,
    pub y_offset: f32,
    pub right: Xyz,
    pub forward: Xyz,
    pub gravity_direction: Xyz,
    pub air_mode: Option<u32>,
    pub normal: Xyz,
    pub surface: Option<Surface>,
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Motion {
    pub displacement: Xyz,
    pub yaw_radians: f32,
    pub contact_code: u8,
    pub surface_id: Option<u16>,
}

/// 0x133078. Valor transmitido no quinto registrador de argumento.
pub fn contact_code(state: u8) -> u8 {
    match state {
        7 | 11 => 10,
        8 | 12 => 11,
        6 | 10 => 12,
        9 => 13,
        13 | 14 => 14,
        _ => 0,
    }
}

impl Player {
    /// 0x13622C. O teto da aceleração depende da velocidade tridimensional.
    fn air_control(&mut self, target: Xyz, commands: Commands, frame: Frame) {
        let mut acceleration = self.last_grip.map_or(10., |v| v * 40. + 10.);
        let speed = squared(self.velocity).sqrt();
        if speed > 30. {
            acceleration = acceleration.min(1500. / speed);
        }
        match frame.air_mode {
            None => acceleration = 0.,
            Some(mode) if mode & 15 == 9 => acceleration = 1e30,
            Some(_) if commands.flags & SCALE != 0 => acceleration *= commands.scale,
            _ => {}
        }
        let limit = frame.dt * acceleration;
        let mut delta = [
            target[0] - self.velocity[0],
            0.,
            target[2] - self.velocity[2],
        ];
        if limit * limit < squared(delta) {
            let inv = inverse_length(delta, MIN_SQUARED);
            delta = delta.map(|v| (v * inv) * limit);
        }
        for i in [0, 2] {
            self.velocity[i] += delta[i];
        }
    }

    /// 0x12E3B8. Na saída do chão, recupera X e Z por diferença de posições.
    pub fn impulse(&mut self, value: f32, corrected: Xyz, grounded_before: bool, previous_dt: f32) {
        if grounded_before {
            let inv_dt = 1. / previous_dt;
            for i in [0, 2] {
                self.velocity[i] = (corrected[i] - self.previous[i]) * inv_dt;
            }
            self.jump_bias = 0.;
        }
        self.velocity[1] = self.jump_bias + value;
    }

    /// 0x1408C0.
    pub fn gravity(&mut self, direction: Xyz, magnitude: f32, dt: f32) {
        if self.status & 6 == 2 {
            let force = magnitude * dt;
            for (v, axis) in self.velocity.iter_mut().zip(direction) {
                *v += axis * force;
            }
        }
    }

    /// Bloco 0x137F44 de 0x137B40. Executado depois dos eventos de colisão.
    pub fn cap_speed(&mut self) {
        if squared(self.velocity) > 3600. {
            let inv = inverse_length(self.velocity, MIN_SQUARED);
            self.velocity = self.velocity.map(|v| (v * inv) * 60.);
        }
    }

    /// 0x1302F8. Retorna None sem efeitos para a rota especial em 0x1305F0.
    /// O chamador aplica a colisão e confirma a posição para o quadro seguinte.
    pub fn step(
        &mut self,
        commands: Commands,
        frame: Frame,
        conversion: Conversion,
    ) -> Option<Motion> {
        let flags = commands.flags;
        if flags & (ATTACHED | REDUCED_TURN) == ATTACHED {
            return None;
        }
        let word = |x: f32| match conversion {
            Conversion::NearestEven => x.round_ties_even() as i32,
            Conversion::TowardZero => x as i32,
        };
        let mut turn = if flags & TURN != 0 {
            word(commands.turn_rate.0 as f32 * frame.dt)
        } else {
            0
        };
        let mut large = false;
        let mut axis = |enabled: u64, vector: Xyz, speed: f32| {
            if flags & enabled == 0 {
                return [0.; 3];
            }
            large |= speed.abs() > 1.;
            vector.map(|v| v * speed)
        };
        let forward = axis(FORWARD, frame.forward, commands.forward);
        let right = axis(STRAFE, frame.right, commands.strafe);
        let target = std::array::from_fn(|i| forward[i] + right[i]);
        if let Some(surface) = frame.surface {
            self.last_grip = Some(surface.grip);
            surface.accelerate(&mut self.velocity, target, frame.normal, frame.dt);
            self.velocity[1] = -0.01;
        } else {
            self.air_control(target, commands, frame);
        }
        let mut corrected = frame.position;
        corrected[1] += frame.y_offset;
        if flags & IMPULSE != 0 {
            self.impulse(
                commands.impulse,
                corrected,
                frame.grounded_before,
                frame.previous_dt,
            );
        }
        self.previous = corrected;
        self.gravity(
            frame.gravity_direction,
            f32::from_bits(flags as u32),
            frame.dt,
        );
        if flags & REDUCED_TURN != 0 {
            turn = word(turn as f32 * 0.65);
        }
        self.status = (self.status & !0x10) | (u32::from(large) << 4);
        Some(Motion {
            displacement: self.velocity.map(|v| v * frame.dt),
            yaw_radians: Angle(turn).radians(),
            contact_code: contact_code(self.state),
            surface_id: frame.surface.map(|s| s.id),
        })
    }
}

/// Lê um instantâneo de 32 MiB de RAM EE de SLUS_209.09, sem tocar no processo.
/// Usa o intervalo armazenado como estimativa do próximo quadro. Retorna None
/// para referências inválidas, pose pendente ou contato com outro ator.
pub fn from_ram(mem: &[u8]) -> Option<(Player, Commands, Frame)> {
    if mem.len() != 0x2000000 || &mem[0x306600..0x30660c] != b"SLUS_209.09\0" {
        return None;
    }
    let u = |at: usize| Some(u32::from_le_bytes(mem.get(at..at + 4)?.try_into().ok()?));
    let f = |at| u(at).map(f32::from_bits);
    let xyz = |at: usize| Some([f(at)?, f(at + 4)?, f(at + 8)?]);
    let ptr = |at| {
        let p = u(at)? as usize;
        (p != 0 && p < mem.len() && p.is_multiple_of(4)).then_some(p)
    };
    let ctx = ptr(0x30957c)?;
    let stats = ptr(0x309580)?;
    let actor = ptr(ctx)?;
    let handle = ptr(0x30a5a8)?;
    if ptr(ctx + 0x10)? != stats || ptr(handle)? != actor || ptr(actor + 0xb0)? != handle {
        return None;
    }
    let pose = ptr(actor + 8)?;
    let flags = u(pose + 0x60)?;
    if flags & 3 != 0 {
        return None;
    }
    let status = u(stats + 0x14)?;
    let grounded = status & 4 != 0;
    let previous_dt = f(ptr(actor + 0xd8)? + 0x18)?;
    if !previous_dt.is_finite() || previous_dt <= 0. {
        return None;
    }
    let last_grip = match u(ctx + 0x1b0)? {
        0 => None,
        _ => Some(f(ptr(ctx + 0x1b0)? + 0x10)?),
    };
    let air_mode = match u(ctx + 0xac)? {
        0 => None,
        _ => Some(u(ptr(ctx + 0xac)?)?),
    };
    // 0x1356E0 e 0x281E28. O índice do contato está em ctx+0x1C0+0x30.
    let material = match u(ctx + 0x70)? & 0xf00 {
        0x100 => Some((u(ctx + 0x1f0)? & 0xffff) as usize),
        0x200 | 0x300 => return None,
        _ => grounded.then_some(0),
    };
    let surface = match material {
        None => None,
        Some(index) => {
            let base = 0x3bd890 + 0x90 * index;
            Some(Surface {
                acceleration: f(base + 12)?,
                grip: f(base + 16)?,
                slope_push: f(base + 32)?,
                normal_limit: f(base + 36)?,
                drift: xyz(base + 48)?,
                id: u(base + 96)? as u16,
            })
        }
    };
    let player = Player {
        velocity: xyz(ctx + 0x60)?,
        previous: xyz(ctx + 0x280)?,
        jump_bias: f(ctx + 0x94)?,
        last_grip,
        status,
        state: u(stats + 16)? as u8,
    };
    let commands = Commands {
        flags: u64::from(u(stats + 24)?) | (u64::from(u(stats + 28)?) << 32),
        turn_rate: Angle(u(stats + 32)? as i32),
        forward: f(stats + 36)?,
        strafe: f(stats + 40)?,
        impulse: f(stats + 44)?,
        scale: f(stats + 48)?,
    };
    let frame = Frame {
        dt: previous_dt,
        previous_dt,
        grounded_before: grounded,
        position: xyz(pose + if flags & 4 != 0 { 0x30 } else { 0x40 })?,
        y_offset: f(ctx + 0x278)?,
        right: xyz(pose)?,
        forward: xyz(pose + 0x20)?,
        gravity_direction: xyz(0x30b760)?,
        air_mode,
        normal: xyz(ctx + 0x260)?,
        surface,
    };
    Some((player, commands, frame))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn command_priority() {
        let mut c = Commands {
            flags: 50f32.to_bits().into(),
            ..Default::default()
        };
        assert!(c.set_turn_rate(Angle(500)));
        assert!(c.set_forward(3.));
        assert!(!c.set_forward(8.));
        assert!(c.set_strafe(-1.) && c.set_impulse(5.) && c.set_scale(2.));
        c.reset_axes();
        assert_eq!(c.forward, 3.);
        assert_eq!(c.flags, TURN | u64::from(50f32.to_bits()));
        c.reset_turn();
        assert_eq!(c.flags, u64::from(50f32.to_bits()));
    }

    #[test]
    fn takeoff_inherits_motion_before_gravity() {
        let mut c = Commands {
            flags: 50f32.to_bits().into(),
            ..Default::default()
        };
        c.set_impulse(12.);
        let mut p = Player {
            status: 0x82,
            jump_bias: 2.,
            ..Default::default()
        };
        let f = Frame {
            dt: 0.125,
            previous_dt: 0.25,
            grounded_before: true,
            position: [2., 0., -1.],
            gravity_direction: [0., -1., 0.],
            ..Default::default()
        };
        let m = p.step(c, f, Conversion::TowardZero).unwrap();
        assert_eq!(p.velocity, [8., 5.75, -4.]);
        assert_eq!(m.displacement, [1., 0.71875, -0.5]);
        assert_eq!(p.jump_bias, 0.);
    }

    #[test]
    fn beach_at_rest() {
        let mut p = Player {
            status: 0x86,
            ..Default::default()
        };
        let f = Frame {
            dt: 149. / 9000.,
            surface: Some(Surface {
                acceleration: 1e6,
                grip: 1.,
                ..Default::default()
            }),
            ..Default::default()
        };
        p.step(Commands::default(), f, Conversion::NearestEven)
            .unwrap();
        assert_eq!(p.velocity, [0., -0.01, 0.]);
        assert_eq!(p.last_grip, Some(1.));
    }
}
