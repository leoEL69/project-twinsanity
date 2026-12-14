# Reconstrução de cor das cenas pré-renderizadas

## Upscale da RC12

Na [comparação da abertura](../analysis/rc12/Comparar%20RC12.html), use **Ilha**, **Emblema** e **Árvore** para os três planos completos de `H01_A.PSS`. **Cabana**, **Corações** e **Luva** mostram os recortes. A divisória coloca a RC11 e a RC12 no mesmo instante, nos ciclos 3.938, 4.290 e 4.630. O vídeo de origem mede 512 × 288. No perfil HD o renderizador recebe 2.048 × 1.152, como na RC11. O ganho desta versão está no tratamento dos contornos durante a ampliação.

O filtro ajusta o contraste local em duas escalas no quadro intermediário e limita a correção pelos valores vizinhos. Não gera personagens, objetos ou novos quadros de filme. O desfoque de fundo e os limites de detalhe do vídeo comprimido permanecem. Para comparar com a RC11, inicie o jogo com `TE_MOVIE_DETAIL=0` e a mesma escala. Reinicie sem essa variável para voltar ao padrão.

O [teste do filtro](../analysis/rc12/cinema/test1/report.json) usou quatro quadros por arquivo nos 22 vídeos. No [teste de reprodução](../analysis/rc12/filmes/report.json) da abertura, a trilha estéreo antes da saída de áudio coincidiu byte a byte com a versão anterior. As legendas apareceram nas mesmas marcações e a reprodução voltou à partida. As resoluções por perfil e os comandos de teste abaixo continuam válidos.

## Reprodução na RC11

Abra [Ilha e Estátua no comparador](../analysis/rc11/Detalhes%20RC11.html) para ver duas cenas com os tratamentos da RC10 e da RC11. O jogo trabalha sobre cada quadro decodificado do disco. Antes de ampliar, atenua as descontinuidades de blocos MPEG em áreas de pouco contraste, suaviza as linhas alternadas em contornos móveis e recupera o contraste local com limites de luminosidade. A compressão do disco ainda limita o detalhe, sobretudo em objetos muito pequenos ou em movimento rápido.

| Vídeos | Resolução original | Imagem enviada ao renderizador no perfil HD |
|---|---:|---:|
| 13 | 512 × 288 | 2.048 × 1.152 |
| 3 | 512 × 448 | 1.024 × 896 |
| 6 | 640 × 480 | 1.280 × 960 |

Com escala interna 2×, a ampliação é de 2× para todos os filmes. A partir de 3× vale a tabela acima. O modo leve mantém o tamanho original. A apresentação conserva a proporção dos vídeos. Para repetir o tratamento da RC10, defina `TE_MOVIE_RESTORE=0` antes de iniciar. A ISO e a trilha sonora permanecem intactas.

O [teste do filtro](../analysis/rc11/video/report.json) leu quatro quadros de cada vídeo. O [teste de reprodução](../analysis/rc11/filmes/report.json) usou o pacote de Windows com o perfil em português, verificou três filmes da abertura e as legendas de H01_A e confirmou o retorno ao jogo. Para repetir com pastas de saída novas, use o ambiente de compilação do projeto.

```powershell
python -B tools/test_movie_restore.py --iso $env:TWINSANITY_ISO --out analysis/teste-filtro
python -B tools/test_audio_sync.py --suite movies --hd-movies --text portuguese --exe 'PC/Crash Twinsanity.exe' --out analysis/teste-abertura
```

## Conversão de cor

A versão Windows interpola a cor entre duas amostras vizinhas do MPEG-2. Isso reduz os degraus de cor que se repetiam a cada duas colunas, especialmente em contornos coloridos. Essa etapa trabalha na resolução do disco.

## Escopo

O [inventário da ISO NTSC-U](../analysis/fmv.json) tem 22 vídeos PSS a 30 quadros por segundo. São 13 em 512 × 288, três em 512 × 448 e seis em 640 × 480. O primeiro quadro de cada vídeo usa YUV 4:2:0, matriz `bt470bg`, faixa limitada de TV e crominância posicionada à esquerda.

Na conversão anterior, duas colunas consecutivas compartilhavam a mesma crominância. A medição usa o `sws_getContext` local com `SWS_BILINEAR` e origem e destino do mesmo tamanho. Em uma rampa de U com luminância e V constantes, o canal azul produziu `65, 65, 97, 97, 130, 130, 162, 162`.

O novo [conversor](../native/engine/engine/ipu/hle/fmv_chroma.h) conserva U e V das colunas pares, calcula a média entre essas amostras para a coluna intermediária e estende o último par na borda direita. Usa o Y de cada pixel e faz o arredondamento final na transformação BT.601 para RGBA. Não mistura linhas, campos ou quadros. Não há quadro de espera, textura adicional nem mudança na proporção, no áudio ou no relógio.

A ativação ocorre no [cliente de filmes](../native/engine/engine/platform/ps2e/ps2e_movie.cpp). O [decodificador](../native/engine/engine/ipu/hle/ffmpeg_video_decoder.cpp) usa o tratamento para RGBA com YUV420P limitado, posição de crominância `left` e matriz BT.470BG ou SMPTE 170M. Em caso de outro formato, dimensões ímpares ou passos de linha incompatíveis, mantém o caminho anterior de libswscale. A saída planar e os demais clientes do decodificador permanecem inalterados.

Para comparar, execute a mesma cena com a variável de ambiente `TE_MOVIE_CHROMA=0` antes de abrir o jogo. Remova a variável para restaurar o padrão. Com `TE_MOVIE_TRACE=1`, o primeiro quadro que usa a interpolação registra `left chroma interpolation`.

## Entrelaçamento

Todos os fluxos declaram ordem de campos `bb`. O filtro `idet` do FFmpeg classificou individualmente os primeiros 120 quadros de cada PSS. Ele estima a estrutura das linhas pela imagem, e pode ficar inconclusivo em cenas com pouco movimento.

| Amostra | Primeiro campo superior | Primeiro campo inferior | Progressivos | Indeterminados |
| --- | ---: | ---: | ---: | ---: |
| Todos os 22 PSS | 106 | 139 | 1.337 | 1.058 |
| Os 13 PSS de 512 × 288 | 36 | 8 | 764 | 752 |
| H01_A | 0 | 0 | 20 | 100 |
| H03_F | 0 | 0 | 96 | 24 |
| H04_DA | 1 | 8 | 90 | 21 |
| VIVENDI | 0 | 95 | 1 | 24 |

Os resultados variam entre cenas. Aplicar desentrelaçamento global poderia reduzir a definição de imagens progressivas. A mudança trata apenas o eixo horizontal. O efeito de pente de campos em movimento pode permanecer em alguns vídeos.

## Teste de precisão

O [teste isolado](../tools/test_fmv_remaster.py) decodifica em memória os quadros de índices 24, 49, 74 e 99 de cada PSS, contando a partir de zero. Ele oculta amostras ímpares de U e V que têm vizinhos dos dois lados e mede o erro de estimá-las com apenas o vizinho esquerdo ou com a média dos dois. Cada linha abaixo reúne as duas componentes.

| Vídeo | Erro absoluto médio com repetição | Com interpolação |
| --- | ---: | ---: |
| H01_A | 2,93047 | 1,78643 |
| H02_A | 1,50731 | 0,91514 |
| H03_F | 1,34422 | 0,79370 |
| H04_DA | 1,85192 | 1,30243 |
| H04_DB | 2,27547 | 1,31604 |
| Conjunto de 4.416.384 valores | 1,26646 | 0,81420 |

O erro da estimativa diminuiu nos 22 arquivos. A redução total de **35,711%** se refere a essa amostra de crominâncias ocultas, em níveis de oito bits. A medida não equivale a uma porcentagem de melhora visual e não usa um original sem compressão.

O teste compara ainda o núcleo inteiro com uma conversão independente de dupla precisão usando os mesmos pontos intermediários. O maior desvio foi de um nível por canal RGB. Também confere o alfa, as bordas, os passos de linha, os limites do buffer e a recusa de planos inválidos. O custo mediano do núcleo isolado em Clang x64 otimizado foi 0,234 ms para 512 × 288, 0,364 ms para 512 × 448 e 0,516 ms para 640 × 480 em dados sintéticos. Os tempos variam com a máquina e excluem decodificação, entrega da textura e apresentação.

## Repetição local

O teste usa Python com NumPy e o Clang e FFmpeg já disponíveis no projeto. O comando abaixo compila apenas uma função de teste do cabeçalho. A opção `--iso` habilita a leitura local, sem abrir janela ou gravar imagens, vídeo ou som. Sem ela, são executados apenas os testes sintéticos.

```powershell
python -B tools/test_fmv_remaster.py --scratch .\analysis\fmv-test --iso $env:TWINSANITY_ISO
```

Na RC05, o registro da execução em tempo real confirmou a ativação nos dois logotipos e na abertura de Novo Jogo. A sessão terminou durante o terceiro vídeo. Houve 1.301 quadros decodificados e nenhuma falha de abertura, vídeo pulado ou amostra de silêncio inserida pelo leitor de filmes. Os vídeos avançam no ritmo da fonte, sem interpolar movimento entre os quadros pré-renderizados. A simulação do jogo permanece a 60 Hz.
