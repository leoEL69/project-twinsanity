# Código da edição americana

## O que está no projeto

A análise usa o ELF `SLUS_209.09` retirado do disco americano fornecido. O SHA-256 é `8d114879fb704d328394771aec6276136bdb4ecf4c5f8de06139b7b42974038f`. O banco anotado do IDA para este índice é [Crash_USA_23880481f010.i64](../analysis/rc05/map/Crash_USA_23880481f010.i64). O banco foi gerado novamente e reaberto para conferir os endereços e linhas do módulo instalado. O mapa em `analysis/native-map-final` corresponde à versão de desenvolvimento anterior. O sufixo identifica o índice de arquivos e linhas.

| Parte | Trabalho realizado | Onde conferir |
|---|---|---|
| CPU principal do PS2 | 8.692 funções do IDA com pseudocódigo e função Rust. 86.480 blocos distribuídos em 72 arquivos compilados. | [Rust por endereço](../analysis/ee-rust/functions.tsv) · [Pseudocódigo](../analysis/ee-final/functions.tsv) |
| Processador de entrada e saída | 2.379 funções em 24 módulos IRX, incluindo 748 entradas de importação. | [Índice](../analysis/iop-rust/functions.tsv) · [Módulos e testes](iop-rust.md) |
| Unidade vetorial | 6.662 pares de instruções e 20 posições zeradas. Outros 14 registros são dados DMA/VIF. | [Índice](../analysis/vu-rust/pairs.tsv) · [Modelo](vu-rust.md) |
| Correspondência com a versão de PC | 7.201 ponteiros verificaram 4.205 pares de endereços. 1.944 rótulos foram gravados no banco. | [Relação verificada](../analysis/rc05/map/usa.tsv) |
| Jogo de Windows | 8.733 funções Rust geradas para o módulo do jogo. 241 chamadas externas de plataforma. O motor e os dispositivos usam C/C++. | [Vínculo do executável](../analysis/pc-link.json) · [Índice do PC](../native/build-pc/rsgen/functions.tsv) |

**São dois conjuntos de fontes.** A tradução direta segue as instruções da edição americana. Ela explicita registradores, endereços e serviços da máquina. O executável jogável parte da decompilação europeia distribuída no [TwinsanityEvolved](https://github.com/menaman123/TwinsanityEvolved/tree/fd6840f6d143b9b15036d552f26da3e767810d3f) e usa o disco americano. As contagens de funções incluem auxiliares e diferenças de compilação. Evite somar as duas medidas ou supor que cada endereço americano equivale a uma função europeia.

## Contabilidade das seções

Na CPU principal, as funções identificadas abrangem 1.907.992 de 1.939.976 bytes de `.text` (98,3513%). Há 476.994 posições de instrução e quatro constantes dentro desses intervalos. A tabela [residue.tsv](../analysis/ee-final/residue.tsv) identifica os 31.984 bytes restantes. São 5.982 palavras zeradas, 1.076 restaurações de pilha, 932 instruções isoladas, quatro palavras de epílogos RPC e dois retornos repetidos. As 2.014 palavras não nulas têm tradução separada em `fragment`. A análise não encontrou fluxo direto que as promovesse a funções do jogo. O pseudocódigo do Hex-Rays mantém trechos de assembly em 1.265 funções. O gerador Rust lê as instruções originais de forma independente.

Nos módulos IRX, as funções abrangem 395.392 de 404.792 bytes. A [revisão](iop-reviewed.md) detalha metadados, realocações e enchimento. A seção vetorial inteira soma 53.568 bytes conferidos por recomposição. A contabilidade abrange o código identificado nessas seções. Scripts, recursos, serviços externos e execução das fases têm escopo próprio.

## Comparações locais

| Ensaio | Resultado |
|---|---|
| Blocos inteiros | 20.640 casos em 6.880 blocos, 24 casos adicionais de deslocamento e 514 casos das condições de pulo e giro. |
| Desvios, instruções de atraso e memória | 119.872 casos em 61.347 blocos de 8.036 funções. A captura de registradores ocorre ao chegar à próxima instrução, antes de executá-la. 12.014 vetores excluídos por endereço, alinhamento, exceção ou acesso fora da área de teste. |
| COP1 | 49.657 comparações válidas em 13.161 blocos. As nove operações auxiliares passaram em mais 589.824 entradas comparadas com o C++ do projeto. |
| IOP | 1.000 casos em 125 funções de 22 módulos e testes específicos de importações, chamadas e atrasos. |
| Unidade vetorial | 8.241 casos, incluindo todos os pares individuais, 588 casos de desvio e 971 sequências. |

A comparação de inteiros usa Unicorn MIPS64 com entradas controladas. Ponto flutuante e vetores usam as referências locais do motor. Há sobreposição entre as baterias. Resultados em entradas sintéticas não comprovam equivalência completa ao console. `ee/us_machine.rs` delega dispositivos, interrupções, serviços do processador e transferências à interface `Devices`. A tradução americana separada não inicia o Windows nem executa a campanha sozinha.

## Reprodução

Abra o PowerShell na pasta do projeto. A primeira linha confere os arquivos existentes. As linhas seguintes regeneram a tradução, testam as bibliotecas e reabrem o índice do IDA. A montagem das bibliotecas usa as ferramentas locais descritas no projeto e os arquivos da ISO.

```powershell
python tools/us_coverage.py
python tools/check_us.py
python tools/test_ee_float.py
python tools/iop_rust.py --check
python tools/vu_rust.py --reference
python tools/annotate_ee.py --rc05 --verify
python tools/us_coverage.py
```

Se o índice mudar, crie uma cópia anotada com `python tools/annotate_ee.py --rc05`. O nome muda junto com o hash do índice. [us-coverage.json](../analysis/us-coverage.json) confere os arquivos e as linhas que apontam às funções e separa o resultado da versão para PC. Os testes de campanha estão no [relatório de validação](validacao.md).

