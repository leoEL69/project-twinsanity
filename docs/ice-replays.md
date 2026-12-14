# Testes de Iceberg Lab e Ant Agony pelo controle

As seis primeiras gravações partem dos estados de teste do quadro 3.200 em `analysis/campaign-drive/entries/ice_*`. Os estados vêm de cópias de um cartão de teste preparadas para cada capítulo. Após a carga, cada gravação segue até o fim somente com botões e analógicos. As três gravações seguintes começam pelo menu LOAD GAME com cópias separadas dos cartões de teste dos capítulos 13 e 22. Os testes com prefixo `dec-` partem da transição de `coreent` para `corea` após a perseguição de Evil Crash. Os testes `rpi-` começam no mesmo portal em uma partida que já passou por Dingodile. As gravações da tabela passaram sem mortes registradas, recargas intermediárias ou comandos do gerenciador de cenas.

| Gravação em [ice-proof](../analysis/campaign-drive/ice-proof) | Entradas em áreas durante o jogo | Quadro final |
|---|---|---:|
| iceclimb | caveent 3.201, bergint 4.276 | 4.460 |
| uka-to-lab | ukafight 3.201, ukatrans 14.819, labext 17.333 | 17.550 |
| uka-to-slide | ukafight 3.201, ukatrans 14.819, labext 17.333, labint 19.176, labext 24.125, ptcorr 24.767, psycho 25.140, ptexit 29.064, labext 29.408, slipent 31.249, l05start 32.890 | 32.930 |
| uka-to-highseas | mesmo percurso de uka-to-slide até l05start 32.890, l05roids 35.157, l05chasa 38.422, l05chasb 39.606, l05river 40.979, l05grind 45.050, l05brawl 46.636, gpa01 48.084 | 49.600 |
| slide-to-highseas | l05start 3.201, l05roids 5.403, l05chasa 9.069, l05chasb 10.248, l05river 11.616, l05grind 15.490, l05brawl 17.062, gpa01 18.509 | 19.900 |
| highseas-to-lab | gpa01 3.201, gpa02 4.982, gpa03 5.492, gpa04 6.566, gpa05 10.298, gpa06 11.570, gpa07 14.196, gpa08 17.153, gpa09 17.976, gpa10 24.631, gpa11 29.660, gpa12 30.798, labext 40.267 | 42.600 |
| lab-to-boiler | labext 2.620, airship 10.107, sch_hub 11.660, slk01 15.315, boiler_1 16.632 | 16.900 |
| ant-agony | corea 2.868, coreb 8.904, corec 16.900, cored 30.509, pretreas 43.642, treasure 49.969, afttreas 52.401, throne 54.502 | 55.000 |
| ant-agony-to-credits | mesmo percurso de ant-agony até throne 54.502, créditos 64.563, labext 78.723 | 79.220 |
| dec-to-core | corea 20.533, coreb 26.508, corec 34.498 | 37.500 |
| dec-to-vault | mesmas entradas de dec-to-core, cored 48.103, pretreas 61.236 | 62.000 |
| dec-to-throne | mesmas entradas de dec-to-vault, treasure 67.227, afttreas 69.503, throne 71.490 | 72.120 |
| dec-to-credits | mesmas entradas de dec-to-throne, créditos 81.878, labext 96.038 | 96.550 |
| rpi-corea | corea 148.452, coreb 154.366 | 154.366 |
| rpi-coreb | mesmas entradas de rpi-corea, corec 162.554 | 162.554 |
| rpi-corec | mesmas entradas de rpi-coreb, cored 176.978 | 176.978 |
| ng-coreb | corea 438.042, coreb 443.956 | 452.182 |
| ng-corec | mesmas entradas de ng-coreb, corec 452.183 | 466.674 |
| ng-cored | mesmas entradas de ng-corec, cored 466.806, pretreas 480.297 | 480.317 |
| ng-to-credits | mesmas entradas de ng-cored, treasure 487.989, afttreas 490.246, throne 492.342, créditos 503.617, labext 517.777 | 518.300 |

## Vitória contra Uka Uka

A gravação [uka-to-lab/route.padlog](../analysis/campaign-drive/ice-proof/uka-to-lab/route.padlog) começa na entrada do capítulo do chefe. Crash se junta a Cortex e o arremessa contra o vidro. O objeto do vidro inicia a cena da luta no quadro 4.043, com o comportamento 5451. O jogo devolve o controle no quadro 7.287.

Durante a luta, Cortex aciona as três chaves nos quadros 7.721, 9.423 e 11.092, com o comportamento 1911. Para abrir as saídas de vapor, Crash precisa saltar sobre o botão central. A condição 535 do comportamento 4417 verifica a aterrissagem por salto. A tentativa inicial com a pancada no chão não acionou o botão. O [registro do jogo](../analysis/campaign-drive/ice-proof/uka-to-lab/err.log) identifica o próprio monstro de gelo como origem da cena de derrota, comportamento 5697 no quadro 11.493. A partida volta ao estado Playing no quadro 13.899.

A mesma gravação continua pela ponte de saída e pela sequência de caixas e detonadores de `ukatrans`, até entrar em `labext`. As provas anteriores `uka`, `uka-switch` e `uka-victory` são subconjuntos deste combate e não contam como outras vitórias.

## Do chefe ao início de Slip Slide Icecapades

A gravação estendida [uka-to-slide](../analysis/campaign-drive/ice-proof/uka-to-slide/route.padlog) repete a vitória sobre Uka Uka e atravessa as plataformas móveis do laboratório. Em `labint`, o gerador dos soldados inicia o comportamento 1833 nos quadros 19.301, 20.098 e 20.577. O primeiro grupo é disparado por `act_GENERIC_FMV_PLAYER1` e os dois seguintes por `act_COUNTER_RELAY2`. Após os três grupos, o controlador da cena do laboratório inicia o comportamento 6237 no quadro 21.128. Crash retoma o controle no quadro 23.828.

Depois de descer pelo elevador e atravessar `ptcorr`, Crash inicia a cena do Psychotron no quadro 25.180. O percurso retorna ao exterior por `ptexit` e sobe até o corredor da descida de gelo. Para atravessar os três vãos em `slipent`, Crash ativa um detonador no quadro 31.660, salta sobre a caixa de TNT no quadro 31.986 e ativa outro detonador no quadro 32.434. Isso libera as caixas metálicas que servem de apoio para os saltos. No quadro 32.890, o jogo entra em `l05start` pela passagem do laboratório. Essa gravação e `uka-to-lab` compartilham a mesma luta.

A [repetição até High Seas](../analysis/campaign-drive/ice-proof/uka-to-highseas/route.padlog) percorre toda essa sequência e segue pela descida. O ângulo de entrada na primeira cena altera a direção do trenó. Foi preciso reajustar a condução e os saltos ao longo das pistas. O trajeto completo foi então reproduzido desde o mesmo arquivo do quadro 3.200 de `ukafight` sem recarregar a partida. Os comportamentos das cenas aparecem nos quadros 33.059, 38.486, 42.383 e 48.122. Depois da cena do chalé de Dingodile, o controle volta no quadro 49.370 em `gpa01`. Essa é a mesma sequência de chefes e fases já testados separadamente.

## Alcance dos demais trechos

Em Ice Climb a gravação cruza os blocos de gelo da caverna e chega ao interior do iceberg. Falta ligar a subida do iceberg à entrada de Uka Uka.

A gravação [slide-to-highseas](../analysis/campaign-drive/ice-proof/slide-to-highseas/route.padlog) atravessa a perseguição, o rio, as engrenagens e a descida em bola de neve. A chegada a High Seas inicia a cena do chalé de Dingodile no quadro 18.538, com o comportamento 6257 acionado por Crash. O controle volta no quadro 19.786. Esse percurso chega ao capítulo seguinte sem carregar outro estado.

## Vitória contra N. Gin

A gravação [highseas-to-lab](../analysis/campaign-drive/ice-proof/highseas-to-lab/route.padlog) parte do estado de teste próprio de High Seas. Ela atravessa os piratas suspensos e dispara a sequência de N. Gin em `gpa04` no quadro 6.764. Crash atravessa os tambores giratórios, desvia dos barris e atinge o pirata no quadro 8.397. As duas plataformas móveis dão acesso às passarelas superiores. Crash aciona os detonadores nos quadros 9.072 e 9.353 e entra em `gpa05` pelo corredor de saída. Nas redes giratórias, Crash salta nos quadros 10.671 e 11.120 em resposta ao comportamento 4419. Em `gpa06` passa pelas manivelas e pelo elevador de pistão. Depois atravessa os dois andares do hangar com as plataformas móveis e aciona o detonador no quadro 16.701. Em `gpa08` coleta o cristal no quadro 17.845 e pega a plataforma de acesso à luta.

Na arena de `gpa09`, o percurso desvia dos mísseis e atrai as caixas de TNT para as bases de sustentação. O [registro do jogo](../analysis/campaign-drive/ice-proof/highseas-to-lab/err.log) mostra três lançamentos de N. Gin, comportamento 2991 nos quadros 20.018, 21.579 e 23.187. Os pilares iniciam o comportamento 2937 exatamente 270 quadros após cada lançamento. No quadro 23.461, N. Gin inicia o comportamento de derrota 6799. Crash aciona a sequência da perseguição no quadro 23.970, comportamento 6021. O teste chega ao controle da fuga em `gpa10` no quadro 24.631.

## Perseguição e vitória contra N. Brio e N. Tropy

A mesma partida atravessa a perseguição da morsa em duas etapas. Crash alcança a caixa de controle no quadro 27.001 e aciona a segunda morsa no quadro 27.079. Para atravessar o convés, salta os buracos, evita as saídas de vapor e passa entre as caixas de nitro. A cena das caixas de TNT começa em `gpa11` no quadro 29.735. Manter o analógico neutro durante o lançamento permitiu aterrissar em `gpa12`. Em um ensaio anterior com o direcional acionado, Crash passou do ponto de aterrissagem e caiu na água.

Durante o combate, Crash circula pela plataforma para escapar das investidas de N. Brio. Quando N. Tropy divide a camada de gelo, Crash salta entre os blocos antes que afundem, retorna ao centro com o escudo abaixado e gira para atingir o chefe. Os quadros da tabela vêm dos eventos do controlador da luta em `err.log`.

| Ciclo | N. Brio inicia 4515 | N. Tropy inicia 4539 |
|---|---:|---:|
| 1 | 32.588 | 33.442 |
| 2 | 34.854 | 35.707 |
| 3 | 37.023 | 37.876 |

A cena de vitória começa no quadro 39.185. No quadro seguinte, Crash inicia o comportamento 6719 e o controlador do combate inicia o 4523 em N. Brio. A gravação mantém o controle neutro durante a volta e termina em `labext`, com o jogo novamente em `Playing` desde o quadro 40.267. As gravações anteriores do hangar e de N. Gin são parciais e não contam como outras vitórias.

## Dirigível e Academia

A gravação [lab-to-boiler](../analysis/campaign-drive/ice-proof/lab-to-boiler/route.padlog) parte do laboratório no capítulo 13. A reprodução desde o menu não carrega estados suspensos. Usa os comandos de `analysis/campaign-final/routes/lab.padlog` até a partida do dirigível e substitui o trecho em que Cortex perdia uma vida. A cena do laboratório começa no quadro 3.971 e a partida do dirigível no quadro 9.455. Depois, o jogo passa o controle a Cortex.

Os três grupos de inimigos aparecem nos quadros 10.394, 10.661 e 11.019. O jogo registra sete ativações do comportamento 4169 por `CORTEXLASER` em cinco inimigos básicos e dois soldados. O controlador de transição inicia o comportamento 5259 no quadro 11.620. No quadro 11.660, Crash chega à Academia. Após a cena 5605 no quadro 12.180, ele desce a escada em espiral e atravessa o corredor `slk01` até o início de Boiler Room Doom em `boiler_1`.

A [prova de High Seas até o dirigível](../analysis/campaign-final/brio-flight-controller/summary.json) resolve a ligação que falhou na primeira tentativa. Com o estado de teste de `gpa01`, a plataforma do dirigível ainda estava inativa após vencer N. Brio e N. Tropy. Depois da visita ao Psicotrão, o comportamento 6739 passou do nó 8 ao nó 9 e a plataforma passou a sustentar Crash. Essa reprodução segue até os dois primeiros acertos no dirigível, no quadro 54.500. A vitória no dirigível e a chegada à Academia foram testadas separadamente a partir do cartão do capítulo 13.

## Ant Agony

O [percurso do capítulo 22](../analysis/campaign-drive/ice-proof/ant-agony/route.padlog) começa no menu LOAD GAME do cartão de teste. Usa o início da gravação `analysis/campaign-final/routes/core.padlog` e segue por todos os portais até a sala do trono. Foram registrados quinze acionamentos de caixas de controle e a coleta do cristal no quadro 43.524. A prova termina com Crash em `throne` na posição `(-0,208 / 0 / -111,577)`, antes de disparar a cena do chefe.

| Trecho | Eventos observados no [registro](../analysis/campaign-drive/ice-proof/ant-agony/err.log) |
|---|---|
| `corea` | Encaixes das esferas em 3.590 e 6.342, detonador em 6.851, seis ativações de fusíveis entre 7.264 e 7.957. |
| `coreb` | Plataformas alternadas e soldados. A placa em 14.853 aciona a ponte em 14.856. A esfera encaixa em 16.430. |
| `corec` | Lasers em rotação, plataformas móveis, quatro fusíveis de 22.350 a 23.648, nova placa em 29.586 e ponte em 29.589. |
| `cored` | A placa em 32.298 precede o corredor de lasers. Quatro fusíveis entre 36.386 e 37.165, última placa em 38.730, caixas de controle em 39.245 e 41.533, golpe no soldado em 43.292 e cristal em 43.524. |
| `pretreas` | Primeiro encaixe em 43.999, detonador em 44.747. As duas esferas da porta final encaixam em 47.319 e 49.375. O contador da porta é acionado em 47.502 e 49.558. |
| `treasure` e `afttreas` | A cena da sala do tesouro começa em 50.436, a última caixa de controle é acionada em 52.912 e o comportamento inicial 5721 do chefe é carregado em 53.380. Crash atravessa o portal da sala do trono em 54.502. |

Em `pretreas`, a ilha central fica 1,6 unidade acima das laterais. O giro sozinho lançou as esferas contra a parede. A [página 106 do guia de estratégia](https://www.ogxbox.co.uk/media/com_eshop/attachments/Crash_Twinsanity_Strategy_Guide_2004_Book.pdf#page=106) sugeriu a rasteira. No teste local, Crash empurra a esfera até perto da borda, recua, corre na direção da esfera e usa CIRCLE. O impulso vertical permite atravessar o vão. Na rampa da direita, outra rasteira antes da subida também ajuda a vencer o degrau. A gravação inclui a remoção dos obstáculos do lado esquerdo com as bombas e os ataques aos dois soldados do centro.

## Dos portais de Ant Agony aos créditos

O teste [ant-agony-to-credits](../analysis/campaign-drive/ice-proof/ant-agony-to-credits/route.padlog) reproduz os mesmos comandos até o quadro 55.000 e continua sem recarregar o jogo. A fase final usou como referência os comandos de [campaign_final.py](../tools/campaign_final.py), com outra sincronização e dois ajustes nos desvios. Para Nina, o analógico esquerdo muda para `255 87` no quadro 58.435 e volta a `255 128` quarenta quadros depois. Para Cortex, os desvios do segundo braço começam em 61.558, com 86 quadros para a direita a cada 192 quadros.

| Trecho | Evidência do [replay contínuo](../analysis/campaign-drive/ice-proof/ant-agony-to-credits/err.log) |
|---|---|
| Nina | O controle começa em 56.265. Os seis geradores registram o comportamento 5813 em 56.953, 57.112, 58.101, 58.262, 59.278 e 59.437. |
| Cortex | O controle começa em 60.274. Há 128 ativações de 6055 por `CORTEXLASER` entre 60.445 e 62.501. |
| Mecha Bandicoot | O controle começa em 63.138. O comportamento de disparo 5561 ocorre 31 vezes, de 63.407 a 63.841. A cena de encerramento começa em 63.854. |
| Retorno | Os créditos começam em 64.563. O jogo volta a `Playing` em `labext` no quadro 78.723 e encerra o teste em 79.220, com cinco vidas. |

A flag `--skip-movies` mantém os eventos de transição e pula os filmes `B04_A`, `H04_DA` e `H04_DB`. O [teste separado do capítulo 23](../analysis/campaign-final/controller/summary.json) inclui os filmes e registrou 129 ativações do alvo de Cortex. Esses tempos e contagens pertencem a percursos diferentes.

Para conferir o avanço da história, duas reprises de diagnóstico leram os bits 21 a 25 de `PlayState` conforme [progress.h](../native/game/include/game/progress.h). A reprise da porta (`vault-door/err.log`) registra a mudança de 22 para 23 em 49.792. Na reprise do chefe (`ant-graphs/err.log`), o primeiro registro com 24 é de 64.467. Essas duas conferências usam estados intermediários e ficam separadas da prova contínua desde o menu. Os dois registros estão em `campaign-drive/ice-explore` no [arquivo de regressões](../analysis/regressao-legado.zip).

## Adaptação da entrada após a perseguição

A partida começa no [estado do quadro 20.532](../analysis/campaign-drive/dec/20532.ps2st). A troca de área pelo portal muda o ponto inicial de Crash, a câmera e a posição de alguns inimigos em comparação com o cartão do capítulo 22. O registro identifica o personagem como `|AltDoc|act_CRASH1`. Foi preciso reajustar tanto os comandos dos primeiros corredores quanto as esperas para as plataformas. A [primeira gravação](../analysis/campaign-drive/ice-proof/dec-to-core/route.padlog) cobre os encaixes em 21.135, 23.943 e 34.013, as placas em 22.514 e 32.395 e a passagem pelos seis fusíveis de `corea`.

A [segunda gravação](../analysis/campaign-drive/ice-proof/dec-to-vault/route.padlog) continua por `corec` e `cored`. As placas são ativadas em 47.180, 49.891 e 56.324, o cristal em 61.118 e o primeiro encaixe de `pretreas` em 61.594. Nesta parte a diferença para o cartão chega a 17.594 quadros e muda novamente na sala das esferas.

A [terceira gravação](../analysis/campaign-drive/ice-proof/dec-to-throne/route.padlog) diverge da segunda após 61.422. Crash aciona o detonador em 62.341, encaixa as duas esferas da última porta em 64.634 e 66.642, aciona a cena de `treasure` em 67.538 e alcança a caixa de controle de `afttreas` em 70.014. O comportamento 5721 do chefe carrega em 70.482. A chegada em `throne` ocorre em 71.490, com cinco vidas.

A [gravação até os créditos](../analysis/campaign-drive/ice-proof/dec-to-credits/route.padlog) repete a terceira até 72.000. O controle fica neutro por um quadro em 72.001. A cena inicia em 72.127. Nina assume em 72.691 e destrói seis geradores. Cortex assume em 76.700 e registra 129 impactos de 6055 entre 76.869 e 78.921. Mecha Bandicoot assume em 79.558. O jogo registra 88 disparos de 5561 de 79.827 até 81.157, inicia o encerramento em 81.169, chega aos créditos em 81.878 e retorna a `labext` em 96.038. A execução manteve as cinco vidas, com `--skip-movies`.

### Mira do Mecha Bandicoot

Na [reprise de diagnóstico](../analysis/campaign-drive/ice-explore/dec-aim/err.log), o primeiro foguete chega ao piso em 79.832, em `(4.414, 0.000, 20.9351)`. No começo, o punho direito fica a aproximadamente três unidades do chão. Para sobreviver enquanto a mira se ajusta, a gravação move o analógico para a direita em 80.085, para a esquerda em 80.385 e para a frente em 80.432, por 47, 47 e 48 quadros respectivamente. A altura do punho aumenta de 3,10 em 80.530 para 5,39 em 80.580. O grafo 5729 do chefe passa do nó 1 para o 5 em 80.623. Outro ajuste de cinco quadros para a frente começa em 80.936. O grafo chega ao nó 8 em 81.135.

O [diagnóstico](../analysis/campaign-drive/ice-proof/dec-aim.json) inclui três leituras de estados auxiliares. O objeto com o layout de `LookController`, vtable `0x2F3580` e ponteiro de agente `0xD3D640` tinha `restSeconds` de 15,41455 em 79.556, 1,59047 em 80.431 e −0,01542 em 80.916. O indicador `attached` era 0 nas duas primeiras amostras e 1 na última. Essa evolução é compatível com a ausência de inicialização do campo indicada no [construtor](../native/game/src/game/characterlook.cpp) e o retorno prematuro de `Frame` enquanto o contador é positivo. Os endereços são específicos desta execução. Na gravação original `dec-to-credits` e na medição auxiliar, mantivemos o executável da época, a configuração de `look_rest_seconds` e os estados. A relação entre o contador e a altura é uma hipótese sustentada pelas amostras e pelo código. Não houve ensaio com o contador forçado a zero.

Para reproduzir as medições, use `python tools/ice_aim.py`. O script lê os estados locais sem gravar neles, confere os comandos da reprise com os da gravação até os créditos e registra as posições e mudanças de nó. A conclusão do trecho desde 20.532 vem do [registro contínuo](../analysis/campaign-drive/ice-proof/dec-to-credits/err.log).

### Correção no código nativo

Após o replay original, [LookController::Construct](../native/game/src/game/characterlook.cpp) passou a definir `restSeconds = 0.0f` ao construir o objeto. O código de referência da edição de varejo também registra esse defeito em [retail_fixes.h](../native/engine/games/slus_20909_crash_twinsanity/hle/fixes/retail_fixes.h). A mudança em `Construct` independe da opção do outro motor. Ela preserva os intervalos de descanso que a máquina de estados define durante a partida. Estados salvos depois da construção ainda podem reter o valor anterior ao serem restaurados.

O resultado esperado é permitir a atualização das articulações desde o primeiro quadro ativo do personagem. A alteração também afeta outras instâncias de `LookController`. Mesmo com os mesmos comandos, o enquadramento dos personagens, a orientação dos braços, o alvo escolhido e o instante em que um disparo acerta podem mudar. Ao validar uma nova compilação, convém conferir Cortex e Mecha, as transições do grafo 5729, as contagens de impactos e as vidas até o retorno ao laboratório. Os números da tabela descrevem os executáveis cujos hashes estão no índice. A evidência anterior à correção não demonstra o efeito da alteração.

## Entrada pela rota de Dingodile e Evil Crash

O estado de entrada [ng/rpi0](../analysis/campaign-drive/ng/rpi0/148451.ps2st) foi gravado em 148.451. O jogo identifica o personagem como `|AmberCor|act_CRASH`. A [primeira repetição](../analysis/campaign-drive/ice-proof/rpi-corea/route.padlog) encaixa as esferas em 149.055 e 151.799, ativa a placa em 150.369 e passa pelos seis fusíveis de 152.723 até 153.419. Os comandos do [plano de navegação](../analysis/campaign-drive/ice-explore/rpi-corea-plan/route.plan) foram verificados à parte. Eles produzem as mesmas entradas de botões e analógicos durante todo esse trecho.

A [segunda repetição](../analysis/campaign-drive/ice-proof/rpi-coreb/route.padlog) segue por `coreb`, enfrenta o soldado com lança-chamas em 154.597 e atravessa as passarelas elevadas. A caixa de controle registra o comportamento 1055 em 157.511. O analógico direcionado durante o giro permitiu alcançar os dois soldados da ponte no mesmo ataque. No segundo grupo foram registrados quatro impactos de 159.944 a 160.000. A placa é ativada em 160.451 e a esfera encaixa em 162.067. A transição para `corec` ocorre em 162.554. Esta gravação começou com 13 vidas. O [plano de navegação de coreb](../analysis/campaign-drive/ice-explore/rpi-coreb-plan/route.plan) também alcança a mesma posição em 162.554. Duas entradas de analógico, nos quadros 154.983 e 155.004, diferem da prova de reprodução por controle.

A [terceira repetição](../analysis/campaign-drive/ice-proof/rpi-corec/route.padlog) cobre todos os comandos de 148.452 a 176.978. Os quatro fusíveis de `corec` são ativados em 168.004, 168.396, 168.821 e 169.319. A última luta contra os soldados exige duas voltas adicionais em relação à entrada por `dec`. O último impacto ocorre em 175.957. A placa registra o comportamento 5221 em 176.054, a caixa de controle em 176.807 e a transição para `cored` em 176.978, com 14 vidas.

## Trecho da partida iniciada em New Game

O estado [slr2](../analysis/campaign-drive/ng/slr2/438041.ps2st) começa em `corea`, no quadro 438.041, com 28 vidas. A animação dos soldados e o ciclo das plataformas mudaram em relação a `rpi0`. O trecho [ng-coreb](../analysis/campaign-drive/ice-proof/ng-coreb/route.padlog) entra em `coreb` em 443.956, ganha uma vida em 444.389 e encaixa a terceira esfera em 451.697. A trajetória desta esfera passa entre as caixas de nitro em X 62 e 66. Crash chega por trás dela, perto de X 63,74 e Z 84,5, e segue na direção de Z 97,4.

O registro [ng-corec](../analysis/campaign-drive/ice-proof/ng-corec/route.padlog) repete todo o trecho anterior e entra em `corec` em 452.183. Crash aciona os quatro fusíveis em 457.911, 458.330, 458.770 e 459.253. As investidas sucessivas contra os soldados terminam em 465.500 e a placa baixa em 465.753. A travessia da última ponte termina na caixa de controle em 466.506. O teste encerra três quadros antes de entrar em `cored`, em 466.674, na posição `(-150.033, 0.000, 104.505)`, com 29 vidas.

Na gravação [ng-cored](../analysis/campaign-drive/ice-proof/ng-cored/route.padlog), a travessia da porta começa após uma espera adicional. A área `cored` entra em 466.806. Crash acerta o soldado com lança-chamas em 467.256, aciona duas placas em 468.594 e 475.278 e pega o cristal em 480.178. No último salto sobre as plataformas, o segundo toque de X foi adiado em 11 quadros para desviar do disparo de um soldado. Crash entra em `pretreas` em 480.297 e termina em 480.317 na posição `(-14.483, 0.000, -119.714)`.

### Do cofre até a volta ao laboratório

A [gravação ng-to-credits](../analysis/campaign-drive/ice-proof/ng-to-credits/route.padlog) mantém todos os comandos de `ng-cored` até 480.317. Crash encaixa as três esferas de `pretreas` em 480.649, 485.241 e 487.345. O detonador é acionado em 481.401. A cena em `treasure` é ativada em 488.295. A caixa de controle de `afttreas` é atingida em 490.745 e o chefe carrega o comportamento 5721 em 491.216.

No [registro contínuo](../analysis/campaign-drive/ice-proof/ng-to-credits/err.log), a abertura da luta começa em 493.034. Nina assume em 493.598 e derruba seis geradores, três com a mão extensível e três por contato. Cortex assume em 497.608 e registra 128 impactos de `CORTEXLASER` entre 497.776 e 499.817. Mecha Bandicoot assume em 500.454. São 155 disparos do comportamento 5561 entre 500.734 e 502.904. A cena de encerramento começa em 502.908. Com `--skip-movies`, a partida entra em `Credits` em 503.617 e retorna a `Playing` no laboratório em 517.777.

O [diagnóstico auxiliar de Mecha](../analysis/campaign-drive/ice-explore/nrb04/err.log) amostrou o grafo 5729 a cada dois quadros a partir do estado de 500.463. O punho já estava a 5,28 unidades de altura em 500.520. O registro mostra os nós 5, 6, 7 e 8 em 500.756, 501.592, 502.256 e 502.874. O controle executa três sequências de esquiva. As duas primeiras começam para a direita em 500.992 e 501.819, voltam para a esquerda e avançam. A terceira começa para a esquerda em 502.440, volta para a direita e avança. Esta gravação ainda usa o executável anterior à correção de `restSeconds`.

As gravações `ng-` usam `--config none` e mantêm os números absolutos dos quadros. A prova de 438.042 a 518.300 inclui 80.259 quadros e 62.353 amostras em `Playing`. Não houve reinícios ou mortes. A única mudança no contador de vidas foi o aumento de 28 para 29 em 444.389. A posição final em `labext` é `(79.003, -99.094, 19.162)`. A reprodução desde o começo da campanha precisa incluir os comandos anteriores ao estado de 438.041.

## Reprodução

Na raiz do projeto, `python tools/ice_replays.py` verifica os resultados, os estados de entrada, os eventos e as transições registrados. A verificação compara a ordem das passagens, inclusive retornos à mesma área, e exige que não haja queda no contador de vidas, reinícios ou eventos de morte de Crash e Cortex. O [índice](../analysis/campaign-drive/ice-proof/checks.json) contém os hashes SHA-256 do executável de PC, dos estados e das gravações. Cada subdiretório contém o arquivo de controle, o comando utilizado em `result.json` e o registro `err.log`. 

Para repetir o teste com os arquivos locais, use `python tools/ice_replays.py --rerun nova_rodada`. Para uma só gravação, acrescente `--route uka-to-lab`, por exemplo. Use um nome de pasta novo. A execução usa a ISO americana local e `PC/TwinsanityRust.exe` em modo determinístico, sem áudio ou desenho na tela. O executável usa a camada nativa de PC. Este teste não valida a execução direta da tradução estática americana, a saída gráfica, o áudio ou a campanha inteira em uma única partida. Os diretórios em `ice-explore` registram ensaios de rota, inclusive falhas, e são separados das gravações aprovadas.
