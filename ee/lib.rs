//! Rotinas folha recompiladas no próprio jogo (EE, ABI de registradores).
//! Os ponteiros representam RAM do PS2. Este módulo não é executado pelo host.
#![no_std]
#![allow(unsafe_op_in_unsafe_fn)]

#[unsafe(no_mangle)]
pub unsafe extern "C" fn pad_button(pad: *const u32, bit: u32, edge: u32) -> u32 {
    let mask = 1u32.wrapping_shl(bit);
    ((*pad & mask != 0) && (edge == 0 || *pad.add(1) & mask == 0)) as u32
}

#[inline(always)]
unsafe fn any_pressed(row: *const u8, n: u32, buttons: u32) -> bool {
    let mut i = 0;
    while i < n {
        let bit = *row.add(i as usize);
        if buttons & 1u32.wrapping_shl(bit as u32) != 0 {
            return true;
        }
        i += 1;
    }
    false
}

#[unsafe(no_mangle)]
pub unsafe extern "C" fn pad_action(
    config: *const *const u8,
    pad: *const u32,
    action: u32,
    edge: u32,
) -> u32 {
    let table = *config.add(1);
    let row = table.add((action as usize).wrapping_mul(8));
    let flags = *row.add(4).cast::<u32>();
    let down = *pad;
    let active = if edge == 0 { down } else { down & !*pad.add(1) };
    if !any_pressed(row, flags & 15, active) {
        return 0;
    }
    if flags & 16 == 0 {
        return 1;
    }
    let alt = table.add(((flags >> 3) & 0x7f8) as usize);
    let count = *alt.add(4) & 15;
    (any_pressed(alt, count as u32, down) == (flags & 32 != 0)) as u32
}

#[unsafe(no_mangle)]
pub unsafe extern "C" fn component_at(object: *const i32, slot: u32) -> i32 {
    *object.add(1 + (slot & 255) as usize)
}

#[unsafe(no_mangle)]
pub unsafe extern "C" fn id_copy(out: *mut u16, src: *const u16) -> *mut u16 {
    *out = *src;
    out
}

#[unsafe(no_mangle)]
pub unsafe extern "C" fn audio_entry(bank: *const *const u32, index: u32) -> *const u32 {
    let data = *bank;
    let last = (*data).wrapping_sub(1);
    let id = if index < last { index } else { last };
    data.wrapping_add(2usize.wrapping_add((id as usize).wrapping_mul(5)))
}

#[unsafe(no_mangle)]
pub extern "C" fn sample_pitch(rate: i32) -> i32 {
    (rate << 12) / 48_000
}

#[unsafe(no_mangle)]
pub extern "C" fn matrix_row(matrix: u32, row: u32) -> u32 {
    matrix.wrapping_add(row << 4)
}

#[unsafe(no_mangle)]
pub unsafe extern "C" fn pad_ready(owner: *const *const u32) -> u32 {
    let pad = *owner.add(2);
    if pad.is_null() {
        0
    } else {
        (*pad.add(347) >> 2) & 1
    }
}
