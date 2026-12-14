# Análise do disco americano

## Resultado da segunda passagem

A cópia anotada para abrir no IDA é `analysis\native-map-reviewed\Crash_USA.i64`. Reabri esse banco no IDA para confirmar a persistência dos 4.205 comentários e 1.944 nomes com prefixo `tw_`. Os comentários indicam o endereço americano, a correspondência PAL e a posição da rotina Rust. O banco da primeira passagem continua em `analysis/ee/image.i64`.

| Objeto | Funções com pseudocódigo | Bytes em funções | Total de bytes de .text | Cobertura |
|---|---:|---:|---:|---:|
| SLUS_209.09 | 8.683 | 1.907.004 | 1.939.976 | 98,300% |
| 24 módulos IRX | 2.347 | 389.532 | 404.792 | 96,230% |
| Conjunto | 11.030 | 2.296.536 | 2.344.768 | 97,943% |

A primeira passagem identificou 7.504 funções no executável americano. A revisão identificou 1.179 inícios adicionais em trechos antes descobertos. O IDA já reconheceu oito deles ao reabrir o banco. Foram adicionadas 1.171 funções com limites explícitos em uma cópia. A revisão usou referências regionais, ponteiros de dados, instruções de chamada, tabelas de salto e padrões de chamadas de sistema. A lista completa de candidatos, inclusive os que ficaram de fora, está em `analysis/ee-candidates/candidates.tsv`.

**O que os números permitem concluir**  
O Hex-Rays gerou pseudocódigo para as 11.030 funções identificadas. Em 1.270 delas há pelo menos um trecho de assembly. Restam 48.232 bytes fora das funções nos 25 módulos. No executável principal são 32.972 bytes, dos quais 23.968 fazem parte de palavras de valor zero. Outros 4.316 têm o padrão de ajuste de pilha e 4.688 têm classificação inconclusiva. Marcar todos esses bytes como funções inflaria a cobertura. O relatório de intervalos está em `analysis/ee-reviewed/coverage.tsv`. Os bytes restantes e possíveis decodificações estão em `analysis/ee-reviewed/gaps`. A remontagem com os bytes das funções e das lacunas reproduziu as 25 seções originais.

A seção de programas vetoriais tem mais 53.568 bytes, fora desse percentual. O script `tools/verify_vu.py` conferiu sua representação binária. A validação de precisão e temporização requer trabalho adicional. Consulte `docs/vu.md`.

## Do PS2 para o Rust

O port usa [TwinsanityEvolved](https://github.com/menaman123/TwinsanityEvolved) e a decompilação [twinsanity-reversed](https://github.com/Smartkin/twinsanity-reversed). O código da comunidade parte da versão europeia. O leitor adapta os dados da edição americana. Para rastrear o que corresponde entre as versões, o script compara o SHA-256 do ELF local com o mapa regional, verifica o destino do ponteiro no binário americano, busca o símbolo registrado no módulo para PC e confere a linha da função Rust.

Esse método vinculou **4.205 funções americanas distintas** por meio de **7.201 ponteiros**. Rotinas chamadas diretamente podem ficar de fora. As outras 4.478 funções americanas não têm um vínculo confirmado por esse método. Uma referência válida também não garante comportamento idêntico entre regiões. A pasta `analysis/native-map-reviewed` contém as tabelas `usa.tsv`, `pal.tsv` e `pointers.tsv`.

| Rotina | Endereço USA | Endereço PAL | Índice do módulo |
|---|---|---|---:|
| Aplicar velocidade | 0010C910 | 0010C880 | 2376 |
| Selecionar câmera | 0010F1D0 | 0010F140 | 2350 |
| Consultar giro | 0012C4C8 | 0012C438 | 3062 |
| Consultar salto | 0012C520 | 0012C490 | 3063 |

O IDA exportou o pseudocódigo da edição americana em `analysis/ee-reviewed/pseudo`. Para pesquisar as funções da câmera no PowerShell a partir da raiz do projeto, use

```powershell
Import-Csv .\analysis\native-map-reviewed\usa.tsv -Delimiter ([char]9) |
    Where-Object retail_name -Match 'Camera' |
    Select-Object usa_addr,retail_name,rust_path,rust_line
```

O índice local de Rust tem 8.731 definições, incluindo auxiliares e adaptações de chamada. A auditoria de objetos Windows verificou essas definições em 48 arquivos compilados por rustc e incorporados a `tegame.lib`. Ainda há 239 funções importadas da plataforma. A camada gráfica e o restante do motor nativo incluem C e C++. É possível editar e recompilar o port sem converter todos os componentes do PS2.

## Referência para regressões

- `analysis/pc-link.json` registra a versão x86-64 instalada, bibliotecas e contagens da compilação.
- `analysis/pc-start` registra a integridade da ISO, o controle de PS4, vídeo e áudio em saída silenciosa.
- `analysis/pc-retail/result.json` registra a caminhada com as configurações da campanha.
- `analysis/jump-final/result.json` registra os hashes do salto duplo, giro e caminhada.
- `analysis/stages-final/summary.json` lista as 21 entradas de área e seus resultados.
- `analysis/check-Praia Nativa` registra a retomada da praia e o salto por entrada simulada.
- `analysis/rust-tests.log` contém os resultados dos 39 testes Cargo.

Os testes comprovam os percursos registrados no PC. Ainda falta validar a campanha inteira, chefes, transições percorridas normalmente, progresso salvo em sessões longas, comportamento do controle físico durante a partida e diferenças em relação ao hardware original. Não há certificação de 100% de equivalência ao PS2.

## Regerar as anotações

`python tools/annotate_ee.py` cria uma cópia do banco revisado e a reabre para verificar as anotações. A ferramenta preserva um banco anotado já existente. Se houver mudanças de código que alterem os índices, guarde primeiro as anotações de trabalho em outro arquivo.

