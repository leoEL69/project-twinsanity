//! Conversão dos botões e eixos do DualShock 4 para o pacote de controle do PS2.
use twinsanity::pad::Report;

fn packet(buttons: [bool; 15], axes: [i16; 6]) -> Report {
    let mut rep = Report::default();
    let mut held = 0u16;
    for (sdl, bit, pressure) in [
        (0, 6, 14),
        (1, 5, 13),
        (2, 7, 15),
        (3, 4, 12),
        (4, 8, 0),
        (6, 11, 0),
        (7, 9, 0),
        (8, 10, 0),
        (9, 2, 16),
        (10, 3, 17),
        (11, 12, 10),
        (12, 14, 11),
        (13, 15, 9),
        (14, 13, 8),
    ] {
        if buttons[sdl] {
            held |= 1 << bit;
            if pressure > 0 {
                rep.0[pressure] = 255;
            }
        }
    }
    for (i, value) in axes[..4].iter().enumerate() {
        rep.0[[6, 7, 4, 5][i]] = ((i32::from(*value) + 32768) >> 8) as u8;
    }
    for i in 0..2 {
        let v = axes[4 + i].max(0);
        rep.0[18 + i] = (i32::from(v) * 255 / 32767) as u8;
        if v > 4095 {
            held |= 1 << i;
        }
    }
    rep.0[2..4].copy_from_slice(&(!held).to_be_bytes());
    rep
}

#[test]
fn ps4_to_pad() {
    for (sdl, game) in [
        (0, 5),
        (1, 6),
        (2, 7),
        (3, 4),
        (4, 23),
        (6, 22),
        (7, 18),
        (8, 21),
        (9, 16),
        (10, 19),
        (11, 0),
        (12, 1),
        (13, 2),
        (14, 3),
    ] {
        let mut b = [false; 15];
        b[sdl] = true;
        assert_eq!(packet(b, [0; 6]).logical_mask(), 1 << game);
    }
    assert_eq!(packet([false; 15], [0; 6]).logical_mask(), 0);
    assert_eq!(
        packet([false; 15], [32767, 0, 0, -32768, 32767, 32767]).logical_mask(),
        (1 << 11) | (1 << 12) | (1 << 17) | (1 << 20)
    );
}
