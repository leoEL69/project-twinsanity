# Microprogramas vetoriais

## O que foi recuperado

A seção `.vutext` de `SLUS_209.09` ocupa 53.568 bytes entre `0x002d9a10` e `0x002e6b50`, com fim exclusivo. A ferramenta Rust separou os programas dos registros de transferência e identificou as duas operações de cada par não nulo. Um segundo programa, em Python, remontou os mnemônicos e operandos e reproduziu os bytes da seção original. Essa verificação cobre a representação das palavras. A equivalência do comportamento em execução continua aberta.

| Conteúdo | Unidades de 8 bytes | Bytes |
|---|---:|---:|
| Pares não nulos, todos com decodificação | 6.662 | 53.296 |
| Pares inteiramente zerados dentro dos programas | 20 | 160 |
| Registros de controle DMA e VIF | 14 | 112 |
| Total | 6.696 | 53.568 |

Os registros `ZERO` preservam posições zeradas sem atribuir função a elas. Há 224 desvios relativos, 86 operações XGKICK, 178 imediatos LOI e 42 marcas E. Os mnemônicos seguem o [manual de instruções VU](https://www.ps2dev.com/files/vu-instruction-manual.pdf), com verificação das famílias de opcodes pelas [tabelas do PCSX2](https://github.com/PCSX2/pcsx2/blob/master/pcsx2/VUops.cpp). As vias superior e inferior representam operações paralelas. A marca I destina a palavra inferior a uma constante. E encerra a execução após o próximo par, conforme a [descrição do pipeline no ps2tek](https://psi-rockin.github.io/ps2tek/index.html).

## De onde vêm os limites

**35 regiões iniciais.** Em `.vudata`, um inteiro de 16 bits a cada quatro bytes informa o tamanho em pares. A soma dá 5.668 pares e termina exatamente no primeiro pacote DMA. A rotina `0x001cc580` cadastra várias regiões. Em `0x001d9ff0`, o registro usa passo de 76 bytes, arredonda o tamanho para um número par de posições e guarda a base e a posição de carga. O mesmo arredondamento aparece em `0x001da4f8`. O pseudocódigo confirma a associação de ponteiro e tamanho para 33 das 35 regiões. Os limites de `raw_17` e `raw_18` continuam inferidos pela tabela. A coluna `hint` preserva o segundo inteiro quando existe, sem presumir seu significado.

**Cinco transferências em três cadeias.** Em `0x002b17f0`, o EE guarda os endereços `0x002e4b30`, `0x002e5850` e `0x002e5d90`. Os comandos VIF MPG e a tabela `.DVP.ovlytab` concordam quanto ao endereço de origem, tamanho e destino. O campo de contagem zero corresponde a 256 pares, conforme o [formato VIF MPG](https://psi-rockin.github.io/ps2tek/index.html). As cinco seções `.DVP.overlay.*` são inteiramente zeradas. Os dados reais estão em `.vutext`.

| Cadeia DMA | Regiões | Posições de destino | Pares |
|---|---|---|---:|
| `002E4B30` | `mpg_00` e `mpg_01` | 0 e 256 | 415 |
| `002E5850` | `mpg_02` | 0 | 164 |
| `002E5D90` | `mpg_03` e `mpg_04` | 0 e 256 | 435 |

As 40 regiões físicas podem conter múltiplas entradas, trechos compartilhados ou extensões. O número de regiões não determina quantas rotinas independentes existem. Para `raw_*`, a coluna `slot` usa uma origem local zero. Para `mpg_*`, ela usa a posição de carga especificada no comando. O campo `relative_target_slot` soma o deslocamento assinado à posição seguinte. Saltos indiretos e posições de carga variáveis dependem do estado em execução.

## Primeiro caminho de geometria em Rust

A função `build_raw00` reconstrói o fluxo que começa em `0x002d9a10`. A entrada é uma memória VU de 1.024 vetores de quatro palavras, junto com TOP e vi14. O chamador recebe quatro pacotes via callback. O primeiro vetor de cada pacote é o cabeçalho. Seguem oito grupos de quatro vértices, com três vetores por vértice. O pacote soma 97 vetores.

- Os pares 0 a 5 carregam quatro colunas e um cabeçalho das posições 79 a 83.
- Os pares 6 a 19 selecionam a saída e consultam a marca da entrada em TOP + 32.
- Os pares 20 a 67 convertem deslocamentos com 12 bits fracionários, calculam quatro posições, aplicam a matriz e dividem por W. O índice de coordenadas de textura usa os seis bits baixos da quarta palavra do centro.
- Os pares 68 a 71 sobrescrevem apenas as posições de um grupo marcado com `[0, 0, 0, 0x8000]`.
- Os pares 72 a 89 avançam os índices, emitem XGKICK e encerram ou reiniciam o fluxo.

O teste usa uma matriz identidade, deslocamentos conhecidos e uma entrada marcada. A versão nativa usa `f32` e presume entradas usuais com W finito e diferente de zero. Permanecem sem validação os casos extremos de conversão, o arredondamento do hardware, as latências e a ligação ao GIF e ao GS. Os outros microprogramas estão em formato de listagem.

## Reprodução

Na raiz do projeto, execute em ordem

```powershell
cargo test vu::
cargo run --example vu
python tools/verify_vu.py
```

O último comando requer pyelftools, a exportação local do IDA e o executável original. O verificador recodifica as instruções observadas a partir do texto das duas vias, compara cada palavra e verifica a cobertura sem sobreposição. Para os 14 registros de controle são usadas diretamente as palavras brutas.

- [Regiões, tamanhos e contagens](../analysis/vu/programs.tsv)
- [Pares de instruções, operandos e desvios](../analysis/vu/pairs.tsv)
- [Registros DMA e VIF](../analysis/vu/framing.tsv)
- [Referências correspondentes no EE](../analysis/vu/xrefs.tsv)
- [Código Rust](../src/vu.rs)

