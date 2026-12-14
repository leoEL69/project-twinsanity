//! Leitor do ícone estático de Startup\Crash.ico da edição SLUS-20909.
//! Formato PS2 com uma forma e textura sem compressão. Não é um ICO do Windows.
//! Compilar com rustc --edition=2024 -O tools/ps2_icon.rs -o analysis/icon-test/ps2_icon.exe
use std::{
    fs::{File, OpenOptions},
    io::{self, Read, Seek, SeekFrom, Write},
    path::{Path, PathBuf},
};

#[allow(dead_code)]
#[path = "../src/archive.rs"]
mod archive;

const SIDE: usize = 128;
const TEXELS: usize = SIDE * SIDE;
const FIX: f32 = 4096.0;

fn bad(s: &'static str) -> io::Error {
    io::Error::new(io::ErrorKind::InvalidData, s)
}
fn check(ok: bool, msg: &'static str) -> io::Result<()> {
    if !ok {
        return Err(bad(msg));
    }
    Ok(())
}
struct Input<'a>(&'a [u8]);
impl Input<'_> {
    fn take<const N: usize>(&mut self) -> io::Result<[u8; N]> {
        let (a, b) = self
            .0
            .split_first_chunk()
            .ok_or_else(|| bad("campo truncado"))?;
        self.0 = b;
        Ok(*a)
    }
    fn u32(&mut self) -> io::Result<u32> {
        Ok(u32::from_le_bytes(self.take()?))
    }
    fn f32(&mut self) -> io::Result<f32> {
        Ok(f32::from_le_bytes(self.take()?))
    }
    fn short(&mut self) -> io::Result<i16> {
        Ok(i16::from_le_bytes(self.take()?))
    }
    fn vec3(&mut self) -> io::Result<[f32; 3]> {
        let v = [self.short()?, self.short()?, self.short()?];
        check(self.short()? == 0, "componente reservado do vetor não nulo")?;
        Ok(v.map(|x| f32::from(x) / FIX))
    }
}

#[derive(Clone, Copy, Debug)]
pub struct Vertex {
    pub pos: [f32; 3],
    pub normal: [f32; 3],
    pub uv: [f32; 2],
    pub rgba: [u8; 4],
}
#[derive(Debug)]
pub struct Icon {
    pub vertices: Vec<Vertex>,
    pub texture: Vec<[u8; 4]>,
    pub header_value: f32,
    pub animation_offset: usize,
    pub texture_offset: usize,
}

fn texel(v: u16) -> [u8; 4] {
    let channel = |i: u16| {
        let c = ((v >> i) & 31) as u8;
        (c << 3) | (c >> 2)
    };
    [
        channel(0),
        channel(5),
        channel(10),
        if v & 0x8000 == 0 { 0 } else { 255 },
    ]
}
pub fn decode(data: &[u8]) -> io::Result<Icon> {
    let mut input = Input(data);
    check(input.u32()? == 0x10000, "assinatura PS2 incorreta")?;
    check(input.u32()? == 1, "somente uma forma estática é suportada")?;
    check(
        input.u32()? == 6,
        "variante diferente da textura direta de Crash.ico",
    )?;
    let header_value = input.f32()?;
    check(
        header_value == 1.0,
        "valor desconhecido no cabeçalho estático",
    )?;
    let n = input.u32()? as usize;
    check(
        n > 0 && n % 3 == 0 && n <= 65535,
        "contagem de vértices inválida",
    )?;
    check(
        input.0.len() == n * 24 + 36 + TEXELS * 2,
        "tamanho fora do perfil estático da edição americana",
    )?;
    let mut vertices = Vec::with_capacity(n);
    for _ in 0..n {
        let pos = input.vec3()?;
        let normal = input.vec3()?;
        let norm2 = normal.iter().map(|x| x * x).sum::<f32>();
        check((0.98..1.02).contains(&norm2), "normal inválida")?;
        let uv = [input.short()?, input.short()?].map(|x| f32::from(x) / FIX);
        check(
            uv.iter().all(|c| (0.0..=1.0).contains(c)),
            "UV fora da textura",
        )?;
        let rgba = input.take()?;
        vertices.push(Vertex {
            pos,
            normal,
            uv,
            rgba,
        });
    }
    let animation_offset = data.len() - input.0.len();
    // O bloco deste recurso tem período e velocidade 1, sem deslocamento.
    // A única trilha mantém a forma 0 com peso 1 no instante 0.
    check(
        input.u32()? == 1 && input.u32()? == 1 && input.f32()? == 1.0 && input.u32()? == 0,
        "cabeçalho de animação diferente do esperado",
    )?;
    check(
        input.u32()? == 1
            && input.u32()? == 0
            && input.u32()? == 1
            && input.f32()? == 0.0
            && input.f32()? == 1.0,
        "trilha de animação incompatível",
    )?;
    let texture_offset = data.len() - input.0.len();
    let texture = input
        .0
        .chunks_exact(2)
        .map(|c| texel(u16::from_le_bytes([c[0], c[1]])))
        .collect();
    Ok(Icon {
        vertices,
        texture,
        header_value,
        animation_offset,
        texture_offset,
    })
}

fn sample(icon: &Icon, uv: [f32; 2]) -> [f32; 4] {
    let [u, v] = uv.map(|a| (a * SIDE as f32 - 0.5).clamp(0.0, (SIDE - 1) as f32));
    let x = u as usize;
    let y = v as usize;
    let a = u - x as f32;
    let b = v - y as f32;
    let mut c = [0.; 4];
    for (j, q) in [(y, 1. - b), ((y + 1).min(SIDE - 1), b)] {
        for (i, p) in [(x, 1. - a), ((x + 1).min(SIDE - 1), a)] {
            let pixel = icon.texture[j * SIDE + i];
            for k in 0..4 {
                c[k] += q * p * pixel[k] as f32;
            }
        }
    }
    c
}

fn edge(a: [f32; 3], b: [f32; 3], x: f32, y: f32) -> f32 {
    (b[0] - a[0]) * (y - a[1]) - (b[1] - a[1]) * (x - a[0])
}
fn limits(v: &[[f32; 3]], axis: usize) -> (f32, f32) {
    v.iter()
        .fold((f32::INFINITY, f32::NEG_INFINITY), |(lo, hi), p| {
            (lo.min(p[axis]), hi.max(p[axis]))
        })
}

// Câmara ortográfica sobre o eixo -Z. O fundo fica transparente. A luz da
// prévia é neutra para distinguir a textura original das sombras da malha.
fn render(icon: &Icon, size: usize) -> io::Result<Vec<[u8; 4]>> {
    let mut points: Vec<_> = icon.vertices.iter().map(|p| p.pos).collect();
    let (x0, x1) = limits(&points, 0);
    let (y0, y1) = limits(&points, 1);
    check(x1 > x0 && y1 > y0, "malha sem área")?;
    let scale = size as f32 * 0.958 / (x1 - x0).max(y1 - y0);
    for p in &mut points {
        p[0] = (p[0] - (x0 + x1) * 0.5) * scale + size as f32 * 0.5;
        p[1] = (p[1] - (y0 + y1) * 0.5) * scale + size as f32 * 0.5;
    }
    let mut depth = vec![f32::INFINITY; size * size];
    let mut rgba = vec![[0u8; 4]; size * size];
    for (tri, v) in points.chunks_exact(3).zip(icon.vertices.chunks_exact(3)) {
        let area = edge(tri[0], tri[1], tri[2][0], tri[2][1]);
        if area.abs() < 1e-7 {
            continue;
        }
        let (l, r) = limits(tri, 0);
        let (t, b) = limits(tri, 1);
        for j in t as usize..(b.ceil() as usize).min(size) {
            for i in l as usize..(r.ceil() as usize).min(size) {
                let x = i as f32 + 0.5;
                let y = j as f32 + 0.5;
                let a = edge(tri[1], tri[2], x, y) / area;
                let b = edge(tri[2], tri[0], x, y) / area;
                let c = 1. - a - b;
                if a < -1e-5 || b < -1e-5 || c < -1e-5 {
                    continue;
                }
                let index = j * size + i;
                let z = tri[0][2] * a + tri[1][2] * b + tri[2][2] * c;
                if z >= depth[index] {
                    continue;
                }
                let interp = |f: fn(&Vertex) -> f32| f(&v[0]) * a + f(&v[1]) * b + f(&v[2]) * c;
                let u = interp(|p| p.uv[0]);
                let vv = interp(|p| p.uv[1]);
                let tex = sample(icon, [u, vv]);
                let diffuse =
                    interp(|p| -(p.normal[0] * 0.3 + p.normal[1] * 0.4 + p.normal[2] * 0.8660254))
                        .clamp(0., 1.);
                let light = 0.57 + 0.52 * diffuse;
                let mut color = [0u8; 4];
                for k in 0..4 {
                    let mul =
                        v[0].rgba[k] as f32 * a + v[1].rgba[k] as f32 * b + v[2].rgba[k] as f32 * c;
                    let factor = if k == 3 { 1. / 255. } else { light / 191. };
                    color[k] = (tex[k] * mul * factor).round().clamp(0., 255.) as u8;
                }
                if color[3] > 0 {
                    depth[index] = z;
                    rgba[index] = color;
                }
            }
        }
    }
    Ok(rgba)
}

fn crc32(bytes: &[u8]) -> u32 {
    let mut n = !0u32;
    for &b in bytes {
        n ^= b as u32;
        for _ in 0..8 {
            n = (n >> 1) ^ (0xedb88320 & 0u32.wrapping_sub(n & 1));
        }
    }
    !n
}
fn png(size: usize, pixels: &[[u8; 4]]) -> Vec<u8> {
    assert_eq!(pixels.len(), size * size);
    let mut bytes = b"\x89PNG\r\n\x1a\n".to_vec();
    let mut chunk = |tag: &[u8; 4], data: &[u8]| {
        bytes.extend((data.len() as u32).to_be_bytes());
        let at = bytes.len();
        bytes.extend(tag);
        bytes.extend(data);
        bytes.extend(crc32(&bytes[at..]).to_be_bytes());
    };
    let mut header = (size as u32).to_be_bytes().repeat(2);
    header.extend([8, 6, 0, 0, 0]);
    chunk(b"IHDR", &header);
    let mut scan = Vec::new();
    for row in pixels.chunks_exact(size) {
        scan.push(0);
        scan.extend(row.as_flattened());
    }
    let mut stream = vec![0x78, 1];
    let mut a = 1u32;
    let mut b = 0u32;
    for &x in &scan {
        a = (a + x as u32) % 65521;
        b = (b + a) % 65521;
    }
    let mut blocks = scan.chunks(u16::MAX as usize).peekable();
    while let Some(block) = blocks.next() {
        stream.push(if blocks.peek().is_some() { 0 } else { 1 });
        let len = block.len() as u16;
        stream.extend(len.to_le_bytes());
        stream.extend((!len).to_le_bytes());
        stream.extend(block);
    }
    stream.extend(((b << 16) | a).to_be_bytes());
    chunk(b"IDAT", &stream);
    chunk(b"IEND", &[]);
    bytes
}
fn put(dir: &Path, name: &str, bytes: &[u8]) -> io::Result<()> {
    OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(dir.join(name))?
        .write_all(bytes)
}

// Redução em área com alfa pré-multiplicado durante a soma. Esta conversão
// mantém a cor das bordas translúcidas em fundos claros e escuros.
fn reduce(img: &[[u8; 4]], side: usize, out: usize) -> Vec<[u8; 4]> {
    assert_eq!(side % out, 0);
    let m = side / out;
    let count = (m * m) as u32;
    let mut pixels = Vec::with_capacity(out * out);
    for y in 0..out {
        for x in 0..out {
            let mut sum = [0u32; 4];
            for j in y * m..(y + 1) * m {
                for px in &img[j * side + x * m..j * side + (x + 1) * m] {
                    let a = u32::from(px[3]);
                    for c in 0..3 {
                        sum[c] += u32::from(px[c]) * a;
                    }
                    sum[3] += a;
                }
            }
            let mut p = [0u8; 4];
            let a = sum[3];
            p[3] = ((a + count / 2) / count) as u8;
            if p[3] > 0 {
                for c in 0..3 {
                    p[c] = ((sum[c] + a / 2) / a) as u8;
                }
            }
            pixels.push(p);
        }
    }
    pixels
}

// BITMAPINFOHEADER, linhas BGRA de baixo para cima e máscara AND em 1 bpp.
fn dib(n: usize, pixels: &[[u8; 4]]) -> Vec<u8> {
    let stride = n.div_ceil(32) * 4;
    let mut data = Vec::new();
    for v in [
        40,
        n as u32,
        (2 * n) as u32,
        0x00200001,
        0,
        (n * n * 4) as u32,
        0,
        0,
        0,
        0,
    ] {
        data.extend(v.to_le_bytes());
    }
    let mut mask = vec![0u8; stride * n];
    for (row, v) in pixels.chunks_exact(n).rev().enumerate() {
        for (x, &[r, g, b, a]) in v.iter().enumerate() {
            data.extend([b, g, r, a]);
            if a == 0 {
                mask[row * stride + x / 8] |= 0x80 >> (x % 8);
            }
        }
    }
    data.extend(mask);
    data
}
const SUPERSAMPLE: usize = 1536;
const SIZES: [usize; 8] = [16, 24, 32, 48, 64, 96, 128, 256];
fn windows_icon(img: &[[u8; 4]]) -> Vec<u8> {
    let mut header = vec![0, 0, 1, 0, SIZES.len() as u8, 0];
    let mut body = Vec::new();
    for n in SIZES {
        let p = reduce(img, SUPERSAMPLE, n);
        let data = if n == 256 { png(n, &p) } else { dib(n, &p) };
        let offset = 6 + 16 * SIZES.len() + body.len();
        // 256 é indicado por zero no diretório ICO.
        header.extend([n as u8, n as u8, 0, 0, 1, 0, 32, 0]);
        header.extend((data.len() as u32).to_le_bytes());
        header.extend((offset as u32).to_le_bytes());
        body.extend(data);
    }
    header.extend(body);
    header
}

// Subconjunto do ISO 9660 usado pelo disco fornecido. Cada entrada da pasta
// é uma extensão contínua. Os valores de localização e tamanho estão em LE e BE.
const SECTOR: u64 = 2048;
#[derive(Clone, Copy, Debug)]
struct Extent {
    offset: u64,
    len: u64,
}
fn both(bytes: &[u8]) -> io::Result<u32> {
    let (a, b) = bytes.split_at(4);
    let value = u32::from_le_bytes(a.try_into().unwrap());
    check(
        value == u32::from_be_bytes(b.try_into().unwrap()),
        "inteiros LE/BE divergentes na ISO",
    )?;
    Ok(value)
}
fn record(data: &[u8]) -> io::Result<Extent> {
    check(
        data.len() >= 34 && data[0] >= 34 && usize::from(data[0]) <= data.len(),
        "registro de diretório truncado",
    )?;
    check(
        data[1] == 0 && data[25] & 0x80 == 0 && data[26] == 0 && data[27] == 0,
        "extensão ISO não suportada",
    )?;
    Ok(Extent {
        offset: u64::from(both(&data[2..10])?) * SECTOR,
        len: u64::from(both(&data[10..18])?),
    })
}
fn block(file: &mut File, range: Extent) -> io::Result<Vec<u8>> {
    check(
        range.len <= 4 * 1024 * 1024 && range.offset + range.len <= file.metadata()?.len(),
        "bloco inválido na ISO",
    )?;
    file.seek(SeekFrom::Start(range.offset))?;
    let mut data = vec![0; range.len as usize];
    file.read_exact(&mut data)?;
    Ok(data)
}
fn entry(dir: &[u8], wanted: &[u8]) -> io::Result<Extent> {
    let mut i = 0usize;
    while i < dir.len() {
        let n = usize::from(dir[i]);
        if n == 0 {
            i += SECTOR as usize - i % SECTOR as usize;
            continue;
        }
        let bytes = dir.get(i..i + n).ok_or_else(|| bad("pasta truncada"))?;
        let extent = record(bytes)?;
        let name = bytes
            .get(33..33 + usize::from(bytes[32]))
            .ok_or_else(|| bad("nome de arquivo inválido"))?;
        if name
            .strip_suffix(b";1")
            .unwrap_or(name)
            .eq_ignore_ascii_case(wanted)
        {
            return Ok(extent);
        }
        i += n;
    }
    Err(bad("entrada esperada ausente na ISO"))
}
fn original(path: &Path) -> io::Result<Vec<u8>> {
    let mut iso = File::open(path)?;
    let pvd = block(
        &mut iso,
        Extent {
            offset: SECTOR * 16,
            len: SECTOR,
        },
    )?;
    check(
        &pvd[..7] == b"\x01CD001\x01" && pvd[128..132] == [0, 8, 8, 0],
        "descritor de volume inesperado",
    )?;
    let root = block(&mut iso, record(&pvd[156..])?)?;
    entry(&root, b"SLUS_209.09")?;
    let crash = block(&mut iso, entry(&root, b"CRASH6")?)?;
    let header = entry(&crash, b"CRASH.BH")?;
    let body = entry(&crash, b"CRASH.BD")?;
    check(
        body.offset + body.len <= iso.metadata()?.len(),
        "CRASH.BD truncado",
    )?;
    let bh = block(&mut iso, header)?;
    let idx = archive::BatchIndex::parse(&bh, body.len)?;
    let icon = idx
        .lookup(r"Startup\Crash.ico")
        .ok_or_else(|| bad("Crash.ico não encontrado"))?;
    let range = Extent {
        offset: body.offset + u64::from(icon.data.offset),
        len: u64::from(icon.data.size),
    };
    println!(
        "CRASH.BH LBA {}, CRASH.BD LBA {}, {} +{}, ISO +0x{:X}, {} bytes",
        header.offset / SECTOR,
        body.offset / SECTOR,
        icon.name,
        icon.data.offset,
        range.offset,
        range.len
    );
    block(&mut iso, range)
}

fn write_files(dir: &Path, icon: &Icon) -> io::Result<()> {
    let img = render(icon, SUPERSAMPLE)?;
    std::fs::create_dir_all(dir)?;
    put(
        dir,
        "UkaUka.png",
        &png(512, &reduce(&img, SUPERSAMPLE, 512)),
    )?;
    put(dir, "texture.png", &png(SIDE, &icon.texture))?;
    put(dir, "UkaUka.ico", &windows_icon(&img))?;
    println!("Prévia, textura e ícone Windows em {}", dir.display());
    Ok(())
}

fn main() -> io::Result<()> {
    let mut iso = std::env::var_os("TWINSANITY_ISO").map(PathBuf::from);
    let mut card = None;
    let mut output = None;
    let mut args = std::env::args_os().skip(1);
    while let Some(arg) = args.next() {
        if arg == "--help" {
            println!(
                "ps2_icon --iso arquivo.iso [--card Crash.ico] [--out pasta]\n\
                 TWINSANITY_ISO fornece o caminho se --iso for omitido.\n\
                 --card compara o recurso com a cópia opcional do cartão.\n\
                 Sem --out, somente confere os dados."
            );
            return Ok(());
        }
        let value = PathBuf::from(args.next().ok_or_else(|| bad("falta o caminho"))?);
        if arg == "--iso" {
            iso = Some(value);
        } else if arg == "--card" {
            card = Some(value);
        } else if arg == "--out" {
            output = Some(value);
        } else {
            return Err(bad("opção desconhecida"));
        }
    }
    let iso = iso.ok_or_else(|| bad("informe --iso ou TWINSANITY_ISO"))?;
    let bytes = original(&iso)?;
    if let Some(card) = card {
        check(
            card.metadata()?.len() == bytes.len() as u64 && std::fs::read(&card)? == bytes,
            "Crash.ico do cartão não corresponde à imagem fornecida",
        )?;
        println!("Cópia do cartão idêntica.");
    }
    let icon = decode(&bytes)?;
    println!("CRC32 do recurso {:08X}", crc32(&bytes));
    println!(
        "{} vértices, {} triângulos, animação +0x{:X}, textura A1B5G5R5 128×128 +0x{:X}",
        icon.vertices.len(),
        icon.vertices.len() / 3,
        icon.animation_offset,
        icon.texture_offset
    );
    if let Some(dir) = output {
        write_files(&dir, &icon)?;
    }
    Ok(())
}

#[cfg(test)]
mod icon_checks {
    use super::*;
    fn small() -> Vec<u8> {
        let mut data = Vec::new();
        for v in [0x10000, 1, 6, 1f32.to_bits(), 3] {
            data.extend(v.to_le_bytes());
        }
        for (x, y) in [(0i16, 0i16), (4096, 0), (0, 4096)] {
            for n in [x, y, 0, 0, 0, 0, -4096, 0, 2048, 2048] {
                data.extend(n.to_le_bytes());
            }
            data.extend([191, 191, 191, 255]);
        }
        for v in [1, 1, 1f32.to_bits(), 0, 1, 0, 1, 0, 1f32.to_bits()] {
            data.extend(v.to_le_bytes());
        }
        data.extend([31, 128].repeat(TEXELS));
        data
    }
    #[test]
    fn static_icon() {
        let icon = decode(&small()).unwrap();
        assert_eq!(icon.texture[0], [255, 0, 0, 255]);
        assert_eq!(icon.vertices[1].pos, [1., 0., 0.]);
        let img = render(&icon, 32).unwrap();
        assert!(img[8 * 32 + 8][0] > 240);
        assert_eq!(img[30 * 32 + 30][3], 0);
    }
    #[test]
    fn reject_invalid() {
        let data = small();
        for n in [0, 4, 18, 20, 93, data.len() - 1] {
            assert!(decode(&data[..n]).is_err());
        }
        for (i, x) in [
            (2, 0),
            (4, 2),
            (8, 7),
            (16, 4),
            (26, 1),
            (33, 0),
            (37, 42),
            (92, 3),
            (127, 0),
        ] {
            let mut b = data.clone();
            b[i] = x;
            assert!(decode(&b).is_err(), "offset {i}");
        }
    }
    #[test]
    fn palette_and_alpha() {
        assert_eq!(texel(0xfc00), [0, 0, 255, 255]);
        assert_eq!(texel(0x03e0), [0, 255, 0, 0]);
        let img = [[0; 4], [100, 150, 200, 255], [0; 4], [0; 4]];
        assert_eq!(reduce(&img, 2, 1), vec![[100, 150, 200, 64]]);
        assert_eq!(crc32(b"123456789"), 0xcbf43926);
    }
    #[test]
    fn ico_directory() {
        let ico = windows_icon(&vec![[1, 2, 3, 255]; SUPERSAMPLE * SUPERSAMPLE]);
        let mut off = 6 + 16 * SIZES.len();
        for (i, n) in SIZES.into_iter().enumerate() {
            let at = 6 + 16 * i;
            assert_eq!(ico[at], n as u8);
            let word = |p| u32::from_le_bytes(ico[p..p + 4].try_into().unwrap()) as usize;
            assert_eq!(word(at + 12), off);
            if n < 256 {
                assert_eq!(&ico[off + 40..off + 44], &[3, 2, 1, 255]);
                assert_eq!(word(off + 8), 2 * n);
            } else {
                assert_eq!(&ico[off..off + 4], b"\x89PNG");
            }
            off += word(at + 8);
        }
        assert_eq!(off, ico.len());
    }
    #[test]
    #[ignore = "requer o caminho da ISO NTSC-U em TWINSANITY_ISO"]
    fn supplied_disc() {
        let iso = std::env::var_os("TWINSANITY_ISO").expect("TWINSANITY_ISO");
        let data = original(Path::new(&iso)).unwrap();
        let icon = decode(&data).unwrap();
        assert_eq!(icon.vertices.len(), 1797);
        assert_eq!(
            (icon.animation_offset, icon.texture_offset),
            (0xa88c, 0xa8b0)
        );
        assert!(icon.texture.iter().all(|pixel| pixel[3] == 255));
    }
}
