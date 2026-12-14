# Remaster HD · revisão artística

## RC11 · Câmera, interface e filmes

Na [galeria de detalhes](../analysis/rc11/Detalhes%20RC11.html), mova a divisória sobre o tronco para comparar a distância da câmera no mesmo instante do jogo. Em **Analógico**, os dois lados mostram a RC11. O da direita usa o analógico direito. Veja a arte da pausa em **Totem Hokum**, o contorno das letras em **Letras** e os traços do rosto de Crash em **Ícones**. **Ilha** e **Estátua** mostram quadros de dois vídeos do disco no mesmo tamanho de exibição.

## RC11 · Rosto e figurino

Abra a [galeria da RC11](../analysis/rc11/Comparar%20RC11.html) e segure a barra de espaço para ver a versão anterior. Em **Crash**, passe a divisória pela borda do nariz e pelos olhos. Em **Cortex**, olhe o contorno das luvas e as costuras do jaleco. Em **Uniforme** e **Mãos**, compare as dobras do tecido e as articulações metálicas de Nina. A iluminação azul da escola é a mesma nas duas imagens.

O [comparador em movimento](../analysis/rc11/movimento/C%C3%A2mera%20em%20movimento.html) usa o mesmo figurino, a mesma animação e os mesmos comandos dos dois lados. A indicação de giro considera todas as amostras da câmera de acompanhamento a 60 Hz. O vídeo comparativo mostra uma a cada três. A [validação de saída](../analysis/rc11/saida/report.json) testa separadamente a referência usada para caminhar quando a câmera passa pela vertical.

## RC10 · Personagens e cantos apertados

No [comparador da RC10](../analysis/rc10/Comparar%20RC10.html), mova a divisória sobre os olhos de Cortex, o braço de Tiny e as íris de Crash. Em **Perfil**, observe a piscada de Crash. O pequeno trecho verde que ainda aparecia no fechamento da pálpebra desapareceu nessa pose. Os [modelos](modelos.md) usam as mesmas animações do disco. O [acabamento das texturas](texturas.md) preserva as cores nas regiões muito esticadas do rosto.

As duas passagens da escola também estão no [comparador em movimento](../analysis/rc10/movimento/C%C3%A2mera%20em%20movimento.html). Os dois lados usam os personagens da RC10. À esquerda a câmera usa as regras da RC09 e à direita as da RC10. Compare a saída da porta no quadro 3.216 e a aproximação da parede no quadro 3.213 do corredor.

A [página de controles](controles.md) mantém os anéis azuis, a fonte do jogo, o destaque animado, os ícones e os sons da tela de opções. O texto das linhas deixa espaço para as letras acentuadas e os ícones dos botões.

## RC09 · Rostos, luz e espaço para a câmera

Abra o [comparador da RC09](../analysis/rc09/Comparar%20RC09.html). A RC08 fica à esquerda. Arraste a divisória ou segure **Espaço** com o foco na imagem para ver a versão anterior. A página usa dez dos 50 pares capturados em 4× e 16:9, todos no mesmo ponto da animação em cada versão.

- Em **Crash**, observe a passagem entre a pálpebra e o branco dos olhos. O contorno segue a expressão, enquanto a pupila conserva a forma redonda. Em **Cortex** e **Ripper Roo**, acompanhe os perfis da testa, da boca e do focinho. Veja [como as curvas são calculadas](modelos.md).
- Em **Praia**, **Pátio**, **Escola**, **Gelo** e **Nina**, compare as áreas de penumbra com as que recebem luz direta. A [iluminação](iluminacao.md) usa a direção da superfície e os tons que já existem na fase.
- Em **Porta** e **Corredor**, a diferença mais visível está no espaço livre ao redor de Cortex. Para isolar a [câmera](camera.md), abra o [comparador em movimento](../analysis/rc09/movimento/C%C3%A2mera%20em%20movimento.html). Os dois lados usam a arte da RC09. A busca lateral está desligada à esquerda. Diminua a velocidade ou avance pelas imagens para examinar a saída das quinas.

## RC08 · Cenários, personagens e câmera

Abra o [comparador de dez cenas](../analysis/rc08f/Comparar%20RC08.html). A página contém as imagens e funciona sem internet. Mova a divisória para examinar o desenho dos olhos de Crash, o focinho de Ripper Roo, a areia, as tábuas e a parede de gelo. Em **Porta** e **Corredor**, compare o espaço visível ao redor de Cortex. No segundo caso, a câmera sobe bastante para evitar a parede.

As duas metades usam a mesma escala 4× e o mesmo ciclo da partida. As cinco primeiras cenas isolam as mudanças de [materiais](texturas.md) e [geometria](modelos.md), mantendo a câmera ajustada. As três seguintes comparam os pacotes RC07 e RC08. As duas últimas isolam a [câmera](camera.md). Os recortes mantêm a resolução original da captura. A página os dimensiona conforme o espaço disponível.

## RC07 · Iluminação e apresentação

Abra **Remaster HD.lnk** para jogar com o novo perfil ou [compare as capturas locais](../analysis/rc07f/Comparar%20remaster.html) antes de entrar no jogo. A página funciona sem internet. Arraste a divisória sobre o cabelo, as mãos e os tênis na primeira imagem. No totem, observe a aresta de pedra à direita e a gaivota ao fundo.

## O que muda no jogo

| Perfil | Desenho interno em NTSC | Uso |
|---|---|---|
| Remaster HD | 2.048 × 1.792 | 4×, tela cheia 16:9, taxa automática com interpolação. Usa mais GPU. |
| Jogar em PT-BR ou abrir o executável | 2.048 × 1.792 nos ajustes iniciais da RC12 | 4×, taxa automática e interpolação ligada. Conserva as preferências do jogador. |
| Modo leve | 512 × 448 | 1×, taxa automática. Conserva o caminho leve de iluminação e de texturas. |

**Bordas.** Os tamanhos acima são os da superfície em que o jogo desenha. O port aplica a perspectiva escolhida ao apresentar a imagem. Ao reduzir de 2.048 × 1.792 para 1.920 × 1.080, o novo filtro calcula a contribuição dos pixels que cobrem cada ponto da tela. Ele combina quatro leituras bilineares sem misturar quadros consecutivos. Isso suaviza as diagonais do cabelo, das folhas e dos objetos de pedra. A ampliação de 2× conserva o filtro da RC06b. Os vídeos continuam na proporção de origem.

**Personagens.** A luz das cavernas tem muito azul. Olhar apenas o canal mais forte deixava de fora partes escuras dos personagens. A [luz de preenchimento](modelos.md) agora considera o brilho percebido, as influências dos ossos e o ângulo das superfícies em relação à câmera. A curva é aplicada ao modelo. Os fundos, os ícones e a fumaça preservam suas cores. A geometria, os desenhos das texturas e as animações continuam vindo do jogo fornecido.

**Sombra do salto.** Junto à escotilha do navio, a sombra projetada no chão subia pela parede. O renderizador agora separa as faces verticais opacas que recebiam a projeção. Repetimos o salto com a correção ligada, desligada e sem a sombra. No ciclo 193.953, a [comparação em 4×](../analysis/rc07f/parede.json) encontrou 8.064 pixels afetados na amostra da parede antes do ajuste e zero depois. Os 7.546 pixels de sombra na amostra do piso ficaram idênticos.

**Leitura.** A fala do tutorial e a dica de deslizar ocupavam a mesma faixa. O texto agora leva em conta os elementos que o jogo já enviou para aquela imagem. O ajuste também separa a fala do relógio e do placar na fazenda. No dirigível, a instrução cabe em duas linhas sem cruzar o número à direita. O aviso de gravação passou a se referir ao computador.

## Como fizemos a revisão

Usamos os comandos gravados na campanha de 23 capítulos para produzir uma folha de contato a cada 16 capturas. O número sob cada imagem é o ciclo da referência sem os vídeos pré-renderizados. Uma visita é um intervalo contínuo na mesma parte do mapa. Uma fase pode incluir muitas visitas, inclusive voltas a áreas anteriores. O roteiro separa os estados de jogo, as cenas, o menu, os avisos e os créditos.

O levantamento usa 4:3 na saída 1.920 × 1.080 para preservar o enquadramento da gravação antiga. O perfil HD para jogar usa 16:9. A amostra da praia repete as mesmas entradas em 16:9. As comparações de detalhes usam sempre a mesma câmera nos dois lados. A página de comparação contém recortes sem perda das capturas reais, ampliados conforme o tamanho da janela.

O [roteiro](../analysis/rc07/arte/roteiro.json) cobre 139 visitas a 123 áreas distintas e 71 cenas do motor. As 53 pranchas reúnem **839 imagens**. Há 631 de jogo, 201 de cenas, cinco de créditos, uma do menu e uma de pausa. Os registros de movimento coincidiram nas 517.021 amostras da referência. Os filmes pré-renderizados têm uma passagem separada com som.

Na versão instalada, repetimos 45 momentos em oito trechos com três configurações de imagem. A primeira usa 2× sem a nova luz, a segunda usa 2× com ela e a terceira usa 4× com o filtro por área. As posições e a câmera coincidiram nas três configurações. Para as legendas, a página compara o levantamento inicial com o texto revisado. Para a parede, os dois lados usam 4× e apenas a correção da sombra muda.

## Caderno por fase

| Visitas | Trecho · pranchas | Leitura e decisão |
|---|---|---|
| 1–5 | Ilha N. Sanity e Selva Trapalha · 1–4 | A trilha mantém contraste entre folhagem e céu. Na sombra dos troncos ainda se vê o caminho. Corrigimos os avisos em 2.550 e 4.480 e a legenda em 9.364. Na luta, os jatos de fogo continuam distintos da barra de vida. |
| 6–16 | Caverna do Caos · 4–8 | As lâmpadas âmbar e os cristais verdes guiam o jogador. A porta com a caveira em 36.465 serviu para separar a luz do personagem da luz na madeira e na fumaça. Há enquadramentos apertados nas pás e na passarela. |
| 17–27 | Retorno, Doc Amok e Treta no Totem · 8–12 | Cogumelos e interruptores se destacam do rio azulado. Os espinhos, as abelhas e os ícones de controle mantêm contornos distintos. Preservamos a moldura dos binóculos e a espuma da cachoeira. |
| 28–31 | Fazenda e barco · 12–14 | Em 101.590 a fala deixa livres o progresso e o tempo. O preto de 114.917 e 115.056 antecede a tomada do barco. A separação entre proa, palha, água e horizonte retorna na cena seguinte. |
| 32–46 | Laboratório Glacial e Escalada no Gelo · 14–20 | O reflexo do gelo e o clarão do portal são locais. A luz nos corredores ajuda a ler a silhueta. A sequência 165.458–165.588 confirma que o batente encobre parte de Crash enquanto a porta se move. A câmera volta a mostrar o corpo ao entrar na sala. Conservamos a trajetória. |
| 47–53 | Escorrega no Gelo · 20–22 | As curvas, a pista azul e o perseguidor continuam reconhecíveis. O sulco do trenó exibe arestas cruzadas em 182.382. A revisão preservou a malha e a trajetória originais. |
| 54–65 | Folia em Alto-Mar · 22–27 | Corrigimos a sombra que subia pela parede da escotilha em 193.953. Em 211.860 um contador ainda aparece junto à faixa superior da cena. A transição entre os dois últimos compartimentos mantém o HUD brevemente sobre o fundo preto. |
| 66–73 | Dirigível e entrada da Academia do Mal · 27–29 | A instrução em 238.635 foi encurtada. A quina de tijolos em 242.290 cobre grande parte da imagem antes do túnel. O enquadramento já está aberto em 242.459. |
| 74–83 | Caldeira Maldita e retorno · 29–33 | A seta laranja guia o retorno diante do fogo em 254.315. O botão vermelho contrasta com o verde em 264.970. A névoa em 266.407 preserva o contorno dos canos. A luz passa de verde para laranja na entrada da arena em 288.329. |
| 84–101 | Caos na Classe, Crash e Cortex · 33–38 | A sequência 179 começa com a parede verde ocupando o quadro em 307.610. O vigia reaparece em 307.709. A porta em 316.207 e o clarão em 336.574 escondem parte do personagem. Na conversa com Nina, a silhueta escura ganha separação no plano seguinte. |
| 102–109 | Fúria nos Telhados · 38–41 | Em 347.977 uma peça azul cobre Nina. Em 370.387 um clarão junto ao radiador encobre o corpo, mas a cabeça e o contador ainda aparecem. Preservamos o contraste dos portais violeta e das caixas. |
| 110–116 | Madame Amberly, retorno e portal · 41–43 | O batente ocupa o primeiro plano em 376.721. O ângulo fica fechado enquanto Cortex está parado. Em 378.241 ele está inteiro. No portal em 393.721 as duas linhas de legenda e a expressão de Cortex estão visíveis. |
| 117–124 | Outra dimensão e Pedras Rolantes · 43–45 | A máscara entra grande na curva em 409.554. A dupla e a rampa ficam visíveis. Em 411.579 a saída azul, as partículas e a cabeça amarela de Cortex orientam a passagem pelo túnel. |
| 125–129 | Ilha Twinsanity e Caça ao Bandicoot · 45–47 | Os interruptores ciano e verde contrastam com o rio roxo e as bordas claras das plataformas. Em 428.225 uma peça de metal divide o quadro. Na volta à trilha, em 432.932, a legenda fica dentro da faixa inferior. |
| 130–131 | Fortaleza e entrada de Agonia de Formiga · 48 | Com a porta azul ao fundo, as duas linhas de texto em 435.669 ficam abaixo dos personagens. Em 437.528 a luz da lava delimita a rocha escura. A esfera verde e a dica de 438.726 ficam separadas. |
| 132–134 | Agonia de Formiga · 48–50 | As bordas coloridas e as frutas indicam os saltos em 445.191 e 447.493. O feixe azul passa perto da cabeça em 474.502. Entre 476.405 e 478.308 o contorno azul das plataformas dá profundidade ao abismo. |
| 135–137 | Passarelas e sala do tesouro · 50–51 | Os botões verdes e vermelhos se destacam do piso em 483.605 e 484.679. A legenda continua inteira mesmo com Cortex perto da câmera em 489.685. A cortina vermelha encobre parte do salto em 491.293 e a passagem está livre em 492.257. |
| 138 | Gêmeos do Mal e créditos · 51–53 | O piso escuro dificulta ver as pernas de Nina em 497.056. Os clarões laranja e azul em 501.680 e 502.823 encobrem parte do adversário. O texto da última cena cabe na faixa em 503.436. A rolagem dos créditos mantém as letras laranja sobre o fundo escurecido. |
| 139 | Volta ao Laboratório Glacial · 53 | Depois dos créditos, Crash, a máscara e a fruta voltam a se destacar sobre a neve em 517.851 e 518.226. O registro termina no ciclo 518.300, com controle ativo e 29 vidas. |

Os pareceres locais incluem observações por visita e links para as pranchas [1–11](../analysis/rc07/arte/parecer01-11.md), [12–25](../analysis/rc07/arte/parecer12-25.md), [26–39](../analysis/rc07/arte/parecer26-39.md), [40–46](../analysis/rc07/arte/parecer40-46.md) e [47–53](../analysis/rc07/arte/parecer47-53.md).

## Filmes da rota

Cada prancha mostra oito instantes de dois filmes. Os números desta série incluem o tempo dos vídeos. A [primeira](../analysis/rc07/filmes/filmes-1.jpg) mostra os logotipos. Na [ilha](../analysis/rc07/filmes/filmes-2.jpg) e na [passagem do totem](../analysis/rc07/filmes/filmes-3.jpg), a legenda fica na faixa inferior e deixa as expressões visíveis. As luzes verdes recortam as silhuetas no [laboratório](../analysis/rc07/filmes/filmes-4.jpg). No [dirigível e na cena dos gêmeos](../analysis/rc07/filmes/filmes-5.jpg), há planos claros e escuros em sequência. Preservamos a exposição de cada plano.

Na [mudança de dimensão](../analysis/rc07/filmes/filmes-6.jpg), o clarão branco sobre o gelo em 416.132 reaparece em rosa em 416.322. Na mesma prancha, as duas linhas de texto permanecem sob o rosto do personagem em 517.729. No [desfecho](../analysis/rc07/filmes/filmes-7.jpg), o contraluz destaca o contorno das redomas na cabana. A legenda em 532.908 está abaixo dos rostos. Em 535.236, o feixe azul ocupa o centro do laboratório e a fala fica na faixa escura. O [relatório técnico](validacao.md) registra a diferença de cinco ciclos na saída de um filme.

## O que ainda merece revisão

As imagens localizam as obstruções de câmera na escola, nos telhados e junto às portas. Para decidir onde deslocar a câmera, é preciso medir quanto tempo o personagem fica encoberto e o que acontece com a direção do próximo salto. Também falta avaliar a duração dos clarões, a textura esticada na curva de 405.040 e o custo do perfil HD em GPUs de entrada. O limite de 60 FPS depende da máquina.
