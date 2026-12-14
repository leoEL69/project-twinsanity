//! Interpretação dos pacotes de controle em SLUS_209.09.
//! O formato de entrada e a correspondência com o ELF estão em docs/pad.md.

/// 0x002B3548. SLLV usa somente os cinco bits baixos do índice.
#[inline]
pub const fn button(current: u32, previous: u32, bit: u32, edge_only: bool) -> bool {
    let mask = 1u32.wrapping_shl(bit);
    current & mask != 0 && (!edge_only || previous & mask == 0)
}

/// Duas máscaras de 24 entradas lógicas, uma por atualização.
#[derive(Debug, Default, Clone, Copy, PartialEq, Eq)]
#[repr(C)]
pub struct Buttons {
    pub current: u32,
    pub previous: u32,
}

impl Buttons {
    /// 0x002B23B4. Ausência de relatório válido limpa a máscara atual.
    pub fn advance(&mut self, report: Option<&Report>) {
        self.previous = self.current;
        self.current = report.map_or(0, Report::logical_mask);
    }

    pub const fn active(self, bit: u32, edge_only: bool) -> bool {
        button(self.current, self.previous, bit, edge_only)
    }
}

/// Entrada de oito bytes do mapeamento digital.
#[derive(Debug, Default, Clone, Copy, PartialEq, Eq)]
#[repr(C)]
pub struct Binding {
    pub bits: [u8; 4],
    pub flags: u32,
}

impl Binding {
    fn keys(&self) -> Option<&[u8]> {
        self.bits.get(..(self.flags & 15) as usize)
    }

    fn any(&self, state: Buttons, edge_only: bool) -> Option<bool> {
        Some(
            self.keys()?
                .iter()
                .any(|&key| state.active(key.into(), edge_only)),
        )
    }

    fn enabled(&self, table: &[Binding], state: Buttons) -> Option<bool> {
        if self.flags & 0x10 == 0 {
            return Some(true);
        }
        let modifier = table.get(((self.flags >> 6) & 0xff) as usize)?;
        Some(modifier.any(state, false)? == (self.flags & 0x20 != 0))
    }

    fn first(&self, table: &[Binding], state: Buttons, value: impl Fn(u32) -> f32) -> Option<f32> {
        let keys = self.keys()?;
        if !self.enabled(table, state)? {
            return Some(0.0);
        }
        let output = keys
            .iter()
            .map(|&key| value(key.into()))
            .find(|x| x.abs() > f32::from_bits(0x3851_b717));
        Some(output.unwrap_or(0.0))
    }
}

/// 0x002B2FE8. A regra auxiliar consulta o nível atual mesmo no teste de borda.
/// Tabela inválida ou índice ausente produz None.
pub fn mapped(table: &[Binding], id: usize, state: Buttons, edge_only: bool) -> Option<bool> {
    let binding = table.get(id)?;
    let active = binding.any(state, edge_only)?;
    Some(binding.enabled(table, state)? && active)
}

/// 0x002B3128. Primeira intensidade significativa entre as entradas configuradas.
pub fn mapped_strength(
    table: &[Binding],
    id: usize,
    state: Buttons,
    report: &Report,
) -> Option<f32> {
    table
        .get(id)?
        .first(table, state, |key| report.strength(key))
}

/// Entrada de 16 bytes da tabela de eixos.
#[derive(Debug, Clone, Copy, PartialEq)]
#[repr(C)]
pub struct AxisBinding {
    pub sources: Binding,
    pub dead_zone: f32,
    pub scale: f32,
}

impl AxisBinding {
    /// 0x002B32C0. A condição auxiliar usa a tabela digital.
    pub fn read(&self, table: &[Binding], state: Buttons, report: &Report) -> Option<f32> {
        self.sources.first(table, state, |key| {
            let v = report.axis(key);
            if v.abs() > self.dead_zone {
                let shifted = if v < 0.0 {
                    v + self.dead_zone
                } else {
                    v - self.dead_zone
                };
                shifted * self.scale
            } else {
                0.0
            }
        })
    }
}

/// Primeiros 20 bytes de uma leitura válida, a partir de +0x574 no estado do controle.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Report(pub [u8; 20]);

impl Default for Report {
    fn default() -> Self {
        let mut packet = [0; 20];
        packet[2..4].fill(255);
        packet[4..8].fill(128);
        Self(packet)
    }
}

#[derive(Debug, Default, Clone, Copy, PartialEq, Eq)]
pub struct Edges {
    pub held: u16,
    pub pressed: u16,
    pub released: u16,
}

// Constantes de precisão simples carregadas pelo executável.
const PRESSURE_SCALE: f32 = f32::from_bits(0x3b80_8081);
const STICK_SCALE: f32 = f32::from_bits(0x3c00_8081);

impl Report {
    /// 0x002B29DC. Os dois bytes de botões estão em ordem alta/baixa e são ativos em zero.
    pub const fn buttons(&self) -> u16 {
        !u16::from_be_bytes([self.0[2], self.0[3]])
    }

    pub const fn edges(&self, previous: u16) -> Edges {
        let held = self.buttons();
        let changed = held ^ previous;
        Edges {
            held,
            pressed: held & changed,
            released: previous & changed,
        }
    }

    /// 0x002B2A28. Ordem LX, LY, RX, RY. O bit 35 habilita a zona morta.
    pub fn integer_axes(&self, dead_zone: bool) -> [i32; 4] {
        let input = [
            i32::from(self.0[6]) - 128,
            128 - i32::from(self.0[7]),
            i32::from(self.0[4]) - 128,
            128 - i32::from(self.0[5]),
        ];
        if !dead_zone {
            return input;
        }
        input.map(|axis| {
            let value = axis - axis.clamp(-32, 32);
            value * 255 / 223
        })
    }

    /// 0x002B2B88. Ganho 1 e margem 0,1 são os valores iniciais de 0x002B3890.
    pub fn calibrated_axes(&self, dead_zone: bool, gain: [f32; 4], margin: [f32; 4]) -> [f32; 4] {
        let axes = self.integer_axes(dead_zone);
        core::array::from_fn(|i| {
            let value = (axes[i] as f32 * (gain[i] + margin[i])) * (1.0 / 128.0);
            if value > 0.0 {
                (value - margin[i]).max(0.0)
            } else if value < 0.0 {
                (value + margin[i]).min(0.0)
            } else {
                value
            }
        })
    }

    fn pressure(&self, index: usize) -> f32 {
        f32::from(self.0[index]) * PRESSURE_SCALE
    }

    fn dpad(&self, positive: usize, negative: usize) -> f32 {
        let response = |value: f32| if value > 0.25 { 1.0 } else { 0.5 + value * 2.0 };
        if self.0[positive] != 0 {
            response(self.pressure(positive))
        } else if self.0[negative] != 0 {
            -response(self.pressure(negative))
        } else {
            0.0
        }
    }

    /// 0x002B1F50. Usa os bytes do pacote diretamente, com centro em 127,5.
    pub fn axis(&self, id: u32) -> f32 {
        let stick = |index: usize| (f32::from(self.0[index]) - 127.5) * STICK_SCALE;
        match id {
            0 => stick(6),
            1 => -stick(7),
            2 => stick(4),
            3 => -stick(5),
            4 => self.dpad(8, 9),
            5 => self.dpad(10, 11),
            _ => 0.0,
        }
    }

    /// 0x002B19D0. Pressão ou intensidade direcional de uma das 24 entradas.
    pub fn strength(&self, id: u32) -> f32 {
        match id {
            0..=7 => self.pressure([10, 11, 9, 8, 12, 14, 13, 15][id as usize]),
            8..=15 => {
                let axis = self.axis([1, 1, 0, 0, 3, 3, 2, 2][(id - 8) as usize]);
                let value = if matches!(id, 8 | 11 | 12 | 15) {
                    axis
                } else {
                    -axis
                };
                ((value - 0.25) * 2.0).clamp(0.0, 1.0)
            }
            16 => self.pressure(16),
            17 => self.pressure(18),
            19 => self.pressure(17),
            20 => self.pressure(19),
            18 | 21..=23 => {
                let mask = match id {
                    18 => 0x0200,
                    21 => 0x0400,
                    22 => 0x0800,
                    _ => 0x0100,
                };
                f32::from(self.buttons() & mask != 0)
            }
            _ => 0.0,
        }
    }

    /// 0x002B23CC. O teste contra o limiar é estrito.
    pub fn logical_mask(&self) -> u32 {
        let mut mask = 0;
        for id in 0..24 {
            if self.strength(id) > 0.05 {
                mask |= 1 << id;
            }
        }
        mask
    }
}

/// Chamadas externas de libpad, isoladas do estado do controle.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Command {
    State,
    ModeInfo(i32, i32),
    MainMode(i32, i32),
    RequestState,
    ActuatorInfo(i32, i32),
    Align([u8; 6]),
    PressureSupported,
    EnterPressure,
    Read,
}

/// Campos usados em 0x002B2558. O contador de espera é global e fica fora deste estado.
#[derive(Debug, Clone, Copy, Default, PartialEq, Eq)]
pub struct Port {
    pub stage: u32,
    pub mode: i32,
    /// Bits 32 a 39 da palavra em +0x568.
    pub flags: u8,
    pub edges: Edges,
    pub report: Report,
}

impl Port {
    /// 0x002B35A0.
    pub const fn ready(&self) -> bool {
        self.flags & 4 != 0
    }

    /// 0x002B3998 até a chamada externa. Preserva os demais bytes do atuador.
    pub const fn motors(&self, small: i32, large: i32) -> Option<[u8; 2]> {
        if self.flags & 5 == 5 {
            Some([(small > 0) as u8, large as u8])
        } else {
            None
        }
    }

    fn restart(&mut self) {
        self.stage = 0;
        self.flags &= !7;
    }

    /// Uma atualização. O adaptador deve escrever o pacote quando recebe Read.
    /// Retorna a máscara original de validade (-1 para pronto e 0 para inativo).
    pub fn poll(
        &mut self,
        wait: &mut i32,
        mut call: impl FnMut(Command, &mut Report) -> i32,
    ) -> i32 {
        use Command::*;
        let state = if *wait > 0 {
            *wait -= 1;
            0
        } else {
            let state = call(State, &mut self.report);
            if matches!(state, 0..=2 | 7) {
                *wait = 60;
                0
            } else {
                state
            }
        };
        if state == 0 {
            self.restart();
        } else {
            match self.stage {
                0 => {
                    self.restart();
                    self.mode = call(ModeInfo(1, 0), &mut self.report);
                    if self.mode != 0 {
                        let extended = call(ModeInfo(2, 0), &mut self.report);
                        if extended > 0 {
                            self.mode = extended;
                        }
                        self.stage = match self.mode {
                            4 => 1,
                            7 => 4,
                            _ => 9,
                        };
                    }
                }
                1 => {
                    if call(ModeInfo(4, -1), &mut self.report) != 0 {
                        self.stage = 2;
                    } else {
                        self.restart();
                    }
                }
                2 => {
                    if call(MainMode(1, 3), &mut self.report) == 1 {
                        self.stage = 3;
                    }
                }
                3 | 5 | 8 => {
                    // O ELF consulta o progresso duas vezes. O segundo retorno tem prioridade.
                    let next = match self.stage {
                        3 => 0,
                        5 => 6,
                        _ => 9,
                    };
                    if call(RequestState, &mut self.report) == 1 {
                        self.stage -= 1;
                    }
                    if call(RequestState, &mut self.report) == 0 {
                        self.stage = next;
                        if next == 9 {
                            self.flags |= 2;
                        }
                    }
                }
                4 => {
                    if call(ActuatorInfo(-1, 0), &mut self.report) == 0 {
                        self.stage = 9;
                    } else if call(Align([0, 1, 255, 255, 255, 255]), &mut self.report) != 0 {
                        self.stage = 5;
                    }
                }
                6 => {
                    self.flags |= 1;
                    if call(PressureSupported, &mut self.report) == 1 {
                        self.stage = 7;
                    } else {
                        self.restart();
                    }
                }
                7 => {
                    if call(EnterPressure, &mut self.report) == 1 {
                        self.stage = 8;
                    }
                }
                _ if self.flags & 3 == 3 && state == 6 => {
                    let prior_mode = self.report.0[1];
                    if call(Read, &mut self.report) <= 0 {
                        self.report.0[2..4].fill(0);
                    }
                    self.edges = self.report.edges(self.edges.held);
                    self.flags |= 4;
                    if prior_mode != 0 && prior_mode != self.report.0[1] {
                        self.restart();
                    }
                }
                _ => self.restart(),
            }
        }
        if self.ready() {
            -1
        } else {
            self.edges = Edges::default();
            self.report.0[4..8].fill(128);
            self.report.0[8..20].fill(0);
            0
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn active_low_and_edges() {
        let mut report = Report::default();
        assert_eq!(report.logical_mask(), 0);
        report.0[2] = !8;
        report.0[3] = !4;
        assert_eq!(
            report.edges(0x0801),
            Edges {
                held: 0x0804,
                pressed: 4,
                released: 1,
            }
        );
        assert_eq!(report.logical_mask(), 1 << 22);
        assert!(button(1, 0, 32, true));
        assert!(!button(1, 1, 32, true));
        assert!(button(1, 1, 32, false));
    }

    #[test]
    fn pressure_threshold_and_history() {
        let mut report = Report::default();
        let mut state = Buttons::default();
        report.0[14] = 12;
        state.advance(Some(&report));
        assert_eq!(state.current, 0);
        report.0[14] = 13;
        state.advance(Some(&report));
        assert!(state.active(5, true));
        state.advance(Some(&report));
        assert!(state.active(5, false));
        assert!(!state.active(5, true));
        state.advance(None);
        assert_eq!(
            state,
            Buttons {
                current: 0,
                previous: 1 << 5
            }
        );
    }

    #[test]
    fn two_distinct_stick_curves() {
        let mut report = Report::default();
        assert_eq!(report.calibrated_axes(false, [1.0; 4], [0.1; 4]), [0.0; 4]);
        assert!(report.axis(0) > 0.0 && report.axis(0) < 0.004);
        report.0[4..8].copy_from_slice(&[160, 161, 0, 255]);
        assert_eq!(report.integer_axes(false), [-128, -127, 32, -33]);
        assert_eq!(report.integer_axes(true), [-109, -108, 0, -1]);
        assert_eq!(report.strength(10), 1.0);
        assert_eq!(report.strength(9), 1.0);
        assert_eq!(report.strength(11), 0.0);
        assert_eq!(report.strength(24), 0.0);
        assert_eq!(report.axis(6), 0.0);
    }

    #[test]
    fn dpad_and_modifier_precedence() {
        let mut report = Report::default();
        report.0[8..12].copy_from_slice(&[1, 255, 0, 64]);
        assert_eq!(report.axis(4), 0.5 + 2.0 * PRESSURE_SCALE);
        assert_eq!(report.axis(5), -1.0);
        let held = Buttons {
            current: 3,
            previous: 2,
        };
        let mut table = [
            Binding {
                bits: [0, 1, 0, 0],
                flags: 0x72,
            },
            Binding {
                bits: [1, 0, 0, 0],
                flags: 1,
            },
        ];
        assert_eq!(mapped(&table, 0, held, true), Some(true));
        assert_eq!(mapped(&table, 1, held, true), Some(false));
        assert_eq!(
            mapped_strength(&table, 0, held, &report),
            Some(64.0 * PRESSURE_SCALE)
        );
        let axis = AxisBinding {
            sources: Binding {
                bits: [0, 5, 0, 0],
                flags: 0x72,
            },
            dead_zone: 0.25,
            scale: 1.5,
        };
        assert_eq!(axis.read(&table, held, &report), Some(-1.125));
        table[0].flags ^= 0x20;
        assert_eq!(mapped(&table, 0, held, true), Some(false));
        table[0].flags = 5;
        assert_eq!(mapped(&table, 0, held, true), None);
        assert_eq!(mapped(&[], 0, held, true), None);
    }

    #[test]
    fn port_handshake_disconnect_and_delay() {
        use Command::*;
        let mut port = Port::default();
        let mut wait = 0;
        for expected in [4, 5, 6, 7, 8, 9, 9] {
            let mut requests = 0;
            let status = port.poll(&mut wait, |cmd, report| match cmd {
                State => 6,
                ModeInfo(1, 0) => 7,
                ModeInfo(2, 0) => 0,
                RequestState => {
                    requests += 1;
                    if requests == 1 { 1 } else { 0 }
                }
                ActuatorInfo(-1, 0)
                | Align([0, 1, 255, 255, 255, 255])
                | PressureSupported
                | EnterPressure => 1,
                Read => {
                    report.0[1] = 0x79;
                    report.0[14] = 255;
                    20
                }
                _ => panic!("comando inesperado"),
            });
            assert_eq!(port.stage, expected);
            assert_eq!(status != 0, port.ready());
        }
        assert_eq!(port.report.logical_mask(), 1 << 5);
        assert_eq!(port.motors(20, 257), Some([1, 1]));
        assert_eq!(port.poll(&mut wait, |_, _| 7), 0);
        assert_eq!(port.motors(1, 0), None);
        assert_eq!(wait, 60);
        for _ in 0..60 {
            assert_eq!(port.poll(&mut wait, |_, _| unreachable!()), 0);
        }
        assert_eq!(wait, 0);
    }

    #[test]
    fn failed_transfer_and_mode_change() {
        let mut port = Port {
            stage: 9,
            flags: 3,
            ..Port::default()
        };
        let mut wait = 0;
        port.report.0[1] = 0x79;
        assert_eq!(
            port.poll(&mut wait, |cmd, _| if cmd == Command::State {
                6
            } else {
                0
            }),
            -1
        );
        assert_eq!(port.edges.held, u16::MAX);
        assert_eq!(
            port.poll(&mut wait, |cmd, packet| {
                if cmd == Command::Read {
                    packet.0[1] = 0x73;
                }
                6
            }),
            0
        );
        assert_eq!(port.edges.held, 0);
        assert_eq!(port.stage, 0);
    }
}
