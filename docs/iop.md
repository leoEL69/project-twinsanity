# Áudio e módulos do IOP

A edição USA usa o serviço SIF `0x12345`. O executável principal compõe o identificador em `0x1e1328` e `0x1e1334`, antes da chamada em `0x1e1338`. Em `STREAM.IRX`, a rotina `0x64f4` registra o mesmo serviço com callback em `0x64cc`. Os endereços do módulo são relativos à base virtual do ELF antes da relocação. Os nomes em Rust descrevem a função inferida.

## O que já funciona

A partir da pasta do projeto, execute `cargo run --example iop` para simular o envio de um pacote e ver os destinos das chamadas. O dispositivo de teste retorna zero. A simulação não produz áudio. O exemplo aceita uma sequência de palavras de 16 bits, como em `cargo run --example iop -- 0 2 16 1 8 4 1 25`. Esse pacote define o limite de streams como 8 e solicita o desligamento da voz 25.

| Região do módulo | Implementação em Rust |
|---|---|
| `0x0000` e chamada em `0xe0cc` | `split_stereo` separa 256 pares de amostras de 16 bits em duas metades de 512 bytes por bloco. |
| `0x01c4` | `abs_iop` preserva o resultado de NEGU para o menor inteiro de 32 bits. |
| `0x64cc`, `0x8d28`, `0x12504` | `Streamer::rpc` e `command` leem o pacote, tratam comandos especiais, reproduzem as 116 posições da tabela em `0x12bfc` e enviam máscaras por núcleo. |
| `0x108bc–0x10a58`, `0x11030` | Filtragem de registradores e atualização de parâmetros de até 48 vozes, alternando dois núcleos. |
| `0x11aec–0x11f20`, `0x12414–0x12500` | `SfxHeap` aloca por primeira região livre, alinha tamanhos a 16 bytes, protege um único dono por vez, libera e reúne regiões adjacentes. |
| `0x11f24`, `0x11fb8`, `0x12014` | Compactação de um bloco por vez. As vozes ocupadas impedem a movimentação de sua amostra. As cópias são emitidas em trechos de até 4096 bytes. |
| `0x126b4` | `write_report` resume a ocupação e grava os pares de endereço e tamanho dos blocos livres. |

A função RPC 0 ignora a primeira palavra do pacote e lê a contagem assinada na segunda. Em seguida, cada comando informa código, quantidade de argumentos e argumentos. O transporte usa palavras little-endian. Para reconstruir um valor de 32 bits, o primeiro argumento fornece os 16 bits superiores. A função retorna o endereço relativo `0x14a90`. A memória de resposta completa ainda não foi implementada.

A interface `Device` representa as chamadas ainda sem implementação nativa, com endereço de destino, argumentos e, em quatro casos, a parte restante do pacote. O exemplo omite o agendamento de threads, a sincronização real do IOP e as transferências físicas da SPU2. O alocador usa uma lista em Rust que conserva os índices dos descritores. A API limita a entrada a pacotes válidos, vozes de 0 a 47, buffers completos, identificadores de amostra válidos e tamanhos representáveis. Rejeita condições de leitura fora do buffer ou esgotamento dos 512 descritores. A carga das tabelas de amostras e a atualização do estado por rotinas externas permanecem pendentes.

## Verificação local

- `cargo test iop::` executa seis testes de unidade.
- `python tools/iop_verify.py` exige Unicorn e rustc. O programa confere o SHA-256 de `STREAM.IRX`, compila a implementação Rust e compara resultados com o MIPS original em uma máquina virtual. Passaram 573 casos, com 244 pacotes RPC, 69 inteiros, 4 buffers estéreo e 256 passos do alocador. Nos pacotes, foram confrontados os destinos, os argumentos fornecidos, as posições dos ponteiros no buffer e uma seleção de variáveis globais. As rotinas externas foram substituídas por retornos zero. Na compactação, a cópia física foi omitida e a lista de blocos e o relatório foram comparados após cada passo.
- `python tools/iop_inventory.py` exige pyelftools. O programa separa os 16 ELF contidos em `IOPRP300.IMG` e cataloga também os oito IRX isolados de `CRASH6/SYS`. Os binários separados ficam em `analysis/iop/rom`.

Em `analysis/iop`, `romdir.tsv` lista os deslocamentos e hashes do pacote e `modules.tsv` registra os nomes internos e os tamanhos das seções. Os arquivos `exports.tsv` e `imports.tsv` contêm 807 exportações e 748 importações, das quais 641 têm ao menos um candidato pelo nome da biblioteca e pelo ordinal. A seleção final depende do ambiente e da ordem de carga. Quando há mais de um candidato, a tabela os separa com `|`. As relocações R_MIPS_32 permitem distinguir uma exportação no endereço zero do fim da lista.

