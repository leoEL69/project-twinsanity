# Desempenho no Windows

## v1.0.0 · Seis trechos com gravação

O ensaio usou um Ryzen 7 5700X3D e uma Radeon RX 9060 XT. O jogo, a captura local e o x264 dividiram duas CPUs lógicas em núcleos físicos distintos. A configuração Original usa 4:3, resolução interna de 512 × 448 e 60 Hz. O codificador recebeu todos os 13.297 quadros e produziu vídeo em 1280 × 720 a 60 FPS. A medição usa o instante de envio de cada quadro para apresentação em uma janela oculta.

| Trecho | Quadros | Média em FPS | Mínimo em 60 intervalos | P99 em ms | Pico desde o início em ms |
|---|---:|---:|---:|---:|---:|
| Formigas | 1.660 | 60,00 | 59,71 | 17,14 | 21,51 |
| Perseguição | 1.800 | 60,01 | 59,45 | 18,64 | 26,12 |
| Dingodile | 2.800 | 60,00 | 59,67 | 16,76 | 22,23 |
| Cortex | 2.136 | 60,00 | 59,76 | 16,78 | 20,85 |
| Nina | 4.445 | 60,00 | 59,82 | 16,79 | 20,14 |
| Mecha | 456 | 60,00 | 59,90 | 17,70 | 23,13 |

A média, o mínimo e o percentil 99 excluem os 120 quadros iniciais e os dez finais de cada trecho. Nenhum trecho teve campos extras de simulação. Nos 12.511 intervalos após o recorte, o P99 agregado foi de 16,82 ms. Na RC23, o valor era de 17,06 ms. O pico incluindo a abertura aumentou de 25,38 para 26,12 ms. Ocorreram dois intervalos acima de 25 ms na perseguição da v1.0.0. Há apenas uma medição principal por trecho e versão.

### Limites e comparação de CPU

A classificação dos vértices usa comparações vetoriais com os limites do volume visível. Ao dispor de até duas CPUs lógicas, a thread de renderização pode calcular uma malha já publicada que está aguardando na fila. As demais tarefas e o ritmo da simulação mantêm suas funções. Em um ensaio preliminar de quatro rodadas por configuração no começo da perseguição, com captura e dois núcleos, a espera média pelas malhas passou de 3,79 para 2,99 ms. A variável `TE_GFX_NO_ASSIST=1` permite desativar essa participação para comparação.

Com o jogo e o x264 limitados aos dois processadores lógicos de **um único núcleo físico**, SSE2 e envio dinâmico de vértices, a perseguição registrou 21 intervalos acima de 25 ms desde o início, contra dez na RC23. O pico foi de 44,06 ms. A disputa por um núcleo ainda compromete a regularidade.

As medições locais não incluem a transmissão da área de trabalho pela rede. A afinidade de CPU e o modo SSE2 simulam parte da carga de uma máquina menor. A RTX 3050 e o NVENC precisam de medição direta em outro computador. Os arquivos de `analysis` citados nos registros históricos permanecem na máquina de desenvolvimento.

### Carga simultânea e repetições

A captura direta pela Radeon (AMF) completou os mesmos 13.297 quadros e os 188 eventos dos seis trechos. O P99 após aquecimento ficou em 16,99 ms. Houve cinco intervalos acima de 25 ms no início dos trechos e nenhum no recorte após aquecimento.

O teste de sobrecarga usou quatro instâncias em conjuntos distintos de CPUs lógicas. As instâncias compartilharam GPU, memória e disco. Outro jogo também estava em execução durante parte das medições. Nos testes de vídeo externo, o x264 recodificou um arquivo local em paralelo. A velocidade do codificador mede quanto vídeo ele processa a cada segundo transcorrido. Uma taxa de 1× acompanha o tempo real.

| Recodificação de vídeo externo | Sob sobrecarga | Só uma instância do port | Pico do jogo na segunda rodada |
|---|---:|---:|---:|
| Perfil Leve, perseguição | 0,616× | 1,01× | 24,83 ms |
| Perfil Leve, formigas | 0,659× | 1,01× | 18,98 ms |
| Perfil Leve, Cortex | 0,707× | 1,01× | 18,48 ms |
| Perfil Leve, Nina | 0,655× | 1,00× | 21,50 ms |
| Praia em SSE2 com envio dinâmico | 0,461× | 0,936× | 22,46 ms |

A primeira rodada desses cinco ensaios não alcançou o volume mínimo de vídeo. O medidor passou a comparar o total codificado com a sequência inteira, incluindo os quadros que ficam fora da média de FPS. Os registros dessas rodadas ficam em pastas com o sufixo `-sobrecarga`. O relatório do perfil Leve identifica as quatro repetições individuais. Em sobrecarga, a perseguição com SSE2, captura e um núcleo também apresentou intervalos acima de 50 ms nos ensaios de prioridade. As três repetições da captura direta dos troncos em 720p60, uma de cada vez, registraram 60,00 FPS de média e pico de 23,48 ms entre elas.

### Uma CPU lógica na praia

O teste com afinidade restrita à CPU 0 apresentou 59,55 FPS de média e P99 de 32,16 ms durante a sobrecarga. Com uma só instância do port, a primeira tentativa chegou a 60,00 FPS e P99 de 20,29 ms. Três repetições individuais mantiveram 60,00 FPS de média e registraram P99 de 20,19, 19,90 e 20,43 ms. A rodada mediana de 20,19 ms ultrapassou o limite de 20 ms do teste `tempo_single`. Havia outro jogo aberto nesse período. Essas medições não isolam quanto da variação veio do port e quanto veio da disputa por CPU.

Após o encerramento do outro jogo, repetimos o mesmo teste três vezes com as mesmas opções e afinidade. Todas as rodadas ficaram em 60,00 FPS de média. Os percentis 99 foram 16,89, 16,79 e 16,82 ms. O verificador final usa a rodada mediana, com P99 de 16,82 ms e pico de 26,02 ms. Os tempos de todas as rodadas continuam disponíveis em `analysis/rc24/low`, nos diretórios `cpu0-*` e `quiet-*`. O limite de aprovação de 20 ms para o P99 permaneceu o mesmo nas duas séries.

Em um ensaio adicional da perseguição com saída oculta em 1080p, o jogo e o x264 compartilharam um núcleo físico. O preset `veryfast` recodificou um vídeo externo a 0,633× em uma rodada e a 0,640× em outra. Ambas ficaram abaixo do mínimo de 80% da duração. O preset `ultrafast` chegou a 1,02× e o jogo registrou média de 60,01 FPS. Esse ensaio mede a disputa com outro vídeo e fica fora das verificações de captura direta.

## RC23 · Como interpretar os testes

A referência é a **RC21**, última versão instalada. A candidata intermediária RC22 falhou em nove verificações, entre elas a continuidade da luta da Nina. A perseguição chegou a 188,98 ms e a luta da Nina a 143 ms na série principal com captura. O [registro da RC22](../analysis/rc22/final/staged.json) preserva esses resultados. Houve atividade de compilação e de outras instâncias durante parte dos ensaios complementares da RC22.

A medição usa um Ryzen 7 5700X3D e uma Radeon RX 9060 XT. Limitar a afinidade e forçar SSE2 permite testar a disputa de tempo de CPU e o caminho de compatibilidade. A largura de banda, o cache e a GPU continuam sendo os desta máquina. A captura é local. Transmissão, composição da área de trabalho, NVENC e uma RTX 3050 física precisam de medição em outro computador.

### Captura pelo x264 com dois núcleos

A [série de seis cenas](../analysis/rc23/combates.html) usa o perfil de vídeo Original em 4:3, escala interna 1×, saída de 512 × 448 e gravação local a 1280 × 720 a 60 FPS. O jogo, o medidor e o x264 compartilham as CPUs lógicas 0 e 2. As médias arredondaram para 60,00 FPS. As 188 ativações de inimigos e chefes foram confirmadas. O número de ativações não equivale à quantidade simultânea de inimigos.

| Trecho | P99 | Maior intervalo após aquecimento | Maior intervalo desde a primeira imagem | Mínimo em 60 intervalos |
|---|---:|---:|---:|---:|
| Caverna | 16,77 ms | 18,55 ms | 18,55 ms | 59,87 FPS |
| Totem Hokum | 16,70 ms | 17,12 ms | 25,38 ms | 59,97 FPS |
| Cortex | 16,74 ms | 17,17 ms | 17,17 ms | 59,97 FPS |
| Mecha | 16,68 ms | 16,71 ms | 17,26 ms | 60,00 FPS |
| Dingodile | 16,86 ms | 18,90 ms | 18,90 ms | 59,87 FPS |
| Nina | 17,21 ms | 19,11 ms | 19,11 ms | 59,85 FPS |

O gravador entregou os 13.297 quadros, sem perda nem bloqueio por fila cheia. Em Dingodile uma escrita levou **174,73 ms** e a fila chegou a 11 quadros. O maior intervalo de apresentação dessa cena foi 18,90 ms. Não houve avanço extra do relógio nas seis cenas.

Após excluir 120 quadros de aquecimento e os dez finais de cada cena, nenhum dos 12.511 intervalos excedeu 25 ms. O P99 agregado passou de 16,68 ms na RC21 para 17,05 ms na RC23. Incluindo a abertura, houve um intervalo de 25,38 ms na perseguição. A RC21 ficou abaixo de 25 ms em toda essa série. Há uma medição por cena e versão.

### Posição na praia

Os quatro testes com gravação do jogo em 720p60 preservaram as 164 amostras do controle sem gravação e do teste de codificação externa. Os picos, inclusive a abertura, foram 21,52 ms, 17,01 ms, 24,65 ms e 16,85 ms. A terceira captura usou a pasta temporária do disco do sistema. Na gravação em 1080p60 com quatro CPUs lógicas, o pico foi de 19,26 ms.

### Um único núcleo físico

Na perseguição, ao limitar o jogo e o x264 às CPUs 0 e 1 com SSE2 e buffers dinâmicos, os intervalos acima de 25 ms caíram de 22 para 10 desde a abertura e de cinco para dois após aquecimento. O mínimo em 60 intervalos subiu de 59,36 para 59,84 FPS. A captura por AMF variou mais, com nove intervalos acima de 25 ms contra três na RC21. O pico de abertura e jogo juntos caiu de 62,69 para 32,02 ms. **Ainda há picos quando o jogo divide um núcleo com a captura.**

### Testes de carga

O modo leve em 16:9, escala interna 1× e saída de 1920 × 1080 compartilhou duas CPUs lógicas com a conversão de outro vídeo pelo x264. Nos seis trechos, o maior intervalo desde a primeira imagem caiu de 82,64 ms para 24,13 ms. A conversão do vídeo acompanhou o tempo real nas seis cenas. Em outro par de CPUs, o AMF da Radeon codificou os quadros do jogo em 720p60. O pico caiu de 48,94 ms para 21,00 ms.

Os sete ensaios com CPU limitada completaram 9.820 quadros. O maior intervalo foi 23,70 ms na escola. Os testes em que a gravação e o jogo foram restritos a um único núcleo físico enquanto outras instâncias rodavam em paralelo tiveram oscilações maiores. O pico na perseguição foi de 61,39 ms com a prioridade antiga, que é uma opção de diagnóstico. A ordem das tarefas e o compartilhamento da GPU e do disco variam de uma execução para outra.

### Início da perseguição e vídeo externo

Uma segunda instância do jogo abriu durante a terceira passagem dos troncos e permaneceu aberta durante os testes de retomada e de saída em 1080p com um núcleo físico. A carga dessa instância não foi controlada. Os seis combates da série principal e a bateria de carga terminaram antes disso.

Em oito aberturas curtas da perseguição, o pico desde o primeiro quadro chegou a 50,41 ms com gravação pela GPU e 39,90 ms sem gravação. As oito tiveram picos abaixo de 21 ms depois do aquecimento. Na perseguição completa em 1080p com apenas uma CPU lógica, o maior intervalo chegou a 73,92 ms no início e a 20,58 ms depois do aquecimento. O relógio avançou dois campos extras nessa execução. Com duas CPUs lógicas do mesmo núcleo e sem gravação, o pico total ficou em 21,24 ms e o relógio não avançou campos extras.

Ao dividir essas duas CPUs com o x264 convertendo um vídeo externo, o jogo ficou próximo de 60 FPS tanto em `veryfast` quanto em `ultrafast`. A conversão do vídeo atingiu 0,679× e 1,02× respectivamente. A velocidade do vídeo importa para a transmissão mesmo quando o FPS mostrado pelo jogo é alto.

### Trabalho por quadro

- O jogo reaproveita o espaço ocupado pela geometria animada mesmo depois de enviar o lote para desenho. O conjunto de buffers de vértices passou de 16 para 32 MiB no Windows. A GPU pode concluir mais trabalho entre os pontos de sincronização.
- No [teste controlado](../analysis/rc23/reuse/report.json), a quantidade de reduções de capacidade caiu de 109.113 para 1.692 no Mecha e de 1.043.153 para 66.029 na perseguição. As trocas de região do buffer caíram de 158 para 79 e de 956 para 477. Há um custo em memória. O maior espaço reservado por lote na perseguição passou de 2,51 para 10,76 MB. Essas contagens medem gestão de memória, não FPS.
- A iluminação das malhas usa SSE2 ou AVX2/FMA conforme a CPU. A projeção das texturas foi transferida para o shader de vértices. Os testes comparam as cores e a profundidade.
- Ao carregar um estado, a primeira imagem exibida pode iniciar o relógio. O jogo descarta o horário da sessão anterior. A espera tem limite de 500 ms. Se a primeira imagem não for exibida, o relógio segue o intervalo normal. A medição entre apresentações não inclui a espera até a primeira imagem.
- O gravador de diagnóstico escreve os arquivos PPM em outra thread, com limite de 16 quadros e 64 MiB. Ele espera se a fila encher. Isso reduz o risco de uma escrita lenta bloquear o desenho durante as medições. O compartilhamento de tela por um programa externo usa outro caminho.

## RC21 · Combates e captura em 720p60

A RC21 apresentou **13.297 quadros nos seis trechos sem intervalos acima de 25 ms** na série principal. A gravação local pelo x264 compartilhou as CPUs lógicas 0 e 2 com o jogo e o medidor. Todas as médias arredondaram para 60,00 FPS. Os 188 eventos dos inimigos e chefes foram confirmados nos registros das duas versões. Não houve avanço extra do relógio na série principal. Os [gráficos](../analysis/rc21/combates.html) mostram cada intervalo desde o primeiro quadro, incluindo os picos na abertura.

| Trecho | Pico após aquecimento na RC20 | Pico após aquecimento na RC21 | Pico desde a abertura na RC21 | Mínimo em 60 intervalos na RC21 |
|---|---:|---:|---:|---:|
| Caverna do Caos | 20,63 ms | 16,93 ms | 22,84 ms | 59,91 FPS |
| Totem Hokum | 18,00 ms | 16,71 ms | 20,57 ms | 60,00 FPS |
| Dingodile | 17,07 ms | 17,13 ms | 18,43 ms | 59,97 FPS |
| Nina | 26,54 ms | 17,08 ms | 18,49 ms | 59,98 FPS |
| Cortex | 16,76 ms | 16,93 ms | 19,05 ms | 59,98 FPS |
| Mecha | 16,81 ms | 16,87 ms | 18,47 ms | 59,99 FPS |

O recorte usa os 12.511 intervalos entre os quadros restantes após excluir os 120 primeiros e os dez últimos de cada cena. O mínimo em 60 intervalos usa esse recorte. O P99 agregado caiu de 16,80 para 16,68 ms. Na RC21, os dois intervalos acima de 20 ms ficaram no aquecimento das áreas de grupos. A primeira troca nessas áreas ficou mais lenta do que na RC20. O início do teste inclui a carga da cena restaurada. A inicialização do contexto OpenGL acontece antes do primeiro quadro e tem tempo próprio no registro.

O jogo usou o perfil Original, com 4:3, escala e texturas em 1× e VSync desligado. O redimensionamento para 1280 × 720 parte de um quadro de 512 × 448. O protocolo lê as imagens da GPU e grava arquivos PPM antes de entregá-los ao x264. É um teste local sem captura da área de trabalho, composição do Windows ou rede. O Ryzen 7 5700X3D e a Radeon RX 9060 XT mantêm sua velocidade por núcleo e largura de banda, mesmo quando se restringe a afinidade dos processos. Uma RTX 3050 e um PC com vídeo integrado ainda precisam de medidas próprias.

### O que mudou

- O desenho avisa o jogo assim que há espaço na fila de quadros. Antes, o jogo podia continuar esperando até terminar a apresentação seguinte. Quando só há uma ou duas CPUs lógicas disponíveis no Windows, o renderizador recebe a mesma prioridade da simulação. O relógio continua independente.
- O primeiro quadro preto inicializa a troca de buffers do OpenGL durante a abertura. O renderizador também confere em conjunto o filtro e a repetição da textura. O cálculo de projeção e recorte das sombras usa SSE2 ou AVX2/FMA conforme o processador.
- A exportação de diagnóstico agrupa linhas de pixels em blocos. Na série principal, o tempo mediano entre o fim da troca e a conclusão do quadro caiu de 1,25 para 0,66 ms. Na partida normal esse modo de captura fica desligado.

### Posição do Crash nos troncos

A RC20 registrou uma queda intermitente para 48,32 FPS na primeira captura de diagnóstico. Na RC21, as quatro passagens em 720p60 mantiveram 60,00 FPS sem intervalos maiores que 25 ms, inclusive na abertura. Os picos desde a abertura foram 18,06, 18,06, 18,41 e 18,13 ms. A terceira passagem usou o disco do sistema para os arquivos PPM. A captura em 1080p60 com quatro CPUs lógicas registrou pico de 18,01 ms. Todas as passagens coincidiram nas 164 amostras de posição, movimento, câmera e relógio com o controle sem captura. Não houve mudança da velocidade da simulação. Os testes não reproduziram a queda intermitente. A causa da ocorrência anterior permanece incerta.

### Limite de um núcleo com gravação

Na perseguição de Totem Hokum, as CPUs lógicas 0 e 1 dividiram um núcleo físico. Os testes usaram SSE2, envio dinâmico de vértices e as 1.800 imagens capturadas em cada passagem. O P99 e os picos do recorte são calculados depois do aquecimento.

| Versão e codificador | P99 | Pico no recorte | Acima de 25 ms no recorte | Acima de 25 ms desde a abertura |
|---|---:|---:|---:|---:|
| RC20 · x264 | 17,28 ms | 33,55 ms | 2 | 12 |
| RC21 · x264 | 18,55 ms | 29,33 ms | 5 | 22 |
| RC20 · AMF | 16,69 ms | 17,74 ms | 0 | 0 |
| RC21 · AMF | 16,80 ms | 20,54 ms | 0 | 3 |

O pico do x264 caiu, mas os atrasos ficaram mais frequentes nessa passagem. No AMF, os três picos ocorreram nos primeiros 72 intervalos. O de 62,69 ms teve 57,17 ms entre a entrada no desenho e o início da troca, sem espera programada. A troca em si levou 0,05 ms. A captura inclui leitura síncrona de pixels da GPU. O registro não identifica isoladamente quanto desse tempo foi gasto pelo driver, pela leitura ou pelo escalonamento do sistema. O relógio terminou sem campos extras nas duas execuções da RC21.

### Teste com várias instâncias

As quatro séries começaram juntas, em conjuntos de CPUs distintos e compartilhando GPU, memória e disco. Cada série abre um processo por trecho, então o nível de concorrência varia. O resultado mede a margem sob sobrecarga. A comparação direta das versões é a série principal.

- **Perfil Leve.** O jogo usou as CPUs 4 e 6, escala interna 1×, filtro bilinear e saída 1920 × 1080. O x264 converteu um clipe de 720p60 em paralelo. Após o aquecimento, nenhum dos seis trechos passou de 25 ms. As aberturas de Totem Hokum e da caverna tiveram cinco e um picos, respectivamente. O maior chegou a 82,64 ms. O vídeo externo ficou abaixo do tempo real em Totem Hokum (0,886×) e Cortex (0,975×).
- **Captura por hardware.** O AMF codificou em 720p60 a 6 Mbit/s nas CPUs 8 e 10 com a GPU local. O pico foi de 48,94 ms na caverna e 25,77 ms na Nina. Os outros quatro trechos ficaram abaixo de 25 ms do primeiro ao último quadro.
- **Processador limitado.** A escola e a engrenagem usaram as CPUs 0 e 2, SSE2 e buffers dinâmicos. Os picos no recorte foram 20,17 e 17,26 ms. Nos troncos com apenas a CPU 0, a primeira troca teve intervalo de 29,07 ms. O pico no recorte foi 19,64 ms.
- **Prioridade.** Na perseguição com as CPUs 12 e 13, SSE2 e x264, as quatro rodadas alternaram a prioridade do desenho na ordem nova, antiga, antiga e nova. No recorte, as duas novas tiveram 12 intervalos acima de 25 ms somados e as antigas tiveram 13. Desde a abertura, as somas foram 50 e 41, respectivamente. Houve um campo extra na primeira das duas passagens com a prioridade antiga. Essas rodadas não demonstram vantagem constante de uma prioridade.

### Abertura da perseguição

Repetimos os primeiros 360 quadros de Totem Hokum oito vezes em um núcleo, alternando a prioridade do desenho e invertendo a ordem na segunda metade. Nos quatro testes em 1080p sem gravação, só o primeiro intervalo ultrapassou 25 ms (28,16 a 43,01 ms). Nas quatro gravações com AMF, uma passagem teve três intervalos acima de 25 ms, com pico de 27,40 ms. Nas oito passagens, depois do aquecimento, o maior intervalo foi de 17,50 ms. As repetições curtas não reproduziram o pico de 62,69 ms.

## RC20 · Preparação dos modelos e tempo de apresentação

Na comparação com captura por CPU, os seis combates ficaram em **60,00 FPS de média**. Os intervalos maiores que 25 ms caíram de sete para um nessa rodada. O único na RC20 foi de 26,54 ms no ciclo 9.660 da Nina. A thread de desenho começou 14,86 ms depois do início do ciclo e já não havia espera programada quando terminou o desenho. A simulação desse ciclo levou 2,0 ms. Os tempos não identificam com certeza a causa do atraso. O [relatório da RC20](../analysis/rc20/combates.html) permite conferir cada ponto e a [validação](validacao.md) descreve os testes.

| Trecho | P99 RC19 → RC20 | Pior intervalo RC19 → RC20 | Acima de 25 ms RC19 → RC20 | Pior janela de 60 intervalos na RC20 |
|---|---:|---:|---:|---:|
| Caverna do Caos | 16,69 → 16,68 ms | 17,23 → 20,63 ms | 0 → 0 | 59,96 FPS |
| Totem Hokum | 16,68 → 16,69 ms | 16,84 → 18,00 ms | 0 → 0 | 59,92 FPS |
| Dingodile | 16,77 → 16,73 ms | 27,98 → 17,07 ms | 1 → 0 | 59,98 FPS |
| Nina | 16,77 → 16,91 ms | 28,19 → 26,54 ms | 6 → 1 | 59,41 FPS |
| Cortex | 16,68 → 16,68 ms | 19,86 → 16,76 ms | 0 → 0 | 59,99 FPS |
| Mecha | 16,68 → 16,68 ms | 16,71 → 16,81 ms | 0 → 0 | 60,00 FPS |

Cada versão codificou 13.297 imagens da própria janela oculta em 720p60 com x264. O motor renderizou em 512 × 448, perfil Original em 4:3, escala e texturas 1×, sombras ligadas e VSync desligado. Jogo, medidor e codificador compartilharam as CPUs lógicas 0 e 2 do Ryzen 7 5700X3D. A placa local é uma Radeon RX 9060 XT. A tabela usa os 12.511 intervalos entre apresentações depois dos primeiros 120 quadros e antes dos dez finais de cada cena. Incluindo as pontas, as contagens acima de 25 ms também foram sete e um. As duas versões registraram as mesmas 188 ativações e nenhuma teve intervalo acima de 25 ms nos 1.208 intervalos próximos a elas. Os testes locais não incluem transmissão pela rede, composição da área de trabalho ou medições em uma RTX 3050 e em PCs com vídeo integrado.

A primeira troca após carregar o estado ficou entre 16,67 e 18,47 ms na RC20, ante 21,65 a 24,25 ms na RC19 com a mesma captura. A margem da apresentação agora cresce gradualmente quando o primeiro quadro chega antes de o relógio da simulação estar ativo. O primeiro quadro continua sendo enviado assim que fica pronto. Filmes, mudanças de modo e saltos no relógio descartam essa transição.

### Modo leve em 1080p

A área de desenho da janela oculta foi confirmada em **1920 × 1080**, com cena interna 1×, 16:9 e filtro bilinear. O novo teste também mede o custo da ampliação final na GPU. Os ensaios antigos sem leitura de pixels usavam a área reduzida de uma janela oculta, mesmo quando o tamanho lógico da saída era maior. Nesta série o x264 recodificou um clipe local em paralelo, usando as mesmas duas CPUs lógicas do jogo. As seis médias ficaram em 60,00 FPS.

| Trecho | P99 | Pico após aquecimento | Pico desde a abertura | Mínimo em 60 intervalos |
|---|---:|---:|---:|---:|
| Caverna do Caos | 16,77 ms | 18,15 ms | 24,18 ms | 59,91 FPS |
| Totem Hokum | 16,77 ms | 18,59 ms | 25,98 ms | 59,88 FPS |
| Dingodile | 16,68 ms | 17,39 ms | 19,52 ms | 59,96 FPS |
| Nina | 16,74 ms | 17,07 ms | 21,57 ms | 59,98 FPS |
| Cortex | 16,68 ms | 23,30 ms | 23,57 ms | 59,60 FPS |
| Mecha | 16,74 ms | 16,86 ms | 22,20 ms | 59,99 FPS |

Nenhum dos 12.511 intervalos recortados passou de 25 ms. O único acima desse limiar na execução completa foi o primeiro de Totem Hokum. Não houve espera artificial na troca desse quadro. O P99 e o mínimo móvel usam o mesmo recorte da tabela anterior.

### Codificação por hardware

A captura usa os mesmos comandos e os mesmos quadros do perfil Original em 4:3. O redimensionamento, a leitura das imagens e a conversão de cores continuam na CPU. O AMF codifica em H.264 a 6 Mbit/s na Radeon. O x264 usa quatro threads com o ajuste `veryfast`. A comparação avalia essas duas formas de gravação local. A qualidade e a taxa de bits não foram igualadas.

| Cena | Quadros por codificador | Pico com x264 | Pico com AMF | Pico com AMF desde a abertura |
|---|---:|---:|---:|---:|
| Totem Hokum | 1.800 | 18,00 ms | 16,73 ms | 18,45 ms |
| Nina | 4.445 | 26,54 ms | 17,11 ms | 18,24 ms |
| Dingodile | 2.800 | 17,07 ms | 16,85 ms | 18,32 ms |

O AMF processou todos os 9.045 quadros das três cenas, sem intervalo de apresentação acima de 25 ms. O teste usou as CPUs lógicas 0 e 2. A ferramenta também aceita `--capture --capture-encoder h264_nvenc` e `h264_qsv` quando o hardware e o codificador estão disponíveis. Esses dois modos ainda precisam de medições nos respectivos PCs.

### Um núcleo físico e buffers dinâmicos

Na perseguição com as CPUs lógicas 0 e 1, SSE2 e envio dinâmico de vértices, o x264 ainda encontrou dificuldades no início. Na RC19 houve dez intervalos acima de 25 ms desde a abertura e quatro após o aquecimento. Na RC20 houve doze desde a abertura e dois após o aquecimento. Os doze apareceram nos primeiros 2,2 segundos. O P99 do recorte melhorou de 18,28 para 17,28 ms, mas o pior intervalo do recorte aumentou de 32,32 para 33,55 ms. Com a RC20 e o AMF, o pico desde a abertura ficou em 19,43 ms e o do recorte em 17,74 ms. Todos os testes codificaram as 1.800 imagens da perseguição.

Nos troncos sem captura, com uma CPU lógica disponível, o pior intervalo recortado foi de 17,13 ms. Na escola e nas engrenagens, com duas CPUs lógicas, SSE2 e buffers dinâmicos, os piores intervalos recortados foram de 17,84 e 16,70 ms. Em todos eles a média arredondou para 60,00 FPS.

### Perfil Original em 1080p com um núcleo físico

Na saída de 1920 × 1080 em 4:3 com barras laterais, a preparação das malhas usou SSE2 e buffers dinâmicos. As CPUs lógicas 0 e 1 do mesmo núcleo executaram o jogo, o medidor e a recodificação de um clipe local de 720p60 com o x264 em `veryfast`. O teste de cada trecho incluiu a atividade dos inimigos e dos chefes. Todos os percursos terminaram com o número esperado de campos do relógio.

| Trecho | FPS no recorte | Mínimo em 60 intervalos | Pico no recorte | Pico desde a abertura | Velocidade do vídeo |
|---|---:|---:|---:|---:|---:|
| Caverna do Caos | 60,00 | 59,50 | 25,05 ms | 33,15 ms | 0,864× |
| Totem Hokum | 60,01 | 59,91 | 22,73 ms | 39,93 ms | 0,778× |
| Dingodile | 60,00 | 59,99 | 16,77 ms | 19,81 ms | 0,991× |
| Nina | 60,00 | 59,91 | 17,26 ms | 20,35 ms | 0,852× |
| Cortex | 60,00 | 59,98 | 16,94 ms | 22,73 ms | 0,844× |
| Mecha | 60,00 | 59,94 | 17,59 ms | 24,46 ms | 0,845× |

Um intervalo de 25,05 ms na caverna e três durante o aquecimento das duas áreas com grupos passaram de 25 ms. A taxa do vídeo corresponde ao progresso final informado pelo FFmpeg. Abaixo de 1×, a recodificação ficou atrás do tempo real, mesmo quando o jogo manteve a média perto de 60 FPS. A carga inclui a decodificação do arquivo local e não reproduz exatamente o compartilhamento de tela. Na rodada do perfil Leve com dois núcleos físicos, as seis velocidades ficaram entre 1,00× e 1,04×. Os perfis e os recursos disponíveis mudaram juntos entre as duas séries.

Para testar a margem do codificador, repeti as duas áreas com grupos mantendo o mesmo núcleo, vídeo externo, perfil e comandos. A única mudança foi `--encode-preset ultrafast` no x264. O FFmpeg registrou 1,02× nas duas execuções. Na Caverna do Caos, o pico caiu de 25,05 para 18,88 ms no recorte e de 33,15 para 23,01 ms desde a abertura. Em Totem Hokum, caiu de 22,73 para 19,52 ms no recorte e de 39,93 para 39,12 ms desde a abertura. Essa última passagem registrou um campo extra. O preset mais rápido pode aumentar o volume de dados ou reduzir a qualidade a uma taxa de bits fixa. Nenhuma configuração externa de gravação foi alterada.

### Tarefas auxiliares de geometria em Totem Hokum

A perseguição foi repetida seis vezes com as CPUs lógicas 0 e 1, SSE2, buffers dinâmicos e captura dos 1.800 quadros em 720p60 com x264. A quantidade de tarefas de geometria foi a única alteração entre execuções. A ordem foi 1, 0, 2, 2, 0, 1. Cada linha apresenta os dois valores na ordem de execução.

| Tarefas | P99 no recorte | Pico no recorte | Acima de 25 ms no recorte | Acima de 25 ms desde a abertura | Campos extras |
|---|---:|---:|---:|---:|---:|
| 0 | 19,60 e 19,05 ms | 68,14 e 32,31 ms | 6 e 2 | 19 e 15 | 2 e 2 |
| 1 | 19,06 e 19,27 ms | 24,07 e 30,38 ms | 0 e 5 | 4 e 17 | 0 e 0 |
| 2 | 17,69 e 17,60 ms | 25,66 e 27,98 ms | 1 e 1 | 10 e 5 | 1 e 0 |

A configuração padrão com dois auxiliares apresentou o menor P99 nas duas rodadas e a menor soma de intervalos maiores que 25 ms. A primeira rodada ainda teve um campo extra. A captura em um único núcleo com x264 pode causar atrasos mesmo com esse ajuste. Os valores completos estão no [relatório](../analysis/rc20/combates.html#cargas).

### Troncos e avanço do relógio

A primeira captura em 720p60 no perfil Original falhou nos testes de desempenho e trajetória. Foram **48,32 FPS**, P99 de 76,65 ms, pico de 348,53 ms e 173 intervalos acima de 25 ms no recorte. Em 155 quadros, a etapa posterior à apresentação levou mais de 25 ms. O diagnóstico lê pixels da GPU e grava cada quadro em um arquivo PPM antes de entregá-lo ao x264. Essa exportação síncrona fica desativada na partida normal. O registro agrupa leitura, gravação e outras operações. Ele não permite atribuir os atrasos exclusivamente ao disco.

Quando a fila de desenho enche, o jogo espera pelo renderizador. Ao retomar, a simulação processa os pulsos já vencidos para acompanhar o tempo real. Nesta execução, o relógio acumulou 8.939 campos em 8.500 ciclos. Os comandos do teste são indexados pelo ciclo. A partir do ciclo 6.881, houve diferenças em 162 das 164 amostras de posição, velocidade, câmera e tempo. A última posição do Crash foi (17,444, 1,282, −84,389), contra (−59,691, 0,192, 69,175) no controle. Congelar a simulação em um campo por ciclo desaceleraria o jogo durante uma queda de FPS. O relógio foi mantido.

As três repetições programadas usaram os mesmos 1.640 quadros e comandos por execução. Apenas a segunda repetição mudou o diretório de saída temporário para o disco do sistema. Todas ficaram em 60,00 FPS, sem intervalos acima de 25 ms após o aquecimento. Os picos foram 16,86, 16,70 e 17,13 ms. As 164 amostras de cada uma coincidiram com os dois controles independentes, sem gravação e com codificação de vídeo externo. A origem da primeira queda permanece em aberto.

### Custo da geometria

A projeção de vértices processa várias coordenadas de uma vez, mantendo a divisão, o arredondamento e a saturação dos valores inteiros. Em seis pares de execuções alternadas de 336 preparações, a mediana das medianas passou de 1,730 para 1,356 ms em SSE2 e de 1,456 para 0,829 ms em AVX2/FMA. Isso representa reduções de 21,6% e 43,1% nessa operação isolada. O ganho depende da cena. No caminho dinâmico do OpenGL, o Windows passou a aproveitar o envio da faixa inteira ao liberar o mapeamento. O caminho persistente permanece disponível. `TE_VERTEX_RING=dynamic-explicit` seleciona a descarga explícita anterior para diagnóstico.

## RC19 · Tempo entre quadros nas ondas e nos chefes

Nos dois trechos com grupos de inimigos, o pior intervalo passou de **33,83 para 17,23 ms**. A luta com Nina e a sala do Dingodile ainda tiveram picos isolados. Todas as seis médias arredondaram para 60,00 FPS. A meta de 60 Hz pede um quadro a cada 16,67 ms, então a média sozinha esconde os atrasos.

| Trecho | P99 RC18 | P99 RC19 | Pior RC18 | Pior RC19 | Acima de 25 ms RC18 → RC19 |
|---|---:|---:|---:|---:|---:|
| Caverna do Caos | 19,46 ms | 16,69 ms | 30,84 ms | 17,23 ms | 2 → 0 |
| Totem Hokum | 19,37 ms | 16,68 ms | 33,83 ms | 16,84 ms | 4 → 0 |
| Dingodile | 16,78 ms | 16,77 ms | 24,03 ms | 27,98 ms | 0 → 1 |
| Chefe final com Nina | 16,86 ms | 16,77 ms | 21,03 ms | 28,19 ms | 0 → 6 |
| Chefe final com Cortex | 16,87 ms | 16,68 ms | 21,62 ms | 19,86 ms | 0 → 0 |
| Chefe final com Mecha | 17,34 ms | 16,68 ms | 20,04 ms | 16,71 ms | 0 → 0 |

Os [gráficos por trecho](../analysis/rc19/combates.html) mostram a primeira execução de cada versão, incluindo o aquecimento. O jogo, o medidor e o x264 compartilharam as CPUs lógicas 0 e 2 do Ryzen 7 5700X3D, com uma Radeon RX 9060 XT. O perfil Original usou 4:3, 1×, sombras ligadas, VSync desligado, janela oculta e áudio simulado. A captura leu as 13.297 imagens em 512 × 448 e as codificou em 720p60 por versão. Medimos o início de cada troca de buffers. A captura e a codificação são locais. Ainda falta medir a composição da área de trabalho e a transmissão real em uma RTX 3050 e em PCs com vídeo integrado.

Após descartar os primeiros 120 e os últimos dez quadros de cada trecho, ficaram 12.511 intervalos por versão. O percentil 99 caiu nos seis trechos. Os intervalos acima de 25 ms passaram de 6 para 7, e os acima de 33,33 ms de 1 para 0. Incluindo as pontas, foram 7 maiores que 25 ms em cada versão. Nenhum dos sete atrasos da RC19 coincidiu com as janelas de três ciclos antes e depois das 188 ativações monitoradas. As janelas cobrem 1.208 intervalos e representam o início de comportamentos específicos.

### Repetições nas lutas com picos

| Luta e carga, CPUs 0 e 2 | P99 | Pior intervalo | Intervalos acima de 25 ms |
|---|---:|---:|---:|
| Nina, segunda captura interna RC18 | 20,34 ms | 46,25 ms | 33 |
| Nina, segunda captura interna RC19 | 16,68 ms | 18,43 ms | 0 |
| Nina, clipe externo RC19 | 16,69 ms | 16,77 ms | 0 |
| Dingodile, sem codificador RC19 | 16,69 ms | 16,89 ms | 0 |
| Dingodile, clipe externo RC19 | 16,70 ms | 17,36 ms | 0 |

Na segunda captura da Nina, a pior janela móvel de 60 intervalos passou de 58,19 para 59,89 FPS. As 33 ocorrências na RC18 e os seis picos na primeira execução da RC19 mostram a variação entre rodadas. O ponto de 27,98 ms em Dingodile, no ciclo 6.539, ficou abaixo de 25 ms nas duas repetições. Houve um pico durante o aquecimento de cada repetição com clipe externo e na de Dingodile sem codificador. As ocorrências isoladas continuam em observação. A codificação de um clipe externo disputa CPU com o jogo, mas não lê o conteúdo da tela.

### Poucos núcleos e codificação em paralelo

| Perfil e trecho | CPUs lógicas | Carga adicional | P99 | Pior intervalo |
|---|---|---|---:|---:|
| Leve, Caverna do Caos | 0 e 2 | Codificação de clipe | 16,86 ms | 24,69 ms |
| Leve, Totem Hokum | 0 e 2 | Codificação de clipe | 16,95 ms | 24,63 ms |
| Leve, Cortex | 0 e 2 | Codificação de clipe | 16,69 ms | 17,86 ms |
| Leve, Totem Hokum, SSE2 e buffers dinâmicos | 0 e 1 | Nenhuma | 16,69 ms | 16,77 ms |
| Original, troncos | 0 | Nenhuma | 16,88 ms | 19,06 ms |
| Original, troncos, SSE2 e buffers dinâmicos | 0 e 2 | Codificação de clipe | 16,77 ms | 19,08 ms |
| Original, engrenagens, SSE2 e buffers dinâmicos | 0 e 2 | Nenhuma | 16,68 ms | 16,83 ms |
| Original, escola, SSE2 e buffers dinâmicos | 0 e 2 | Nenhuma | 16,96 ms | 17,56 ms |
| Original, troncos | 0 e 2 | Captura interna 720p60 | 16,69 ms | 17,04 ms |
| Original, troncos | 0 a 3 | Captura interna 1080p60 | 17,11 ms | 18,53 ms |

Os valores seguem o mesmo recorte da tabela principal. A codificação de clipe usa um vídeo local em paralelo com o jogo. O perfil Leve usa 16:9, filtro bilinear, escala 1× e o limite de 60 FPS do atalho. No teste de Totem Hokum com duas threads de um núcleo, o P99 na RC18 era 17,23 ms, o pior intervalo era 18,52 ms e o tempo médio da thread de apresentação fora de espera e troca de buffers passou de 8,32 para 3,34 ms. As duas versões tiveram um intervalo maior que 25 ms no aquecimento. Forçar SSE2 e reduzir a afinidade exercita os caminhos de compatibilidade, mantendo o cache e a frequência da CPU local.

### Medidor do modo leve

O [medidor](../tools/medir_combates.ps1) rodou os seis trechos sem restrição de CPU, sem captura e sem áudio em janela oculta. O [resumo](../analysis/rc19/real/resumo.json) confirma 60,00 FPS de média em cada cena e sequência íntegra. Na mesma janela de 12.511 intervalos, o pior foi de 17,13 ms. Todas as rodadas tiveram o primeiro intervalo entre 25,4 e 27,3 ms ao carregar o estado. Os demais ficaram abaixo de 25 ms. O [kit da RC19](../analysis/rc19/Medir-combates-RC19.zip) inclui os estados e os comandos de teste. Use o executável correspondente ao repetir o teste em outro computador.

### Mudanças no motor

- A projeção e o recorte de malhas usam operações vetoriais SSE2 ou AVX2 com FMA de acordo com o processador. No teste isolado de 47.040 triângulos a mediana passou de 2,70 ms para 2,18 ms em SSE2 e 1,50 ms com FMA.
- Com duas CPUs lógicas disponíveis no Windows, duas threads preparam a geometria. Na parte mais pesada da perseguição, entre as apresentações 94.801 e 95.400, o tempo médio de preparação caiu de 7,45 para 5,08 ms. A espera pelo resultado caiu de 4,72 para 0,97 ms. Os valores incluem as demais mudanças da versão.
- Quadros sem interpolação reaproveitam os dados dos vértices durante o desenho. Quadros interpolados mantêm a cópia. O OpenGL evita repetir comandos quando as máscaras de escrita de cor e profundidade já estão corretas.
- Para isolar as mudanças em testes, use `TE_GFX_MESH_SIMD=0` para o cálculo escalar, `1` para SSE2 e `2` para detecção automática. `TE_GFX_BUILD_THREADS=1` limita a preparação a uma thread. `TE_GFX_EXPAND_VIEW=0` força a cópia e `TE_GFX_PC_MASK_CACHE=0` desativa o reaproveitamento das máscaras.

## RC18 · Inimigos, chefes e captura

O [relatório dos combates](../analysis/rc18/combates.html) mostra cada intervalo de apresentação, com as janelas de ação marcadas no gráfico. A [validação](validacao.md) descreve os seis roteiros e os controles usados. A meta a 60 Hz é apresentar um quadro a cada 16,67 ms. Para medir as oscilações, a tabela mostra o percentil 99 (P99) e conta os intervalos maiores que 25 ms. Valores menores são melhores.

| Trecho | P99 RC17 | P99 RC18 | Acima de 25 ms na RC17 | Acima de 25 ms na RC18 | Pior intervalo RC18 |
|---|---:|---:|---:|---:|---:|
| Caverna do Caos | 22,24 ms | 19,46 ms | 3 | 2 | 30,84 ms |
| Totem Hokum | 27,33 ms | 19,37 ms | 25 | 4 | 33,83 ms |
| Dingodile | 16,68 ms | 16,78 ms | 2 | 0 | 24,03 ms |
| Chefe final com Nina | 20,76 ms | 16,86 ms | 17 | 0 | 21,03 ms |
| Chefe final com Cortex | 22,07 ms | 16,87 ms | 9 | 0 | 21,62 ms |
| Chefe final com Mecha | 19,85 ms | 17,34 ms | 1 | 0 | 20,04 ms |

Na RC18, a média das seis cenas ficou em 60,00 FPS ao arredondar para duas casas. Em Totem Hokum, a pior janela móvel de 60 intervalos passou de 54,0 para 59,0 FPS. Na caverna os dois picos da RC18 aconteceram durante a câmera dirigida. A parte jogável subsequente teve pico de 17,93 ms. Na RC17 os três picos ocorreram no trecho jogável. A introdução ainda merece atenção.

O teste usou o perfil Original em 4:3 com sombras, textura e renderização 1×, sem VSync, áudio simulado e relógio em tempo real. O Ryzen 7 5700X3D tinha as CPUs lógicas 0 e 2 disponíveis para o jogo, a leitura dos pixels e o codificador simultâneo. A GPU era uma Radeon RX 9060 XT. O programa capturou a própria janela oculta em 512×448 e o x264 codificou em 1280×720 a 60 FPS. O teste não transmite a tela pela rede. Restringir os núcleos testa a concorrência por CPU. A potência da GPU e o desempenho por núcleo ainda são os da máquina local.

Cada versão codificou 13.297 imagens, sem saltos de numeração. Medimos o início de cada troca de buffers. Isso permite medir os atrasos do jogo antes da exibição pelo sistema. Descontando os primeiros 120 quadros e os últimos dez de cada cena, sobraram 12.511 intervalos por versão. Os intervalos acima de 25 ms passaram de **57 para 6** e os maiores que 33,33 ms passaram de 5 para 1. Incluindo o início e o fim, foram **74 e 7** acima de 25 ms. Cada par representa uma execução por versão. Os valores variam com a carga externa.

### Mudanças no PC

- O jogo reaproveita posições de sombras em malhas com repetições suficientes, dados da vista de partículas e memória dos lotes de personagens animados. As sombras continuam ligadas.
- O OpenGL atualiza os parâmetros necessários ao shader selecionado. Em dois testes sintéticos com 30 mil desenhos cada, as chamadas de atualização caíram de 93.540 para 46.584 e de 102.020 para 64.256. As comparações não detectaram diferenças.
- O cálculo de visibilidade tem caminhos para CPUs com SSE2 e para CPUs com AVX2 e FMA. Os três modos, incluindo o de referência, passaram nos 288 mil casos de teste cada. O modo de teste SSE2 e os buffers dinâmicos permitem exercitar esses caminhos no PC local.
- Em tempo real, quando o Windows disponibiliza até quatro processadores lógicos para o jogo, o processo em foco pode usar prioridade **Acima do normal**. O jogo restaura a prioridade ao perder foco ou sair e respeita alterações externas. Para desativar esse ajuste, defina `TE_NO_PLAY_PRIORITY=1` antes de abrir o jogo. Com até dois processadores lógicos, a entrega pode adiantar até 2 ms se houver tempo livre.
- O gravador interno escreve os dados por linha. Parte do ganho dos testes com captura vem dessa mudança específica da ferramenta. Para separar esse custo, também usamos uma codificação externa em paralelo com o jogo sem exportar imagens dele.

### Ensaios complementares

O [medidor de rotas](../tools/bench_beach.py) usou o mesmo percurso da praia para variar o número de processadores lógicos e a carga de vídeo. Os tempos são da RC18. A captura em 1080p corresponde à saída do codificador a partir do quadro Original do jogo.

| Ensaio | CPUs lógicas | P99 | Maior intervalo | Acima de 25 ms |
|---|---:|---:|---:|---:|
| Praia, sem captura | 1 | 16,68 ms | 18,90 ms | 0 |
| Praia, dois threads do mesmo núcleo | 2 | 16,72 ms | 17,03 ms | 0 |
| Praia, um thread por núcleo | 2 | 16,68 ms | 17,00 ms | 0 |
| Praia, SSE2 e OpenGL com buffers dinâmicos | 2 | 16,68 ms | 17,14 ms | 0 |
| Engrenagem, SSE2 e buffers dinâmicos | 2 | 16,68 ms | 16,71 ms | 0 |
| Escola, SSE2 e buffers dinâmicos | 2 | 17,01 ms | 20,09 ms | 0 |
| Praia com captura a 720p60 | 2 | 16,77 ms | 17,24 ms | 0 |
| Praia com captura a 1080p60 | 4 | 16,81 ms | 17,88 ms | 0 |
| Praia com codificação de vídeo externa | 2 | 16,77 ms | 17,92 ms | 0 |
| Praia com vídeo externo, SSE2 e buffers dinâmicos | 2 | 16,77 ms | 19,61 ms | 0 |

No ensaio com vídeo externo, o FFmpeg transcodificou um vídeo local a 720p60 pelo processador enquanto o jogo seguia os mesmos comandos. Na praia, o pior intervalo caiu de 49,69 para 17,92 ms e os picos acima de 25 ms passaram de 16 para zero. Com buffers dinâmicos, passaram de 11 para zero. Ainda falta medir a transmissão ao vivo na RTX 3050 e testar hardware integrado e dedicado de menor desempenho.

### Perfil leve em 16:9 com vídeo em paralelo

O atalho usa escala 1× e filtro bilinear. Repetimos dois trechos de combate com os mesmos comandos, o perfil leve e o mesmo vídeo externo em duas CPUs lógicas. Acrescentamos a caverna para observar a introdução na nova versão. A gravação interna do jogo ficou desligada nessas medições.

| Trecho | Versão | FPS médio | P99 | Maior intervalo | Acima de 25 ms |
|---|---|---:|---:|---:|---:|
| Totem Hokum | RC17 | 60,01 | 29,71 ms | 42,14 ms | 47 |
| Totem Hokum | RC18 | 60,00 | 17,40 ms | 20,60 ms | 0 |
| Cortex | RC17 | 60,00 | 22,57 ms | 36,01 ms | 15 |
| Cortex | RC18 | 60,00 | 16,67 ms | 16,82 ms | 0 |
| Caverna do Caos | RC18 | 60,00 | 17,66 ms | 21,17 ms | 0 |

### Como medir durante uma partida

O atalho **Modo leve 60 FPS** usa `PC/userdata/leve.ini` e fixa a taxa de apresentação ao iniciar. Para medir no próprio PC, rode `.\tools\medir_60fps.ps1 -Leve60` no PowerShell. O [medidor](../tools/medir_60fps.ps1) registra apenas os tempos, contadores e parâmetros de apresentação. Ao encerrar o jogo normalmente, o CSV e o resumo ficam ao lado do executável. Sem `-Leve60`, a medição usa o perfil principal. O resumo da sessão inclui menus e carregamentos e discrimina interrupções maiores que um segundo.

## RC17 · Captura do jogo a 60 FPS

A RC17 usa AVX2 e FMA quando a CPU e o sistema têm suporte. O [teste de visibilidade](../tools/test_rc17_box.ps1) comparou 288 mil casos por versão com a referência, inclusive em diferentes modos de arredondamento. Na máquina de teste, 436 classificações sintéticas passaram de 0,4815 para 0,0668 ms de mediana. O caminho escalar permanece disponível. O OpenGL também reaproveita os vértices da apresentação enquanto o recorte e a orientação se mantêm.

Em 60 Hz com VSync desligado e mais de dois processadores lógicos disponíveis, o jogo antecipa gradualmente a entrega de 11 até 8 ms após o início do ciclo quando há folga. Atrasos repetidos ampliam o prazo novamente. O relógio da simulação não muda. A espera ativa antes da apresentação também se ajusta à precisão do temporizador do Windows.

O [teste da praia](../tools/bench_beach.py) usou um Ryzen 7 5700X3D e uma Radeon RX 9060 XT. A configuração foi Original em 4:3, escala interna e texturas 1×, filtro do jogo, sombras e contador ativos, limite de 60 FPS e VSync desligado. A opção `--capture` lê cada imagem de 512 × 448 da janela oculta, ajusta para 4:3 com barras laterais e envia ao x264 com quatro threads, *veryfast* e *zerolatency*. Cada execução codificou 1.640 quadros. O relatório mede os 1.510 centrais após descartar 120 de aquecimento e 10 do encerramento. Os testes não acessam a área de trabalho nem enviam dados pela rede.

| Captura a 720p60 | [RC16](../analysis/rc17/capture16/report.json) | [RC17](../analysis/rc17/capture/report.json) |
|---|---:|---:|
| Média de quadros exportados por segundo | 60,00 | 60,00 |
| Tempo médio da simulação | 1,73 ms | 1,53 ms |
| Trabalho médio do renderizador com leitura e exportação | 6,48 ms | 6,72 ms |
| Tempo médio entre início do ciclo e fim da exportação | 15,65 ms | 12,66 ms |
| P99 desse tempo | 16,93 ms | 14,15 ms |
| Exportações concluídas depois do início do ciclo seguinte | 28 | 0 |
| Maior intervalo entre exportações concluídas | 19,12 ms | 18,82 ms |

O ganho principal veio da antecipação da entrega. O custo médio de renderização com a cópia dos pixels aumentou 0,24 ms nesta passagem. Na RC17 o registro também inclui o instante da chamada de troca de buffers. O intervalo entre chamadas ficou em 16,68 ms no percentil 99 e 16,77 ms no pior caso. Atrasos de exportação e perda de quadros são medidas distintas.

Na [captura da RC17 em 1080p60](../analysis/rc17/stress/report.json), com `--capture --capture-height 1080`, a média foi de 60,00 FPS. O intervalo P99 entre chamadas de troca foi de 16,67 ms e o maior foi de 16,71 ms. O codificador recebeu todas as 1.640 imagens sem duplicação ou descarte. A resolução interna permaneceu em 1×. A resolução de saída do vídeo foi de 1920 × 1080.

Uma segunda comparação usou o vídeo local de 720p60 com `--encode`, sem exportar as imagens do jogo. O tempo médio da simulação foi de [1,76 ms na RC16](../analysis/rc17/bench16/report.json) e [1,47 ms na RC17](../analysis/rc17/bench/report.json). O trabalho médio do renderizador passou de 1,41 para 1,55 ms. As duas versões mantiveram 60,00 FPS nesse teste.

Estas medições cobrem o trecho da praia até a ponte dos gambás, em janela oculta e com áudio simulado. Ainda é preciso validar o compartilhamento real na RTX 3050, incluindo a composição da janela, o aplicativo de transmissão e o codificador escolhido.

## RC16 · Praia em 4:3 com codificação de vídeo

O [teste da praia](../tools/bench_beach.py) repetiu os comandos do primeiro tronco até a ponte dos gambás em uma janela oculta, com relógio real, contador ligado, resolução 1×, filtro original, texturas 1×, VSync desligado e limite de 60 FPS. Cada execução usou o estado do ciclo 6860 da própria versão. Foram avaliadas 1.510 apresentações por versão após descontar o aquecimento e o encerramento. O FFmpeg recodificou ao mesmo tempo um vídeo local de 720p a 60 FPS com x264, perfil de velocidade *veryfast* e quatro threads. A saída foi descartada. O teste não capturou a área de trabalho nem transmitiu pela rede.

| Medida | [RC15](../analysis/rc16/bench/rc15/report.json) | [RC16](../analysis/rc16/final/bench/report.json) |
|---|---:|---:|
| Apresentações por segundo | 60,00 | 60,00 |
| Tempo médio da simulação | 2,42 ms | 1,82 ms |
| P99 da simulação | 4,20 ms | 2,70 ms |
| Tempo médio de desenho sem espera ou troca de buffers | 1,59 ms | 1,46 ms |
| P99 do intervalo entre apresentações | 16,80 ms | 16,75 ms |
| Maior intervalo entre apresentações | 17,05 ms | 17,12 ms |
| Intervalos acima de 25 ms | 0 | 0 |

O teste local usou um Ryzen 7 5700X3D e uma Radeon RX 9060 XT. Os números indicam menor custo de simulação nessa passagem. A queda para 26,9 FPS da RTX 3050 não se repetiu aqui. A janela oculta não mede a cadência no monitor nem os efeitos de um programa de captura ou do codificador da placa de vídeo.

O port agora solicita a GPU dedicada quando o sistema oferece essa escolha. Em drivers compatíveis com armazenamento persistente de buffers, o OpenGL compartilha o mesmo mapeamento entre vários envios de vértices. O caminho anterior continua disponível com `TE_VERTEX_RING=dynamic`. O [teste dos dois caminhos](../analysis/rc16/final/stream/report.json) comparou as imagens em 16 instantes por filtro, com Nítido e Bilinear. A simulação descarta cedo os raios que permanecem de um mesmo lado do plano de colisão. O [teste diferencial](../analysis/rc16/ray/report.txt) verificou 1.060.000 casos contra o cálculo completo.

No modo Automático, uma janela curta permite reduzir o trabalho de interpolação em sobrecarga prolongada. No teste de cadência com meta de 180 Hz e entrega simulada de 26,9 FPS, o ajuste ocorreu após 11 intervalos, cerca de 409 ms. Esse teste mede o tempo para mudar a meta. A velocidade do jogo e os limites escolhidos manualmente permanecem iguais.

## Renderização da RC14

No Windows, o OpenGL aceita diretamente os vértices projetados pelo jogo. A GPU ajusta as coordenadas de textura. Casos como neblina e transformações especiais de textura conservam a conversão anterior. Depois da interpolação, o port pode enviar juntas as sequências de triângulos com o mesmo estado gráfico. A ordem dos triângulos continua igual. O agrupamento respeita cópias de tela, partículas e operações de sombra.

Na máquina com Ryzen 7 5700X3D e Radeon RX 9060 XT, quatro passagens alternadas pela praia usaram 920 ciclos a partir do estado 2.668, renderização interna 4×, saída 1920 × 1080, Nítido, texturas até 16× e meta fixa de 180 FPS. A janela estava oculta e o VSync desligado. A análise exclui o aquecimento de 120 imagens e as últimas dez. O trabalho de renderização desconta a espera programada e a troca de buffers.

| Versão e passagem | Trabalho médio por quadro | P95 do trabalho | Apresentações por segundo |
|---|---:|---:|---:|
| [RC13 A](../analysis/rc14/bench/bench13A/stats.json) | 4,161 ms | 5,477 ms | 177,0 |
| [RC14 A](../analysis/rc14/bench/bench14A/stats.json) | 3,170 ms | 4,501 ms | 177,6 |
| [RC14 B](../analysis/rc14/bench/bench14B/stats.json) | 3,267 ms | 4,726 ms | 177,9 |
| [RC13 B](../analysis/rc14/bench/bench13B/stats.json) | 4,143 ms | 5,738 ms | 176,4 |

A média das duas passagens caiu de 4,152 para 3,219 ms de trabalho por quadro, uma redução de 22,5%. A simulação permaneceu próxima de 60 Hz. Essa medição local cobre a praia. Outras fases podem apresentar custos diferentes.

Com a janela visível, a tela a 180 Hz, VSync ligado e taxa automática, o PresentMon registrou [121,81 FPS na RC13](../analysis/rc14/live/rc13/report.json) e [178,14](../analysis/rc14/live/rc14/report.json) e [177,83 FPS](../analysis/rc14/live/rc14b/report.json) na RC14. Só a RC13 manteve o foco necessário nas amostras. Por isso, as médias de tela são indicativas e não permitem atribuir uma porcentagem de ganho à atualização. Os relatórios preservam a falha do critério de foco.

Para comparar as rotas de desenho na mesma compilação, use `TE_GFX_PC_RAW=0` para voltar à conversão em CPU e `TE_GFX_PC_RUNS=0` para separar novamente os envios. O teste `tools/test_pc_stream.py` valida as duas opções juntas com e sem otimização.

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
