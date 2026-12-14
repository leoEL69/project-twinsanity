//! Rotinas recuperadas de STREAM.IRX (multi_streamer 1.02).
//! Os endereços são relativos ao módulo, antes das relocações do IOP.
pub const SERVICE_ID: u32 = 0x12345;
pub const RESPONSE: u32 = 0x14a90;
pub const VOICES: usize = 48;

/// 0x0000. Separa os canais de cada bloco sem agrupar blocos distintos.
/// No original há um do-while. A API exige pelo menos um bloco completo.
pub fn split_stereo(input: &[u8], output: &mut [u8]) -> bool {
    if input.is_empty() || !input.len().is_multiple_of(1024) || output.len() < input.len() {
        return false;
    }
    for (source, target) in input
        .as_chunks::<1024>()
        .0
        .iter()
        .zip(output.as_chunks_mut::<1024>().0)
    {
        let (left, right) = target.split_at_mut(512);
        for (i, pair) in source.as_chunks::<4>().0.iter().enumerate() {
            left[i * 2..i * 2 + 2].copy_from_slice(&pair[..2]);
            right[i * 2..i * 2 + 2].copy_from_slice(&pair[2..]);
        }
    }
    true
}

/// 0x1c4. NEGU preserva o padrão de bits de INT_MIN.
pub fn abs_iop(value: i32) -> i32 {
    value.wrapping_abs()
}

/// A ordem do vetor corresponde à lista duplamente encadeada em 0x1e460.
/// O índice físico do descritor é independente da ordem dos endereços.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Block {
    pub slot: u16,
    pub address: u32,
    pub size: u32,
    pub owner: Option<i32>,
}

#[derive(Debug, Clone)]
pub struct SfxHeap {
    blocks: Vec<Block>,
    slots: Vec<u16>,
    lock: i32,
}

impl SfxHeap {
    /// 0x11aec. O limite observado é literalmente 0x1fffff.
    pub fn new(base: u32) -> Option<Self> {
        Some(Self {
            blocks: vec![Block {
                slot: 0,
                address: base,
                size: 0x1f_ffffu32.checked_sub(base)?,
                owner: None,
            }],
            slots: (1..512).rev().collect(),
            lock: 0,
        })
    }

    pub fn blocks(&self) -> &[Block] {
        &self.blocks
    }

    /// 0x11b6c. Primeiro bloco livre suficiente, resto em outro descritor.
    pub fn allocate(&mut self, size: u32, id: i32) -> Option<Block> {
        let size = size.checked_add(15)? & !15;
        let i = self
            .blocks
            .iter()
            .position(|b| b.owner.is_none() && b.size >= size)?;
        let old = self.blocks[i];
        if old.size != size {
            self.blocks.insert(
                i + 1,
                Block {
                    slot: self.slots.pop()?,
                    address: old.address + size,
                    size: old.size - size,
                    owner: None,
                },
            );
        }
        self.blocks[i].size = size;
        self.blocks[i].owner = Some(id);
        Some(self.blocks[i])
    }

    /// 0x11d10 / 0x11d68. A API exclui descritores sem dono.
    pub fn find(&self, id: i32) -> Option<Block> {
        self.blocks.iter().find(|b| b.owner == Some(id)).copied()
    }

    /// 0x12414. Um único dono por vez. Valor positivo representa o endereço.
    pub fn lock(&mut self, id: i32) -> i32 {
        let key = id.wrapping_add(1);
        if self.lock != 0 {
            return if self.lock == key { -1 } else { -2 };
        }
        let addr = self.find(id).map_or(0, |b| b.address);
        if addr != 0 {
            self.lock = key;
        }
        addr as i32
    }

    /// 0x12478.
    pub fn unlock(&mut self, id: i32) -> i32 {
        if self.lock == 0 {
            return -2;
        }
        if self.lock != id.wrapping_add(1) {
            return -1;
        }
        self.lock = 0;
        1
    }

    fn merge_right(&mut self, i: usize) {
        while self.blocks.get(i + 1).is_some_and(|b| b.owner.is_none()) {
            let other = self.blocks.remove(i + 1);
            self.slots.push(other.slot);
            self.blocks[i].size += other.size;
        }
    }

    /// 0x124ac / 0x11db8. Coalesce à esquerda e à direita.
    pub fn release(&mut self, id: i32) -> i32 {
        let Some(mut i) = self.blocks.iter().position(|b| b.owner == Some(id)) else {
            return -1;
        };
        if self.lock == id.wrapping_add(1) {
            return -2;
        }
        self.blocks[i].owner = None;
        while i > 0 && self.blocks[i - 1].owner.is_none() {
            i -= 1;
        }
        self.merge_right(i);
        0
    }

    /// 0x12014. Move, no máximo, um bloco por chamada. O chamador fornece
    /// a tabela de vozes em uso e executa a cópia indicada pelo retorno.
    pub fn compact_one(&mut self, active: &[i32]) -> Option<Relocation> {
        if self.lock != 0 {
            return None;
        }
        let i = self.blocks.windows(2).position(|pair| {
            pair[0].owner.is_none() && pair[1].owner.is_some_and(|id| !active.contains(&id))
        })?;
        let free = self.blocks[i];
        let used = self.blocks[i + 1];
        self.blocks.swap(i, i + 1);
        self.blocks[i].address = free.address;
        self.blocks[i + 1].address = free.address + used.size;
        self.merge_right(i + 1);
        Some(Relocation {
            id: used.owner?,
            from: used.address,
            to: free.address,
            bytes: used.size,
        })
    }

    /// 0x126b4. Cabeçalho e pares (base, tamanho) dos blocos livres.
    pub fn write_report(&self, response: &mut [u32; 512], start: usize, failed: bool) {
        if start >= 512 {
            return;
        }
        let mut cursor = start + 4;
        let mut stats = [0u32; 4];
        for b in &self.blocks {
            let free = usize::from(b.owner.is_none());
            stats[free] += b.size;
            stats[free + 2] += 1;
            if free == 1 && cursor < 510 {
                response[cursor..cursor + 2].copy_from_slice(&[b.address, b.size]);
                cursor += 2;
            }
        }
        if cursor < 508 {
            if failed {
                stats[3] = (-2i32) as u32;
            }
            response[start..start + 4].copy_from_slice(&stats);
        }
    }
}

#[derive(Debug, Copy, Clone, PartialEq, Eq)]
pub struct Relocation {
    pub id: i32,
    pub from: u32,
    pub to: u32,
    pub bytes: u32,
}

impl Relocation {
    /// 0x11f24. Cada trecho passa por um buffer temporário de 4096 bytes.
    pub fn chunks(self) -> impl Iterator<Item = (u32, u32, u32)> {
        (0..self.bytes)
            .step_by(4096)
            .map(move |n| (self.from + n, self.to + n, (self.bytes - n).min(4096)))
    }
}

/// Ponto de integração das rotinas de dispositivo ainda não traduzidas.
/// Os valores escalares seguem a ordem da ABI MIPS. A cauda substitui
/// o ponteiro temporário para os parâmetros restantes do pacote, quando há um.
pub trait Device {
    fn call(&mut self, target: u32, args: &[u32], tail: Option<&[u16]>) -> u32;
}

#[derive(Debug, Copy, Clone, PartialEq, Eq)]
pub enum RpcError {
    Truncated,
    InvalidLength,
    MissingArgument(u16),
    InvalidVoice,
    InvalidBase,
}

#[derive(Debug, Clone, Copy, Default)]
pub struct Voice {
    pub active: bool,
    pub effect: i16,
    pub value: u32,
}

#[derive(Debug)]
pub struct Streamer {
    pub voices: [Voice; VOICES],
    pub key_on: [u32; 2],
    pub stream_count: u16,
    pub current: Option<u16>,
    pub current_flags: (u8, u8),
    pub restrict_change: bool,
    pub mode: u32,
    pub next: u16,
    pub next_arg: u16,
    pub globals: [u32; 4],
    pub pending: [Option<u32>; 2],
    pub heap: Option<SfxHeap>,
    pub samples: Vec<(i32, u32)>,
    pub pending_id: i32,
    pub pending_size: u32,
    pub last_address: u32,
    pub failed: bool,
    pub transfer_busy: bool,
    pub semaphore: u32,
    pub task: Option<[u32; 3]>,
    pub thread: u32,
    pub core_busy: [bool; 2],
    pub core_limits: [u32; 2],
    pub core_masks: [u32; 2],
    pub voice_param: [u16; VOICES],
}

impl Default for Streamer {
    fn default() -> Self {
        Self {
            voices: [Voice::default(); VOICES],
            key_on: [0; 2],
            stream_count: 0,
            current: None,
            current_flags: (0, 0),
            restrict_change: false,
            mode: 0,
            next: u16::MAX,
            next_arg: 0,
            globals: [0, 0, 0, 3],
            pending: [None; 2],
            heap: None,
            samples: Vec::new(),
            pending_id: 0,
            pending_size: 0,
            last_address: 0x5010,
            failed: false,
            transfer_busy: false,
            semaphore: 0,
            task: None,
            thread: 0,
            core_busy: [false; 2],
            core_limits: [0x1fffff, 0x1dffff],
            core_masks: [0xffffff; 2],
            voice_param: [0; VOICES],
        }
    }
}

impl Streamer {
    /// 0x64cc / 0x8d28. Cada palavra de 16 bits é little-endian no pacote.
    pub fn rpc(
        &mut self,
        function: u32,
        packet: &[u16],
        device: &mut impl Device,
    ) -> Result<u32, RpcError> {
        if function != 0 {
            return Ok(RESPONSE);
        }
        let count = *packet.get(1).ok_or(RpcError::Truncated)? as i16;
        let mut rest = &packet[2..];
        for _ in 0..count {
            let [opcode, len, params @ ..] = rest else {
                return Err(RpcError::Truncated);
            };
            let len = usize::from(*len);
            if len > 256 {
                return Err(RpcError::InvalidLength);
            }
            let (words, remaining) = params.split_at_checked(len).ok_or(RpcError::Truncated)?;
            self.command(*opcode, words, device)?;
            rest = remaining;
        }
        for (core, mask) in self.key_on.iter_mut().enumerate() {
            if *mask != 0 {
                device.call(0x12aa4, &[0x1500 | core as u32, *mask], None);
                *mask = 0;
                device.call(0x129d8, &[40], None);
            }
        }
        device.call(0x12a14, &[self.semaphore], None);
        Ok(RESPONSE)
    }

    /// 0x12570, 0x6fa0. A seleção da amostra depende da tabela carregada.
    fn reserve(&mut self, base: u32, device: &mut impl Device) -> Result<(), RpcError> {
        if self.heap.is_none() {
            self.heap = Some(SfxHeap::new(base).ok_or(RpcError::InvalidBase)?);
            self.last_address = base;
        }
        let Some(record) = self.samples.iter_mut().find(|r| r.0 == self.pending_id) else {
            return Ok(());
        };
        let heap = self.heap.as_mut().ok_or(RpcError::InvalidBase)?;
        if let Some(b) = heap.allocate(self.pending_size, self.pending_id) {
            record.1 = b.address;
            heap.lock(self.pending_id);
            self.last_address = b.address;
        } else {
            self.failed = true;
            device.call(0x12920, &[0x12de8], None);
        }
        Ok(())
    }

    fn compact(&mut self, device: &mut impl Device) {
        if self.transfer_busy || self.pending_id != -1 {
            return;
        }
        let Some(heap) = self.heap.as_mut() else {
            return;
        };
        let active: Vec<i32> = self
            .voices
            .iter()
            .filter(|v| v.active)
            .map(|v| i32::from(v.effect))
            .collect();
        if let Some(movement) = heap.compact_one(&active) {
            for (from, to, len) in movement.chunks() {
                device.call(0x11a6c, &[0x1d460, from, len], None);
                device.call(0xd694, &[0x1d460, to, len], None);
            }
            if let Some(record) = self.samples.iter_mut().find(|r| r.0 == movement.id) {
                record.1 = movement.to;
            }
        }
    }

    /// 0x12504 e tabela em 0x12bfc. As chamadas indiretas ao dispositivo
    /// ficam explícitas para permitir testes sem uma SPU2.
    pub fn command(
        &mut self,
        opcode: u16,
        words: &[u16],
        device: &mut impl Device,
    ) -> Result<(), RpcError> {
        let word = |i: usize| {
            words
                .get(i)
                .copied()
                .map(u32::from)
                .ok_or(RpcError::MissingArgument(opcode))
        };
        let pair = |i: usize| -> Result<u32, RpcError> { Ok((word(i)? << 16) | word(i + 1)?) };
        macro_rules! call {
            ($addr:expr $(, $arg:expr)*) => {{ device.call($addr,&[$($arg),*],None); }};
        }
        macro_rules! tail {
            ($addr:expr,$index:expr $(, $arg:expr)*) => {{
                let data=words.get($index..).ok_or(RpcError::MissingArgument(opcode))?;
                device.call($addr,&[$($arg),*],Some(data));
            }};
        }
        match opcode {
            0 => call!(
                0x7068,
                pair(0)?,
                word(2)?,
                word(3)?,
                word(4)?,
                word(5)?,
                word(6)?,
                0
            ),
            1 => {
                let args = [
                    word(2)?,
                    word(3)?,
                    word(4)?,
                    pair(0)?,
                    word(5)?,
                    word(6)?,
                    word(7)?,
                ];
                call!(0xe5d0);
                device.call(0x888, &args, None);
                call!(0xe5e4);
            }
            2 => call!(0x72c0, word(0)?, word(1)?, word(2)?, 0),
            3 => call!(0x73f0, word(0)?, word(1)?),
            4 => {
                let index = word(0)? as usize;
                let voice = self.voices.get_mut(index).ok_or(RpcError::InvalidVoice)?;
                let core = index / 24;
                let channel = index % 24;
                let bit = 1u32 << channel;
                self.key_on[core] &= !bit;
                call!(0x12aa4, 0x1600 | core as u32, bit);
                call!(0x129d8, 40);
                if device.call(
                    0x12a9c,
                    &[0x500 | (channel as u32) << 1 | core as u32],
                    None,
                ) == 0
                {
                    voice.active = false;
                    voice.value = 0;
                }
            }
            5 => call!(0xc8f0, word(0)?, 0),
            7 => call!(0x645c, 0),
            9 => {
                let id = word(0)? as u16;
                let blocked = self.restrict_change
                    && (id == u16::MAX
                        || (Some(id) == self.current && self.current_flags == (1, 0)));
                if !blocked && self.mode != 2 {
                    self.next = id;
                    if id != u16::MAX {
                        self.next_arg = word(1)? as u16;
                        self.mode = 2;
                    }
                }
                call!(0x6568);
            }
            10 => call!(0x7460),
            11 => call!(0x7d7c),
            12 => call!(0x29c, word(0)?, word(1)?, word(2)?, word(3)?),
            13 => call!(0x618c, word(0)?, pair(1)?, pair(3)?),
            14 => self.reserve(pair(0)?, device)?,
            15 => call!(0x8c14, word(0)?),
            16 => {
                let n = word(0)?;
                if n < 48 {
                    self.stream_count = n as u16;
                }
            }
            17 => self.task = Some([word(0)?, word(1)?, word(2)?]),
            18 => self.task = None,
            19 if word(1)? != 0 => call!(
                0xa414,
                word(0)?,
                word(1)?,
                word(2)?,
                word(3)?,
                word(4)?,
                word(5)?
            ),
            19 | 20 => call!(0xa5b8, word(0)?),
            21 => call!(0xa614, word(0)?, word(1)?, word(2)?),
            22 => call!(0xa864, word(0)?),
            23 => call!(0xa920, word(0)?),
            24 => call!(0xa660, word(0)?),
            25 => call!(0xa760, word(0)?),
            27 => tail!(0xa9e0, 2, word(0)?, word(1)?),
            28 => call!(0xab98, pair(0)?, pair(2)?),
            29 => tail!(0xac40, 1, word(0)?),
            30 => call!(0xaecc, pair(0)?, pair(2)?, pair(4)?, word(6)?, pair(7)?),
            31 => tail!(0xb114, 4, pair(0)?, pair(2)?),
            32 => call!(0xafb4, pair(0)?),
            33 => call!(0xb1a8),
            34 => tail!(0xada4, 2, pair(0)?),
            35 => call!(0xb2a4, word(0)?),
            36 => call!(0xb378),
            37 => call!(0xb3e4, word(0)?),
            38 => call!(0xb474),
            39 => call!(0xb4d8),
            40 => call!(0xb524, pair(0)?),
            41 => {
                let bytes = pair(4)?;
                self.pending_size = bytes;
                call!(0xb648, pair(0)?, pair(2)?, bytes);
            }
            42 => call!(0xb6d0, word(0)?),
            43 => call!(0xd320, word(0)?, word(1)?, pair(2)?),
            44 => call!(
                0xb904,
                word(0)?,
                word(1)?,
                word(2)?,
                word(3)?,
                word(4)?,
                pair(5)?
            ),
            45 => call!(0xabfc),
            46 => call!(0xcc68, word(0)?),
            47 => call!(0xcbcc, word(0)?),
            48 => call!(0xd270, word(0)?, word(1)?),
            49 | 50 => self.pending[usize::from(opcode - 49)] = Some(pair(0)?),
            51 => call!(0xd5e8, word(0)?, pair(1)?),
            52 => call!(0xd694, pair(0)?, pair(2)?, pair(4)?),
            53 => call!(0x41a0),
            54 => call!(0xd780),
            55 => call!(0x4224),
            56 => call!(0xd7c8),
            57 => call!(
                0x7068,
                pair(0)?,
                word(2)?,
                word(3)?,
                word(4)?,
                word(5)?,
                word(6)?,
                word(7)?
            ),
            58 => call!(0x12b60, 0),
            59 | 60 => {
                call!(0x12ae4, 1, 1);
                if opcode == 59 {
                    call!(0x12b04, 1, 0, 0);
                } else {
                    call!(0x12b04, 1, 0x13a8, 0x12f20);
                }
            }
            61 => {} // 0x64c4 retorna sem efeitos.
            62 => self.globals[0] = word(0)?,
            63 => call!(0x726c, word(0)?),
            64 => call!(0x9bcc, word(0)?, word(1)?, word(2)?, word(3)?),
            65 => {
                let state = word(0)?;
                if state < 2 {
                    call!(0x12ac4, 10, state);
                }
            }
            66 => call!(0x6ff0, word(0)?, pair(1)?),
            67 => call!(0x1104, word(0)?, pair(1)?, word(3)?),
            68 => call!(0xd808, word(0)?, word(1)?),
            69 => call!(0xd940, word(0)?, word(1)?, word(2)?),
            70 => call!(0xdb20, word(0)?, word(1)?),
            71 => call!(0x6374, word(0)?, pair(1)?),
            72 => call!(0xd8ec, word(0)?, word(1)?),
            73 => self.globals[1] = pair(0)?,
            74 => call!(0x1258, word(0)?, pair(1)?),
            75 => call!(0xdc40),
            76 => call!(0xdcd8),
            77 => call!(0xda68, pair(0)?, word(2)?),
            78 => call!(0xd880, word(0)?),
            79 => call!(0xdbbc),
            80 => self.globals[2] = word(0)?,
            81 => call!(0xe4f8, word(0)?, word(1)?),
            82 => call!(0x627c, word(0)?, pair(1)?),
            83 => call!(0xe7f8, word(0)?),
            84 => call!(0xe8b4, word(0)?),
            85 => call!(0xe5f4, word(0)?),
            86 => call!(0xe6f4, word(0)?),
            87 => call!(0xe974),
            88 => call!(0xe9a4),
            89 => call!(0xdd38),
            90 => call!(0xdd98),
            // 0x108bc..0x10a58. O validador retém apenas oito bits.
            91..=94 => {
                let reg = word(0)?;
                let (lo, hi, shift, target) = match opcode {
                    91 => (0x13, 0x1b, 8, 0x12aa4),
                    92 => (0, 0x12, 8, 0x12a94),
                    93 => (0x1c, 0x22, 8, 0x12ab4),
                    _ => (0, 10, 1, 0x12ac4),
                };
                let value = if opcode == 91 || opcode == 93 {
                    pair(1)?
                } else {
                    word(1)?
                };
                if (lo..=hi).contains(&((reg >> shift) & 255)) {
                    call!(target, reg, value);
                }
            }
            95 => call!(
                0x12adc,
                word(0)? as i16 as i32 as u32,
                word(1)?,
                pair(2)?,
                pair(4)?,
                pair(6)?
            ),
            96 => call!(0x10b7c, word(0)?, word(1)?, word(2)?),
            97 => {
                // 0x11030. A ordem das escritas intercala os dois núcleos.
                let value = word(0)?;
                let masks = [pair(1)?, pair(3)?];
                for channel in 0..24 {
                    for (core, mask) in masks.iter().enumerate() {
                        if mask & (1 << channel) != 0 {
                            self.voice_param[core * 24 + channel] = value as u16;
                            call!(0x12a94, 0x200 | (channel as u32) << 1 | core as u32, value);
                        }
                    }
                }
            }
            98 => {
                let value = word(0)?;
                if self.thread != 0 {
                    call!(0x129b8, self.thread, value);
                }
            }
            99 => call!(0x11174, word(0)?, pair(1)?),
            100 => call!(0x11244, word(0)?, word(1)?),
            101 => call!(0x79c8, word(0)?, word(1)?),
            102 => call!(0x84c4, word(0)?, word(1)?),
            103 => {
                let limits = [pair(0)?, pair(2)?];
                for (id, &busy) in self.core_busy.iter().enumerate() {
                    if busy {
                        call!(0xa5b8, id as u32);
                    }
                }
                self.core_limits = limits;
            }
            104 => call!(0x11604, pair(0)?),
            105 => call!(0x1170c, pair(0)?),
            106 => call!(0x11784, pair(0)?, word(2)?, pair(3)?),
            108 => call!(0x478),
            114 => self.core_masks = [pair(0)?, pair(2)?],
            115 => call!(0x60f0, word(0)?, pair(1)?, pair(3)?, pair(5)?, pair(7)?),
            0x101 => self.globals[3] = word(0)?,
            0x103 => {
                let id = word(0)? as i32;
                if let Some(heap) = self.heap.as_mut() {
                    heap.unlock(id);
                }
                self.pending_id = -1;
            }
            0x104 => self.compact(device),
            // Nove lacunas da tabela, 0x105 (0x127d8) e códigos desconhecidos.
            _ => {}
        }
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[derive(Default)]
    struct Recorder(Vec<(u32, Vec<u32>)>);
    impl Device for Recorder {
        fn call(&mut self, addr: u32, args: &[u32], _: Option<&[u16]>) -> u32 {
            self.0.push((addr, args.to_vec()));
            0
        }
    }

    #[test]
    fn stereo_and_sign() {
        let data: Vec<_> = (0..2048).map(|i| (i / 4 + i / 1024) as u8).collect();
        let mut out = vec![0; data.len()];
        assert!(!split_stereo(&data[..1023], &mut out));
        assert!(!split_stereo(&data, &mut out[..1024]));
        assert!(split_stereo(&data, &mut out));
        assert_eq!(&out[1024..1028], &[1, 1, 2, 2]);
        assert_eq!(abs_iop(i32::MIN), i32::MIN);
        assert_eq!(abs_iop(-987), 987);
    }

    #[test]
    fn rpc_header_and_arguments() {
        let mut state = Streamer::default();
        let mut log = Recorder::default();
        assert_eq!(state.rpc(1, &[], &mut log), Ok(RESPONSE));
        assert!(log.0.is_empty());
        state
            .rpc(
                0,
                &[0, 2, 115, 9, 8, 1, 2, 3, 4, 5, 6, 7, 8, 19, 2, 42, 0],
                &mut log,
            )
            .unwrap();
        assert_eq!(
            log.0,
            [
                (0x60f0, vec![8, 0x10002, 0x30004, 0x50006, 0x70008]),
                (0xa5b8, vec![42]),
                (0x12a14, vec![0])
            ]
        );
        assert_eq!(
            state.rpc(0, &[0, 1, 0, 257], &mut log),
            Err(RpcError::InvalidLength)
        );
        assert_eq!(
            state.rpc(0, &[0, 1, 0, 1], &mut log),
            Err(RpcError::Truncated)
        );
        assert_eq!(
            state.rpc(0, &[0, 1, 0, 0], &mut log),
            Err(RpcError::MissingArgument(0))
        );
    }

    #[test]
    fn key_off_then_flush() {
        let mut state = Streamer {
            key_on: [0, 7],
            ..Default::default()
        };
        state.voices[25].active = true;
        let mut log = Recorder::default();
        state.rpc(0, &[0, 1, 4, 1, 25], &mut log).unwrap();
        assert_eq!(state.key_on, [0, 0]);
        assert!(!state.voices[25].active);
        assert_eq!(log.0[0], (0x12aa4, vec![0x1601, 2]));
        assert_eq!(log.0[3], (0x12aa4, vec![0x1501, 5]));
        assert_eq!(
            state.command(4, &[48], &mut log),
            Err(RpcError::InvalidVoice)
        );
    }

    #[test]
    fn allocation_and_compaction() {
        let mut heap = SfxHeap::new(0x5010).unwrap();
        let first = heap.allocate(17, 1).unwrap();
        let second = heap.allocate(4100, 2).unwrap();
        assert_eq!(first.size, 32);
        assert_eq!(second.address, 0x5030);
        assert_eq!(heap.lock(1), first.address as i32);
        assert_eq!(heap.lock(1), -1);
        assert_eq!(heap.lock(2), -2);
        assert_eq!(heap.release(1), -2);
        assert_eq!(heap.unlock(1), 1);
        assert_eq!(heap.release(1), 0);
        assert_eq!(heap.compact_one(&[2]), None);
        let op = heap.compact_one(&[]).unwrap();
        assert_eq!(
            op.chunks().collect::<Vec<_>>(),
            [(0x5030, 0x5010, 4096), (0x6030, 0x6010, 16)]
        );
        assert_eq!(heap.release(2), 0);
        assert_eq!(heap.blocks().len(), 1);
        let mut reply = [0; 512];
        heap.write_report(&mut reply, 0, false);
        let total = 0x1fffff - 0x5010;
        assert_eq!(&reply[..6], &[0, total, 0, 1, 0x5010, total]);
    }

    #[test]
    fn capacity_exhaustion_keeps_the_list_intact() {
        let mut heap = SfxHeap::new(0x5010).unwrap();
        for i in 0..511 {
            assert!(heap.allocate(16, i).is_some());
        }
        assert!(heap.allocate(16, 511).is_none());
        assert_eq!(heap.blocks().len(), 512);
        for i in 0..511 {
            assert_eq!(heap.release(i), 0);
        }
        assert_eq!(heap.blocks().len(), 1);
    }

    #[test]
    fn sample_lifecycle() {
        let mut state = Streamer {
            pending_id: 9,
            pending_size: 127,
            samples: vec![(9, 0)],
            ..Default::default()
        };
        let mut log = Recorder::default();
        state.command(14, &[0, 0x5010], &mut log).unwrap();
        assert_eq!(state.samples[0].1, 0x5010);
        state.command(0x103, &[9], &mut log).unwrap();
        assert_eq!(state.heap.as_mut().unwrap().release(9), 0);
    }
}
