# Retomadas de fase e câmera

Ensaios com a edição americana (SLUS-20909, 60 ciclos por segundo) no PC. Os testes usam comandos gravados, sem janela, saída de áudio ou dispositivos de entrada do sistema. As campanhas de referência usam relógio determinístico. Alguns trechos curtos também usam o relógio de uma partida normal. Os cartões, quando usados, são cópias de teste separadas dos arquivos do jogador. Nos registros, `b` identifica o ciclo da simulação.

A compilação integrada aqui é `analysis/rc06/integrada/TwinsanityRust.exe`, com SHA-256 `924e6fdb4869fee56c6306481bd168d85fc13b4fd0a7bba7aae6408691a3d70f`. Os testes usaram a ISO local separada do executável. Uma versão que incorpore o disco ou revise as legendas terá outro hash.

Na integrada, as 47 execuções chegaram ao ponto de parada previsto. Foram 18 na abertura e praia, quatro em Rockslide Rumble, três na fuga da morsa, 13 nas caldeiras e nove para a seleção automática dos ajustes. Permanecem fora deste ensaio o cartão pessoal, a resposta física do controle e a avaliação de imagem e som durante as retomadas.

## Retorno das cenas

Durante um vídeo ou uma cena compatível, segure **Options** no controle ou **Y** no teclado por aproximadamente 0,75 s. Soltar antes de completar cancela. Para pausar depois, solte o botão e aperte de novo. O atalho anterior em **X** ou **Espaço** continua funcionando onde já era aceito.

O contador usa o relógio do jogo. A meta são 6.750 unidades, equivalentes a 45 atualizações a 60 Hz ou 23 imagens a 30 Hz. Nas cenas do motor, a aceleração usa o fluxo de eventos existente e tem como alternativa devolver o controle ao roteiro. As restrições de pulo em sequências com dependências de carregamento continuam valendo.

Em `optic-bin` e na compilação integrada da RC06, o primeiro vídeo H01_A começou em b3559 e terminou em b5846, inclusive ao cancelar. Segurar o comando no começo, no meio e próximo do fim devolveu o controle em b3693, b4755 e b5809. Nas sete execuções da integrada, o jogo entrou na pausa do aviso de salvamento automático dois ciclos depois do retorno, inclusive ao assistir ao vídeo inteiro. Na cena da praia, o controle voltou em b3591 ao assistir ou cancelar, e em b3211, b3425 e b3554 ao confirmar. O teste de pausa separada após a cena funcionou em b3658. Em todos os casos houve no máximo uma confirmação por pressão.

Na compilação integrada da RC06, as 11 execuções da cena da praia repetiram os resultados anteriores. As três confirmações com **Options** produziram os mesmos registros de estado que o comando **X** enviado no ciclo correspondente. O controle voltou com o estado, a câmera e a música da simulação esperados. Soltar após 40 ciclos, com a barra em 88,8%, cancelou o comando. Iniciar a pressão a apenas 17 ciclos do fim também deixou a cena terminar.

Há duas diferenças ao comparar com a cena assistida até o fim. No salto inicial, a comparação estrita dos objetos distingue uma borboleta da praia. No salto pelo meio, a posição do personagem divergiu a partir de 273 ciclos (4,55 s) após o retorno do controle. Em cinco segundos de amostras, os desvios máximos foram de 0,185 unidade para o personagem e de 0,130 para a câmera. Os mesmos desvios ocorreram com **X**, sem diferença nas contagens, nos níveis, na música ou no estado da partida. Os registros de referência ficam em `analysis/rc06/skip/optic` e os da integrada, em `analysis/rc06/verificacao-retry/scenes`. A suíte cobre a abertura e a primeira cena e não avalia o som pelos alto-falantes nem o desenho das legendas.

## Rockslide Rumble

O desvio foi mantido como no jogo de origem. O controle neutro leva Crash e Cortex contra a segunda fileira de Nitro. Há tempo para um desvio leve à esquerda, inclusive depois que as caixas aparecem com clareza. A medição vale para a pista e a trajetória testadas.

A referência foi uma entrada de teste em `l10roids` com a dupla no tobogã, progresso 20 e direção `retail`. A primeira colisão veio em b3142. Depois dela, deixamos o analógico em repouso durante três retomadas consecutivas.

| Retomada em jogo | Colisão | Intervalo |
| ---: | ---: | ---: |
| 3346 | 3502 | 2,60 s |
| 3706 | 3861 | 2,58 s |
| 4065 | 4221 | 2,60 s |

Nas oito capturas sem janela a 16×9, a tela ainda estava preta em b3346. Em b3351 a imagem era escura. Em b3366 as partículas cobriam parte da pista. Em b3396 dava para distinguir uma fileira de Nitro perto do pilar e a seguinte mais ao fundo. Em b3426 elas já apareciam com clareza. Esses são marcos visuais de uma amostra de imagens, sem pretensão de medir o primeiro pixel visível.

Para repetir o desvio, incline o analógico esquerdo até aproximadamente metade do curso para a esquerda (X 64, Y 128 no arquivo de controle) e mantenha por 74 ciclos, cerca de 1,23 s. Deixe os outros comandos em repouso. O desvio iniciado 78 ciclos após a retomada passou. Repetimos com atrasos de 92, 105, 113, 120, 126, 127 e 128 ciclos e também passamos até b3640. Com 129 ciclos de atraso a dupla colidiu em b3504. Os atrasos de 130, 131, 132, 138 e 144 também falharam.

O último início bem-sucedido observado foi b3474, 2,13 s após recuperar o controle. Isso deixa **1,30 s** desde b3396 ou **0,80 s** desde b3426 para iniciar esse comando. A medida testa essa fileira, sem afirmar que a descida inteira pode ser feita sem outras correções.

Os registros locais estão em `analysis/rc06/skip/rockslide-suite`, `rockC`, `window*` e `rock-view/rock-nitro/harness`. O teste automatizado repetiu as três colisões e os desvios com atrasos 78, 128 e 129 no executável `optic-bin` e na compilação integrada da RC06. As quatro passagens da integrada ficaram em `analysis/rc06/verificacao-retry/rockslide`.

## A fuga da morsa

No começo de `gpa10`, a posição de Crash é (18,842 / 12,715 / −275,712). O capítulo avulso e a campanha colocaram a câmera em lados opostos na primeira amostra jogável, com aproximadamente 172° de diferença entre os vetores horizontais.

| Entrada na referência | Ciclo | Posição da câmera X / Y / Z | Direção X / Z |
| --- | ---: | --- | --- |
| Capítulo pelo cartão de teste | 3679 | 18,8 / 16,9 / −263,2 | 0,00 / −0,99 |
| Reinício do capítulo após captura | 4561 | 18,8 / 16,9 / −263,2 | 0,00 / −0,99 |
| Novo jogo após N. Gin | 212438 | 19,8 / 15,0 / −282,8 | −0,14 / +0,98 |

As posições e dimensões dos volumes de câmera coincidem nas duas entradas. Nos estados de diagnóstico de `optic-bin`, o campo de colisão `leftOut` de Crash estava nulo no capítulo. Na campanha ele apontava ao endereço `0x00eb97b0` que o primeiro gatilho de câmera ocupava então. A consulta `SkipInQuery` copiava esse valor para o segundo endereço a ignorar e impedia o gatilho de entrar na lista. No capítulo a lista tinha dois objetos e a câmera especial era selecionada. Na campanha só o outro objeto foi encontrado e o jogo conservou a câmera geral.

Uma exceção em `chunkscenery.cpp` admite o candidato se a instância viva for exclusivamente de câmera em `gpa10`, a consulta for de gatilhos do jogador e apenas a segunda exclusão coincidir. A rotina preserva as verificações de volume, prioridade, chão e estado do personagem. O endereço antigo é usado apenas para comparação. O campo do personagem, os obstáculos e os gatilhos de mensagens ficam intactos.

O reinício também depende da entrada legítima. Em um teste sem comandos na campanha de referência, a morsa alcançou Crash em b212565 e o controle voltou em `gpa09` em b213131, com uma vida a menos. No cartão de teste que já começa em `gpa10`, o reinício voltou à própria perseguição.

Com a correção ativa no executável `walrus-bin`, repetimos Novo jogo até b217650. Em b212438 a câmera coincidiu com a do capítulo, tanto na posição quanto na direção. O analógico em X 128, Y 255 levou Crash para longe da morsa, com velocidade (−0,013 / +8,999) em b212440. No segundo trecho a câmera continuou orientada para a perseguição, com direção (−0,02 / −0,98) em b214900. Reutilizamos os comandos da gravação `ice-proof/highseas-to-lab` a partir de b24631. Em 5.030 amostras até a entrada de `gpa11`, o maior desvio de posição entre as rotas foi 0,0032 unidade nas coordenadas arredondadas. A passagem sem mortes em b217467 ocorreu 19 ciclos antes da rota anterior.

A comparação com a opção desligada partiu de b211730, antes da troca de mapa, e reproduziu a direção antiga em b212438. O capítulo avulso manteve a câmera no reinício. Um carregamento de cartão real de jogador não foi testado. Os registros ficam em `analysis/rc06/skip/{suiteW,campaignW,walrus-off,directW/chapter}`.

Na integrada da RC06, as seis verificações de `analysis/rc06/verificacao-retry/walrus/report.json` passaram. As 216.371 linhas com posição do personagem e câmera de Novo jogo até b217650 coincidiram com a gravação de `campaignW`. Em b212440, a mesma entrada do analógico levou Crash a Z −275,563 com a correção e Z −275,860 sem ela. A primeira posição indica movimento para longe da morsa. A campanha com a correção chegou a `gpa11` em b217467 sem perder vidas.

## Boiler Room Doom

Os dois pontos intermediários valem só na visita atual. O sistema marca um piso fixo alcançado por Crash depois dos eventos da sala. Ao cair em um perigo, Crash retorna ali e o cenário permanece ativo. O jogo desconta a vida normalmente. A nova posição usa espaço do próprio ponto de controle em memória e a segunda posição temporária. O formato do cartão e a posição da caixa de origem permanecem intactos. O carregamento do cartão continua usando as caixas do jogo.

As quedas durante o deslocamento de Cortex, as mortes conjuntas, a falta de vidas, a saída do mapa e os estados incompatíveis usam o fluxo original. O código também recusa a retomada em operações de gravação. A espera pela inserção do cartão, que pode ficar ativa pela campanha inteira, não impede uma nova tentativa. Não houve simulação de gravação interrompida ou teste de fim de vidas.

### Alinhamento dos tubos

Na quarta sala, Cortex precisa estar na esfera. A rotina espera o temporizador e o alinhamento de três segmentos distintos, além da chegada a pé ao patamar depois da plataforma giratória. A tampa aberta invalida o ponto. Na partida sem quedas, a caixa foi marcada em b263650. A quarta válvula foi acionada em b268839 e o terceiro segmento alinhou em b268893. O piso de retorno foi alcançado em b269157, cerca de 91,8 s depois da caixa.

| Marco do teste com quedas | Ciclo | Vidas |
| --- | ---: | ---: |
| Primeira queda perto da placa | 270660 | 20 |
| Controle devolvido no patamar | 270794 | 19 |
| Segunda queda | 272457 | 19 |
| Controle devolvido no mesmo patamar | 272591 | 18 |
| Abertura da tampa pela placa de pressão | 274571 | 18 |
| Entrada em `boiler_5` | 277505 | 18 |

A tentativa seguinte fez o percurso das plataformas e empurrou Cortex pelo corredor. A última amostra dos atores em b277961 encontrou ambos na quinta sala. A comparação com o recurso desligado retornou à entrada (39,20 / 4,52 / 67,20) após a primeira queda. Com ele ligado, Crash retornou ao patamar (−25,12 / 8,80 / −9,43).

Testamos também a queda precoce antes do alinhamento, a queda no vazio sem animação de morte e a queda depois de abrir a tampa. Nos três casos, o controle retornou pela caixa nas duas configurações. O teste no vazio evita confundir a ausência de uma animação com uma partida sem perda de vida. A verificação compara o saldo de vidas e a posição.

### Ponte final

Na quinta sala, a saída de Cortex da esfera e a volta à posição de espera permitem guardar o patamar anterior ao arremesso. A caixa foi registrada em b273816. Na partida sem quedas a esfera se abriu em b285802 e o ponto foi marcado em b285907, cerca de 201,5 s depois da caixa. A posição de retorno é (−24,45 / −12,62 / 29,16). Com o recurso desligado, a queda devolve a dupla à entrada (38,40 / −3,20 / −32,00).

| Marco do teste com quedas | Ciclo | Vidas |
| --- | ---: | ---: |
| Primeira queda antes do arremesso | 286086 | 20 |
| Controle devolvido ao lado de Cortex | 286220 | 19 |
| Arremesso de Cortex | 286456 | 19 |
| Interruptor acionado e início do movimento da ponte | 286703 e 286704 | 19 |
| Segunda queda junto à ponte | 286849 | 19 |
| Controle devolvido no mesmo patamar | 286983 | 18 |
| Entrada em `boiler_6` após cruzar a ponte | 287643 | 18 |

A ponte ficou acionada após a segunda queda. Foi necessário voltar até Cortex, girar junto a ele e avançar com a dupla. Verificamos a presença dos dois na sexta sala, além da passagem de Crash pela porta. Um teste separado com queda em b286396, junto à ponte ainda se estendendo, também permitiu retomar e cruzar com ambos em b287115.

### Escopo da evidência

O percurso em português no executável `retry-bin` começou em Novo jogo e chegou à sexta sala em b286868 sem perder vidas. Os testes com quedas partiram de estados dessa execução e reproduziram apenas comandos de controle até a saída de cada sala. As duas salas com quedas são ramificações independentes. Não há uma única partida gravada com todas as quedas. Durante a preparação dos comandos usamos navegação por coordenadas. As provas finais usam somente os arquivos de controle gravados, sem intervenção na memória.

As rotas avulsas históricas `boiler-rooms` e `rock-nitro` divergiram antes dos pontos de interesse na versão de teste. A medição anterior de `boiler-retry` nas plataformas de `boiler_x` foi de 1.091 ciclos, aproximadamente 18,18 s, entre a caixa e a queda. Ela continua sendo uma referência anterior. Os novos pontos só se aplicam a `boiler_4` e `boiler_5`.

O relatório `analysis/rc06/skip/suiteB/report.json` reúne nove verificações. A partida base está em `campaignB` e os comandos adicionais em `routes/valves.padlog` e `routes/bridge.padlog`, dentro da mesma pasta de análise. Os resultados incluem a contagem de vidas, a sequência dos eventos e uma amostra final das salas de Crash e Cortex.

As nove verificações passaram novamente na integrada da RC06. Na partida sem quedas, as 286.241 linhas com posição do personagem e câmera até b287520 coincidiram com os registros de `campaignB`. Cada desvio começou com 20 vidas e terminou com 18, com ambos os personagens na sala seguinte. Os desvios chegaram à quinta e à sexta sala em b277505 e b287643, respectivamente. Os registros e os estados de teste dessa compilação ficam em `analysis/rc06/verificacao-retry/boiler`.

## Seleção automática dos ajustes

Na integrada, os três trechos abaixo passaram com o relógio da partida normal a 60 Hz. No modo determinístico sem opções, as mesmas entradas reproduziram o comportamento antigo. O modo speedrun também preservou as regras originais, mesmo com os dois ajustes solicitados.

| Amostra | Partida normal | Modo determinístico ou speedrun |
| --- | --- | --- |
| Fuga da morsa em b212438 | Câmera da perseguição, direção X / Z de 0,00 / −0,99 | Câmera geral, direção X / Z de −0,14 / +0,98 |
| Válvulas em b270899 | Patamar depois da plataforma | Caixa na entrada da quarta sala |
| Ponte em b286639 | Patamar ao lado de Cortex | Caixa na entrada da quinta sala |

As quedas descontaram uma vida em cada tentativa nos três modos. Estes nove replays curtos partiram de estados das partidas de teste da própria integrada. O relatório separado está em `analysis/rc06/verificacao-retry/defaults/report.json`. Ao executar os comandos abaixo com `--defaults`, os mesmos critérios aparecem nos relatórios de `walrus` e `boiler`.

## Configuração e reprodução

O código do PC habilita as correções na partida normal. Em modo determinístico elas ficam desligadas por padrão para preservar a gravação antiga. O modo de speedrun conserva as regras anteriores. Para desligar os dois ajustes em uma sessão de PowerShell, use

```powershell
$env:TE_ROOM_RETRY = '0'
$env:TE_WALRUS_CAMERA = '0'
```

O valor `1` força o respectivo ajuste inclusive em testes determinísticos fora do modo speedrun. Para restaurar os padrões na mesma sessão, remova as variáveis.

```powershell
Remove-Item Env:TE_ROOM_RETRY, Env:TE_WALRUS_CAMERA -ErrorAction SilentlyContinue
```

O verificador precisa do executável para PC, da ISO americana local, dos cartões de QA de `test_native.py` e das gravações sob `analysis`. Ele cria uma pasta nova por ensaio e recusa reutilizar a saída de outro teste. Cada suíte grava `report.json`. Para obter as oito imagens da descida, acrescente `--capture` ao comando `rockslide`. O programa continua sem janela.

```powershell
$exe = 'analysis/rc06/integrada/TwinsanityRust.exe'
$iso = $env:TWINSANITY_ISO
python -B tools/test_cutscene_hold.py --exe $exe --iso $iso --suite all --out analysis/rc06/skip/run-scenes
python -B tools/test_room_retry.py rockslide --exe $exe --iso $iso --out analysis/rc06/skip/run-rock
python -B tools/test_room_retry.py walrus --defaults --exe $exe --iso $iso --out analysis/rc06/skip/run-walrus
python -B tools/test_room_retry.py boiler --defaults --exe $exe --iso $iso --out analysis/rc06/skip/run-boiler
```

Para uma versão nova, ajuste `$exe` e use um destino inédito. A opção `--pad` indica a gravação integral em português com vozes em inglês. A opção `--routes` indica a pasta dos dois desvios de controle das caldeiras.

Com `--defaults`, o verificador repete a entrada da perseguição e uma queda em cada sala. Ele limpa as duas variáveis de ambiente para comparar a seleção automática com os testes que forçam cada ajuste. Em seguida, ativa o modo speedrun com os dois ajustes solicitados para testar a prioridade das regras originais. Confere no registro o relógio e o modo usados, a posição e a direção da câmera, a posição do personagem, o estado da partida, a sala, as vidas, as mortes e as retomadas. Os replays preservam o ritmo de leitura do disco gravado na referência.
