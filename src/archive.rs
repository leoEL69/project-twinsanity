//! Índices dos pares BH/BD e MH/MB de SLUS_209.09.
//! Os endereços e os limites desta reconstrução estão em docs/archive.md.

use std::io::{self, ErrorKind, Read, Seek, SeekFrom, Write};

fn invalid(message: &'static str) -> io::Error {
    io::Error::new(ErrorKind::InvalidData, message)
}

fn word(input: &mut &[u8]) -> io::Result<u32> {
    let (bytes, rest) = input
        .split_first_chunk::<4>()
        .ok_or_else(|| invalid("u32 truncado"))?;
    *input = rest;
    Ok(u32::from_le_bytes(*bytes))
}

/// Faixa de bytes relativa ao início de um BD ou MB.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Span {
    pub offset: u32,
    pub size: u32,
}

impl Span {
    fn checked(offset: u32, size: u32, body_len: u64) -> io::Result<Self> {
        let span = Self { offset, size };
        if span.end() > body_len {
            return Err(invalid("faixa fora do arquivo de dados"));
        }
        Ok(span)
    }

    pub fn end(self) -> u64 {
        u64::from(self.offset) + u64::from(self.size)
    }

    /// Lê só o intervalo selecionado e acusa uma eventual leitura parcial.
    pub fn copy_to(self, source: &mut (impl Read + Seek), sink: &mut impl Write) -> io::Result<()> {
        source.seek(SeekFrom::Start(self.offset.into()))?;
        let size = self.size.into();
        if io::copy(&mut source.take(size), sink)? != size {
            return Err(io::Error::new(ErrorKind::UnexpectedEof, "dados truncados"));
        }
        Ok(())
    }
}

#[derive(Debug)]
pub struct Entry<'a> {
    pub name: &'a str,
    pub data: Span,
}

#[derive(Debug)]
pub struct BatchIndex<'a> {
    /// Primeira palavra do BH. O leitor original pula esse campo.
    pub header_word: u32,
    entries: Vec<Entry<'a>>,
    by_name: Vec<(String, usize)>,
}

impl<'a> BatchIndex<'a> {
    /// 0x002B43A0. Percorre registros de tamanho variável até o fim do BH.
    pub fn parse(mut header: &'a [u8], bd_len: u64) -> io::Result<Self> {
        let header_word = word(&mut header)?;
        let mut entries = Vec::new();
        let mut by_name = Vec::new();
        while !header.is_empty() {
            let len = word(&mut header)? as usize;
            let raw = header
                .split_off(..len)
                .ok_or_else(|| invalid("nome truncado"))?;
            if raw.is_empty() || !raw.is_ascii() || raw.contains(&0) {
                return Err(invalid("nome inválido no BH"));
            }
            let name = std::str::from_utf8(raw).map_err(|_| invalid("nome inválido no BH"))?;
            let data = Span::checked(word(&mut header)?, word(&mut header)?, bd_len)?;
            by_name.push((name.to_ascii_uppercase(), entries.len()));
            entries.push(Entry { name, data });
        }
        // 0x002B65A8. Ordem decrescente, com substituição de chaves repetidas.
        by_name.sort_unstable_by(|a, b| b.cmp(a));
        by_name.dedup_by(|a, b| a.0 == b.0);
        Ok(Self {
            header_word,
            entries,
            by_name,
        })
    }

    /// Registros na ordem original do BH.
    pub fn entries(&self) -> &[Entry<'a>] {
        &self.entries
    }

    /// 0x002B69C0 + 0x002B4F50. Mantém os separadores originais do PS2.
    pub fn lookup(&self, path: &str) -> Option<&Entry<'a>> {
        let mut key = path.to_ascii_uppercase();
        if let Some(start) = key.find("HOST0:") {
            key.replace_range(start..start + "HOST0:".len(), "");
        }
        let pos = self
            .by_name
            .binary_search_by(|(name, _)| key.cmp(name))
            .ok()?;
        Some(&self.entries[self.by_name[pos].1])
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum StreamKind {
    Mono,
    Stereo,
    Localized,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Stream {
    pub kind: StreamKind,
    pub data: Span,
    pub sample_rate: u32,
    /// Quinto campo da entrada, enviado a 0x001E7800.
    pub parameter: u32,
}

impl Stream {
    /// 0x001E7480. SLL em 32 bits e divisão inteira com sinal.
    pub fn pitch(self) -> i32 {
        (self.sample_rate << 12) as i32 / 48_000
    }
}

#[derive(Debug)]
pub struct StreamBank {
    pub block_size: u32,
    streams: Vec<Stream>,
}

impl StreamBank {
    pub fn parse(mut header: &[u8], mb_len: u64) -> io::Result<Self> {
        let count = word(&mut header)? as usize;
        let block_size = word(&mut header)?;
        if count == 0 || count.checked_mul(20) != Some(header.len()) {
            return Err(invalid("quantidade de faixas incompatível com o MH"));
        }
        let mut streams = Vec::with_capacity(count);
        for _ in 0..count {
            let kind = match word(&mut header)? {
                0 => StreamKind::Mono,
                1 => StreamKind::Stereo,
                2 => StreamKind::Localized,
                _ => return Err(invalid("tipo de faixa desconhecido")),
            };
            let size = word(&mut header)?;
            let offset = word(&mut header)?;
            streams.push(Stream {
                kind,
                data: Span::checked(offset, size, mb_len)?,
                sample_rate: word(&mut header)?,
                parameter: word(&mut header)?,
            });
        }
        Ok(Self {
            block_size,
            streams,
        })
    }

    pub fn streams(&self) -> &[Stream] {
        &self.streams
    }

    /// 0x002AD530. O último registro serve também para IDs fora da tabela.
    pub fn lookup(&self, id: u32) -> &Stream {
        &self.streams[(id as usize).min(self.streams.len() - 1)]
    }

    /// 0x001DD7D0 e 0x001DDC70. O ID original é consultado novamente no banco de idioma.
    pub fn resolve<'a>(&'a self, language: &'a Self, id: u32) -> (BankSource, &'a Stream) {
        let stream = self.lookup(id);
        match stream.kind {
            StreamKind::Localized => (BankSource::Language, language.lookup(id)),
            _ => (BankSource::Music, stream),
        }
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum BankSource {
    Music,
    Language,
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::io::Cursor;

    fn words(values: &[u32]) -> Vec<u8> {
        values
            .iter()
            .flat_map(|value| value.to_le_bytes())
            .collect()
    }

    #[test]
    fn name_lookup_and_last_definition() {
        let mut bh = words(&[12345]);
        for (i, name) in [r"Ab\Z", "q", "X", "a", "x"].iter().enumerate() {
            bh.extend(words(&[name.len() as u32]));
            bh.extend(name.as_bytes());
            bh.extend(words(&[i as u32, 1]));
        }
        let index = BatchIndex::parse(&bh, 5).unwrap();
        assert_eq!(index.header_word, 12345);
        assert_eq!(index.entries().len(), 5);
        assert_eq!(index.lookup(r"host0:aB\z").unwrap().data.offset, 0);
        assert_eq!(index.lookup("X").unwrap().data.offset, 4);
        assert!(index.lookup("missing").is_none());
        assert!(index.lookup(r"HOST0:HOST0:AB\Z").is_none());
        assert!(BatchIndex::parse(&bh, 4).is_err());
        assert!(BatchIndex::parse(&bh[..bh.len() - 1], 5).is_err());
        assert!(BatchIndex::parse(&words(&[1, u32::MAX]), 5).is_err());
    }

    #[test]
    fn bounded_read() {
        let span = Span::checked(2, 3, 6).unwrap();
        let mut out = Vec::new();
        span.copy_to(&mut Cursor::new(b"abcde!"), &mut out).unwrap();
        assert_eq!(out, b"cde");
        assert_eq!(
            span.copy_to(&mut Cursor::new(b"abcd"), &mut io::sink())
                .unwrap_err()
                .kind(),
            ErrorKind::UnexpectedEof
        );
        assert!(Span::checked(u32::MAX, 1, u32::MAX as u64).is_err());
    }

    #[test]
    fn stream_selection_and_signed_pitch() {
        let music =
            StreamBank::parse(&words(&[2, 65536, 1, 4, 2, 48_000, 7, 2, 0, 0, 0, 0]), 6).unwrap();
        let lang = StreamBank::parse(&words(&[1, 65536, 0, 3, 0, 32_000, 0]), 3).unwrap();
        assert_eq!(
            music.resolve(&lang, 0),
            (BankSource::Music, music.lookup(0))
        );
        assert_eq!(
            music.resolve(&lang, u32::MAX),
            (BankSource::Language, lang.lookup(0))
        );
        assert_eq!(lang.lookup(9).pitch(), 2730);
        assert_eq!(music.lookup(0).pitch(), 4096);
        assert_eq!(
            Stream {
                sample_rate: 0x80000,
                ..*music.lookup(0)
            }
            .pitch(),
            i32::MIN / 48_000
        );
        assert!(StreamBank::parse(&words(&[0, 1]), 0).is_err());
        assert!(StreamBank::parse(&words(&[u32::MAX, 1]), 3).is_err());
        assert!(StreamBank::parse(&words(&[1, 1, 0, 1, 1, 0, 0]), 1).is_err());
    }

    /// Teste opcional que usa a cópia local da edição americana.
    #[test]
    #[ignore = "requer os arquivos originais de CRASH6"]
    fn usa_disc() -> io::Result<()> {
        use std::fs;
        let root = std::path::Path::new("original/CRASH6");
        let bh = fs::read(root.join("CRASH.BH"))?;
        let len = fs::metadata(root.join("CRASH.BD"))?.len();
        let index = BatchIndex::parse(&bh, len)?;
        assert_eq!(index.entries().len(), 612);
        let mut end = 0;
        for entry in index.entries() {
            assert_eq!(u64::from(entry.data.offset), end);
            assert_eq!(index.lookup(entry.name).unwrap().data, entry.data);
            end = entry.data.end();
        }
        assert_eq!(end, len);
        let bank = |name: &str| {
            StreamBank::parse(
                &fs::read(root.join(format!("{name}.MH")))?,
                fs::metadata(root.join(format!("{name}.MB")))?.len(),
            )
        };
        let music = bank("MUSIC")?;
        let lang = bank("AMERICAN")?;
        assert_eq!((music.streams().len(), lang.streams().len()), (143, 143));
        let mut localized = 0;
        for id in 0..143 {
            let (source, stream) = music.resolve(&lang, id);
            localized += usize::from(source == BankSource::Language);
            assert!(stream.data.size > 0);
            assert!(matches!(stream.sample_rate, 32_000 | 48_000));
        }
        assert_eq!(localized, 68);
        Ok(())
    }
}
