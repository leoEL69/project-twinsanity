//! Inspeção offline dos dados do jogador de uma captura de memória do EE.
use std::error::Error;
use twinsanity::{math::Conversion, player::from_ram};

fn main() -> Result<(), Box<dyn Error>> {
    let file = std::env::args_os()
        .nth(1)
        .ok_or("Uso: cargo run --example player -- caminho/eeMemory.bin")?;
    let mem = std::fs::read(file)?;
    let (mut player, cmds, frame) =
        from_ram(&mem).ok_or("Captura incompatível, pose pendente ou contato dinâmico.")?;
    println!("Posição na captura {:?}", frame.position);
    println!("Velocidade na captura {:?}", player.velocity);
    println!("Material {:?}", frame.surface.map(|s| s.id));
    println!("Intervalo reutilizado {:.8} s", frame.dt);
    let motion = player
        .step(cmds, frame, Conversion::TowardZero)
        .ok_or("O vínculo especial do jogador exige uma pose externa.")?;
    println!("Velocidade estimada antes da colisão {:?}", player.velocity);
    println!("Deslocamento solicitado {:?}", motion.displacement);
    println!("Giro solicitado {:.6} rad", motion.yaw_radians);
    Ok(())
}
