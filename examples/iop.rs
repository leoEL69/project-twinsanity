//! Traço das chamadas IOP a partir de uma sequência de palavras de 16 bits.
use std::collections::HashMap;
use twinsanity::iop::{Device, SERVICE_ID, Streamer};

struct Trace {
    names: HashMap<u32, String>,
}

impl Trace {
    fn new() -> Self {
        let mut names = HashMap::new();
        if let Ok(tsv) = std::fs::read_to_string("analysis/iop/imports.tsv") {
            for line in tsv.lines() {
                let columns: Vec<_> = line.split('\t').collect();
                if let ["STREAM", stub, lib, _, ordinal, module, _, addr] = columns.as_slice()
                    && let Ok(pc) = u32::from_str_radix(stub.trim_start_matches("0x"), 16)
                {
                    let mut label = format!("{lib}#{ordinal}");
                    if !module.is_empty() {
                        label.push_str(&format!(" → {module} {addr}"));
                    }
                    names.insert(pc, label);
                }
            }
        }
        Self { names }
    }
}
impl Device for Trace {
    fn call(&mut self, target: u32, args: &[u32], tail: Option<&[u16]>) -> u32 {
        let values = args
            .iter()
            .map(|v| format!("{v:#x}"))
            .collect::<Vec<_>>()
            .join(", ");
        print!("  0x{target:05x} ({values})");
        if let Some(data) = tail {
            print!(" + {data:x?}");
        }
        if let Some(label) = self.names.get(&target) {
            print!("  {label}");
        }
        println!();
        0
    }
}
fn main() -> Result<(), String> {
    let mut packet = std::env::args()
        .skip(1)
        .map(|s| {
            if let Some(v) = s.strip_prefix("0x") {
                u16::from_str_radix(v, 16)
            } else {
                s.parse::<u16>()
            }
        })
        .collect::<Result<Vec<_>, _>>()
        .map_err(|e| e.to_string())?;
    if packet.is_empty() {
        packet = vec![0, 3, 16, 1, 8, 4, 1, 25, 115, 9, 8, 1, 2, 3, 4, 5, 6, 7, 8];
    }
    let mut state = Streamer::default();
    println!("SIF 0x{SERVICE_ID:x} · simulação de despacho com retorno zero do dispositivo");
    let response = state
        .rpc(0, &packet, &mut Trace::new())
        .map_err(|e| format!("Pacote inválido ({e:?})"))?;
    println!(
        "Resposta em 0x{response:x} · limite de streams {}",
        state.stream_count
    );
    Ok(())
}
