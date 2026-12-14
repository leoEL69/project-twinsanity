//! Uma sequência sintética para inspecionar a lógica da máscara no terminal.
use twinsanity::routines::{Frame, Mask};

fn main() {
    let mut mask = Mask::default();
    let mut frame = Frame {
        same_owner: true,
        owner_flags: 0x400,
        dt: 1.0 / 60.0,
        follow_target: [0.7, 2.0, 0.0],
        anchor: [0.0, 1.4, 0.0],
        axis: [0.0, 0.0, 1.0],
        ..Default::default()
    };
    println!("Ciclo   Estado e HP                  X        Y        Z   Chamadas");
    for cycle in 0..=165 {
        let hp = match cycle {
            0..=4 | 96.. => 1,
            5..=39 | 80..=95 => 2,
            40..=54 | 71..=79 => 3,
            _ => 4,
        };
        frame.packed_hp = hp << 6;
        frame.player_flags = if (55..=70).contains(&cycle) { 0x400 } else { 0 };
        let previous = mask.state;
        let mut events = Vec::new();
        mask.tick(&frame, |event| events.push(event));
        if previous != mask.state || !events.is_empty() || cycle % 15 == 0 {
            let [x, y, z] = mask.position;
            println!(
                "{cycle:>5}   {:<23} {x:8.3} {y:8.3} {z:8.3}   {events:?}",
                mask.state.status(frame.packed_hp)
            );
        }
    }
}
