# Imagem e movimento

A [revisão artística da RC07](revisao-artistica.md) registra a inspeção das fases, as correções de iluminação e textos e o perfil 4×. Os resultados a seguir documentam o ponto de partida na RC06.

## Base da RC06

As mudanças abaixo são aplicadas na apresentação do port para PC. Usam a arte, a malha, a animação e as luzes do disco. O dado reconstruído permanece no PC. O jogo continua lendo do mesmo lugar as texturas, as dimensões dos atlas e as poses que determinam a animação.

| Área | Trabalho implementado | Limite atual |
|---|---|---|
| Texturas de cenário e de modelos | Reconstrução em 2× em cada eixo, preservando gradientes, extremos locais e os níveis de detalhe de origem. | É uma estimativa a partir dos pixels existentes. O filtro não recupera desenhos ausentes da imagem original. |
| Sprites, letras, ícones e HUD | A mesma reconstrução nas páginas enviadas pelo carregador. Tratamento de cor nas bordas transparentes e proteção de cantos e traços finos. | As âncoras e a tipografia continuam as do jogo. Ainda é necessário revisar páginas específicas e suas animações em diferentes resoluções. |
| Materiais e iluminação | A luz difusa acompanha as influências dos ossos nas dobras do modelo. Mantém cores de base, as três luzes, a transparência e a intensidade ambiente. | Apenas malhas articuladas compatíveis recebem a correção, limitada a 16 níveis por canal. Os modelos rígidos conservam a iluminação anterior. |
| Animação dos personagens | Entre dois passos da animação, combinação projetiva da posição e das coordenadas de textura. Variação suave da luz quando a peça e o material correspondem. | Depende de apresentação acima de 60 FPS e interpolação ativa. Cortes, grandes deslocamentos e trocas de topologia mantêm proteções contra misturar poses incompatíveis. |
| Apresentação | Reutilização de memória de vértices entre quadros. Teste opcional de envio antecipado de comandos gráficos no Windows. | Os [ensaios da arena final](desempenho.md) separam o trecho de combate das sequências a 30 FPS. O envio antecipado fica desligado por padrão. |

O redesenho de peças específicas e a alteração das silhuetas continuam em aberto. Os ajustes de textura descritos aqui preservam a resolução do framebuffer e dos vídeos do disco.

## Amostras do pacote instalado

Repetimos do título ao início da ilha com os mesmos comandos e escala 2× em três configurações. A primeira usou as texturas e a luz anteriores. A segunda ativou a reconstrução de texturas. A terceira usou os padrões da RC06b, incluindo a luz nas articulações. As três trajetórias coincidiram nas 2.551 amostras de personagem e câmera, assim como a sequência de estados. Nas duas execuções com reconstrução, o registro contou 321 texturas processadas, sem falha e dentro do limite de 24 MiB de cache.

As seis capturas de 1920 × 1080 abrangeram o menu, a praia e quatro instantes em movimento. Ao ativar a reconstrução, os pixels mudaram nas seis imagens. Ao acrescentar a luz das articulações, o menu ficou idêntico e as cinco imagens de jogo mudaram em 10.804 a 19.112 pixels cada. Isso comprova onde as alterações aparecem. A qualidade artística do restante do jogo ainda precisa de revisão visual.

O relatório e as imagens estão em `analysis/rc06b/arte`. A partir da raiz do projeto, execute `python -B tools/test_game_art.py --out analysis/rc06b/arte-nova` para repetir em outra pasta. O teste requer o pacote com disco embutido e a gravação da campanha.

## Perfis e comparação

A escala inicial 2× ou maior habilita reconstrução de texturas, luz nas juntas, interpolação projetiva nos quadros intermediários e reutilização dos vértices. O perfil leve em 1× mantém as rotas anteriores. Reinicie após mudar a escala para comparar todas as cargas do mesmo perfil.

Para uma referência visual reprodutível, use a mesma gravação, o mesmo instante e a mesma escala interna nas duas passagens. Na segunda passagem, desligue apenas a melhoria em avaliação. Os controles para testes automáticos, o funcionamento e os comandos de compilação isolada estão em [Texturas, sprites e mipmaps](texturas.md) e [Modelos, luz e quadros intermediários](modelos.md). Em particular, use `TE_TEXTURE_2X=0`, `TE_GFX_JOINT_LIGHT=0` ou `TE_GFX_SKIN_INTERP=0` para desligar cada ajuste em separado.

## O que foi verificado

- A reconstrução escalar e a vetorizada produziram a mesma assinatura nos padrões sintéticos. Um pacote gráfico de teste passou pelo decodificador do PS2. O cabeçalho, os dados do pacote e a contagem de transferências permaneceram intactos. A seleção de mipmaps usa a dimensão lógica, enquanto os envios à placa usam o tamanho físico.
- Os programas de vetor processaram triângulos com um, dois e três ossos e com deformação por formas. Posição, textura, alfa e recorte coincidiram com a referência. Os testes de luz verificaram os ganhos previstos, o caso sem iluminação e o cancelamento entre ossos.
- As 36 verificações de interpolação do motor passaram, além dos casos de pose projetada, troca de atlas, material, mudança de topologia e corte de câmera. Em 420 quadros sintéticos, a reutilização de memória preservou 1.057.050 vértices byte a byte e reduziu as mudanças de capacidade de 99 para 5.
- Em uma execução local de desenvolvimento com escala 2× (`analysis/rc06/qa-models/game.log`), o registro de 6.562 apresentações contou 321 texturas reconstruídas, nenhuma falha de textura, 42.166 chamadas de modelos articulados e 3.578 de deformação por formas, sem recusa. O último contador periódico de luz registrou 10.268.213 alterações de cor de vértice durante os cálculos. O total inclui peças preparadas e repetições entre quadros, portanto não mede quantos vértices diferentes apareceram na tela.
- Nesse mesmo ensaio o cache chegou a 25.164.800 bytes de dados de pixels, abaixo de 24 MiB. Das 743 consultas por nível, apenas uma reutilizou dados na carga inicial. A maior duração de reconstrução registrada foi 4,045 ms para uma textura. A soma do trabalho paralelo foi 119,029 ms, sem equivalência direta ao tempo de espera do jogador. O consumo de memória de vídeo e os tempos de transição de outras áreas precisam de medições próprias.

A passagem de desenvolvimento usou apresentação a 60 e não valida imagens entre duas poses reais da campanha. O teste com captura intermediária deve usar a opção de 120 FPS ou superior, a thread de renderização ativa, uma pasta de captura e um intervalo curto de imagens. Ative `TE_GFX_INTERP_PROBE=1` e `TE_GFX_INTERP_DIAG=1` para registrar a fração 0,5 e conferir os contadores da imagem. Desligue os diagnósticos ao medir desempenho em tempo real.
