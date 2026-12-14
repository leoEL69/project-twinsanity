//! Gera listagens VU sem abrir uma sessão do IDA.
use std::{fs, path::Path};
fn main() -> Result<(), Box<dyn std::error::Error>> {
    let elf = fs::read("original/SLUS_209.09")?;
    let listing = twinsanity::vu::analyze(&elf)?;
    let out = Path::new("analysis/vu");
    fs::create_dir_all(out)?;
    fs::write(out.join("pairs.tsv"), listing.pairs)?;
    fs::write(out.join("programs.tsv"), listing.programs)?;
    fs::write(out.join("framing.tsv"), listing.framing)?;
    println!(
        "VU · {} pares decodificados, {} sem classificação, {} zerados, {} registros de controle",
        listing.decoded, listing.unknown, listing.padding, listing.controls
    );
    Ok(())
}
