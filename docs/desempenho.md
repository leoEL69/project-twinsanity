# Desempenho no Windows

## Apresentação automática da RC12

Na abertura normal do executável para Windows, o port tenta apresentar um quadro por atualização da tela. Os novos perfis **Remaster HD**, **Jogar em PT-BR** e **Modo leve** usam `video.frame_rate = auto` e `video.interp = on`. O perfil leve mantém a escala interna de 1× e o HD usa 4×. O gerador de atalhos preserva os arquivos de configuração já existentes. Os limites manuais e a opção de desligar a interpolação continuam disponíveis.

A frequência vem do monitor que contém a janela. O jogo consulta o modo de vídeo na abertura e uma vez por segundo no automático, inclusive ao arrastar a janela para outra tela. Em um monitor de 165 Hz, por exemplo, a primeira meta é 165 FPS com recursos suficientes. A taxa informada pela SDL é inteira. Uma frequência fracionária pode ser arredondada. Se não houver leitura válida, o port segue o ritmo da simulação.

A simulação e o áudio da edição americana continuam a 60 Hz. Em uma tela de 180 Hz, o computador pode renderizar duas imagens intermediárias entre as imagens do jogo. A interpolação usa os movimentos da câmera e dos objetos e tem o custo de aproximadamente uma atualização de atraso. Em cortes de câmera, o port mostra a imagem nova diretamente. Os filmes mantêm a cadência da fonte. A reprodução determinística continua independente da frequência da tela.

O ajuste automático usa um temporizador próprio. A opção VSync continua independente e desligada por padrão. Ativá-la pede ao driver que espere a troca da tela. Igualar a meta de FPS à frequência do monitor, por si só, não garante que a troca coincida com o início de uma varredura.

Em caso de sobrecarga persistente, o port reduz a meta de apresentação depois de duas janelas lentas. Ele tenta aumentá-la depois de seis janelas com folga. Cada janela mede uma quantidade de apresentações igual à meta em FPS. A decisão usa a duração total, o trabalho da thread de desenho e a incidência de intervalos longos. A espera pela troca de buffers conta no tempo total, mas fica fora da estimativa do custo de desenho. Com até dois processadores lógicos disponíveis ou com a interpolação desligada, o automático limita a meta à frequência lógica do jogo. Com três ou quatro, o teto é 120 FPS. As taxas escolhidas manualmente dispensam o ajuste automático.

### Medições na praia

Em 14 de dezembro de 2026, o executável da RC12 com SHA-256 iniciado por `91b766822e` rodou quatro vezes do ciclo 2.668 ao 3.808, com áudio ativo, Ryzen 7 5700X3D, Radeon RX 9060 XT e tela de 1920 × 1080 a 180 Hz. A imagem interna era de 2048 × 1792. As duas configurações usaram a mesma gravação de comandos e o mesmo estado de teste.

**Nenhuma passagem completa atingiu os 95% de amostras em primeiro plano.** O Windows recusou o pedido inicial de ativação em todas elas. O script não insistiu. A tabela mostra o que o PresentMon mediu nessas condições. Não há evidência de 180 FPS sustentados durante todo o percurso.

| Passagem | Amostras com foco | FPS exibidos | P99 em ms | Pior em ms | Quadros interpolados | Imagens do jogo por segundo |
|---|---:|---:|---:|---:|---:|---:|
| Padrão A | 12/41 | 140,310 | 11,197 | 33,342 | 1.495 | 60,004 |
| Padrão B | 0/41 | 131,081 | 11,162 | 16,675 | 1.346 | 60,003 |
| VSync e filtro original A | 0/41 | 108,364 | 16,670 | 22,210 | 1.301 | 60,045 |
| VSync e filtro original B | 0/41 | 173,060 | 11,147 | 16,834 | 2.132 | 60,017 |

O padrão usa filtro bilinear e VSync desligado. Todos os ensaios começaram com meta de 180 FPS. O automático passou a 120 em pelo menos um trecho de cada ensaio e chegou a 90 no primeiro com VSync. O PresentMon contou 18 e 28 descartes nas duas passagens padrão, respectivamente, e nenhum nas outras duas. O áudio não registrou perdas, falta de dados ou estouro da fila. Houve preenchimento de amostras nos quatro testes.

Em um trecho de 5,4 segundos da passagem padrão A, o modo `Hardware: Independent Flip` registrou 970 intervalos de exibição positivos após o aquecimento, com média de **179,546 FPS**, P99 de 8,360 ms e máximo de 13,554 ms. O restante do ensaio inclui composição de janelas do Windows. A atividade média da GPU ficou entre 1,34 e 1,43 ms por quadro nos quatro ensaios, e o tempo médio da thread de desenho fora da espera e da troca ficou entre 3,96 e 4,28 ms. Esses tempos se sobrepõem. As medições não isolam a causa de cada atraso.

Os dados estão em `analysis/rc12/hz/rc12padrao`, `rc12padraoB`, `rc12jogador` e `rc12jogadorB`. Cada pasta contém `report.json` e a subpasta `live` com o registro do jogo, dados de apresentação e a gravação de teste. Os relatórios marcam `focused` e `ok` como falsos para sinalizar a limitação das medições.

### Verificação sem abrir o jogo

Use uma pasta nova em `analysis`. Os testes precisam do compilador e da biblioteca do host já presentes na árvore de compilação para Windows.

```powershell
python -B tools/test_monitor_refresh.py --unit --out analysis/rc12/hz/verificar
```

Em `analysis/rc12/hz/isolado2/report.json`, o seletor passou nas grades de tempo de 23 frequências entre 24 e 1.000 Hz, nos relógios lógicos de 50 e 60 Hz. O teste também cobre mudanças de tela, restrição de CPU, sobrecarga e recuperação. São testes do cálculo de tempo. A máquina usada para a verificação tem um monitor de 1920 × 1080 a 180 Hz.

No Windows x64, o interpolador processa até quatro vértices rígidos por vez. O teste comparou 1.842.300 vértices byte a byte, incluindo posições inválidas, com resultados idênticos. Na cena sintética de 420 grupos, a mediana de 280 amostras por método foi de 974,5 µs no cálculo individual e 730,9 µs em grupos de quatro. A redução de 25% se refere ao trabalho de interpolação nessa cena. O ganho de FPS na tela depende também da GPU e da carga de cada fase.

### Medição em primeiro plano

O teste ao vivo usa o executável indicado, um estado salvo pela mesma compilação e um cartão de teste. Use a pasta da campanha em `analysis` que contém o estado da praia no ciclo 2.668. Mantenha a janela do jogo em primeiro plano e o dispositivo de som disponível durante a medição. O parâmetro `--rate` informa a taxa esperada na análise. Ele não altera o limite do jogo. A opção `--require-target` exige que a média medida pelo PresentMon fique a até 2% da meta.

```powershell
$jogo = 'analysis/rc12/pacote/Crash Twinsanity.exe'
$estado = 'analysis/rc12/campanha-en/at2668.ps2st'
python -B tools/test_monitor_refresh.py --exe $jogo --save $estado --out analysis/rc12/hz/auto --rate 180 --require-target
python -B tools/test_monitor_refresh.py --exe $jogo --save $estado --out analysis/rc12/hz/vsync --rate 180 --set video.frame_rate=auto --set video.vsync=on --set video.texture_filter=title --set video.scale=4
python -B tools/test_monitor_refresh.py --exe $jogo --save $estado --out analysis/rc12/hz/fixo --rate 60 --set video.frame_rate=60 --set video.interp=off --require-target
```

Para comparar com o cálculo individual de vértices, acrescente `--env TE_GFX_SIMD_REPROJECT=0` em outra execução com o mesmo perfil. Para reanalisar uma medição realizada por `tools/bench_live.py` sem iniciar o jogo novamente, use `--inspect` com a pasta que contém `pacing.csv`, `present.csv`, `game.log` e `report.json`.

```powershell
python -B tools/test_monitor_refresh.py --inspect analysis/rc12/hz/auto/live --out analysis/rc12/hz/releitura
```

No relatório, `presentmon.displayed` mede as mudanças de imagem exibidas pelo Windows. `pacing.swaps_fps` conta as apresentações feitas pelo port. `pacing.pictures_per_second` acompanha o ritmo das imagens produzidas pelo jogo. O campo `pacing.event_counts` separa as imagens interpoladas, as reapresentações sem redesenho e os cortes. Uma reapresentação pode coincidir com um corte. `driver.msGPUActive` mede o tempo de GPU ativa quando o driver fornece essa informação. `pacing.render_thread_ms` estima o tempo da thread de desenho descontadas a espera programada e a chamada de troca. A análise exclui os primeiros dois segundos e os 300 ms finais por padrão. Se o PresentMon estiver indisponível, o teste marca a medição da tela como incompleta.

### Diagnóstico da RC11

Na praia, a RC11 reconheceu a tela de 180 Hz e os 16 processadores lógicos disponíveis. A abertura padrão selecionou 60 FPS. Com a taxa em automático, VSync ligado, filtro original da fase e escala 4×, o apresentador também selecionou 60 FPS. A configuração omitia a interpolação e a versão anterior a mantinha desligada nesse caso. O registro final de cada ensaio contou 3.620 apresentações para 3.620 imagens do jogo, sem imagens intermediárias.

Os registros estão em `analysis/rc12/hz/rc11padrao` e `analysis/rc12/hz/rc11jogador`. Em ambos, a janela ficou abaixo do critério de 95% das amostras em primeiro plano. O primeiro registrou 32 de 40 amostras com foco e o segundo, nenhuma. Esses testes identificam o limite selecionado pelo programa. A perda de foco impede uma comparação controlada da fluidez.

## Referência da RC06b

Medições de 14 de dezembro de 2026 em 1920 × 1080 a 180 Hz, com a janela em primeiro plano e áudio ativo. O computador usa um Ryzen 7 5700X3D e uma Radeon RX 9060 XT. A simulação do jogo continua a 60 Hz. O PresentMon mede os quadros efetivamente exibidos. O P99 representa o intervalo dentro do qual 99% desses quadros chegaram à tela. O cálculo exclui os dois segundos iniciais e os 300 ms finais de cada captura.

| Trecho e perfil | FPS médios | P99 em ms | Pior intervalo em ms | Acima de 25 ms |
|---|---:|---:|---:|---:|
| Praia, automático | 180,01 | 6,42 | 20,06 | 0 |
| Praia, limite de 120 | 120,01 | 9,13 | 19,76 | 0 |
| Praia, limite de 120 em quatro processadores lógicos | 120,01 | 9,22 | 15,90 | 0 |
| Praia, leve em dois processadores lógicos | 60,00 | 19,24 | 42,32 | 3 |
| Slip Slide, realocação anterior, limite de 120 | 105,60 | 50,95 | 100,23 | 95 |
| Slip Slide, reutilização de memória, limite de 120 | 120,00 | 9,03 | 9,27 | 0 |
| Combate final até o ciclo 17.317 | 180,02 | 6,32 | 7,05 | 0 |

**O que os números cobrem.** Os comandos são gravados e os cartões são de teste. As duas campanhas aceleradas também estavam em execução. A restrição de CPU usa a mesma GPU. A média de 60 FPS no modo leve inclui três intervalos longos. Falta testar em um computador com gráficos integrados e acompanhar sessões mais longas. O Windows reconheceu o controle de PS4. Estes testes não medem a latência física do analógico.

**Comparação na descida.** Slip Slide usa o mesmo cartão, estado, comandos e configuração, com a estratégia de alocação de vértices como única mudança. O trecho vai do ciclo 187.580 ao 188.720. A entrada em [High Seas](high-seas.md) acontece depois dessa medição.

**Filmes e som.** As 56 amostras das duas execuções na arena coincidiram com os mesmos ciclos da referência determinística. A passagem mais longa da arena inclui uma cena dirigida e o início do filme a 30 FPS. A média mista foi 171,66 FPS e o maior intervalo foi 34,01 ms. Na abertura, os logotipos e o primeiro filme também alternam cadências. Nas nove capturas o dispositivo esteve ativo, sem registros de descarte, falta de dados ou estouro de fila. O motor registrou amostras de preenchimento separadamente. A avaliação da mixagem e da sincronização percebida ainda depende de escuta.

As pastas `finalA`, `final120`, `final4`, `final2`, `slideRefI`, `slideNewI`, `throne-fight`, `throne-live` e `finalIntro` estão em `analysis/rc06b`. Cada uma contém o arquivo de configuração usado, a gravação de controle, o registro da execução, a medição do PresentMon e o relatório.

## Referência da RC06

Em 14 de dezembro de 2026, medimos a saída em tela cheia de 1920 × 1080 a 180 Hz, com som ativo, no Ryzen 7 5700X3D e na Radeon RX 9060 XT. O Windows reconheceu o controle de PS4. As partidas usaram comandos gravados e cartões de teste, com simulação a 60 Hz. Os dados abaixo vêm dos intervalos exibidos pelo PresentMon, após descartar os dois primeiros segundos e os últimos 300 ms de cada captura. P99 é o tempo que abrange 99% dos intervalos.

| Trecho e perfil | FPS médios | P99 em ms | Pior intervalo em ms | Acima de 25 ms |
|---|---:|---:|---:|---:|
| Praia, automático | 180,00 | 6,49 | 8,44 | 0 |
| Praia, limite de 120 | 120,00 | 9,14 | 16,63 | 0 |
| Praia, limite de 120 e quatro processadores lógicos | 120,00 | 9,21 | 9,77 | 0 |
| Praia, modo leve com dois processadores lógicos | 60,02 | 23,51 | 51,75 | 6 |
| Mesma configuração leve, segunda tentativa | 60,01 | 22,16 | 30,04 | 5 |
| Slip Slide, realocação anterior, limite de 120 | 107,69 | 38,89 | 97,65 | 57 |
| Slip Slide, reutilização ativa, limite de 120 | 120,00 | 9,24 | 17,06 | 0 |
| Combate final, automático | 179,98 | 6,41 | 8,18 | 0 |

As campanhas aceleradas estavam rodando em paralelo. Limitar a afinidade do processo simula parte da restrição de CPU na mesma placa de vídeo. O modo leve sustentou a média de 60 FPS, mas ainda apresentou intervalos longos nos dois ensaios. Falta testar em gráficos integrados e em sessões prolongadas.

**Arena final.** Na RC05, carregar o treino em tempo real consumia tempo de jogo durante a restauração. Na RC06, a contagem recomeça a partir do instante salvo. O ensaio de combate termina em b17317, antes da câmera dirigida. A segunda passagem prossegue até b18051. A cena começa em b17318 e o vídeo de 30 FPS em b17931. As 16 amostras da primeira passagem e as 40 da segunda coincidiram com os respectivos ciclos da referência determinística, com cinco vidas. Misturar combate e filme resulta em 171,67 FPS e pico de 33,98 ms, por isso a tabela usa a execução que termina antes da cena.

**Registros.** Em `analysis/rc06`, consulte `finalA`, `final120`, `final4`, `final2`, `lite-repeat`, `slideRefI`, `slideNewI`, `throne-fight` e `throne-live`. A abertura em `finalIntro` reproduziu os logotipos e as primeiras falas de H01_A. A gravação da luta começa em um cartão de teste do capítulo 23. A [validação da campanha](validacao.md) usa outra partida.

## Referência da RC05

O perfil **Jogar em PT-BR** começa com apresentação automática, tela cheia sem bordas e escala interna 2×. **Modo leve** usa escala 1× a 60 FPS, com interpolação desligada. Ambos usam o cartão da campanha. Para trocar os textos, selecione **Options → Game Options → Text Language** ou **Opções → Opções de jogo → Idioma do texto** e use o direcional. O idioma fica salvo em cada perfil.

## O que mudou

O jogo agora controla o instante em que envia o quadro para a tela, levando em conta o tempo gasto no desenho. O motor reutiliza dados de câmera e de interpolação entre apresentações e limita os trabalhadores em máquinas com poucos processadores lógicos. A simulação da edição americana e a mistura de áudio mantêm o relógio de 60 Hz. Acima desse valor, o jogo pode desenhar imagens intermediárias. Os vídeos do disco mantêm os 30 quadros por segundo da fonte.

No automático, o teto depende do monitor, da afinidade da CPU e da interpolação. Em monitores de 60, 90, 120, 144 e 180 Hz, a primeira escolha acompanha a taxa detectada quando há capacidade. A 240 Hz, começa em 120. Com até dois processadores lógicos disponíveis ou sem interpolação, o teto é 60. Com três ou quatro, fica em até 120. Duas janelas seguidas com atrasos frequentes reduzem a meta. O motor pede 15 janelas com folga para subir de novo. Cada janela usa uma quantidade de quadros igual à meta atual. As escolhas manuais permanecem fixas.

## Resultados na praia

O jogo rodou em primeiro plano com som estéreo de 48 kHz e saída 1920 × 1080 em monitor de 180 Hz. O PC tinha Ryzen 7 5700X3D e Radeon RX 9060 XT. Os testes usaram comandos gravados em velocidade normal, com o disco embutido e um cartão separado do jogador. O jogo reconheceu o controle de PS4 conectado. As medições usaram a reprodução dos comandos, sem medir a latência de uma pessoa no controle. A sequência começa no ciclo 2.668 e dura 19 segundos, exceto a referência com quatro processadores, de 18 segundos. Houve outras tarefas em segundo plano, inclusive dois testes de campanha durante a validação da RC05.

O PresentMon mediu o intervalo entre mudanças exibidas, pelo campo `msBetweenDisplayChange`. A análise exclui os dois primeiros segundos e os 300 ms finais da captura. A 120 FPS o intervalo ideal é 8,33 ms. O P99 indica o tempo que abrange 99% dos intervalos. A última coluna mantém visíveis os picos raros.

| Versão e perfil | FPS médios | P95 em ms | P99 em ms | Pior em ms |
|---|---:|---:|---:|---:|
| RC04 automática A | 120,00 | 10,39 | 11,03 | 12,52 |
| RC04 automática B, perda de foco | 119,52 | 11,13 | 11,35 | 62,09 |
| RC04 automática C | 120,00 | 10,64 | 11,23 | 13,03 |
| RC05 automática A | 180,01 | 6,26 | 6,47 | 6,87 |
| RC05 automática B | 180,01 | 6,07 | 6,33 | 6,90 |
| RC05 automática C | 180,00 | 6,08 | 6,36 | 7,06 |
| RC05 a 120 fixos | 120,01 | 8,86 | 9,17 | 9,98 |
| RC04 com quatro processadores lógicos | 119,98 | 11,86 | 12,70 | 13,38 |
| RC05 com quatro processadores lógicos | 120,00 | 8,89 | 9,14 | 9,50 |
| RC05 com dois processadores lógicos | 60,00 | 17,24 | 17,54 | 22,72 |

A RC05 melhorou a regularidade na praia. Na comparação com quatro processadores lógicos, o P99 caiu 28% e o pior intervalo passou de 13,38 para 9,50 ms. Nas três passagens com todos os processadores disponíveis, o automático manteve a meta de 180 FPS. A versão final também sustentou a meta de 120 fixos no trecho da praia. A execução B da RC04 perdeu o foco por parte do teste e teve três descartes, por isso deve ser analisada à parte.

Nos ensaios da RC05 da tabela, todas as amostras da janela visível indicaram primeiro plano. O PresentMon não registrou descartes e a saída de áudio não acusou perda, esvaziamento ou transbordamento do buffer. Os limites de CPU foram definidos por afinidade no mesmo Ryzen. Essa limitação conserva a GPU, o cache e a memória do computador de referência. É preciso repetir em um PC de entrada para medir seu desempenho.

## Slip Slide e High Seas

O diagnóstico apontou uma espera no primeiro envio de vértices depois que o motor reservava novamente os 16 MiB do buffer. O desenho agora alterna entre duas metades de 8 MiB e aguarda a GPU antes de reutilizar uma região ainda em uso. Se o driver sinalizar uma falha de sincronização, o motor solicita outra área de memória para preservar os dados em uso.

Os testes começam na descida, no ciclo 187.580. As quatro últimas linhas abaixo usam a mesma compilação, o mesmo estado e a mesma cópia do cartão de teste. Nos dois ensaios a 120 fixos, o verificador conferiu os hashes dos comandos, preferências e estado da cena e releu os registros de exibição.

| Trecho de 19 segundos | FPS médios | P99 em ms | Pior em ms | Acima de 25 ms |
|---|---:|---:|---:|---:|
| Compilação intermediária a 120 | 108,05 | 56,23 | 91,88 | 58 |
| RC05 a 120, alocação anterior ativada para comparação | 120,01 | 9,17 | 10,33 | 0 |
| RC05 a 120 com reutilização | 120,00 | 9,10 | 9,43 | 0 |
| RC05 automática com quatro processadores lógicos | 120,00 | 9,07 | 9,27 | 0 |
| RC05 leve com dois processadores lógicos | 60,00 | 17,36 | 17,56 | 0 |

Na RC05, a duração do primeiro envio após a troca de região caiu de 5,79 para 0,008 ms no P95. O total de tempo gasto nesses envios foi de 1.159,77 ms em 350 trocas com a estratégia anterior e 1,46 ms em 695 trocas com reutilização. Essa medida considera o tempo da thread de desenho. Ambas as execuções finais ficaram estáveis no monitor. Os picos da compilação intermediária não se repetiram ao reativar a alocação anterior na versão final, então a causa de todos eles continua em aberto.

Na passagem mais longa em automático, foram **56 segundos desde Slip Slide até High Seas**, com imagem e áudio ativos. O teste entrou na cena no ciclo 189.274, voltou ao controle em 190.521 e continuou até 190.940. O PresentMon registrou 9.660 intervalos na faixa analisada, com média de **180,00 FPS**, P99 de **6,30 ms**, máximo de **6,85 ms** e nenhum descarte. A simulação levou até 8,2 ms por atualização. A saída de áudio registrou zero perdas, esvaziamentos e transbordamentos. A gravação inclui movimento depois da cena. É uma passagem específica em um monitor de 180 Hz.

Para reproduzir a comparação, use uma cópia do estado e do cartão da campanha de teste. O estado no meio da fase espera encontrar o arquivo de salvamento automático. Um cartão vazio pode abrir um aviso e deixar o jogo em pausa. Os comandos abaixo criam uma pasta isolada por execução.

```powershell
$base = @('--begin','187580','--frames','1140','--rate','120','--save','analysis/rc05/slideSeed/at187580.ps2st','--copy-test-card','--config','PC/userdata/bilingue.ini','--set','game.text_language=portuguese','--set','video.frame_rate=120','--env','TE_GFX_SUMMARY_EVERY=0','--env','TE_VERTEX_TRACE=1')
python -B tools/bench_live.py analysis/descida-antes @base --env TE_VERTEX_RING=legacy
python -B tools/bench_live.py analysis/descida-depois @base
python -B tools/check_vertex_trace.py analysis/descida-antes analysis/descida-depois --warmup 2 --endtrim 0.3
```

## Luta final e retomada

Em duas medições de 22,5 segundos na arena final, o perfil automático começou em 180 FPS. Os comandos foram reproduzidos a partir do mesmo estado de jogo no ciclo 500.463 com texto em português, áudio em inglês e uma cópia isolada do cartão. Nas duas vezes, a gravação perdeu uma vida e o jogo retomou o combate no ciclo 501.179. A sequência de comandos da campanha acelerada não venceu esse trecho no teste em tempo real. A diferença precisa ser investigada. A conclusão dos 23 capítulos foi conferida nas duas campanhas determinísticas.

| Execução | FPS médios | P99 em ms | Pior em ms | Acima de 25 ms |
|---|---:|---:|---:|---:|
| Primeira passagem | 179,56 | 6,36 | 68,27 | 1 |
| Repetição, com os testes longos encerrados | 180,00 | 5,99 | 6,54 | 0 |

O pico ocorreu depois da retomada do combate e não se repetiu na segunda passagem. O PresentMon não registrou descarte em nenhuma das duas. A saída de som permaneceu ativa sem perdas ou falhas de buffer registradas. Os registros de referência estão em `analysis/rc05/bossI` e `analysis/rc05/bossRepeat`.

## Abertura e som

Com texto em português e áudio original, o jogo reproduziu os logotipos, chegou ao menu, iniciou Novo Jogo e entrou no vídeo de abertura. O teste terminou no ciclo 4.870, durante a primeira cena. O leitor abriu três vídeos, decodificou 1.301 imagens e registrou zero falhas e zero inserções de silêncio na trilha dos vídeos. Esses contadores não medem a qualidade subjetiva da mixagem nem a sincronização de todas as falas.

## Como repetir

Use pastas de saída novas, em uma instalação com as gravações locais. O script requer Python 3.11 com `psutil`. Ele usa o PresentMon instalado pelo driver da AMD ou o executável compatível indicado por `--mon`. Sem essa ferramenta, confira `display_measured` antes de interpretar o resultado. O argumento `--rate` serve de referência estatística. Para fixar o limite no jogo use `--set video.frame_rate=120`.

```powershell
python -B tools/bench_live.py analysis/praia-auto-01 --frames 1140 --rate 180 --config PC/userdata/bilingue.ini --set game.text_language=portuguese
python -B tools/bench_live.py analysis/praia-120-01 --frames 1140 --rate 120 --set video.frame_rate=120 --config PC/userdata/bilingue.ini --set game.text_language=portuguese
python -B tools/bench_live.py analysis/praia-4-01 --frames 1140 --rate 120 --cpus 0 2 4 6 --config PC/userdata/bilingue.ini --set game.text_language=portuguese --set video.frame_rate=120
python -B tools/bench_live.py analysis/leve-01 --frames 1140 --rate 60 --cpus 0 2 --config PC/userdata/leve.ini --set game.text_language=portuguese
```

Escolha índices que existam na máquina de teste. Cada pasta guarda o relatório, o registro do jogo, os arquivos do controle e a configuração efetiva. As capturas da versão instalada estão em `analysis/rc06b`. A [validação da campanha](validacao.md) verifica a rota da história em modo acelerado e separado da medição de desempenho.
