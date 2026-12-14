//! Reproduz a lógica do menu com respostas simuladas de E/S e reprodução de vídeo.
use twinsanity::menu::{Menu, MovieStatus, PLAY, Signals, Transfer};
use twinsanity::pad::Buttons;

fn main() {
    let mut menu = Menu::title(0);
    let mut previous = 0;
    println!("Simulação da lógica de New Game com serviços externos simulados.");
    println!("Tempo   Atual  Pedido  Cursor  Efeitos");
    for (now, current) in [
        (0, 0),
        (150, 1 << 22), // Start
        (300, 0),
        (2700, 1 << 5), // X
        (2850, 0),
        (5100, 0),
        (5250, 0),
        (10800, 0),
        (10950, 1 << 5), // Pular o vídeo
        (11100, 0),
        (11250, 0),
        (11400, 0),
        (13650, 0),
    ] {
        let events = menu.step(Signals {
            now,
            buttons: Buttons { current, previous },
            main_panel: now == 2700,
            transfer: if now == 2850 {
                Transfer::Success { retry: false }
            } else {
                Transfer::Busy
            },
            new_game_panel_ready: now == 5100,
            movie: if now == 10950 {
                MovieStatus::Playing
            } else {
                MovieStatus::Available
            },
            ..Signals::default()
        });
        previous = current;
        println!(
            "{now:5}   {:5}  {:6}  {:6}  {events:?}",
            menu.current(),
            menu.pending(),
            menu.cursor
        );
    }
    assert_eq!(menu.current(), PLAY);
}
