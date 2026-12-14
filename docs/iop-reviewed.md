# Revisão dos 24 módulos do IOP

O [índice de funções](../analysis/iop-reviewed/functions.tsv) cobre os oito IRX do disco e os dezesseis do `IOPRP300.IMG`. Os 2.379 intervalos de função têm pseudocódigo do Hex-Rays. Esse total inclui 748 entradas de importação, cada uma com o par de instruções `jr $ra` e `addiu $zero,$zero,ordinal`. O corpo de uma função importada pertence à biblioteca que a fornece. Veja as [ligações por biblioteca e ordinal](../analysis/iop/imports.tsv).

| Medida | Primeira análise | Revisão |
|---|---:|---:|
| Funções com pseudocódigo | 2.347 | 2.379 |
| Funções com saída apenas em assembly | 0 | 0 |
| Blocos de assembly dentro do pseudocódigo | 8 | 2 |
| Bytes de `.text` dentro de funções | 389.532 | 395.392 |
| Bytes de `.text` fora de funções | 15.260 | 9.400 |
| Total de bytes de `.text` | 404.792 | 404.792 |

A [revisão de intervalos](../analysis/iop-reviewed/extensions.tsv) adicionou 41 inícios de função, dos quais 33 já apareceram ao reabrir as cópias no IDA. Reuni nove entradas indevidamente separadas e ampliei dois epílogos. A diferença líquida é de 32 funções e 5.860 bytes. A verificação confrontou as 66.356 linhas físicas exportadas, incluindo cabeçalhos e linhas vazias, com os índices de cada módulo.

## Evidências dos intervalos

- Os 28 novos inícios em `PADMAN` têm pares de relocação `HI16/LO16`. O script também verifica o fluxo até o retorno e a instrução executada após o salto.
- Em `STREAM`, a rotina em [0x27D4](../analysis/iop-reviewed/disc/STREAM/pseudo/00002000.c#L96) é passada como argumento em dois pontos. Há três chamadas diretas a [0x2C38](../analysis/iop-reviewed/disc/STREAM/pseudo/00002000.c#L273). O endereço do laço em [0x30D4](../analysis/iop-reviewed/disc/STREAM/pseudo/00003000.c#L22) aparece na estrutura preparada a partir de `0x550`.
- `LOADCORE` inclui o [ponto de entrada e o corpo de inicialização](../analysis/iop-reviewed/rom/LOADCORE/pseudo/00000000.c). Três rotinas mudam a execução para endereços sem cache. Os retornos finais tinham sido identificados como três funções vazias independentes. O script só os reúne quando confirma o salto, o retorno e a ausência de referências independentes.
- Seis entradas ELF estavam divididas imediatamente antes do primeiro `jal`. A instrução de importação que codifica o ordinal gerava uma referência numérica coincidente. Para refazer os limites, o script verifica prólogo contínuo, restauração do mesmo quadro da pilha, retorno e ausência de chamadas ou ponteiros independentes para a segunda metade.
- Os epílogos de `SDRDRV` e `THREADMAN` restauram os registradores e o quadro da pilha da função anterior. O segundo vem depois de um `break`. Alcançar essas instruções em execução depende do comportamento do sistema.
- As rotinas isoladas de [MODLOAD em 0x30C0](../analysis/iop-reviewed/rom/MODLOAD/pseudo/00003000.c#L25) e [ROMDRV em 0x6F8](../analysis/iop-reviewed/rom/ROMDRV/pseudo/00000000.c#L328) têm fluxo local completo entre retornos, mas não encontrei referências estáticas às entradas. A classificação `isolated_leaf` registra essa incerteza.

## O que ficou fora de funções

A [classificação das lacunas originais](../analysis/iop-reviewed/classification.tsv) divide os intervalos sem sobreposição. Os 9.400 bytes externos às funções revisadas se distribuem em 8.464 bytes de tabelas de bibliotecas, 80 bytes de auxiliares de relocação em `STREAM` e 856 bytes de palavras zeradas. O primeiro auxiliar de relocação recebe 302 registros `R_MIPS_HI16`. Cada uma das 19 palavras seguintes recebe um `R_MIPS_LO16`. Os zeros restantes são compatíveis com alinhamento. O motivo exato de cada zero não é demonstrável. A coluna `zero_gap_bytes` da [cobertura](../analysis/iop-reviewed/coverage.tsv) conta apenas lacunas inteiras zeradas, sem os zeros de intervalos mistos.

## Pontos que exigem revisão humana

As [três continuações de LOADCORE](../analysis/iop-reviewed/aliases.tsv) foram decompiladas numa segunda cópia. A saída principal mostra transferências para `MEMORY[0xA000…]`. Cada destino repete o `mtc0` executado no delay slot. A cópia auxiliar começa na instrução seguinte para que o Hex-Rays siga o corpo restante. Os valores recebidos nos registradores, em especial `$t0`, vêm do trecho de entrada. Os três corpos auxiliares são contados uma única vez, dentro dos intervalos principais.

O [registro de avisos](../analysis/iop-reviewed/warnings.tsv) inclui três avisos de escrita em região que o Hex-Rays considerou constante e um de pilha em `LOADCORE`. Duas instruções `syscall` permaneceram explícitas, em `MODLOAD` e `THREADMAN`. A cobertura de endereços e a geração de pseudocódigo não demonstram que o programa se comporta como o original. Faltam validar chamadas do sistema, temporização, registradores e assinaturas de bibliotecas.

## Reprodução

Na raiz do projeto, com `pyelftools` instalado, use `python tools/iop_gaps.py` para validar os resultados e refazer os índices. O [resumo](../analysis/iop-reviewed/summary.json) registra as contagens. Para gerar as bases novamente, use `python tools/iop_gaps.py --run-ida --rebuild` com o IDA e o Hex-Rays MIPS instalados. A variável `IDAT` permite indicar o executável local.

O [script de revisão](../tools/iop_gaps.py) verifica os hashes dos ELF e dos bancos originais. O [script IDAPython](../tools/ida_iop_extend.py) só altera cópias em `analysis/iop-reviewed`. Dos 24 módulos, 14 passaram novamente pelo IDA. Os dez sem mudanças foram copiados com suas exportações. As bases em `analysis/modules` continuam disponíveis para comparar os limites anteriores.
