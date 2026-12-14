//! Microcódigo vetorial presente na seção .vutext da edição USA.
//! Uma linha descreve as duas vias paralelas. Não simula latência ou execução.
use std::fmt::Write;

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Pair {
    pub upper: String,
    pub lower: String,
    pub flags: String,
    /// Deslocamento com sinal, em pares, relativo à próxima posição.
    pub branch: Option<i32>,
}

fn component(index: u32) -> char {
    b"xyzw"[(index & 3) as usize] as char
}

fn mask(w: u32) -> String {
    let mut result = String::from(".");
    for i in 0..4 {
        if w & (1 << (24 - i)) != 0 {
            result.push(component(i));
        }
    }
    if result.len() == 1 {
        result.push('-');
    }
    result
}

fn ext(w: u32) -> u32 {
    ((w >> 4) & 0x7c) | (w & 3)
}

fn upper(w: u32) -> String {
    let d = (w >> 6) & 31;
    let s = (w >> 11) & 31;
    let t = (w >> 16) & 31;
    let dest = mask(w);
    let op = w & 63;
    let c = component(op);
    let mut second = format!("vf{t:02}");
    let mut target = format!("vf{d:02}");
    let mnemonic = match op {
        0..=27 => {
            let name = ["ADD", "SUB", "MADD", "MSUB", "MAX", "MINI", "MUL"][(op / 4) as usize];
            second.push(c);
            format!("{name}{c}")
        }
        28..=39 => [
            "MULq", "MAXi", "MULi", "MINIi", "ADDq", "MADDq", "ADDi", "MADDi", "SUBq", "MSUBq",
            "SUBi", "MSUBi",
        ][(op - 28) as usize]
            .to_owned(),
        40..=47 => ["ADD", "MADD", "MUL", "MAX", "SUB", "MSUB", "OPMSUB", "MINI"]
            [(op - 40) as usize]
            .to_owned(),
        60..=63 => {
            target = "ACC".into();
            let x = ext(w);
            match x {
                0..=15 | 24..=27 => {
                    let name = match x / 4 {
                        0 => "ADDA",
                        1 => "SUBA",
                        2 => "MADDA",
                        3 => "MSUBA",
                        _ => "MULA",
                    };
                    second.push(c);
                    format!("{name}{c}")
                }
                16..=23 => {
                    let name = if x < 20 { "ITOF" } else { "FTOI" };
                    let bits = [0, 4, 12, 15][(x & 3) as usize];
                    return format!("{name}{bits}{dest} vf{t:02}, vf{s:02}");
                }
                29 => return format!("ABS{dest} vf{t:02}, vf{s:02}"),
                31 => return format!("CLIPw{dest} vf{s:02}, vf{t:02}w"),
                47 => return "NOP".into(),
                28 | 30 | 32..=42 | 44..=46 => [
                    "MULAq", "", "MULAi", "", "ADDAq", "MADDAq", "ADDAi", "MADDAi", "SUBAq",
                    "MSUBAq", "SUBAi", "MSUBAi", "ADDA", "MADDA", "MULA", "", "SUBA", "MSUBA",
                    "OPMULA",
                ][(x - 28) as usize]
                    .to_owned(),
                _ => return format!(".word 0x{w:08x}"),
            }
        }
        _ => return format!(".word 0x{w:08x}"),
    };
    if mnemonic.ends_with('q') {
        second = "Q".into();
    }
    if mnemonic.ends_with('i') {
        second = "I".into();
    }
    format!("{mnemonic}{dest} {target}, vf{s:02}, {second}")
}

fn lower(w: u32) -> (String, Option<i32>) {
    if w == 0x8000033c {
        return ("NOP".into(), None);
    }
    let s = (w >> 11) & 31;
    let t = (w >> 16) & 31;
    let is = s & 15;
    let it = t & 15;
    let id = (w >> 6) & 15;
    let fs = component(w >> 21);
    let ft = component(w >> 23);
    let dest = mask(w);
    let op = w >> 25;
    let imm11 = ((w << 21) as i32) >> 21;
    let imm15 = ((w >> 10) & 0x7800) | (w & 0x7ff);
    let imm12 = ((w >> 10) & 0x800) | (w & 0x7ff);
    let imm24 = w & 0xffffff;
    let branch = matches!(op, 32 | 33 | 40 | 41 | 44..=47).then_some(imm11);
    let text = match op {
        0 => format!("LQ{dest} vf{t:02}, {imm11}(vi{is:02})"),
        1 => format!("SQ{dest} vf{s:02}, {imm11}(vi{it:02})"),
        4 | 5 => format!(
            "{}{dest} vi{it:02}, {imm11}(vi{is:02})",
            if op == 4 { "ILW" } else { "ISW" }
        ),
        8 | 9 => format!(
            "{} vi{it:02}, vi{is:02}, {imm15}",
            if op == 8 { "IADDIU" } else { "ISUBIU" }
        ),
        16 | 18 | 19 => format!(
            "{} vi01, 0x{imm24:06x}",
            match op {
                16 => "FCEQ",
                18 => "FCAND",
                _ => "FCOR",
            }
        ),
        17 => format!("FCSET 0x{imm24:06x}"),
        20 | 22 | 23 => format!(
            "{} vi{it:02}, 0x{imm12:03x}",
            match op {
                20 => "FSEQ",
                22 => "FSAND",
                _ => "FSOR",
            }
        ),
        21 => format!("FSSET 0x{imm12:03x}"),
        24 | 26 | 27 => format!(
            "{} vi{it:02}, vi{is:02}",
            match op {
                24 => "FMEQ",
                26 => "FMAND",
                _ => "FMOR",
            }
        ),
        28 => format!("FCGET vi{it:02}"),
        32 => format!("B {imm11:+}"),
        33 => format!("BAL vi{it:02}, {imm11:+}"),
        36 => format!("JR vi{is:02}"),
        37 => format!("JALR vi{it:02}, vi{is:02}"),
        40 | 41 => format!(
            "{} vi{it:02}, vi{is:02}, {imm11:+}",
            if op == 40 { "IBEQ" } else { "IBNE" }
        ),
        44..=47 => format!(
            "{} vi{is:02}, {imm11:+}",
            ["IBLTZ", "IBGTZ", "IBLEZ", "IBGEZ"][(op - 44) as usize]
        ),
        64 => match w & 63 {
            op @ (48 | 49 | 52 | 53) => format!(
                "{} vi{id:02}, vi{is:02}, vi{it:02}",
                match op {
                    48 => "IADD",
                    49 => "ISUB",
                    52 => "IAND",
                    _ => "IOR",
                }
            ),
            50 => format!("IADDI vi{it:02}, vi{is:02}, {}", ((w << 21) as i32) >> 27),
            60..=63 => match ext(w) {
                48 => format!("MOVE{dest} vf{t:02}, vf{s:02}"),
                49 => format!("MR32{dest} vf{t:02}, vf{s:02}"),
                52 => format!("LQI{dest} vf{t:02}, (vi{is:02}++)"),
                53 => format!("SQI{dest} vf{s:02}, (vi{it:02}++)"),
                54 => format!("LQD{dest} vf{t:02}, (--vi{is:02})"),
                55 => format!("SQD{dest} vf{s:02}, (--vi{it:02})"),
                56 => format!("DIV Q, vf{s:02}{fs}, vf{t:02}{ft}"),
                57 => format!("SQRT Q, vf{t:02}{ft}"),
                58 => format!("RSQRT Q, vf{s:02}{fs}, vf{t:02}{ft}"),
                59 => "WAITQ".into(),
                60 => format!("MTIR vi{it:02}, vf{s:02}{fs}"),
                61 => format!("MFIR{dest} vf{t:02}, vi{is:02}"),
                62 => format!("ILWR{dest} vi{it:02}, (vi{is:02})"),
                63 => format!("ISWR{dest} vi{it:02}, (vi{is:02})"),
                64 => format!("RNEXT{dest} vf{t:02}, R"),
                65 => format!("RGET{dest} vf{t:02}, R"),
                66 => format!("RINIT R, vf{s:02}{fs}"),
                67 => format!("RXOR R, vf{s:02}{fs}"),
                100 => format!("MFP{dest} vf{t:02}, P"),
                104 => format!("XTOP vi{it:02}"),
                105 => format!("XITOP vi{it:02}"),
                108 => format!("XGKICK vi{is:02}"),
                _ => format!(".word 0x{w:08x}"),
            },
            _ => format!(".word 0x{w:08x}"),
        },
        _ => format!(".word 0x{w:08x}"),
    };
    (text, branch)
}

/// O bit I substitui a operação inferior pelo valor imediato de 32 bits.
pub fn decode(lo: u32, hi: u32) -> Pair {
    let flags = "IEMDT"
        .chars()
        .enumerate()
        .filter_map(|(i, c)| (hi & (1 << (31 - i)) != 0).then_some(c))
        .collect();
    let (lower, branch) = if hi >> 31 != 0 {
        (format!("LOI 0x{lo:08x}"), None)
    } else {
        lower(lo)
    };
    Pair {
        upper: upper(hi),
        lower,
        flags,
        branch,
    }
}

/// Entrada de 76 bytes em 0x3b0470. Os nomes dos campos são inferidos.
/// Recuperada de 0x1d9ff0 e dos cadastramentos em 0x1da4f8 e seguintes.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Registration {
    pub source: u32,
    pub position: u32,
    pub length: u32,
    pub last: i32,
    pub resident: bool,
}

pub fn register(source: u32, size: u16, resident: bool, next: &mut u32) -> Registration {
    let length = (u32::from(size) + 1) & !1;
    let result = Registration {
        source,
        position: *next,
        length,
        last: -1,
        resident,
    };
    if resident {
        *next = next.wrapping_add(length);
    }
    result
}

struct Section<'a> {
    addr: u32,
    data: &'a [u8],
}
fn read_u32(bytes: &[u8], offset: usize) -> Result<u32, &'static str> {
    let span = bytes.get(offset..offset + 4).ok_or("ELF incompleto")?;
    Ok(u32::from_le_bytes(span.try_into().unwrap()))
}
fn read_str(data: &[u8], offset: usize) -> Result<&str, &'static str> {
    let tail = data.get(offset..).ok_or("Offset de texto inválido")?;
    let n = tail
        .iter()
        .position(|&v| v == 0)
        .ok_or("Nome sem terminador")?;
    std::str::from_utf8(&tail[..n]).map_err(|_| "Nome de seção inválido")
}
fn section<'a>(elf: &'a [u8], name: &str) -> Result<Section<'a>, &'static str> {
    if !elf.starts_with(b"\x7fELF\x01\x01") {
        return Err("Esperado ELF32 little-endian");
    }
    let start = read_u32(elf, 32)? as usize;
    let item = read_u32(elf, 44)? >> 16;
    let count = read_u32(elf, 48)? & 0xffff;
    let strings = read_u32(elf, 48)? >> 16;
    if item != 40 || strings >= count {
        return Err("Tabela de seções inválida");
    }
    let pos = |i: u32| start + (item * i) as usize;
    let load = |index: u32| {
        let h = pos(index);
        let offset = read_u32(elf, h + 16)? as usize;
        let length = read_u32(elf, h + 20)? as usize;
        let data = elf.get(offset..offset + length).ok_or("Seção truncada")?;
        Ok(Section {
            addr: read_u32(elf, h + 12)?,
            data,
        })
    };
    let names = load(strings)?.data;
    for i in 0..count {
        let offset = read_u32(elf, pos(i))? as usize;
        if read_str(names, offset)? == name {
            return load(i);
        }
    }
    Err("Seção ausente no ELF")
}

#[derive(Debug, Default)]
pub struct Listing {
    pub pairs: String,
    pub programs: String,
    pub framing: String,
    pub decoded: usize,
    pub unknown: usize,
    pub controls: usize,
    pub padding: usize,
}

struct Region<'a> {
    name: &'a str,
    addr: u32,
    slot: u32,
    bytes: &'a [u8],
    origin: &'a str,
    hint: Option<u16>,
}

impl Listing {
    fn push_region(&mut self, r: Region<'_>) {
        let mut kicks = 0;
        let mut branches = 0;
        let mut ends = 0;
        let mut unknown = 0;
        let mut zeros = 0;
        for (i, pair) in r.bytes.as_chunks::<8>().0.iter().enumerate() {
            let lo = u32::from_le_bytes(pair[..4].try_into().unwrap());
            let hi = u32::from_le_bytes(pair[4..].try_into().unwrap());
            let addr = r.addr + i as u32 * 8;
            let slot = r.slot + i as u32;
            if lo == 0 && hi == 0 {
                self.padding += 1;
                zeros += 1;
                writeln!(
                    self.pairs,
                    "{}\t{addr:08X}\t{slot}\t{lo:08X}\t{hi:08X}\t\tZERO\tZERO\t",
                    r.name
                )
                .unwrap();
                continue;
            }
            let pair = decode(lo, hi);
            if pair.upper.starts_with(".word") || pair.lower.starts_with(".word") {
                self.unknown += 1;
                unknown += 1;
            } else {
                self.decoded += 1;
            }
            kicks += usize::from(pair.lower.starts_with("XGKICK"));
            ends += usize::from(pair.flags.contains('E'));
            branches += usize::from(pair.branch.is_some());
            let target = pair
                .branch
                .map(|delta| (slot as i32 + 1 + delta).to_string())
                .unwrap_or_default();
            writeln!(
                self.pairs,
                "{}\t{addr:08X}\t{slot}\t{lo:08X}\t{hi:08X}\t{}\t{}\t{}\t{target}",
                r.name, pair.flags, pair.upper, pair.lower
            )
            .unwrap();
        }
        let hint = r.hint.map(|n| n.to_string()).unwrap_or_default();
        writeln!(
            self.programs,
            "{}\t{:08X}\t{}\t{}\t{}\t{hint}\t{zeros}\t{unknown}\t{ends}\t{branches}\t{kicks}\t{}",
            r.name,
            r.addr,
            r.slot,
            r.bytes.len() / 8,
            r.bytes.len(),
            r.origin
        )
        .unwrap();
    }

    fn push_control(
        &mut self,
        text: &Section<'_>,
        addr: u32,
        kind: &str,
    ) -> Result<(), &'static str> {
        let i = addr
            .checked_sub(text.addr)
            .ok_or("Controle fora da seção")? as usize;
        let lo = read_u32(text.data, i)?;
        let hi = read_u32(text.data, i + 4)?;
        writeln!(self.framing, "{addr:08X}\t{lo:08X}\t{hi:08X}\t{kind}").unwrap();
        self.controls += 1;
        Ok(())
    }
}

/// Extrai a organização específica deste executável. Exige que o prefixo
/// descrito por .vudata termine exatamente no primeiro pacote DMA.
pub fn analyze(elf: &[u8]) -> Result<Listing, &'static str> {
    let text = section(elf, ".vutext")?;
    let sizes = section(elf, ".vudata")?;
    let overlays = section(elf, ".DVP.ovlytab")?;
    let names = section(elf, ".DVP.ovlystrtab")?;
    if sizes.data.len() != 138 || overlays.data.len() != 60 {
        return Err("Layout VU de outra edição");
    }
    let mut out=Listing{
        pairs:"region\tee_addr\tslot\tlo\thi\tflags\tupper\tlower\trelative_target_slot\n".into(),
        programs:"region\tee_addr\tfirst_slot\tpairs\tbytes\thint\tzero_pairs\tunknown_pairs\tend_flags\trelative_branches\txgkick\torigin\n".into(),
        framing:"ee_addr\tlo\thi\tkind\n".into(),
        ..Default::default()
    };
    let mut cursor = 0;
    for (i, fields) in sizes.data.chunks(4).enumerate() {
        let size = u16::from_le_bytes([fields[0], fields[1]]);
        let len = usize::from(size) * 8;
        let hint = fields.get(2..4).map(|x| u16::from_le_bytes([x[0], x[1]]));
        let bytes = text
            .data
            .get(cursor..cursor + len)
            .ok_or("Programa fora de .vutext")?;
        out.push_region(Region {
            name: &format!("raw_{i:02}"),
            addr: text.addr + cursor as u32,
            slot: 0,
            bytes,
            origin: &format!(".vudata@{:08X}", sizes.addr + 4 * i as u32),
            hint,
        });
        cursor += len;
    }
    let mut end = 0;
    for (i, record) in overlays.data.as_chunks::<12>().0.iter().enumerate() {
        let name = read_str(names.data, read_u32(record, 0)? as usize)?;
        let location = read_u32(record, 4)?;
        let slot = read_u32(record, 8)? / 8;
        let placeholder = section(elf, name)?;
        if placeholder.data.iter().any(|w| *w != 0) {
            return Err("Overlay com conteúdo separado");
        }
        if slot == 0 {
            if end != 0 {
                if cursor != end || read_u32(text.data, cursor)? != 0x70000000 {
                    return Err("Fim DMA inválido");
                }
                out.push_control(&text, text.addr + cursor as u32, "DMA_END")?;
                out.push_control(&text, text.addr + cursor as u32 + 8, "DMA_END_tail")?;
                cursor += 16;
            }
            let dma = read_u32(text.data, cursor)?;
            if dma >> 16 != 0x1000 {
                return Err("DMA_CNT ausente");
            }
            out.push_control(&text, text.addr + cursor as u32, "DMA_CNT")?;
            end = cursor + 16 + ((dma & 0xffff) as usize) * 16;
            cursor += 8;
        }
        let mpg = read_u32(text.data, cursor + 4)?;
        let n = match (mpg >> 16) & 0xff {
            0 => 256,
            v => v,
        };
        if mpg >> 24 != 0x4a
            || mpg & 0xffff != slot
            || location != text.addr + cursor as u32 + 8
            || placeholder.data.len() != n as usize * 8
        {
            return Err("MPG e overlay incompatíveis");
        }
        out.push_control(&text, text.addr + cursor as u32, "VIF_MPG")?;
        cursor += 8;
        let bytes = text
            .data
            .get(cursor..cursor + n as usize * 8)
            .ok_or("MPG truncado")?;
        out.push_region(Region {
            name: &format!("mpg_{i:02}"),
            addr: location,
            slot,
            bytes,
            origin: name,
            hint: None,
        });
        cursor += n as usize * 8;
    }
    if cursor != end || cursor + 16 != text.data.len() || read_u32(text.data, cursor)? != 0x70000000
    {
        return Err("Fim de .vutext inesperado");
    }
    out.push_control(&text, text.addr + cursor as u32, "DMA_END")?;
    out.push_control(&text, text.addr + cursor as u32 + 8, "DMA_END_tail")?;
    Ok(out)
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn register_rounds_and_reserves() {
        let mut cursor = 8;
        let a = register(0x1234, 13, false, &mut cursor);
        assert_eq!((a.position, a.length, cursor), (8, 14, 8));
        let b = register(0x5555, 9, true, &mut cursor);
        assert_eq!((b.position, b.length, cursor), (8, 10, 18));
    }
    #[test]
    fn immediate_suppresses_branch() {
        let pair = decode(0x47000000, 0x800002ff);
        assert_eq!(pair.lower, "LOI 0x47000000");
        assert_eq!(pair.upper, "NOP");
        assert_eq!(pair.flags, "I");
        assert!(pair.branch.is_none());
    }
    #[test]
    fn masks_and_sign_extension() {
        assert_eq!(decode(0x01e40052, 0x2ff).lower, "LQ.xyzw vf04, 82(vi00)");
        assert_eq!(decode(0x5a000fff, 0x200002ff).branch, Some(-1));
        assert_eq!(decode(0x8000033c, 0x400002ff).flags, "E");
        assert_eq!(decode(0x8000033c, 0x002031a2).upper, "ADDi.w vf06, vf06, I");
        assert!(analyze(&[]).is_err());
    }
}

/// Uma posição da memória de dados vetorial com quatro campos de 32 bits.
pub type Quad = [u32; 4];

/// raw_00, pares 23–47. As colunas vf01..vf04 são carregadas dos índices
/// 79..82. A translação entra no acumulador antes dos três produtos.
pub fn project(columns: &[[f32; 4]; 4], point: [f32; 3]) -> [f32; 4] {
    std::array::from_fn(|k| {
        let mut value = columns[3][k];
        for axis in 0..3 {
            value += columns[axis][k] * point[axis];
        }
        value
    })
}

/// raw_00. Reconstituição das escritas em memória e dos quatro XGKICK
/// para entradas finitas usuais, sem reproduzir o pipeline do processador.
/// A função recebe a memória de dados VU1, o TOP do VIF e o registrador vi14.
/// O callback recebe a posição e os 97 quadwords de cada envio.
pub fn build_raw00(
    mem: &mut [Quad; 1024],
    top: u16,
    vi14: u16,
    mut kick: impl FnMut(u16, &[Quad; 97]),
) {
    let columns = std::array::from_fn(|i| mem[79 + i].map(f32::from_bits));
    let header = mem[83];
    let wrap = |addr: usize| addr & 1023;
    let mut source = usize::from(top);
    for group in (1..=4).rev() {
        let start = usize::from(mem[wrap(usize::from(vi14) + group)][0] as u16);
        mem[wrap(start)] = header;
        for item in 0..8 {
            let out = start + 1 + item * 12;
            let first = mem[wrap(source + 32)];
            if first[3] as u16 != 0 {
                for k in 0..4 {
                    mem[wrap(out + 3 * k + 2)] = [0, 0, 0, 0x8000];
                }
            } else {
                let center = mem[wrap(source)];
                let second = mem[wrap(source + 64)];
                let color = mem[wrap(source + 96)];
                let table = 84 + ((center[3] & 63) as usize) * 2;
                let tex = [mem[table], mem[table + 1]];
                // Ordem dos vértices na saída em relação ao centro, +second, +first, -first, -second.
                for (k, (delta, sign)) in
                    [(second, 1.0), (first, 1.0), (first, -1.0), (second, -1.0)]
                        .into_iter()
                        .enumerate()
                {
                    let p = std::array::from_fn(|axis| {
                        f32::from_bits(center[axis]) + sign * (delta[axis] as i32 as f32 / 4096.0)
                    });
                    let projected = project(&columns, p);
                    let q = projected[3].recip();
                    let uv = tex[k / 2];
                    let (x, y, w) = if k % 2 == 0 {
                        (uv[2], uv[3], uv[1])
                    } else {
                        (uv[0], uv[1], uv[3])
                    };
                    mem[wrap(out + k * 3)] = [
                        (f32::from_bits(x) * q).to_bits(),
                        (f32::from_bits(y) * q).to_bits(),
                        q.to_bits(),
                        w,
                    ];
                    mem[wrap(out + k * 3 + 1)] = color;
                    let mut pos = projected.map(|a| (a * q) as i32 as u32);
                    pos[3] = if k < 2 { 0x8000 } else { 0 };
                    mem[wrap(out + k * 3 + 2)] = pos;
                }
            }
            source += 1;
        }
        let copy = std::array::from_fn(|i| mem[wrap(start + i)]);
        kick(start as u16, &copy);
    }
}

#[cfg(test)]
mod raw00_tests {
    use super::*;
    #[test]
    fn geometry_stream() {
        let mut memory = [[0u32; 4]; 1024];
        for n in 0..4 {
            memory[79 + n][n] = 1.0f32.to_bits();
            memory[1 + n][0] = 600 + (n as u32) * 100;
        }
        memory[83] = [1, 2, 3, 4];
        memory[84] = [1., 2., 3., 4.].map(f32::to_bits);
        memory[85] = [5., 6., 7., 8.].map(f32::to_bits);
        memory[300] = [20., 30., 40., 0.].map(f32::to_bits);
        memory[332] = [4096, 0, 0, 0];
        memory[333][3] = 1;
        memory[364] = [0, 8192, 0, 0];
        memory[396] = [1, 2, 3, 4];
        let mut offsets = Vec::new();
        build_raw00(&mut memory, 300, 0, |addr, packet| {
            offsets.push(addr);
            assert_eq!(packet[0], [1, 2, 3, 4]);
            if addr == 900 {
                assert_eq!(packet[1].map(f32::from_bits), [3., 4., 1., 2.]);
                assert_eq!(packet[3], [20, 32, 40, 0x8000]);
                assert_eq!(packet[6], [21, 30, 40, 0x8000]);
                assert_eq!(packet[9], [19, 30, 40, 0]);
                assert_eq!(packet[12], [20, 28, 40, 0]);
                for i in 0..4 {
                    assert_eq!(packet[2 + 3 * i], [1, 2, 3, 4]);
                    assert_eq!(packet[15 + 3 * i], [0, 0, 0, 0x8000]);
                }
            }
        });
        assert_eq!(offsets, [900, 800, 700, 600]);
    }
}
