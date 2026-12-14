# Desempenho da RC05 no Windows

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
python -B tools/bench_live.py analysis/praia-auto-01 --frames 1140 --rate 180
python -B tools/bench_live.py analysis/praia-120-01 --frames 1140 --rate 120 --set video.frame_rate=120
python -B tools/bench_live.py analysis/praia-4-01 --frames 1140 --rate 120 --cpus 0 2 4 6
python -B tools/bench_live.py analysis/praia-2-01 --frames 1140 --rate 60 --cpus 0 2
python -B tools/bench_live.py analysis/leve-01 --frames 1140 --rate 60 --cpus 0 2 --config PC/userdata/leve.ini --set game.text_language=portuguese
```

Escolha índices que existam na máquina de teste. Cada pasta guarda o relatório, o registro do jogo, os arquivos do controle e a configuração efetiva. As capturas de referência estão em `analysis/rc05`. A [validação da campanha](validacao.md) verifica a rota da história em modo acelerado e separado da medição de desempenho.
