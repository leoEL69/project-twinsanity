# Testes de ponto flutuante do EE

[tools/test_ee_float.py](../tools/test_ee_float.py) seleciona os blocos com instruções COP1 do ELF americano e compara o Rust de `analysis/ee-rust/checks.dll` com um executor de teste escrito separadamente em C++. O executor lê as palavras originais da seção `.text`. A comparação inclui o próximo endereço, 32 registradores inteiros nos 64 bits inferiores, os 32 registradores COP1 pelos bits e a memória de escrita. A condição de comparação só é observável quando influencia o fluxo. O estado inicial por bloco segue a interface de testes da DLL.

## Resultados

| Entrada | Casos executados | Divergências anteriores | Divergências com [ee/fpu.rs](../ee/fpu.rs) |
|---|---:|---:|---:|
| Valores exatos e memória com ponteiros | 13.161 | 604 | 0 |
| Valores de −100 a 100 | 12.165 | 2.287 | 0 |
| Valores de −0,01 a 0,01 | 12.166 | 2.267 | 0 |
| Zeros com sinal, extremos e padrões especiais | 12.165 | 1.882 | 0 |
| **Total** | **49.657** | **7.040** | **0** |

O conjunto cobriu 13.161 dos 13.355 blocos candidatos. A referência executou 76.167 dos 78.373 endereços candidatos COP1, incluindo 22.671 LWC1 e 18.050 SWC1. A contagem desconta posições de atraso anuladas. A medição inicial em `baseline` contabilizava todos os endereços dos blocos selecionados. As exclusões de tentativas individuais incluem 3.102 acessos fora dos 4 MiB de teste, 657 blocos com operações fora do executor de teste e 4 acessos desalinhados.

As regras vêm do motor local em `native/engine/engine/ee/cpu/ps2_float.h`, `ps2_float.inl` e `native/engine/tests/ee/test_float_rounding.cpp`. Soma, subtração, multiplicação e conversão inteira para float truncam em direção a zero. Divisão e raízes usam arredondamento ao mais próximo em precisão simples. O modelo limita o expoente 255 nas operações aritméticas afetadas. Os testes independentes dos nove auxiliares usaram 65.536 pares de bits por operação, com 589.824 resultados idênticos ao C++ compilado em `/fp:strict`.

O campo `native` em [checks.json](../analysis/ee-rust/float-checks/checks.json) é a referência de aceitação. O campo `ieee` é um controle com o arredondamento comum do PC e sem os ajustes do motor. As 7.039 divergências desse controle após a mudança mostram a diferença de políticas. [differences.tsv](../analysis/ee-rust/float-checks/differences.tsv) registra os valores por estado divergente, inclusive múltiplas linhas de um mesmo caso. A [medição anterior](../analysis/ee-rust/float-checks/baseline/checks.json) conserva a identificação da DLL daquela versão.

## Reprodução e limites

Execute `python tools/test_ee_float.py` no Windows após gerar `analysis/ee-rust/checks.dll` correspondente à tabela atual de blocos. O teste usa o MSVC 2022 Community ou a variável `VCVARS64` com o caminho de `vcvars64.bat`, Rust e as dependências Python do gerador EE. A DLL é copiada para um diretório temporário. O comando só compila os auxiliares e a referência de teste.

A equivalência medida é com um modelo de software do motor local. Não há medição no console. O teste não verifica registradores de exceção, precisão interna do silício, estado COP1 persistente entre blocos ou campanhas jogadas. A execução de PC usa seu próprio caminho de recompilação.
