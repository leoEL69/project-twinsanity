//! Execute na raiz do projeto. Leia docs/archive.md para exemplos.
use std::env;
use std::fs::{self, File};
use std::io::{self, Write};
use std::path::Path;
use twinsanity::archive::{BatchIndex, StreamBank};

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let root = Path::new("original/CRASH6");
    let args: Vec<_> = env::args().skip(1).collect();
    let mut out = io::BufWriter::new(io::stdout().lock());
    match args.as_slice() {
        [cmd] if cmd == "audio" => {
            let bank = |name: &str| {
                StreamBank::parse(
                    &fs::read(root.join(format!("{name}.MH")))?,
                    fs::metadata(root.join(format!("{name}.MB")))?.len(),
                )
            };
            let music = bank("MUSIC")?;
            let language = bank("AMERICAN")?;
            writeln!(out, "id\tbanco\ttipo\toffset\tbytes\thz\tpitch\tparametro")?;
            for id in 0..music.streams().len() as u32 {
                let (bank, track) = music.resolve(&language, id);
                writeln!(
                    out,
                    "{id}\t{bank:?}\t{:?}\t{}\t{}\t{}\t{}\t{}",
                    track.kind,
                    track.data.offset,
                    track.data.size,
                    track.sample_rate,
                    track.pitch(),
                    track.parameter
                )?;
            }
        }
        _ => {
            let bh = fs::read(root.join("CRASH.BH"))?;
            let mut body = File::open(root.join("CRASH.BD"))?;
            let index = BatchIndex::parse(&bh, body.metadata()?.len())?;
            match args.as_slice() {
                [] => {
                    writeln!(out, "offset\tbytes\tnome")?;
                    for item in index.entries() {
                        writeln!(
                            out,
                            "{}\t{}\t{}",
                            item.data.offset, item.data.size, item.name
                        )?;
                    }
                }
                [cmd, name, dest] if cmd == "extrair" => {
                    let entry = index
                        .lookup(&name.replace('/', "\\"))
                        .ok_or("nome ausente no BH")?;
                    let mut output = File::create_new(dest)?;
                    entry.data.copy_to(&mut body, &mut output)?;
                    output.flush()?;
                    writeln!(
                        out,
                        "{} bytes de {} salvos em {dest}",
                        entry.data.size, entry.name
                    )?;
                }
                _ => {
                    return Err(
                        "uso: cargo run --example archive -- [audio | extrair NOME DESTINO]".into(),
                    );
                }
            }
        }
    }
    out.flush()?;
    Ok(())
}
