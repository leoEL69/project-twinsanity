# Do executável americano ao código Rust

O [índice USA](../analysis/native-map/usa.tsv) liga **3.233 das 7.504 funções identificadas pelo IDA no executável americano (43,08%)** a 3.233 funções Rust distintas. A verificação usa 5.764 ponteiros lidos do próprio `SLUS_209.09`. A porcentagem mede quantos inícios de função podem ser relacionados por esse método. Ela não mede quanto do jogo funciona, foi recompilado ou se comporta de forma idêntica no PC.

A análise em [analysis/ee](../analysis/ee/functions.tsv) vem do disco americano. A base de código em [native/game](../native/game/splat.yaml) usa a edição PAL 1.01, `SLES_525.68`. O carregador traduz referências entre as duas edições. O Rust em `native/build-pc/rsgen` foi gerado a partir do módulo WebAssembly da versão para PC. Assim, o nome de uma função na tabela PAL ajuda a interpretar o pseudocódigo americano, mas a lógica pode variar entre regiões.

## Como localizar uma função

| Nome na versão para PC | Endereço USA | Endereço PAL | Posição na tabela WASM | Índice da função WASM |
|---|---|---|---:|---:|
| `BuildScriptCommand` | `001017C8` | `00101720` | 33 | 2233 |
| `BuildScriptCondition` | `00106CE8` | `00106C40` | 34 | 3484 |
| `Cmd523_ApplyVelocity_Execute` | `0010C910` | `0010C880` | 59 | 2376 |
| `Cmd559_SetCamera_Execute` | `0010F1D0` | `0010F140` | 80 | 2350 |

Para procurar o comando de câmera no PowerShell, execute na raiz do projeto.

```powershell
Import-Csv -LiteralPath '.\analysis\native-map\usa.tsv' -Delimiter "`t" |
    Where-Object retail_name -EQ 'Cmd559_SetCamera_Execute' |
    Format-List
```

As colunas `pseudo_path` e `pseudo_line` apontam para o início do bloco do IDA. As colunas `rust_path` e `rust_line` apontam para a definição gerada. Os endereços USA e PAL são virtuais do PS2, em hexadecimal. Os índices do WASM estão em decimal.

Por exemplo, a palavra de quatro bytes no deslocamento `0x001F0EF4` do **arquivo ELF** ocupa o endereço virtual americano `0x002EFEF4` e contém `0x001017C8` em little-endian. Durante a carga, sua posição PAL é `0x002F0244` e o destino traduzido é `0x00101720`. A tabela do módulo associa esse destino a `BuildScriptCommand`. Compare o [pseudocódigo americano](../analysis/ee/pseudo/00101000.c#L335) à [implementação C++](../native/game/src/game/commands.cpp#L3080).

Para um mod que deva sobreviver à próxima geração, edite a implementação em `native/game` ou a etapa de geração em `native/rust-game`. A recompilação pode sobrescrever os arquivos `partNN.rs`. A coluna `cpp_retail_markers` localiza macros `RETAIL` e `RETAIL_N32` em 3.232 das 3.233 linhas. Uma macro pode estar apenas na declaração. Procure também pelo nome em `native/game/src` para encontrar o corpo.

## Critérios de verificação

1. O [script](../tools/map_native.py) exige que o SHA-256 do [ELF](../original/SLUS_209.09) corresponda ao da [análise IDA](../analysis/ee/meta.json) e do [mapa regional](../native/launcher/discs/region_map_SLUS-20909.json). Confere o ponto de entrada e a presença do mapa no arquivo gerado `native/build-pc/gen/disc/retail_lists.cpp`.
2. O script reproduz a cópia dos segmentos na ordem usada pelo [carregador](../native/runner/te_region.cpp). Para cada posição em `pointers`, exige quatro bytes contíguos no ELF e lê o destino USA. Exclui substituições em `fills` e exceções de código. O destino deve iniciar uma função no IDA e ter um par explícito em `code` cujo destino PAL esteja registrado.
3. O script lê `te_retail_functions`, os elementos da tabela e os nomes diretamente de `native/build-pc/wasm/game.wasm`. Confere cada par endereço e nome com `retail_table.json`, aceitando também o sufixo de adaptação `_n32`. Verifica o índice e o símbolo em `rsgen/symbols.json`, [functions.tsv](../native/build-pc/rsgen/functions.tsv) e na definição Rust. Confere também as linhas indicadas pelo índice do IDA.

O mapa regional contém 6.660 pares de código, incluindo alvos que ficam fora dos inícios de função identificados. Somente um par com inícios confirmados nas duas edições ficou de fora por falta de ponteiro verificável. Ao todo, 4.271 funções do IDA ficaram sem vínculo seguro. Entre elas podem estar funções chamadas diretamente. O script não infere pares por igualdade de endereços, distância entre funções ou pelas propostas de `pal_ntsc_map.tsv`.

## Arquivos de auditoria

- [pointers.tsv](../analysis/native-map/pointers.tsv) lista a posição de cada ponteiro nas duas edições e o deslocamento da palavra no arquivo americano.
- [pal.tsv](../analysis/native-map/pal.tsv) cobre os 7.437 endereços registrados no módulo para PC. Use esse índice para buscar por endereço PAL mesmo quando faltar o vínculo americano.
- [counts.tsv](../analysis/native-map/counts.tsv) agrupa os pares do mapa pelos três critérios de aceitação. O valor 1 indica critério atendido.
- [summary.json](../analysis/native-map/summary.json) registra os hashes e totais. O módulo contém 8.731 definições e 239 funções importadas. O total de definições inclui funções auxiliares e adaptadores.

Depois de gerar os arquivos da versão para PC, execute `python tools/map_native.py` com `pyelftools` instalado. Repita após cada geração, pois a distribuição das funções entre arquivos e as linhas podem mudar.
