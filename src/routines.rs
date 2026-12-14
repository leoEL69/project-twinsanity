//! Lógica da máscara recuperada de SLUS_209.09. Consulte docs/routines.md.
//! As entradas representam valores já lidos do motor. As saídas descrevem
//! a posição desejada e uma parte das chamadas externas, sem renderizar.

pub type Vec3 = [f32; 3];

#[derive(Debug, Copy, Clone, PartialEq, Eq, Default)]
pub enum MaskState {
    #[default]
    Inactive,
    Arriving,
    Leaving,
    Normal,
    Boosted,
    Invincible,
    Unknown(u8),
}

impl From<u8> for MaskState {
    fn from(id: u8) -> Self {
        match id {
            0 => Self::Inactive,
            1 => Self::Arriving,
            2 => Self::Leaving,
            3 => Self::Normal,
            4 => Self::Boosted,
            5 => Self::Invincible,
            other => Self::Unknown(other),
        }
    }
}

impl MaskState {
    pub fn id(self) -> u8 {
        match self {
            Self::Inactive => 0,
            Self::Arriving => 1,
            Self::Leaving => 2,
            Self::Normal => 3,
            Self::Boosted => 4,
            Self::Invincible => 5,
            Self::Unknown(id) => id,
        }
    }

    /// 0x116F38. Os rótulos vêm da tabela em 0x2EDB50.
    pub fn status(self, packed_hp: u32) -> String {
        let name = match self {
            Self::Inactive => "INACTIVE",
            Self::Arriving => "ARRIVING",
            Self::Leaving => "LEAVING",
            Self::Normal => "GOT MASK",
            Self::Boosted => "GOT BOOSTED MASK",
            Self::Invincible => "INVINCIBLE",
            Self::Unknown(_) => "INVALID",
        };
        format!("{name} HP {}", hp(packed_hp))
    }
}

pub fn hp(packed: u32) -> u8 {
    ((packed >> 6) & 0xff) as u8
}

/// Dados já resolvidos pelo motor para um ciclo. Os vetores são mundiais.
#[derive(Debug, Default, Clone, Copy)]
pub struct Frame {
    /// O ponteiro em +0x670 é o mesmo do personagem ativo?
    pub same_owner: bool,
    pub packed_hp: u32,
    /// Campo +0x10 do registro que contém o HP em +0x14.
    pub player_flags: u32,
    /// Palavra de 64 bits lida na entrada de 0x117070.
    pub global_flags: u64,
    /// Campo +4 da entidade em +0x670.
    pub owner_flags: u32,
    /// Produto dos ticks pelo fator de tempo global, já calculado.
    pub dt: f32,
    pub owner_position: Vec3,
    /// Posição após a transformação do deslocamento pelo motor.
    pub follow_target: Vec3,
    /// Se +0xB8 do contexto está ativo, par de pontos em +0x40 e +0x50.
    pub follow_pair: Option<[Vec3; 2]>,
    /// A busca do componente 1 devolveu um objeto durante a saída da invencibilidade.
    pub has_component_one: bool,
    /// Linhas em +0x30 e +0x20 da matriz retornada por 0x293B70.
    pub anchor: Vec3,
    pub axis: Vec3,
}

/// Chamadas externas selecionadas, em ordem. Os nomes indicam o destino
/// e o argumento variável observado. Outros efeitos do motor ficam de fora.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Event {
    Call211D30(u8),
    Call21E310(u8),
    VirtualC4,
    VirtualBC,
    ComponentOneC4,
    Turn22CD68,
    Attach195C78,
    Detach1965F8,
}

#[derive(Debug, Default, Clone, Copy)]
pub struct Mask {
    /// Byte em +0x0C.
    pub state: MaskState,
    /// Byte em +0x0D. Os demais bits são preservados.
    pub control: u8,
    /// Flags da entidade da máscara, obtida indiretamente por +4.
    pub entity_flags: u32,
    /// +0x674 e +0x678.
    pub phase: f32,
    pub distance: f32,
    /// +0x680, +0x690 e +0x6D0. Apenas os componentes XYZ.
    pub offset: Vec3,
    pub leave_target: Vec3,
    pub attach_target: Vec3,
    pub position: Vec3,
}

const ENTITY_BIT: u32 = 0x400;
const ATTACHED: u8 = 2;
const SPECIAL_MODE: u8 = 0x40;
const SAVED_BIT: u8 = 0x80;

impl Mask {
    /// Ramificação final de 0x116E70. A consulta 0x2619D8 é externa.
    pub fn set_owner_kind(&mut self, kind: u32) {
        match kind {
            1 | 3 | 5 => self.control |= 1,
            4 => {}
            _ => self.control &= !1,
        }
    }

    /// 0x117070. O estado é despachado apenas uma vez por ciclo.
    pub fn tick(&mut self, frame: &Frame, mut emit: impl FnMut(Event)) {
        use Event::*;
        use MaskState::*;
        let special = matches!((frame.global_flags >> 44) & 0x3f, 7 | 13);
        if special && self.control & SPECIAL_MODE == 0 {
            self.control &= !SAVED_BIT;
            if frame.owner_flags & ENTITY_BIT != 0 {
                self.control |= SAVED_BIT;
            }
            emit(VirtualC4);
            self.entity_flags &= !(ENTITY_BIT | 8);
            self.control |= SPECIAL_MODE;
        } else if !special && self.control & SPECIAL_MODE != 0 {
            if self.state != Inactive {
                self.entity_flags |= ENTITY_BIT;
            }
            self.control &= !(SPECIAL_MODE | SAVED_BIT);
        }

        let hp = hp(frame.packed_hp);
        let invincible = frame.player_flags & 0x400 != 0;
        match self.state {
            Unknown(_) => {}
            // 0x121AE8, tabela 0x2EFF60. O limite superior é intencional.
            Inactive => {
                if !frame.same_owner {
                    self.entity_flags &= !ENTITY_BIT;
                } else if (2..=4).contains(&hp) {
                    // 0x117268
                    self.state = Arriving;
                    self.offset = [0.7, 2.0, 0.0];
                    self.phase = 0.0;
                    self.position = above(frame.owner_position);
                    self.distance = distance(self.position, frame.owner_position);
                    self.entity_flags |= ENTITY_BIT;
                }
            }
            _ if !frame.same_owner => self.deactivate(&mut emit),
            // 0x117488, 0x118958. A chegada usa quatro vezes a taxa da saída.
            Arriving | Leaving => {
                let arriving = self.state == Arriving;
                self.phase += if arriving { frame.dt * 4.0 } else { frame.dt };
                if self.phase >= 1.0 {
                    if arriving {
                        // 0x121B80
                        self.state = Normal;
                        emit(Call211D30(0));
                        emit(Call21E310(0));
                    } else {
                        self.deactivate(&mut emit);
                    }
                } else {
                    let target = if arriving {
                        frame.follow_target
                    } else {
                        self.leave_target
                    };
                    self.position =
                        flight(self.position, target, self.distance, self.phase, arriving);
                }
            }
            // 0x118310 e 0x117AD8. Perder HP em Boosted segue outro caminho.
            Normal | Invincible if hp < 2 => {
                // 0x118828
                self.state = Leaving;
                self.phase = 0.0;
                self.leave_target = above(frame.owner_position);
                self.distance = distance(frame.owner_position, self.leave_target);
                emit(Call211D30(2));
                emit(Call21E310(1));
                emit(VirtualC4);
            }
            Normal if hp >= 3 => {
                // 0x121BD0
                self.state = Boosted;
                emit(Call211D30(1));
                emit(Call21E310(2));
                emit(VirtualC4);
                emit(VirtualBC);
            }
            // 0x118D78. Mesmo com HP zero, passa pelo estado normal primeiro.
            Boosted if hp < 3 => {
                // 0x121C50
                self.state = Normal;
                emit(Call211D30(0));
                emit(Call21E310(3));
                emit(VirtualC4);
            }
            Boosted if invincible => {
                // 0x1178E8
                self.state = Invincible;
                emit(VirtualC4);
                emit(Call21E310(4));
                emit(Call211D30(2));
                self.control &= !ATTACHED;
                self.phase = 0.0;
                self.attach_target =
                    std::array::from_fn(|i| frame.anchor[i] + frame.axis[i] * 0.15);
                self.distance = distance(self.position, self.attach_target);
            }
            Normal | Boosted => {
                // 0x1183D8. O caminho alternativo usa o ponto médio e
                // solicita a rotação ao motor antes de mover a entidade.
                let target = if let Some([a, b]) = frame.follow_pair {
                    emit(Turn22CD68);
                    std::array::from_fn(|i| ((b[i] - a[i]) * 0.5 + a[i]) + self.offset[i])
                } else {
                    frame.follow_target
                };
                let delta: Vec3 =
                    std::array::from_fn(|i| (target[i] - self.position[i]) * (frame.dt * 4.0));
                if !delta.iter().all(|d| d.abs() <= f32::from_bits(0x3851_b717)) {
                    self.position = std::array::from_fn(|i| self.position[i] + delta[i]);
                }
            }
            Invincible if !invincible => {
                // 0x1181D8
                self.state = Boosted;
                self.entity_flags |= ENTITY_BIT;
                emit(Detach1965F8);
                emit(Call21E310(6));
                emit(Call211D30(1));
                if frame.has_component_one {
                    emit(ComponentOneC4);
                }
                emit(VirtualC4);
                emit(VirtualBC);
            }
            Invincible => {
                // 0x117AD8. A posição de destino é recalculada a cada ciclo.
                let mut delta = frame.axis.map(|v| v * 0.1);
                delta[1] -= 0.2;
                self.attach_target = std::array::from_fn(|i| frame.anchor[i] + delta[i]);
                self.entity_flags =
                    (self.entity_flags & !ENTITY_BIT) | (frame.owner_flags & ENTITY_BIT);
                if self.control & ATTACHED == 0 {
                    self.phase += frame.dt * 8.0;
                    if self.phase >= 1.0 {
                        self.position = self.attach_target;
                        self.control |= ATTACHED;
                        emit(Attach195C78);
                    } else {
                        self.position = flight(
                            self.position,
                            self.attach_target,
                            self.distance,
                            self.phase,
                            true,
                        );
                    }
                }
            }
        }
    }

    fn deactivate(&mut self, emit: &mut impl FnMut(Event)) {
        emit(Event::VirtualC4);
        self.state = MaskState::Inactive;
        self.entity_flags &= !(ENTITY_BIT | 8);
    }
}

fn above([x, y, z]: Vec3) -> Vec3 {
    [x, y + 20.0, z + 3.0]
}

fn squared([x, y, z]: Vec3) -> f32 {
    (x * x + y * y) + z * z
}

fn distance(a: Vec3, b: Vec3) -> f32 {
    squared(std::array::from_fn(|i| a[i] - b[i])).sqrt()
}

/// 0x11C030. Compara o quadrado do comprimento com o limite antes da raiz.
pub fn inverse_length(v: Vec3, threshold: f32) -> f32 {
    let d2 = squared(v);
    if threshold < d2 { 1.0 / d2.sqrt() } else { 0.0 }
}

/// 0x1175DC, 0x118A70 e 0x117D88. A ordem das operações segue o ELF.
fn flight(position: Vec3, target: Vec3, radius: f32, phase: f32, approaching: bool) -> Vec3 {
    let t = if approaching {
        phase * 0.5 + 0.5
    } else {
        phase * 0.5
    };
    let cubic = t * (t * 3.0) - ((t + t) * t) * t;
    let length = radius * if approaching { cubic } else { 1.0 - cubic };
    let v = std::array::from_fn(|i| position[i] - target[i]);
    let scale = inverse_length(v, f32::from_bits(0x312b_cc76));
    std::array::from_fn(|i| (v[i] * scale) * length + target[i])
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn labels_and_bitfields() {
        assert_eq!(
            MaskState::Boosted.status(0xc000_00ff),
            "GOT BOOSTED MASK HP 3"
        );
        assert_eq!(MaskState::from(240).status(u32::MAX), "INVALID HP 255");
        for byte in 0..=255 {
            assert_eq!(MaskState::from(byte).id(), byte);
        }
    }

    #[test]
    fn hp_loss_uses_intermediate_state() {
        let mut mask = Mask {
            state: MaskState::Boosted,
            ..Default::default()
        };
        let frame = Frame {
            same_owner: true,
            dt: 1.0,
            ..Default::default()
        };
        for expected in [MaskState::Normal, MaskState::Leaving, MaskState::Inactive] {
            mask.tick(&frame, |_| {});
            assert_eq!(mask.state, expected);
        }
    }

    #[test]
    fn invincibility_latches_once() {
        let mut mask = Mask::default();
        let frame = Frame {
            same_owner: true,
            dt: 0.25,
            packed_hp: 4 << 6,
            player_flags: 0x400,
            ..Default::default()
        };
        let mut attachments = 0;
        for expected in [
            MaskState::Arriving,
            MaskState::Normal,
            MaskState::Boosted,
            MaskState::Invincible,
            MaskState::Invincible,
            MaskState::Invincible,
        ] {
            mask.tick(&frame, |evt| {
                attachments += usize::from(evt == Event::Attach195C78)
            });
            assert_eq!(mask.state, expected);
        }
        assert_eq!(attachments, 1);
    }

    #[test]
    fn threshold_is_strict() {
        assert_eq!(inverse_length([3., 4., 0.], 25.), 0.);
        assert_eq!(inverse_length([3., 4., 0.], 24.), 0.2);
        assert_eq!(inverse_length([0.; 3], 0.), 0.);
    }
}

/// Tamanho do objeto solicitado a 0x181560 em 0x115EA8.
pub const MASK_BYTES: usize = 0x6e0;

/// Construtor 0x116D48. Trabalha em uma cópia local dos bytes de memória.
/// O endereço do ator é um valor de 32 bits do PS2, nunca um ponteiro nativo.
pub fn construct_mask(raw: &mut [u8; MASK_BYTES], actor: u32, tag: u8) {
    raw[0] = tag;
    raw[4..8].copy_from_slice(&actor.to_le_bytes());
    raw[8..12].copy_from_slice(&0x002e_e218_u32.to_le_bytes());
    raw[12] = 0;
    raw[13] &= 3;
    raw[0x10..0x16].fill(0xff);
    for slot in raw[0x20..0x640].as_chunks_mut::<0x70>().0 {
        // 0x2348D0. Os bits fora dos campos escritos e os intervalos
        // sem atribuição precisam conservar o conteúdo anterior.
        let old = u64::from_le_bytes(slot[..8].try_into().unwrap());
        let flags = (old & 0xf800_0000_e000_0000) | 0x0000_3fc0_0000_4010;
        slot[..8].copy_from_slice(&flags.to_le_bytes());
        slot[8..0x22].fill(0xff);
        slot[0x22] = 0x3f;
        slot[0x24..0x60].fill(0);
        slot[0x48..0x4c].copy_from_slice(&1.0_f32.to_le_bytes());
        slot[0x50..0x54].copy_from_slice(&1.0_f32.to_le_bytes());
    }
    raw[0x640..0x650].fill(0xff);
}

/// Efeito de 0x11E018 sobre o objeto antes da liberação opcional.
/// Os 14 subobjetos são destruídos com o bit 0 desativado em 0x23E8B0.
/// Retorna se o motor chamaria 0x181590. A memória do host fica intacta
/// fora dos quatro bytes da tabela de métodos no buffer recebido.
pub fn destruct_mask(raw: &mut [u8; MASK_BYTES], flags: u32) -> bool {
    raw[8..12].copy_from_slice(&0x002f_0060_u32.to_le_bytes());
    flags & 1 != 0
}

#[cfg(test)]
mod layout_tests {
    use super::*;

    #[test]
    fn constructor_preserves_unknown_fields() {
        let mut buffer = [0xab; MASK_BYTES];
        construct_mask(&mut buffer, 0x1234_5678, 42);
        assert_eq!(&buffer[..4], &[42, 0xab, 0xab, 0xab]);
        assert_eq!(&buffer[4..8], &[0x78, 0x56, 0x34, 0x12]);
        assert_eq!(&buffer[12..16], &[0, 3, 0xab, 0xab]);
        for slot in buffer[0x20..0x640].as_chunks::<0x70>().0 {
            assert_eq!(slot[0x22], 0x3f);
            assert_eq!(slot[0x23], 0xab);
            assert_eq!(&slot[0x60..], &[0xab; 16]);
        }
        assert!(destruct_mask(&mut buffer, 1));
        assert_eq!(&buffer[8..12], &[0x60, 0, 0x2f, 0]);
    }
}
