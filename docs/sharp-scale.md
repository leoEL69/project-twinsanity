# Ampliação da imagem final no OpenGL de desktop

O filtro suaviza a transição entre pixels, concentrando um pouco mais a cor perto de cada centro do que o bilinear comum. Ele se aplica uma única vez, quando a cena e o HUD já compõem o quadro final. O programa opcional faz **uma leitura bilinear por pixel de saída** e usa o mesmo retângulo de destino.

## Ativação e comparação

O padrão é ligado. Para desligar, defina `$env:TE_SHARP_SCALE = '0'` no PowerShell antes de abrir o jogo. Para restaurar, defina `$env:TE_SHARP_SCALE = '1'` e reabra o aplicativo. A opção é lida na criação do programa de apresentação.

O primeiro uso em cada dispositivo imprime `[gl] sharp scale` com a resolução física de origem, o tamanho do destino e as duas intensidades. Se o driver rejeitar o novo programa, o log indica `sharp scanout unavailable` e o jogo continua com o programa linear anterior.

1. Compare duas execuções com o mesmo controle, estado, configuração de janela e câmera. Escolha uma cena parada com letras e bordas diagonais. Use o filtro de apresentação linear e desligue a opção de cor CT16.
2. Garanta que a imagem **física** seja ampliada. Por exemplo, um quadro de 512 × 448 a 1× em uma área de 1024 × 896 amplia os dois eixos. Renderizar internamente a 2× nesse destino já produz uma cópia 1:1. Em modo oculto com dimensões lógicas, a opção de preencher a janela em 16:9 pode ampliar apenas o eixo X. Confira os tamanhos no log.
3. Em processos separados, use `TE_SHARP_SCALE=0` e `TE_SHARP_SCALE=1`. Em cada processo indique uma pasta diferente com `TE_GFX_DUMP_DIR` e o mesmo número de apresentação com `TE_GFX_DUMP_AT`. Deixe `TE_GFX_DUMP_TARGET` desligada para medir a imagem apresentada. Com `TE_GFX_DUMP_TARGET=1`, a leitura ocorre antes do filtro e os alvos devem coincidir.
4. Repita em 1:1, redução, vizinho mais próximo e CT16. Essas saídas devem permanecer idênticas entre os modos.
5. Meça o tempo de quadro e a taxa de apresentações no mesmo trecho após o aquecimento e sem capturas. A leitura de pixels pode interferir no tempo da GPU. Uma taxa limitada pela sincronização vertical pode esconder diferenças de custo.

## Limites e cálculo

`GlDevice::Present` seleciona o programa dedicado apenas para o quadro completo com a ligação de profundidade e stencil de `ps2e_draw`. A captura da apresentação usa a mesma passagem. A composição interna aditiva segue com `ScanoutProgram`. Recortes da fonte, imagens de textura simples, saída Vita, filtro herdado, vizinho mais próximo e dither CT16 conservam seus programas. Se algum eixo diminuir ou se ambos permanecerem em 1:1, o programa original permanece ativo.

Como o quadrilátero de apresentação é afim, o fator local é constante em cada eixo. A CPU calcula `s = destino / origem` e `k = 0,70 × min(1, s − 1)` nos eixos com `s ≥ 1`. Com `t` entre dois centros de texel, o fragmento amostra a fase `t + k × t × (1 − t) × (2t − 1)`. A fase preserva os extremos e o ponto médio. Sua derivada fica entre `1 − k` e `1 + k/2`, sem inversão e sem exceder a ampliação local. Cada cor continua dentro do intervalo dos quatro vizinhos, sem pesos negativos. Texturas finas ainda podem parecer mais marcadas durante movimentos lentos.

Em um teste numérico de 851.981 fases, incluindo casos de identidade, o deslocamento máximo foi de 0,06736 texel. A 2×, as fases 0,25 e 0,75 passam a 0,184375 e 0,815625. A medição verifica a expressão matemática. A qualidade visual depende da cena.

## Resultado da RC05

O driver aceitou o filtro e o executável instalado gerou duas capturas do mesmo menu em PT-BR e duas da praia em 1920 × 1080. As entradas, as transições de estado e a posição registrada na praia coincidiram entre as execuções. Tomando a imagem bilinear como base, a diferença absoluta média por canal de oito bits foi de 0,092 no menu e 0,108 na praia. O gradiente RMS aumentou 2,29% e 3,91%, respectivamente. Essas medidas descrevem o contraste local. Uma borda mais forte ainda precisa de revisão em movimento.

Para repetir, use `python -B tools/test_sharp_scale.py --out analysis/nitidez-01 --text-language portuguese`. Os resultados de referência estão em `analysis/rc05/sharp-pt/report.json`. A [medição em tela cheia](desempenho.md) inclui o filtro ativo e o restante do jogo. O custo isolado do filtro na GPU ainda não foi medido.
