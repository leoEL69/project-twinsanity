# Crash Twinsanity • validação do port para PC

## RC05 instalada

As duas partidas contínuas passaram pelos 23 capítulos e voltaram ao laboratório depois dos créditos. Uma usou os textos em inglês e a outra em português, ambas com o banco de voz em inglês. O seletor também foi testado pelo menu nos dois sentidos, com fechamento e reabertura para conferir a preferência gravada.

| Medida | EN | PT-BR |
|---|---:|---:|
| Critérios atendidos na campanha | 19 de 19 | 20 de 20 |
| Entradas gravadas | 159.601 | 159.601 |
| Amostras do jogador | 517.021 | 517.021 |
| Caminhos de área distintos | 123 | 123 |
| Transições observadas | 138 | 138 |
| Vidas no fim da partida | 29 | 29 |
| Mortes, reinícios e restaurações de estado | 0 | 0 |

O teste em português acrescenta uma verificação de idioma. Os comandos, os 518 blocos de movimento, as mudanças de área e os marcos coincidiram. Em ambas as partidas, Novo Jogo começou no ciclo 2.397, os créditos em 503.617 e o retorno ao laboratório em 517.775. As gravações terminaram no ciclo 518.300. A reprodução usou cartões vazios separados, comandos gravados e o mesmo arquivo de jogo da instalação, verificado por SHA-256.

A campanha foi acelerada com a saída 3D, os vídeos pré-renderizados e a saída de áudio desativados. Os [ensaios em tempo real](desempenho.md) usaram o jogo visível e som ativo em trechos selecionados. Cada uma das 517.021 amostras de movimento também coincidiu com a rota de referência da RC04. A gravação não cobre todos os colecionáveis, espaços de salvamento, finais de cena nem combinações de comandos.

A câmera livre, os ícones de janela e as capturas de menu e praia foram conferidos separadamente. Os testes de tela e proporção passaram em 18 verificações de geometria, 29 de execução e 22 de resultado esperado. Os cartões e as configurações anteriores do jogador mantiveram os mesmos hashes.

Os resultados locais ficam em `analysis/rc05/campanha-en/report.json`, `analysis/rc05/campanha-pt/report.json` e `analysis/rc05/verification.json`. A auditoria final confirmou os 29 critérios da versão. O pacote instalado tem SHA-256 `a6489f62674b671327ed3dd21cccea2d00688ea54cc428175e7ab944312d5069`.

## Referência histórica da RC04

**A RC04 completou os 23 capítulos em uma partida contínua.** O teste partiu do título, selecionou New Game em um cartão vazio, completou a luta final, chegou aos créditos e devolveu o controle no laboratório. O contador passou de 5 para 29 vidas. O registro tem 517.021 amostras do jogador, nenhuma morte, nenhum reinício e nenhuma restauração de estado. As 19 verificações da campanha passaram.

Usei comandos de controle gravados e um cartão de teste isolado. O jogo leu o disco incorporado ao executável. A reprodução não usou comandos para liberar objetivos ou mudar de fase. Para acelerar o teste, desativei o desenho 3D, a saída de áudio e a reprodução de vídeos pré-renderizados. Esse percurso confirma a progressão da história pela rota testada. Ele não cobre todos os colecionáveis, combinações de comandos e cenas, nem serve para medir FPS no monitor.

### Marcos da partida contínua da RC04

| Evento | Ciclo da simulação |
|---|---:|
| Seleção de New Game | 2.397 |
| Entrada na região de gelo | 115.381 |
| High Seas | 189.404 |
| Boiler Room Doom | 243.740 |
| Telhados com Nina | 347.009 |
| Travessia do Psicotrão para a dimensão alternativa | 393.565 |
| Início de Rockslide Rumble | 400.890 |
| Entrada em Ant Agony | 437.613 |
| Sala do tesouro | 487.989 |
| Arena do chefe final | 492.342 |
| Créditos | 503.617 |
| Retorno ao laboratório | 517.775 |
| Controle liberado | 517.777 |
| Última amostra, em pé, no chão e com 29 vidas | 518.300 |

O roteiro de referência exige 137 transições em 120 nomes curtos de área. O registro da partida contém 138 transições em 123 caminhos distintos. As duas dimensões reutilizam os nomes `psycho`, `ptexit` e `labext`. A passagem do Psicotrão da região de gelo para o da dimensão alternativa aparece como uma transição adicional no caminho completo. O verificador conferiu também essa passagem.

A prova está em `analysis/rc04/campaign/report.json`. A segunda conferência releu os eventos, comparou a sequência de comandos e os resumos de blocos da partida, conferiu os arquivos da instalação e guardou o resultado em `analysis/rc04/verification.json`. As 14 verificações passaram. Os primeiros 244.000 ciclos também coincidiram com o trecho de referência nos blocos comparados.

| Arquivo conferido | SHA-256 |
|---|---|
| `PC\Crash Twinsanity.exe` | `4865fc54842de161b5adfb92a458ea05e532894cbce3f26a4b75cd27717b5441` |
| `analysis/campaign-start/new-game.padlog` | `17cd08d19abba66d7cabb277fe2e12cb60fc6176c98097033dca0bbe31a108d5` |

### Câmera, apresentação e som na RC04

- A câmera livre acompanha o analógico nos dois eixos. Em 30 ciclos na praia, direita e esquerda giraram a visão 42,54° em cada direção. Para cima, a visão subiu 18,79°. Para baixo, desceu 20,99°. O teste usa entradas gravadas. Câmeras dirigidas pelo roteiro têm controles próprios.
- A projeção 16:9 abre o campo de visão. Os testes de cenário, interface, pausa, logo e abertura passaram em 18 verificações de geometria, 29 de execução e 22 de comportamento esperado. O jogo abre em tela cheia sem bordas, com resolução interna 2× e filtro bilinear. Os filmes mantêm a proporção original e podem mostrar barras. A captura foi feita em uma superfície de teste. Não houve inspeção do monitor físico do jogador.
- O ícone do arquivo tem oito tamanhos. Comparei as imagens e máscaras de 16 × 16 e 32 × 32 pixels que o Windows recebeu da janela oculta com as do ícone do executável. As duas coincidiram. Resultado em `analysis/rc04/icon/report.json`.
- A cena que bloqueava o controle em High Seas voltou a funcionar nas três variações de entrada. Na rota que travava, a cena iniciou no ciclo 189.359 e devolveu o controle em 190.674. O conserto mantém Cortex junto da transição de área no fim da descida.
- O ajuste de volume de Tiki Mon agora limita o ganho antes de converter para o formato inteiro. O registro até o ciclo 187.580 contém 13.535 pedidos de som e nenhuma recusa. A contagem não confirma a mixagem audível. O efeito de reverberação e a sincronização ainda precisam de revisão.
- A inicialização do tempo de repouso da mira do robô foi corrigida. O tempo de espera de 15,41 segundos ocorreu numa gravação anterior. O percurso de teste inclui esquivas e disparos até o encerramento.

As evidências ficam em `analysis/rc04/freecam`, `screen`, `visual`, `softlock` e `bench`. Os ensaios de apresentação que usam o estado da praia foram feitos com o executável instalado. Nos testes de diagnóstico e de desempenho, o programa antes de anexar o disco foi conferido byte a byte com a parte executável do pacote.

### Ensaio histórico de FPS na RC04

A irregularidade na exibição motivou a revisão do controle de apresentação na RC05. Foram medidos 840 ciclos de uma sequência curta em janela oculta no Ryzen 7 5700X3D com Radeon RX 9060 XT. O ensaio usa saída de áudio virtual, escala 2× e filtro bilinear.

| Limite | Quadros apresentados por segundo | Lógica por segundo | Tempo de atualização no percentil 99 |
|---:|---:|---:|---:|
| 60 | 59,94 | 60,01 Hz | 5,26 ms |
| 120 | 119,05 | 60,00 Hz | 8,11 ms |
| 144 | 143,06 | 60,01 Hz | 5,95 ms |

A última coluna mede a atualização da lógica. As medições com o monitor e o áudio real foram feitas na RC05 e aparecem no [relatório de desempenho](desempenho.md). A posição final diferiu em aproximadamente 0,12 unidade entre os ensaios de 60 e 120 FPS. O teste curto não explica a causa dessa diferença. Acima de 60 FPS há interpolação. O desempenho de máquinas mais modestas continua em aberto.

## Histórico dos testes anteriores às correções

Os primeiros testes atravessaram os 23 capítulos em cinco sessões que se sobrepõem. A sequência cobriu 137 transições em 120 áreas. Esses resultados descrevem a versão de desenvolvimento. Alguns problemas relatados nas seções abaixo já foram corrigidos no pacote atual, conforme registrado acima.

O executável usado nas sessões anteriores foi `PC\TwinsanityRust.exe`, SHA-256 `cd2a2adee14d6306fcf3e18998671bb3c21606eec2521d00a4bb3cbd1e4695ab`. Essa versão lia a ISO americana local. Os testes a seguir reproduzem comandos do controle em pastas isoladas. Preservam os saves do jogador.

| Percurso | Resultado comprovado | Limite da prova |
|---|---|---|
| New Game → Uka Uka → Slip Slide → High Seas | 190.801 ciclos sem mortes nem reinícios. Passou por Tiki Mon, pela viagem de barco e pelas engrenagens de Ice Climb. Venceu Uka Uka e passou pelo Psicotrão e completou Slip Slide. A cena de Dingodile terminou no ciclo 190.679. | O teste começou com cartão vazio e usou os padrões do motor. A direção na descida ainda precisa ser conferida com a configuração instalada. |
| High Seas → laboratório → Academia → Boiler Room Doom | Os percursos `chship5` e `chship6` continuaram a partida até o ciclo 244.110, sem mortes nem reinícios. N. Gin, a fuga da morsa, N. Brio e N. Tropy, o Psicotrão e a viagem de dirigível foram concluídos. | Uma nova execução desde o título confirmou as 242.831 amostras de jogador, sem restaurações intermediárias. O ensaio pulou os filmes e desligou o áudio. |
| Caldeiras → Dingodile → Academia | A reprodução desde a entrada das caldeiras até a arena de Dingodile teve 43.135 amostras idênticas, sem perder vidas, até 287.245. Nos trechos seguintes, a cena de vitória começou em 298.068. O controle foi devolvido a caminho do elevador em 298.634. A partida chegou à biblioteca em 308.908 e ao controle de Cortex em 317.207. | Testes por trechos da mesma partida. A partida contínua da RC04 passou pelo mesmo trecho. |
| Classroom Chaos → Rooftop Rampage | Na mesma partida desde New Game, o controle passou para Nina. A rota alcançou o quinto setor dos telhados em 361.164. | O teste da campanha usa gravações de comandos e estados intermediários. |
| Salvar e carregar em Iceberg Lab | O menu confirmou a gravação. Uma nova sessão carregou o slot e devolveu o controle no checkpoint. A leitura preservou os bytes do cartão. | O teste de gravação usou uma cópia isolada da partida no ciclo 115.800. O slot indicou 16%, três cristais e 14 vidas em reserva. |
| Doc Amok → Totem Hokum → fazendeiro | 11 áreas. Os 35.634 registros comparáveis coincidiram, incluindo 15 ações com Cortex e o evento de conclusão de Whack-a-Worm. | Começa por Load Game em cartão de teste. |
| Região do gelo | Uma gravação liga a luta de Uka Uka à descida completa de Slip Slide e ao início de High Seas. Outra cobriu N. Gin, a fuga, N. Brio e N. Tropy até a volta ao laboratório. Um terceiro percurso passou pelo dirigível e pela Academia até as caldeiras. | Usam entradas preparadas para cada trecho. |
| High Seas → laboratório → dirigível | Do ciclo 3.200 ao 54.500, sem morte nem reinício. O retorno ao Psicotrão e o encontro com Coco liberaram a plataforma de embarque. Foram registrados dois acertos no combate aéreo. | O estado inicial foi criado em High Seas. A continuação do combate está em outra gravação. |
| Boiler Room Doom | 43.151 amostras coincidiram de Load Game até a entrada do setor de Dingodile. Inclui 14 válvulas, quatro interruptores de Cortex e as duas passagens pela máquina de retirar a cápsula. | O ensaio de 43.151 amostras termina antes da luta. |
| Boiler Room Doom → Dingodile → elevador | 54.794 amostras coincidiram. Crash pegou o cristal, venceu os quatro ciclos da luta e chegou ao checkpoint de saída com cinco vidas. | A rota parte do começo do capítulo 15. Inclui o ensaio das 43.151 amostras. |
| Caldeiras → Classroom Chaos | A gravação `boiler-classroom` prolongou os dois testes anteriores até a segunda sala de aula. Foram 57.549 amostras coincidentes, sem perder vidas, incluindo a volta pelo elevador, o pátio e o detonador das caixas Nitro. | O jogador precisa aguardar o elevador cobrir o ácido. O período observado foi de aproximadamente seis segundos. |
| Dingodile → Classroom Chaos → Madame Amberly | 97.080 ciclos, os cinco setores de telhados com Nina, a perseguição do ônibus e a vitória sobre Madame Amberly com 11 vidas restantes. | Começou em cartão do capítulo 15, na luta de Dingodile. |
| Dingodile → início de Rockslide Rumble | O percurso anterior foi estendido para 113.930 ciclos, 39 caminhos de setor, 12 vidas no fim. Inclui a volta de dirigível, o Psicotrão e o encontro com Evil Crash. | O teste termina no começo da descida. |
| Rockslide Rumble → ilha | A gravação `rock-island` atravessou cinco setores da descida, o túnel de saída e a entrada da ilha. As 17.144 amostras coincidiram. O contador passou de cinco a sete vidas, sem mortes. | O percurso começa por Load Game no capítulo 20 e inclui o trecho de `rock-slide`. |
| Rockslide Rumble → casa de Evil Crash → início da perseguição | A gravação `rock-doc` inclui o trecho anterior, a cena da casa e o caminho até a entrada de `altdoc`. As 21.791 amostras coincidiram sem perda de vidas. | A perseguição em si é testada a partir do capítulo 21. |
| Início de Rockslide → perseguição de Evil Crash → Ant Agony | As 34.642 amostras de posição, morte, sala e estado coincidiram. A dupla completou as cinco áreas de descida, a ilha e os três trechos de perseguição até a entrada da fortaleza. | A gravação começou no estado salvo em Rockslide durante o teste de Dingodile, no ciclo 113.809. |
| Perseguição de Evil Crash → Ant Agony | A gravação `chase-core` atravessou os três setores da perseguição, pegou o cristal, abriu o portão e entrou em `corea`. As 19.468 amostras coincidiram sem reinício e com cinco vidas. Inclui as 14.398 amostras de `evil-crash` e as 9.798 de `doc-pistons`. | O cartão de teste começa no capítulo 21. A entrada na fortaleza não comprova a travessia completa de Ant Agony. |
| Ant Agony → sala do tesouro → arena final | O replay `ant-agony` passou pelos quatro setores principais, obteve o cristal no ciclo 43.524, encaixou as duas esferas, atravessou o tesouro e chegou à arena no ciclo 54.502. O teste termina em 55.000 sem mortes. | Começou pelo cartão do capítulo 22. O percurso ampliado até os créditos está na linha seguinte. |
| Ant Agony → créditos → laboratório | A gravação contínua do capítulo 22 chegou ao laboratório no ciclo 78.723 e acabou em 79.220, sem mortes. No chefe final, Nina destruiu seis geradores, Cortex acertou 128 impactos e o robô deu 31 tiros. | Começou em cartão de teste e pulou os vídeos pré-renderizados. |
| Fim da história | As três partes da luta final foram concluídas. A sequência de encerramento chegou aos créditos e à retomada no laboratório. | Começou em cartão do capítulo 23. O progresso desde o início foi conferido depois na RC04. |

O verificador em `tools/campaign_order.py` confere a sequência de salas no registro de cada processo e a identidade da área nas duas pontas de cada junção. As junções são entrada das caldeiras, arena de Dingodile, início de Rockslide e entrada de Ant Agony. Nenhuma das cinco execuções selecionadas perdeu vidas ou usou comandos para liberar objetivos. As junções não comprovam que todos os objetos e estados da história sejam os mesmos nos dois lados. A lista fica em `analysis/campaign-start/segments.json`.

As sequências sobrepostas não devem ser somadas para estimar um percentual. A cobertura das 8.692 funções identificadas no ELF americano é uma medida de tradução estática. O módulo jogável tem uma base de código própria, derivada da versão europeia. Comparar o comportamento com o disco americano continua sendo uma etapa separada.

### Perda de controle na entrada de High Seas na versão anterior

Duas tentativas partiram do mesmo ponto de Slip Slide, com 17 vidas. Na primeira, a cena de Dingodile começou no ciclo 189.359. O jogo continuava em cena no ciclo 195.000, **94,02 segundos** depois. A pausa respondia. Na segunda, o analógico foi para a esquerda no fim da descida e o comando para a frente começou três ciclos antes. A cena começou em 189.432 e devolveu o controle em 190.679, após **20,78 segundos**.

Quando a cena não terminou, Cortex recebeu o comando 715 na área anterior e o comando 6261 não apareceu no registro. Na tentativa bem-sucedida, os dois comandos ocorreram em High Seas. No trecho com falha, o jogo para de atualizar o roteiro de Cortex quando ele fica duas áreas atrás. A solicitação para iniciar a ação 6261 se perde e o diretor da cena continua esperando a resposta. O diagnóstico está em `analysis/campaign-start/softlock/diagnose.md`. A correção na RC04 trata a passagem de Cortex pelo portal. Falta comparar essa situação com o PS2.

Uma terceira variante chamada `one-tick` mantém todos os comandos da tentativa com falha, exceto o analógico esquerdo totalmente à esquerda no ciclo 187.758. A cena começou em 189.352 e terminou em 190.600, após 20,80 s. Esse teste isola uma diferença de um ciclo, sem exigir que um jogador acerte esse instante para progredir. As três rotas foram repetidas com sucesso na RC04.

Comparei as duas compilações desde o título, sem carregar estados intermediários. Na rota que travou, os **193.721 registros** até o ciclo 195.000 coincidiram entre C++ e Rust. Na rota que terminou a cena, coincidiram todos os **189.522 registros** até o ciclo 190.801. A comparação em `tools/check_highseas.py` inclui posição, câmera, sala e estado. A coincidência indica que a falha não é exclusiva do módulo Rust. Os dois executáveis usam o mesmo motor de PC.

As três sequências de controle estão em `analysis/campaign-start/softlock`. O script `repro.py` usa um cartão de teste. A opção `--case all` executa as três variantes. A opção `--cold` reproduz a partida desde o título. O campo `playing` indica se o jogo devolveu o controle.

### Câmera na praia antes da correção

Com Crash parado, mantive cada posição do analógico direito por 30 ciclos e comparei o vetor de visão com o de repouso. Na versão anterior às melhorias, a direita girou a visão 42,54° para a esquerda e a esquerda girou 42,54° para a direita. Empurrar para cima fez a visão descer 20,99°. Empurrar para baixo fez subir 18,79°. Os cinco testes estão em `analysis/campaign-start/camera/before/report.json`. O sinal dos eixos brutos do controle estava correto. A inversão acontece no cálculo da câmera que segue o personagem. O comportamento na perseguição é um caso separado.

### Direção na perseguição da morsa

Logo após a cena de N. Gin, a câmera apontou em direções separadas por **171,9°** dependendo da entrada. Fiz quatro ensaios com a mesma sequência de 1.143 comandos, variando a origem da partida e a configuração da descida. Nos dois ensaios vindos do capítulo, mover o analógico esquerdo para baixo acelerou Crash no sentido da fuga. Nos dois vindos da campanha, esse comando o levou para a morsa. A opção da descida não mudou o resultado em nenhum dos estados.

A partida continuou sem morte ao mudar o sentido do movimento. Ainda falta isolar a causa da diferença de enquadramento. Esse caso é separado da inversão da câmera livre no analógico direito. O roteiro e os registros ficam em `analysis/campaign-start/walrus`.

### Checkpoint nas plataformas de Boiler Room Doom

A gravação de controle `boiler-retry` foi reproduzida sem carregar estados intermediários. O salto de saída da segunda plataforma giratória terminou em queda. É uma tentativa de referência para medir a repetição. O teste isolado não demonstra um defeito de colisão.

| Ciclo | Acontecimento |
|---:|---|
| 12.875 | A caixa de checkpoint em `boiler_x` foi ativada. |
| 13.966 | Primeiro registro de morte após o salto. |
| 14.061 | O contador baixou de cinco para quatro. |
| 14.097 | O jogo iniciou a reposição da dupla. |
| 14.100 | O jogo voltou ao estado de controle no mesmo setor, junto à caixa de checkpoint. |

A 60 ciclos por segundo, foram 18,18 s do checkpoint à queda e 2,23 s da queda ao retorno ao estado jogável. São tempos da simulação. A execução automatizada não mede a espera real de uma pessoa nem quanto ela demora para refazer o salto. No replay `boiler-bridge`, o salto terminou na plataforma e a dupla alcançou a próxima caixa sem perder vidas. Os dois resultados se repetiram em sessões independentes.

O verificador observa o estado de morte, o contador de vidas, os reinícios e eventos de falha de Crash e Cortex. Em uma tentativa nos canos, a queda de Cortex provocou um reinício enquanto o indicador de morte de Crash permaneceu zerado. Por isso uma partida com zero mortes registradas só passa quando as demais verificações também forem atendidas.

### Checkpoint das quatro válvulas em Boiler Room Doom

O replay `boiler-valve-retry` repetiu as 26.801 amostras da rota até o retorno do controle. Depois de abrir o checkpoint em `boiler_4` no ciclo 21.168, Crash acionou as quatro válvulas e caiu no caminho de volta, antes de liberar Cortex. O jogo registrou a morte em 27.857, descontou uma vida em 27.952 e retomou o controle em 27.991. Na recarga, os três segmentos de tubo voltaram ao estado inicial e Cortex reapareceu fora da tubulação.

A tentativa durou **1 min 51,48 s** entre o checkpoint e a queda, incluindo esperas do roteiro. A retomada em si levou 2,23 s. A principal questão para o remaster é quanto do quebra-cabeça precisa ser refeito. Testar uma retomada após a quarta válvula, mantendo os tubos alinhados e Cortex na posição correta. Conferir se é possível concluir a sala, morrer de novo e prosseguir sem reativar as quatro válvulas nem duplicar recompensas.

### Ponte depois das oito válvulas

Na quinta sala, a tentativa `boiler-late-retry` ativou o checkpoint no ciclo 31.022 e o interruptor de Cortex em 43.509. A ponte começou a se mover em 43.510. Crash caiu e o jogo registrou a morte em 43.563, descontou uma vida em 43.658 e devolveu o controle na entrada em 43.697. Os dois segmentos retos voltaram ao estado inicial. Foram **3 min 29,02 s** entre a caixa e a queda, com as esperas incluídas, e 2,23 s até o retorno. A reprodução coincidiu com as 42.511 amostras do percurso.

Na tentativa `boiler-rooms`, Crash se afastou da borda enquanto a ponte se movia e atravessou com Cortex até o setor da luta. Para a revisão dos checkpoints, testar uma retomada em piso firme após a saída de Cortex da cápsula, antes de arremessá-lo. Revisar o contato da ponte em movimento com o personagem. Os registros ainda não permitem atribuir a queda a um erro de colisão.

### Retomada na descida de Rockslide Rumble

Nos testes `rock-nitro` e `rock-turn`, a dupla atingiu uma caixa de Nitro no ciclo 8.791. O controle voltou em 8.995. Com o analógico em repouso, o jogo registrou outras colisões em 9.151, 9.511 e 9.871. Após cada retorno ao controle foram **156 ciclos, ou 2,60 s**, até a colisão seguinte. A última tentativa termina antes da reposição da dupla. Não se deve contar quatro vidas perdidas no registro de três descontos.

A segunda gravação desviou o analógico esquerdo no ciclo 9.073 e voltou ao centro em 9.147. Com o mesmo cartão e a mesma trajetória inicial, a dupla passou do obstáculo e chegou ao ciclo 9.290. A reprodução confirmou 8.464 amostras na primeira tentativa e 7.864 na segunda, sem divergência. O teste mostra uma rota de saída. Para avaliar se a retomada é justa, medir em vídeo quando as caixas se tornam visíveis e quanto tempo resta para escolher uma direção.

### Áudio da versão de referência

Foram executados oito testes com saída virtual SDL. Repetir um trecho parado produziu os mesmos dados de áudio. No teste de salto e no de giro, as amostras começaram a diferir do repouso dois ciclos após cada comando. A cena do laboratório, o encerramento, os dois filmes de teste e os créditos produziram áudio. Isso mede o sinal do mixer e da saída virtual. Ainda é preciso ouvir as cenas e comparar os efeitos com o jogo original.

Na partida que foi do título às caldeiras, o motor registrou 670 pedidos de reverberação sem aplicar o efeito. O mixer recusou o som 603 três vezes no ataque de Tiki Mon, nos ciclos 105.055, 107.575 e 110.082. O roteiro pede volume 2,5. Depois da multiplicação por 16.383 o valor inteiro 40.957, lido com sinal em 16 bits, se torna −24.579. A análise do motor mostra a causa da recusa. Ainda falta comparar a reprodução com o console. No teste com ritmo real, o ajuste da fila descartou 4.992 amostras estéreo. Falta verificar se isso é audível na saída física. Dados em `analysis/campaign-start/audio/proof/report.json` e `analysis/campaign-start/journey22/stderr.log`.

### Mira no chefe final antes da correção

Em uma partida que chegou à fortaleza pela perseguição, os primeiros disparos do Mecha atingiram o chão. O estado salvo antes da luta mostrou um temporizador de mira de 15,41 segundos. Após esquivar e esperar o realinhamento, a partida terminou com os créditos em 81.878 e a volta ao laboratório em 96.038. O registro de `dec-to-credits` contém 88 disparos. A outra tentativa iniciada direto no capítulo 22 teve 31. A duração e a posição inicial são relevantes para reproduzir o problema.

### Desempenho da versão de referência

Teste curto na praia com renderização OpenGL em janela oculta, Ryzen 7 5700X3D e Radeon RX 9060 XT. A interpolação foi habilitada na cópia da configuração do teste. A configuração do jogador foi preservada. O áudio usou uma saída de teste.

| Limite de exibição | FPS medidos | Lógica do jogo | Tempo de atualização no percentil 99 |
|---:|---:|---:|---:|
| 60 | 59,93 | 60,00 Hz | 5,72 ms |
| 120 | 119,94 | 60,00 Hz | 5,33 ms |
| 144 | 143,70 | 60,01 Hz | 6,72 ms |
| 240 | 236,52 | 60,01 Hz | 7,33 ms |

As 840 amostras do percurso e quatro impressões digitais de quadros coincidiram em todos os limites. O motor indicou cerca de 3,3 ms de latência de apresentação a 60 FPS e 24 a 25 ms nos modos acima de 60. Falta medir o atraso do controle até a imagem em tela cheia. Antes de escolher o padrão, repetir o ensaio em hardware modesto, com cenas mais pesadas e áudio real. A taxa de atualização lógica e o tempo de apresentação são medidas diferentes.

## Como conferir no projeto

Na raiz do projeto, estes comandos conferem o pacote, os índices da edição americana, a gravação da campanha, os cinco percursos históricos e as vinte rotas complementares. O verificador da versão instalada lê os registros e compara a gravação com o resultado anterior. Ele não executa o jogo.

```powershell
python -B tools/audit_pc.py
python -B tools/us_coverage.py
python -B tools/verify_release.py
python -B tools/campaign_order.py
python -B tools/ice_replays.py
```

Para repetir a campanha com o executável instalado, escolha um diretório de saída novo. Essa execução ignora os controles físicos e usa um cartão vazio em uma pasta de teste. O argumento `--embedded` seleciona os dados do jogo no executável. A partida normal usa os ajustes do jogador. A execução determinística usa ajustes de referência, pula os filmes pré-renderizados e desliga a saída de áudio e o desenho 3D.

```powershell
python -B tools/campaign_proof.py --embedded --exe "PC/Crash Twinsanity.exe" --padlog analysis/campaign-start/new-game.padlog --stop-at 518300 --finish return --out analysis/repeticao-01
python -B tools/verify_release.py --campaign analysis/repeticao-01
python -B tools/campaign_proof.py --embedded --exe "PC/Crash Twinsanity.exe" --padlog analysis/campaign-start/new-game.padlog --stop-at 518300 --finish return --text-language portuguese --out analysis/repeticao-pt-01
```

O verificador com `--campaign` compara o teste em inglês fornecido com a campanha em português registrada em `analysis/rc05/campanha-pt`. Para uma nova comparação, confira os blocos de movimento, as transições e os marcos nos dois relatórios criados pelo comando de campanha.

Para repetir o teste de ícones em uma pasta nova, execute `python -B tools/test_window_icons.py --out analysis/icones-01`. O teste abre uma janela oculta, lê os ícones da janela do próprio jogo e encerra a partida automaticamente.

### Arquivos de regressão

Os replays por capítulo usam versões específicas do jogo. Para repetir esses testes antigos, o executável anterior está no backup local da versão anterior, em `PC\TwinsanityRust.exe`. Os arquivos `analysis/historico-testes.zip` e `analysis/regressao-legado.zip` conservam comandos, relatórios e dados de comparação. Os arquivos compactados guardam os caminhos relativos à pasta `analysis`. Eles não são necessários para jogar. Para examinar uma tentativa, extraia apenas os dados dela em uma pasta separada. Para comparar o trecho de High Seas com a RC03, restaure os logs correspondentes de `regressao-legado.zip` nos caminhos originais, sem sobrescrever arquivos novos.

A maioria dos estados temporários, as cópias de cartões de teste, os mapas de colisão descartáveis e as imagens intermediárias foram removidos. As instruções históricas que esperavam as pastas de tentativas originais podem exigir a recriação da tentativa. Os comandos acima usam as provas mantidas nesta versão.

Para orientar os percursos, foram consultados o [guia no SuperCheats](https://www.supercheats.com/playstation2/walkthroughs/crashtwinsanity-walkthrough02.txt) e a [discussão de estratégias no GameFAQs](https://gamefaqs.gamespot.com/ps2/920120-crash-twinsanity/answers/150907-what-is-the-best-strategy-for-nsanity-island). As medições acima vêm de execuções locais.

