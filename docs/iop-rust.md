# Tradução estática dos módulos do IOP para Rust

A [biblioteca Rust](../analysis/iop-rust/lib.rs) reúne os 24 módulos IRX da edição americana de Crash Twinsanity. O [gerador](../tools/iop_rust.py) lê cada instrução do ELF local nos limites verificados na [revisão do IDA](iop-reviewed.md). Os arquivos têm uma função Rust por entrada, com os blocos identificados pelos deslocamentos do IRX. O código de cada bloco contém as operações para registradores, memória e desvios. A tradução independe do pseudocódigo do Hex-Rays.

| Medida | Quantidade |
|---|---:|
| Funções revisadas e traduzidas | 2.379 |
| Entradas de importação incluídas nesse total | 748 |
| Blocos com entrada identificada | 21.560 |
| Instruções únicas | 98.848 |
| Bytes em intervalos de função | 395.392 |
| Operações distintas | 58 |
| Registros de relocação processados | 21.370 |

A geração falha se uma instrução dentro dos intervalos verificados não tiver tradução. Cada instrução tem um comentário com o deslocamento. Os três saltos de `LOADCORE` para endereços sem cache voltam à instrução no próprio *delay slot*. Essa palavra aparece em dois blocos e conta uma vez nos totais. Os 9.400 bytes de `.text` externos aos intervalos de função permanecem na imagem do módulo como dados, tabelas e zeros.

## Como localizar a lógica

O [índice de funções](../analysis/iop-rust/functions.tsv) liga nome, deslocamento, arquivo Rust e linha ao índice anterior do Hex-Rays. Os nomes dos arquivos partem da pasta `analysis/iop-rust`. O [índice de blocos](../analysis/iop-rust/blocks.tsv) mostra os limites internos. O [inventário dos módulos](../analysis/iop-rust/modules.tsv) registra os hashes dos ELF e do Rust gerado. O [inventário de operações](../analysis/iop-rust/operations.tsv) conta as instruções únicas de cada tipo.

Para abrir a rotina de áudio em `STREAM.IRX` no deslocamento `0x27D4`, execute na raiz do projeto.

```powershell
$funcao = Import-Csv -LiteralPath '.\analysis\iop-rust\functions.tsv' -Delimiter "`t" |
    Where-Object { $_.module -eq 'stream' -and $_.address -eq '000027D4' }
Get-Content -LiteralPath (Join-Path '.\analysis\iop-rust' $funcao.file) |
    Select-Object -Skip ([int]$funcao.line - 1) -First 31
```

A função lê o índice em `0x1339C`, calcula a posição `0x15980 + índice × 632`, troca o valor 5 por 6 no byte `+0x55` quando aplicável e zera a palavra em `0x12F30`. Os endereços são relativos à base carregada.

## Interface de execução

A [máquina do IOP](../ee/iop_machine.rs) fornece registradores, HI, LO, o resultado pendente das leituras e a interface `Bus`. O chamador escolhe um módulo em `MODULES`, define a base, reserva memória e aplica `image.relocate(base, destino)` sobre a fatia que começa nessa base. A imagem inclui os dados iniciais e espaço para BSS. O host configura a pilha, o ponteiro global e os argumentos adequados ao ponto de entrada.

Uma chamada a `block(cpu, pc)` executa um bloco. O resultado `Step::Next` traz o próximo PC absoluto. O bloco captura a condição ou o destino antes de executar a instrução seguinte ao salto. As leituras de memória tornam o resultado visível após a instrução subsequente. A dupla `lwl/lwr` combina valores pendentes do mesmo registrador.

`Step::Import` identifica a biblioteca, versão, ordinal e retorno. `Step::Syscall`, `Step::Break`, `Step::Overflow` e `Step::Misaligned` expõem eventos que o host precisa tratar. Um destino sem bloco registrado resulta em `Step::External`. A seleção de blocos considera os endereços diretos, os ponteiros relocados e os três aliases verificados de `LOADCORE`. Um destino indireto calculado em execução pode exigir outra entrada. Os registradores de controle e a memória dos dispositivos são acessados pelo barramento.

## Verificação

Na raiz do projeto, `python tools/iop_rust.py` regenera os módulos a partir dos IRX e da revisão. Para compilar e testar com o Rust da edição 2024, `pyelftools` e `unicorn`, execute `python tools/iop_rust.py --check`. Para compilar só a biblioteca, use o comando abaixo.

```powershell
rustc --edition=2024 --crate-type rlib --crate-name iop_us -Ccodegen-units=16 .\analysis\iop-rust\lib.rs -o .\analysis\iop-rust\libiop_us.rlib
```

Os [oito testes](../analysis/iop-rust/tests.rs) incluem as verificações no arquivo da máquina. Passaram as 748 saídas de importação, quatro bases para a rotina de áudio, o salto para um endereço sem cache, as operações desalinhadas, os atrasos de leitura, os casos extremos de divisão e a saída de sistema. O teste diferencial executou **1.000 casos em 125 funções de 22 módulos** contra as instruções originais com Unicorn. Comparou os registradores gerais, HI e LO. A amostra seleciona funções sem acesso externo à memória, com retorno dentro do limite de instruções. Veja o [registro da execução](../analysis/iop-rust/checks.json).

## Limites

Esta biblioteca serve ao estudo da edição americana. O executável para PC não a chama. A tradução das instruções identificadas está completa dentro dos limites da revisão. Faltam um host do IOP com serviços, interrupções, DMA, temporização e integração com os dispositivos e o EE. Os testes não abrangem todas as funções ou efeitos físicos. Nomes de variáveis e tipos de alto nível do programa original continuam ausentes.
