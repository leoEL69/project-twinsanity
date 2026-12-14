# Cobertura da análise estática

Nos 25 ELF, o IDA atribuiu 2.231.676 dos 2.344.768 bytes de `.text` a funções (95,177%). O Hex-Rays produziu pseudocódigo para 9.851 funções. Em 1.114 delas, o texto conserva pelo menos um bloco `__asm`. Esses índices medem a análise do binário. A implementação e a validação em Rust são etapas separadas.

| Módulo | Funções | Pseudo | Trechos | .text (B) | Cobertos (B) | Cobertura | Lacunas | Fora (B) | Funções com asm | Blocos asm |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| EE | 7.504 | 7.504 | 7.512 | 1.939.976 | 1.842.144 | 94,957% | 3.886 | 97.832 | 1.106 | 5.686 |
| IOP | 2.347 | 2.347 | 2.347 | 404.792 | 389.532 | 96,230% | 277 | 15.260 | 8 | 8 |
| Total | 9.851 | 9.851 | 9.859 | 2.344.768 | 2.231.676 | 95,177% | 4.163 | 113.092 | 1.114 | 5.694 |

## Como interpretar

- O denominador vem da seção `.text` original de cada ELF. Os hashes SHA-256, os limites das seções e as contagens de funções foram conferidos com `meta.json`.
- Foram lidos os intervalos de `chunks` de cada linha de `functions.tsv`. Há 7 funções com trechos separados. A união dos intervalos de cada módulo evita contar bytes compartilhados em duplicidade ou preencher artificialmente espaços entre trechos.
- As lacunas somam 113.092 bytes. Desse total, 11.796 pertencem a lacunas inteiramente zeradas. As outras podem incluir instruções, preenchimento, tabelas ou dados. Os intervalos são semiabertos, com fim exclusivo.
- O campo `inline_asm_blocks` conta ocorrências de `__asm` nos arquivos de pseudocódigo, inclusive blocos com várias instruções. O campo `fallback` conta funções exportadas apenas em assembly. No conjunto, houve 0 desses casos.
- O executável do EE também contém 53.568 bytes em `.vutext`, fora do cálculo. Os programas de unidades vetoriais e os overlays DVP precisam de análise específica. A porcentagem de `.text` não mede a cobertura deles, dos dados, dos recursos do disco ou da jogabilidade.

## Por módulo

| Módulo | Funções | Pseudo | Trechos | .text (B) | Cobertos (B) | Cobertura | Lacunas | Fora (B) | Funções com asm | Blocos asm |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| SLUS_209.09 | 7.504 | 7.504 | 7.512 | 1.939.976 | 1.842.144 | 94,957% | 3.886 | 97.832 | 1.106 | 5.686 |
| CDVDSTM.IRX | 57 | 57 | 57 | 17.024 | 16.680 | 97,979% | 12 | 344 | 0 | 0 |
| LIBSD.IRX | 79 | 79 | 79 | 18.496 | 18.100 | 97,859% | 16 | 396 | 0 | 0 |
| MCMAN.IRX | 241 | 241 | 241 | 72.784 | 72.152 | 99,132% | 19 | 632 | 0 | 0 |
| MCSERV.IRX | 77 | 77 | 77 | 4.672 | 4.348 | 93,065% | 11 | 324 | 0 | 0 |
| PADMAN.IRX | 238 | 238 | 238 | 32.688 | 30.888 | 94,493% | 27 | 1.800 | 0 | 0 |
| SDRDRV.IRX | 58 | 58 | 58 | 3.872 | 3.576 | 92,355% | 11 | 296 | 0 | 0 |
| SIO2MAN.IRX | 76 | 76 | 76 | 3.856 | 3.352 | 86,929% | 10 | 504 | 0 | 0 |
| STREAM.IRX | 320 | 320 | 320 | 76.744 | 74.080 | 96,529% | 16 | 2.664 | 0 | 0 |
| CDVDFSV.IRX | 120 | 120 | 120 | 19.408 | 19.004 | 97,918% | 15 | 404 | 0 | 0 |
| CDVDMAN.IRX | 202 | 202 | 202 | 49.504 | 48.416 | 97,802% | 15 | 1.088 | 1 | 1 |
| EESYNC.IRX | 13 | 13 | 13 | 640 | 472 | 73,750% | 6 | 168 | 1 | 1 |
| FILEIO.IRX | 126 | 126 | 126 | 11.904 | 11.544 | 96,976% | 16 | 360 | 1 | 1 |
| IOMAN.IRX | 60 | 60 | 60 | 7.776 | 7.444 | 95,730% | 7 | 332 | 0 | 0 |
| LOADCORE.IRX | 52 | 52 | 52 | 7.968 | 5.596 | 70,231% | 7 | 2.372 | 0 | 0 |
| LOADFILE.IRX | 66 | 66 | 66 | 6.752 | 6.460 | 95,675% | 11 | 292 | 1 | 1 |
| MODLOAD.IRX | 120 | 120 | 120 | 13.200 | 12.752 | 96,606% | 13 | 448 | 2 | 2 |
| ROMDRV.IRX | 21 | 21 | 21 | 2.128 | 1.848 | 86,842% | 6 | 280 | 0 | 0 |
| SIFCMD.IRX | 72 | 72 | 72 | 7.312 | 6.936 | 94,858% | 9 | 376 | 0 | 0 |
| SIFMAN.IRX | 45 | 45 | 45 | 4.160 | 3.924 | 94,327% | 4 | 236 | 0 | 0 |
| STDIO.IRX | 22 | 22 | 22 | 1.856 | 1.656 | 89,224% | 6 | 200 | 1 | 1 |
| SYSCLIB.IRX | 47 | 47 | 47 | 6.272 | 5.812 | 92,666% | 11 | 460 | 0 | 0 |
| SYSMEM.IRX | 21 | 21 | 21 | 4.208 | 4.116 | 97,814% | 2 | 92 | 0 | 0 |
| THREADMAN.IRX | 175 | 175 | 175 | 27.792 | 26.820 | 96,503% | 23 | 972 | 1 | 1 |
| TIMEMANI.IRX | 39 | 39 | 39 | 3.776 | 3.556 | 94,174% | 4 | 220 | 0 | 0 |

## Maiores lacunas com bytes não nulos no EE

| Início | Fim exclusivo | Offset no ELF | Bytes |
|---|---|---|---:|
| `002C8260` | `002C9168` | `001C9260` | 3.848 |
| `002BEEA4` | `002BFB98` | `001BFEA4` | 3.316 |
| `00218274` | `00218888` | `00119274` | 1.556 |
| `001D7784` | `001D7BE0` | `000D8784` | 1.116 |
| `001C7FC0` | `001C83E8` | `000C8FC0` | 1.064 |
| `001EDF28` | `001EE330` | `000EEF28` | 1.032 |
| `0017C994` | `0017CD68` | `0007D994` | 980 |
| `0026AD84` | `0026B148` | `0016BD84` | 964 |

## Reprodução

Execute `python tools/coverage_report.py` com pyelftools instalado. O programa lê as exportações locais sem abrir o IDA. Ele recria este relatório, [o índice de cobertura](../analysis/coverage.tsv) e [a lista de lacunas](../analysis/gaps.tsv). Nos índices, endereços e offsets são hexadecimais. Tamanhos e contagens estão em decimal.
