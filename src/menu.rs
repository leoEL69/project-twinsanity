//! Fluxo do título americano e do menu inicial. Efeitos externos ficam com o chamador.
//! As regiões efetivamente reconstruídas estão discriminadas em docs/menu.md.

use crate::pad::Buttons;

pub const TITLE: u8 = 7;
pub const MAIN_MENU: u8 = 8;
pub const LOAD_GAME: u8 = 9;
pub const NEW_GAME: u8 = 10;
pub const PREPARE: u8 = 11;
pub const PLAY: u8 = 12;
pub const MOVIE: u8 = 14;
pub const STAY: u8 = 24;

/// Ordem da busca em 0x00171740, em palavras relativas ao gestor de telas.
pub const PANEL_ORDER: [usize; 14] = [
    1781, 3407, 1861, 3161, 3204, 3247, 3290, 1701, 1951, 1994, 2074, 2503, 2339, 2583,
];

/// A primeira tela com o estado 3 recebe a consulta de foco.
pub fn active_panel(words: &[u32]) -> Option<usize> {
    PANEL_ORDER
        .into_iter()
        .find(|&i| words.get(i).is_some_and(|v| v & 15 == 3))
}

/// 0x00257CC0 com a tabela de sete entradas da tela principal de Menu.p2s.
/// Bits 0 a 6 em ordem de confirmação, voltar, Start, cima, baixo, esquerda, direita.
#[derive(Debug, Default, Clone, Copy, PartialEq, Eq)]
pub struct Commands {
    pub pressed: u8,
    pub held: u8,
}

impl Commands {
    pub fn read(buttons: Buttons, accept_start: bool) -> Self {
        let read = |edge| {
            let key = |bit| buttons.active(bit, edge);
            let mut bits = u8::from(key(5))
                | (u8::from(key(4)) << 1)
                | (u8::from(accept_start && key(22)) << 2);
            for i in 0..4 {
                bits |= u8::from(key(i) || key(i + 8)) << (i + 3);
            }
            bits
        };
        Self {
            pressed: read(true),
            held: read(false),
        }
    }
}

/// 0x00256FD0 e 0x00257090 para uma coluna sem ligação com outra lista.
/// Cada célula contém as máscaras de habilitação e visibilidade para oito jogadores.
pub fn navigate(
    rows: &[[u8; 2]],
    current: usize,
    player: u8,
    up: bool,
    wrap: bool,
) -> Option<usize> {
    if current >= rows.len() || player >= 8 {
        return None;
    }
    let mut pos = current;
    for _ in 1..rows.len() {
        pos = match (up, pos) {
            (true, 0) if wrap => rows.len() - 1,
            (true, 0) => return None,
            (true, n) => n - 1,
            (false, n) if n + 1 < rows.len() => n + 1,
            (false, _) if wrap => 0,
            _ => return None,
        };
        let [enabled, visible] = rows[pos];
        if enabled & visible & (1 << player) != 0 {
            return Some(pos);
        }
    }
    None
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Choice {
    New,
    Load,
    Options,
    Back,
}

/// 0x00257778 especializando a lista de três itens de 0x00166328.
pub fn choose(cursor: &mut u8, commands: Commands) -> Option<Choice> {
    let keys = commands.pressed;
    if keys & 4 != 0 {
        return Some(Choice::Back);
    }
    if keys & (8 | 16) != 0 {
        let next = navigate(&[[1, 1]; 3], *cursor as usize, 0, keys & 8 != 0, true)?;
        *cursor = next as u8;
    }
    if keys & 2 != 0 {
        return Some(Choice::Back);
    }
    if keys & 1 == 0 {
        return None;
    }
    [Choice::New, Choice::Load, Choice::Options]
        .get(*cursor as usize)
        .copied()
}

/// Saídas de subsistemas externos testadas pelo fluxo de menu.
#[derive(Debug, Clone, Copy, Default, PartialEq, Eq)]
pub enum Transfer {
    #[default]
    Busy,
    Failed,
    Success {
        retry: bool,
    },
}

#[derive(Debug, Clone, Copy, Default, PartialEq, Eq)]
pub enum MovieStatus {
    #[default]
    Available,
    Unavailable,
    StartFailed,
    Playing,
    Finished,
}

#[derive(Debug, Default, Clone, Copy)]
pub struct Signals {
    pub now: i32,
    pub buttons: Buttons,
    pub main_panel: bool,
    pub transfer: Transfer,
    pub new_game_panel_ready: bool,
    pub movie: MovieStatus,
    pub pause_reason: u8,
    pub pause_page_limit: u8,
    pub pause_tabs_locked: bool,
    pub resume_requested: bool,
    pub level_mode: u8,
    pub scene_slot_four_ready: bool,
}

/// As chamadas de apresentação, E/S e preparação de cena são entregues ao adaptador.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Effect {
    ClearSlot(u8),
    TitleScene { fade: i32, fallback: bool },
    OpenMenu { fade: i32 },
    Request { code: u8, timeout: i32 },
    RestoreMenu,
    OpenOptions,
    NewGameFade(i32),
    ResetLevel,
    MovieFade(i32),
    PlayMovie(i32),
    SkipMovie,
    FinishMovie,
    PrepareScene(u8),
    StartScene,
    ResumeScene,
    ShowHud(u8),
    Pause(u8),
    ExternalState(u8),
}

/// Campos de controle no objeto apontado por 0x0030950C.
#[derive(Debug, Default, Clone, Copy, PartialEq, Eq)]
pub struct Menu {
    pub flags: u64,
    pub hud_delay: i32,
    pub frame: u32,
    pub movie_frame: u32,
    pub entered_frame: u32,
    pub entered_at: i32,
    pub retry_at: i32,
    pub movie_delay: i32,
    pub movie_id: i32,
    pub cursor: u8,
    pub leaving_menu: bool,
}

impl Menu {
    pub fn title(now: i32) -> Self {
        Self {
            flags: (u64::from(TITLE) << 44) | (u64::from(STAY) << 50),
            entered_at: now,
            ..Self::default()
        }
    }

    pub const fn current(&self) -> u8 {
        ((self.flags >> 44) & 63) as u8
    }
    pub const fn previous(&self) -> u8 {
        ((self.flags >> 38) & 63) as u8
    }
    pub const fn pending(&self) -> u8 {
        ((self.flags >> 50) & 63) as u8
    }
    pub const fn job(&self) -> u8 {
        ((self.flags >> 59) & 15) as u8
    }

    fn field(&mut self, shift: u32, mask: u64, value: u8) {
        self.flags = (self.flags & !(mask << shift)) | ((u64::from(value) & mask) << shift);
    }
    fn queue(&mut self, state: u8) {
        self.field(50, 63, state);
    }

    /// 0x0017B868. O filme 1 é H01_a e o 13 é Attract.
    pub fn queue_movie(&mut self, delay: i32, id: i32) {
        self.movie_delay = delay;
        self.movie_id = id;
        self.queue(MOVIE);
    }

    /// 0x0017B980. O destino depende do estado anterior, não do ID do filme.
    pub fn finish_movie(&mut self) -> bool {
        if self.current() != MOVIE {
            return false;
        }
        self.queue(match self.previous() {
            TITLE => 6,
            15 => 15,
            _ => PREPARE,
        });
        true
    }

    /// Fases do pedido iniciadas por 0x0017BEB0 e 0x0017BDD8.
    fn transfer(&mut self, input: &Signals, events: &mut Vec<Effect>) {
        match self.job() {
            1 => {
                if self.retry_at == 0 {
                    self.retry_at = input.now;
                } else if input.now.wrapping_sub(self.retry_at) >= 2250 {
                    events.push(Effect::Request {
                        code: 2,
                        timeout: 0,
                    });
                    self.field(59, 15, 2);
                }
            }
            job @ (4 | 5) if input.transfer != Transfer::Busy => {
                let new_game = job == 5;
                self.field(59, 15, 0);
                if let Transfer::Success { retry } = input.transfer {
                    self.field(56, 7, if new_game && !retry { 1 } else { 2 });
                    if retry {
                        self.field(59, 15, 1);
                        self.retry_at = 0;
                    }
                    if !new_game {
                        self.field(23, 15, 2);
                    }
                    self.queue(if new_game { NEW_GAME } else { LOAD_GAME });
                } else {
                    events.push(Effect::RestoreMenu);
                }
            }
            2 if input.transfer != Transfer::Busy => {
                if matches!(input.transfer, Transfer::Success { .. }) {
                    self.field(59, 15, 1);
                    self.retry_at = input.now;
                } else {
                    self.field(59, 15, 0);
                    self.field(56, 7, 1);
                }
            }
            _ => {}
        }
    }

    /// Início de 0x00177168 sem tarefa assíncrona. O pedido de estado só entra em vigor no quadro seguinte.
    pub fn begin_frame(&mut self, now: i32, start: bool) {
        self.field(31, 1, start.into());
        self.frame = self.frame.wrapping_add(1);
        self.commit(now);
    }

    fn commit(&mut self, now: i32) {
        let next = self.pending();
        if next != STAY {
            self.entered_at = now;
            self.entered_frame = self.frame;
            self.field(38, 63, self.current());
            self.field(44, 63, next);
            self.queue(STAY);
        }
    }

    /// 0x00172B60, com a resposta do reprodutor fornecida pelo chamador.
    fn movie(&mut self, input: &Signals, events: &mut Vec<Effect>) -> bool {
        let prior_frame = self.movie_frame;
        let active = prior_frame != 0;
        self.movie_frame = 0;
        if input.movie == MovieStatus::Unavailable {
            return true;
        }
        if self.frame == self.entered_frame {
            events.push(Effect::MovieFade(self.movie_delay));
            return false;
        }
        if input.now.wrapping_sub(self.entered_at) <= self.movie_delay.wrapping_add(900) {
            return false;
        }
        if active {
            self.movie_frame = prior_frame;
            if input.movie == MovieStatus::Playing {
                if !input.buttons.active(5, true) {
                    return false;
                }
                events.push(Effect::SkipMovie);
                return true;
            }
        } else {
            self.movie_frame = self.frame;
            events.push(Effect::PlayMovie(self.movie_id));
            if input.movie != MovieStatus::StartFailed {
                return false;
            }
        }
        events.push(Effect::FinishMovie);
        true
    }

    /// Um quadro da edição americana, cujo relógio do menu usa 9.000 unidades por segundo.
    pub fn step(&mut self, input: Signals) -> Vec<Effect> {
        let mut events = Vec::new();
        let start = input.buttons.active(22, true);
        self.field(31, 1, start.into());
        self.frame = self.frame.wrapping_add(1);
        self.transfer(&input, &mut events);
        self.commit(input.now);
        let entering = self.frame == self.entered_frame;
        let elapsed = input.now.wrapping_sub(self.entered_at);
        match self.current() {
            TITLE => {
                if entering {
                    events.extend((0..6).map(Effect::ClearSlot));
                    events.push(Effect::TitleScene {
                        fade: 4500,
                        fallback: !input.scene_slot_four_ready,
                    });
                } else if start {
                    self.queue(MAIN_MENU);
                } else if elapsed >= 450_000 {
                    self.queue_movie(4500, 13);
                }
            }
            MAIN_MENU => {
                if entering {
                    events.push(Effect::OpenMenu { fade: 2250 });
                    self.cursor = 0;
                    self.leaving_menu = false;
                } else if self.leaving_menu {
                    self.queue(TITLE);
                } else if input.main_panel && self.job() == 0 {
                    let cmd = Commands::read(input.buttons, true);
                    match choose(&mut self.cursor, cmd) {
                        Some(Choice::Back) => self.leaving_menu = true,
                        Some(Choice::Options) => events.push(Effect::OpenOptions),
                        Some(choice) => {
                            let new_game = choice == Choice::New;
                            self.field(56, 7, 0);
                            self.field(59, 15, if new_game { 5 } else { 4 });
                            events.push(Effect::Request {
                                code: if new_game { 3 } else { 5 },
                                timeout: 18_000,
                            });
                        }
                        None => {}
                    }
                }
            }
            NEW_GAME => {
                if entering {
                    events.push(Effect::NewGameFade(2250));
                } else if input.new_game_panel_ready {
                    events.push(Effect::ResetLevel);
                    self.queue_movie(4500, 1);
                }
            }
            MOVIE => {
                if self.movie(&input, &mut events) {
                    self.finish_movie();
                }
            }
            PREPARE => {
                if entering {
                    events.extend((0..6).map(Effect::ClearSlot));
                    events.push(Effect::PrepareScene(self.previous()));
                    if matches!(self.previous(), 0 | 9 | 13 | 14 | 19 | 22) {
                        self.flags &= !(1 << 63);
                    }
                } else {
                    events.push(Effect::StartScene);
                    self.hud_delay = 2250;
                    self.queue(PLAY);
                }
            }
            PLAY => {
                if entering {
                    events.push(Effect::ResumeScene);
                } else if input.pause_reason != 0 || start {
                    let reason = input.pause_reason.max(1);
                    self.field(27, 15, reason);
                    self.field(32, 63, self.current());
                    self.queue(15);
                    events.push(Effect::Pause(reason));
                } else if self.hud_delay != 0 && elapsed >= self.hud_delay {
                    let hidden = self.flags >> 63 != 0;
                    match input.level_mode & 15 {
                        1 => events.push(Effect::ShowHud(1)),
                        2 if hidden => {}
                        2 => events.push(Effect::ShowHud(2)),
                        _ => events.push(Effect::ShowHud(0)),
                    }
                    self.hud_delay = 0;
                }
            }
            15 => {
                let page = ((self.flags >> 27) & 15) as u8;
                let next = pause_page(
                    page,
                    input.pause_page_limit,
                    input.pause_tabs_locked,
                    input.buttons,
                );
                self.field(27, 15, next);
                if next != page {
                    events.push(Effect::Pause(next));
                }
                if input.resume_requested && next != 0 {
                    if (self.flags >> 32) & 63 != 13 && self.flags >> 63 == 0 {
                        self.hud_delay = 2250;
                    }
                    self.queue(17);
                }
            }
            17 if elapsed >= 2250 => self.queue(((self.flags >> 32) & 63) as u8),
            17 => {}
            state => events.push(Effect::ExternalState(state)),
        }
        events
    }
}

/// 0x00176470. Seleção entre páginas de pausa com os botões de ombro.
/// A progressão é o campo de cinco bits a partir do bit 26 da palavra em +0x4F4.
pub fn pause_page(page: u8, progress: u8, locked: bool, buttons: Buttons) -> u8 {
    let left = !locked && (buttons.active(16, true) || buttons.active(17, true));
    let right = !locked && (buttons.active(19, true) || buttons.active(20, true));
    let last = match progress & 31 {
        0..=5 => 8,
        6..=12 => 9,
        13..=19 => 10,
        _ => 11,
    };
    if left {
        match page {
            1 => 12,
            8 => 1,
            9..=11 => page - 1,
            12 => last,
            _ => page,
        }
    } else if right {
        match page {
            1 => 8,
            8..=11 if page < last => page + 1,
            8..=11 => 12,
            12 => 1,
            _ => page,
        }
    } else if (2..7).contains(&page) {
        1
    } else {
        page
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn at(now: i32, current: u32) -> Signals {
        Signals {
            now,
            buttons: Buttons {
                current,
                previous: 0,
            },
            ..Signals::default()
        }
    }

    #[test]
    fn press_start_then_select_new_and_skip_intro() {
        let mut menu = Menu::title(0);
        menu.step(at(1, 1 << 22));
        assert_eq!((menu.current(), menu.pending()), (TITLE, MAIN_MENU));
        assert_eq!(menu.step(at(2, 0)), [Effect::OpenMenu { fade: 2250 }]);
        let select = Signals {
            main_panel: true,
            ..at(3, 1 << 5)
        };
        assert_eq!(
            menu.step(select),
            [Effect::Request {
                code: 3,
                timeout: 18_000
            }]
        );
        assert_eq!(menu.job(), 5);
        assert_eq!(
            menu.step(Signals {
                transfer: Transfer::Success { retry: false },
                ..at(4, 0)
            }),
            [Effect::NewGameFade(2250)]
        );
        assert_eq!(menu.current(), NEW_GAME);
        menu.step(Signals {
            new_game_panel_ready: true,
            ..at(5, 0)
        });
        assert_eq!(menu.step(at(6, 0)), [Effect::MovieFade(4500)]);
        assert!(menu.step(at(5406, 0)).is_empty());
        assert_eq!(menu.step(at(5407, 0)), [Effect::PlayMovie(1)]);
        assert_eq!(
            menu.step(Signals {
                movie: MovieStatus::Playing,
                ..at(5408, 1 << 5)
            }),
            [Effect::SkipMovie]
        );
        assert_eq!(menu.pending(), PREPARE);
        menu.step(at(5409, 0));
        assert_eq!(menu.current(), PREPARE);
        assert_eq!(menu.step(at(5410, 0)), [Effect::StartScene]);
        assert_eq!(menu.step(at(5411, 0)), [Effect::ResumeScene]);
        assert_eq!(menu.current(), PLAY);
        assert!(menu.step(at(7660, 0)).is_empty());
        assert_eq!(menu.step(at(7661, 0)), [Effect::ShowHud(0)]);
    }

    #[test]
    fn title_priority_rollover_and_attract() {
        let mut menu = Menu::title(i32::MAX - 10);
        let now = menu.entered_at.wrapping_add(450_000);
        menu.step(at(now - 1, 0));
        assert_eq!(menu.pending(), STAY);
        let mut start = menu;
        start.step(at(now, 1 << 22));
        assert_eq!(start.pending(), MAIN_MENU);
        menu.step(at(now, 0));
        assert_eq!((menu.pending(), menu.movie_id), (MOVIE, 13));
        menu.step(Signals {
            movie: MovieStatus::Unavailable,
            ..at(now + 1, 0)
        });
        assert_eq!(menu.pending(), 6);
    }

    #[test]
    fn cursor_skips_hidden_and_disabled_rows() {
        let rows = [[1, 1], [1, 0], [0, 1], [1, 1]];
        assert_eq!(navigate(&rows, 0, 0, false, true), Some(3));
        assert_eq!(navigate(&rows, 0, 0, true, true), Some(3));
        assert_eq!(navigate(&rows, 3, 0, false, false), None);
        assert_eq!(navigate(&rows, 0, 1, true, true), None);
        assert_eq!(navigate(&rows, 0, 8, true, true), None);
        let mut cursor = 0;
        assert_eq!(
            choose(
                &mut cursor,
                Commands {
                    pressed: 9,
                    held: 0
                }
            ),
            Some(Choice::Options)
        );
        assert_eq!(cursor, 2);
        assert_eq!(
            choose(
                &mut cursor,
                Commands {
                    pressed: 20,
                    held: 0
                }
            ),
            Some(Choice::Back)
        );
        assert_eq!(cursor, 2);
    }

    #[test]
    fn enter_title_sets_up_scene_and_does_not_accept_start() {
        let mut menu = Menu::title(0);
        menu.queue(TITLE);
        let events = menu.step(at(1, 1 << 22));
        assert_eq!(events.len(), 7);
        assert_eq!(
            events.last(),
            Some(&Effect::TitleScene {
                fade: 4500,
                fallback: true
            })
        );
        assert_eq!(menu.pending(), STAY);
    }

    #[test]
    fn pause_and_resume_after_delay() {
        let mut menu = Menu {
            flags: (u64::from(PLAY) << 44) | (u64::from(STAY) << 50),
            ..Menu::default()
        };
        assert_eq!(menu.step(at(10, 1 << 22)), [Effect::Pause(1)]);
        menu.step(at(11, 0));
        assert_eq!(menu.step(at(12, 1 << 19)), [Effect::Pause(8)]);
        menu.step(Signals {
            resume_requested: true,
            ..at(13, 0)
        });
        menu.step(at(14, 0));
        assert_eq!(menu.current(), 17);
        menu.step(at(2263, 0));
        assert_eq!(menu.pending(), STAY);
        menu.step(at(2264, 0));
        assert_eq!(menu.pending(), PLAY);
    }
}
