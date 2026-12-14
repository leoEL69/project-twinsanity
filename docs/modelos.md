# Geometria, movimento e iluminação de personagens

## Volumes e silhuetas na RC11

A partir de 2×, a malha articulada ganha curvas mais suaves entre os vértices e um pequeno ajuste de volume em superfícies contínuas. O efeito fica mais visível no contorno do nariz de Crash nos quadros 18.790 e 19.490 e nas pontas dos dedos durante a piscada em 18.890. Com a câmera atrás de Nina ou de Cortex, a diferença é discreta. O recorte do focinho rígido de Ripper Roo em 20.490 permaneceu igual.

O [cálculo da malha](../native/engine/games/slus_20909_crash_twinsanity/hle/graphics/skin_detail.h) mede a curvatura em repouso usando de quatro a oito vizinhos. Cada aresta que chega ao vértice precisa ter duas faces distintas. Cópias do mesmo vértice com normais divergentes, costuras abertas e bordas identificadas dos olhos ficam fixas. A correção usa 23% da distância média dos vizinhos na direção da normal. O deslocamento fica limitado ao menor entre 8% da aresta mais curta e 10% da menor altura dos triângulos adjacentes.

Na animação, o deslocamento acompanha a normal da pose depois da expressão e da transformação pelos ossos. A projeção recalcula a profundidade e conserva as coordenadas de textura de cada face, inclusive quando a costura separa ilhas distintas no atlas. Nas arestas divididas em quatro segmentos, as duas pontas podem ter inclinações diferentes. A curva considera essa diferença e limita a correção de cada quarto a 20% da curvatura no ponto médio. O máximo continua em dez triângulos por face.

### Iluminação nas curvas

A RC11 calcula a luz difusa no ponto médio da curva usando a normal da pose e as direções de luz da própria cena. O ajuste corresponde à diferença entre essa resposta e a média da resposta nas pontas. Uma transição suave entre luz e sombra evita uma quebra brusca quando a luz passa de frente para trás. Os quartos de curva acompanham o ponto médio corrigido.

A cor de cada lado vem dos seus próprios vértices. A correção exige pigmento neutro e uniforme, normais coincidentes nos dois lados de uma aresta compartilhada e opacidade de pelo menos 112 nas pontas. Cada lado de uma costura catalogada calcula sua própria luz sem ler as cores ou as texturas da peça vizinha. A correção exclui o contorno das pálpebras e preserva os vértices originais. O ganho comum dos três canais fica limitado a 9% e a dez níveis no canal mais intenso antes da aplicação da textura.

Use `TE_GFX_MODEL_SHADE=0` para desligar apenas essa correção. No teste com dez pares de imagens do primeiro chefe, as assinaturas de áudio e o registro de estado coincidiram. No quadro 18.790, a transição ficou mais suave na bochecha à direita da tela. Sob o nariz, a mudança foi discreta. Uma marca diagonal persistiu na bochecha esquerda com a correção ligada e desligada. Ela sumiu na captura de diagnóstico com textura uniforme, o que aponta para a textura ou seu mapeamento. Algumas facetas permanecem visíveis.

### Comparação de volumes em 4× e 16:9

Para reproduzir o teste, use a mesma sequência de comandos, luz, texturas e câmera em dois processos. Fixe `TE_GFX_MODEL_SHADE=0` em ambos para isolar a geometria. Compare o volume padrão com `TE_GFX_MODEL_VOLUME=0`, que recupera a geometria da RC10 e também desliga a nova interpolação de luz. A escala 1× mantém a malha de origem.

| Trecho | Pares de imagens | Triângulos articulados na RC10 | Triângulos articulados na RC11 | Variação |
| --- | ---: | ---: | ---: | ---: |
| Primeiro chefe | 10 | 74.645.190 | 74.913.833 | +0,36% |
| Cortex | 4 | 10.890.510 | 10.913.185 | +0,21% |
| Nina | 4 | 39.461.699 | 40.777.299 | +3,33% |

Os totais abrangem o trecho inteiro de cada execução. Nos três pares de execuções, os arquivos de estado e as assinaturas de áudio coincidiram. Os registros indicaram zero desenhos descartados e zero malhas articuladas recusadas. A conferência da pálpebra de Crash em 18.890 continuou com zero pixels verdes pelo critério da RC10. As imagens inspecionadas não mostraram novas frestas. A comparação cobre essas cenas.

### Teste isolado

O [teste de geometria](../tools/test_skin_detail.py) cobre a malha original, RC08, RC09, RC10, RC11 com e sem interpolação de luz e a configuração padrão. No estado local do ciclo 18.030, houve ajuste em 567 de 4.340 registros de vértice. As 1.924 ocorrências de pontas de aresta nas costuras catalogadas e nos contornos dos olhos mantiveram a posição de origem. As 417 costuras faciais continuaram pareadas. Em 120 poses, coincidiram os 80 pontos de contato dos olhos de Crash e os 88 de Cortex.

Uma malha sintética verifica a continuidade de um vértice dividido entre quatro ilhas de textura durante a rotação e a mudança de profundidade. Outro ensaio percorre 241 posições da luz ao redor de duas faces e confere a continuidade nas subdivisões, o limite do ganho, a transparência e o isolamento entre materiais.

Para repetir, indique uma pasta de saída nova. Sem `--eye-state`, o teste dispensa os pacotes da cena local.

```powershell
python -B tools/test_skin_detail.py --out analysis/rc11/modelos/verificacao --eye-state analysis/rc11/campanha-pt/at18030.ps2st
```

## Expressões e perfis na RC10

Em 2× ou mais, a RC10 suaviza os contornos dos olhos de Cortex e corrige o fechamento da pálpebra de Crash. Durante a piscada, a curva acompanha o deslocamento da pálpebra em relação à cabeça. Ela diminui e se dobra ligeiramente para dentro no fim do movimento. Os vértices originais, a posição da pupila e os comandos de expressão permanecem os mesmos.

Cada olho de Cortex tem onze segmentos no contorno. O branco, a faixa escura e a pele usam a mesma curva nas bordas correspondentes. A direção acompanha o osso da cabeça. Os olhos mantêm a inclinação das sobrancelhas e o desenho assimétrico das expressões.

### Costuras entre partes do rosto

O jogo divide cada rosto em vários lotes de desenho. Algumas arestas que parecem abertas em um lote continuam em outro. O [catálogo de geometria](../native/engine/games/slus_20909_crash_twinsanity/hle/graphics/skin_detail.h) identifica 417 desses pares, 196 em Crash e 221 em Cortex. A verificação compara posição de origem, normal e influências dos ossos nas duas pontas. A assinatura de cada lote inclui os reinícios de tira. Uma mudança na assinatura impede a aplicação da seleção específica àquela peça.

Os dois lados calculam o ponto médio na mesma ordem, com deslocamento limitado a 7% do comprimento da aresta. Cada superfície conserva suas próprias coordenadas de textura. O tratamento deixa de fora os vincos acentuados, o anel da íris e as junções sem correspondência confirmada. A seleção abrange as malhas articuladas identificadas. No quadro 20.490, nenhuma delas cobria o focinho de Ripper Roo. O contorno dessa parte mantém a geometria anterior.

### Conferência no primeiro chefe

Na comparação em 4× e 16:9, os quadros 18.690 e 19.190 mostram o novo contorno dos olhos de Cortex. Nos quadros 18.790 e 19.490, a íris de Crash conserva a forma circular. Na piscada de perfil em 18.890, o pequeno trecho verde que aparecia pela pálpebra fechada desapareceu. Para repetir a medição na imagem de 1.920 × 1.080, conte os pixels com verde mais de cinco níveis acima do vermelho no recorte `x = 1215…1273`, `y = 230…287`, com origem no canto superior esquerdo. A contagem caiu de 21 na referência para zero na versão instalada. Essa verificação cobre uma pose específica.

Os dois percursos usaram os mesmos comandos, com 2.462 poses e dez imagens capturadas em cada um. Os registros de posição, as assinaturas de áudio e o traço de estado coincidiram. O total de triângulos de malhas articuladas passou de 73.678.040 para 74.645.190, aumento de 1,31%. O ensaio não registrou recusa de malhas nem descarte de desenhos. A comparação visual inclui os outros ajustes da prévia.

### Teste e comparação

Para isolar a geometria, repita a mesma cena na mesma escala e mantenha luz, texturas e câmera fixas. `TE_GFX_MODEL_PROFILE=0` recupera a geometria da RC09. `TE_GFX_MODEL_REFINE=0` recupera a da RC08 e `TE_GFX_MODEL_DETAIL=0` usa a malha original. Em 1× os três refinamentos ficam desligados. Com `TE_GFX_MODEL_TRACE=1`, o campo `rim_splits` conta as divisões nos contornos dos olhos e `seam_splits` conta as divisões nas costuras entre lotes.

Na RC10, o [teste de geometria](../tools/test_skin_detail.py) percorria a malha original, as duas revisões anteriores, a RC10 explícita e o padrão. Para conferir também a correspondência das peças de rosto, use uma captura local do ciclo 18.030 e indique uma pasta de saída nova.

```powershell
python -B tools/test_skin_detail.py --out analysis/rc10/modelos/verificacao --eye-state analysis/rc10/p2/inicio/at18030.ps2st
```

O teste encontrou os 417 pares de costuras e verificou 120 rotações e deslocamentos sintéticos. Em todas as poses, as superfícies coincidiram em X, Y, Z e Q nos 80 pontos dos contornos dos olhos de Crash e nos 88 de Cortex. O teste de fechamento verifica que a curvatura diminui gradualmente. Sem o estado local, omita `--eye-state` e o caminho para executar os testes sintéticos.

## Curvas de perfil na RC09

A partir de 2×, o PC usa até quatro segmentos por aresta nas regiões de maior curvatura das malhas articuladas. A classificação acontece na pose de origem. Quando as normais nas duas pontas formam um ângulo superior a cerca de 38°, o motor reserva dois pontos adicionais, a um quarto e a três quartos do comprimento da aresta. Mudar a distância da câmera não muda essa classificação.

A cada pose, o motor calcula o ponto médio em 3D com as normais do personagem animado. O deslocamento fica limitado a 15% do comprimento da aresta e a 25% da menor altura das duas faces. A curva perde força nos vincos. Quando a diferença entre as normais de faces vizinhas na mesma ponta supera cerca de 44°, a aresta permanece reta. Se a animação facial separa as duas cópias de um ponto, o motor deixa de uni-las.

Os pontos adicionais seguem uma parábola que passa pelos dois extremos e pelo ponto médio. Ambos os lados da costura usam a mesma projeção desses pontos, cada um com as coordenadas da sua região de textura. Se a projeção de um dos quartos falhar, os dois lados usam apenas o ponto médio. As bordas abertas e as divisões entre materiais sem correspondência confirmada permanecem retas.

O limite passa de quatro para dez triângulos por face. Um lote de 64 vértices originais pode gerar até 620 triângulos, ou 1.860 entradas na lista de desenho do PC. Partes acima de 8.192 vértices de entrada continuam usando a geometria de origem.

### Pálpebras de Crash

O branco dos olhos e a pele pertencem a superfícies diferentes. Cada olho tem dez arestas no contorno externo. O motor reconhece os vinte pares de arestas pelas posições de origem e pelo vínculo com o osso da cabeça. Cada par recebe uma curva cúbica com tangentes calculadas a partir dos dois vizinhos do contorno. A direção da curva acompanha a cabeça. Os dois materiais usam os mesmos pontos de referência, mesmo quando suas normais apontam para lados diferentes.

Essa correção fica no contorno externo. O anel interno conserva o mapeamento da íris, e os comandos de expressão continuam controlando as pálpebras. Os cantos que fazem parte da expressão são preservados. Outros modelos e páginas de olho com geometria diferente continuam usando o refinamento geral.

Na RC09, os quadros 18.790 e 19.490 da apresentação do primeiro chefe mostraram o contorno arredondado nas duas expressões. A pupila e o anel verde mantiveram a forma circular. Na piscada do quadro 18.890, um pequeno trecho da íris ainda aparecia no canto da pálpebra. A RC10 corrige essa pose.

### Comparação e testes

Para comparar só a geometria, mantenha câmera, luz, texturas, escala e comandos iguais em processos separados.

| Opção | Desenho dos personagens |
|---|---|
| Padrão em 2× ou mais | Curvas de perfil da RC09 |
| `TE_GFX_MODEL_REFINE=0` | Subdivisão da RC08 |
| `TE_GFX_MODEL_DETAIL=0` ou escala 1× | Triângulos de origem |
| `TE_GFX_MODEL_TRACE=1` | Acrescenta diagnósticos de desenho. O campo `arcs` registra as arestas que receberam os dois pontos adicionais e `rim_splits` conta as divisões em cada cópia dos contornos dos olhos. |

O [teste isolado de geometria](../tools/test_skin_detail.py) cobre a opção padrão, a RC09 ligada explicitamente e as duas formas de desligar o refinamento. Verifica as 27 combinações de arestas retas, divididas ao meio ou em quatro segmentos, nas duas orientações das tiras. Um ensaio de 120 poses acompanha uma costura entre dois lotes durante rotação, deslocamento em profundidade e animação de textura.

O teste opcional das pálpebras lê apenas os pacotes de geometria da captura local do ciclo 18.030, sem restaurar a partida. A verificação encontrou as duas cópias de cada aresta em 12 peças. Em 120 rotações e deslocamentos sintéticos, os 20 pontos originais e os 60 adicionais coincidiram nas duas superfícies em X, Y, Z e Q. O ensaio verifica a costura em movimento e não simula todas as expressões do jogo.

```powershell
python -B tools/test_skin_detail.py --out analysis/rc09/modelos/verificacao --eye-state analysis/rc09/campanha-pt/at18030.ps2st
```

Sem a captura local, omita `--eye-state` e o caminho para executar os testes sintéticos. A pasta de saída deve ser nova.

No caso sintético de 2.048 vértices, todas as arestas internas têm normais a 90°. A malha original gerou 1.984 triângulos em 0,34 ms, a RC08 gerou 5.888 em 0,73 ms e a RC09 gerou 13.696 em 1,25 ms no [teste isolado](../analysis/rc09/modelos/final/report.json). Essa medição de CPU força o uso dos arcos em todas as arestas internas. O custo em jogo depende da proporção de arestas curvas, da quantidade de modelos na cena e do desenho na GPU.

No trecho do primeiro chefe em 4× e 16:9, a comparação com a RC08f reuniu dez pares de imagens e 2.462 poses por execução. Os registros de estado, câmera e áudio coincidiram. O total de triângulos de personagens passou de 43,38 para 73,68 milhões no trecho, sem recusa de malhas ou descarte de desenhos. Para observar o custo das mudanças, o [ensaio isolado](../analysis/rc09/custo/report.json) repetiu o trecho com o executável instalado e o mesmo estado inicial. A primeira passagem usou `TE_GFX_MODEL_REFINE=0`, `TE_GFX_ACTOR_LIGHT=0`, `TE_GFX_IRIS_DETAIL=0` e `TE_GFX_SCENE_LIGHT=0`. A segunda usou o padrão da RC09. As dez imagens de cada passagem coincidiram com as respectivas capturas de referência. A média passou de 5,97 para 7,55 ms por ciclo. Em cada passagem, 11 dos 2.461 ciclos medidos passaram de 16,6 ms. Os valores incluem iluminação e geometria e vêm de uma passagem por perfil sem janela. O desempenho em tela cheia ainda depende da máquina e da cena.

## Contorno dos personagens na RC08

No PC, a partir de 2×, as malhas articuladas ganham vértices entre os pontos originais. A diferença aparece melhor em perfis, focinhos, ombros e dedos em primeiro plano. Em 1× o desenho conserva os triângulos de origem. A alteração fica restrita à apresentação dos modelos articulados, incluindo aqueles com expressões animadas. Cenário rígido, colisão, esqueleto e volumes de sombra seguem os caminhos anteriores.

### Olhar e roupa de Crash

Na apresentação do primeiro chefe, a íris verde de Crash agora tem um contorno contínuo, com a pupila e os reflexos bem definidos nas duas expressões em primeiro plano. A pintura é reconstruída no centro de duas páginas de textura. O deslocamento do olhar e o piscar seguem a animação do jogo. Já o volume mais arredondado do nariz vem dos novos triângulos. A borda externa dos olhos, o recorte das orelhas e outras divisões entre materiais ainda podem parecer angulares.

Nos [atlas de olhos e roupa](texturas.md#olhos-e-roupa-de-crash), a seleção da trama do jeans e das botas evita as áreas reservadas a rosto e expressões. A subdivisão conserva a posição de cada vértice de origem e calcula a textura separadamente em cada lado das costuras. Para isolar a mudança de pintura em 2× ou mais, compare a mesma pose com e sem `TE_ACTOR_MATERIALS=0`, mantendo o refinamento da malha ligado.

### Comparar a geometria

Para comparar, repita a cena em dois processos na mesma escala, com a mesma câmera, as mesmas texturas e a mesma entrada. Use `TE_GFX_MODEL_DETAIL=0` no primeiro e remova a variável ou use `TE_GFX_MODEL_DETAIL=1` no segundo. Em 1× ambos desenham a malha original. Para conferir o trabalho da subdivisão, `TE_GFX_MODEL_TRACE=1` registra em `[te.model]` os totais acumulados de partes processadas, arestas candidatas, arestas curvas e triângulos antes e depois do refinamento.

### Como a superfície acompanha a pose

1. Ao decodificar cada parte, o motor identifica arestas usadas por exatamente duas faces diferentes. A correspondência exige a mesma posição de origem, escala e influências dos ossos. A tabela pode unir tiras e lotes do mesmo material. Fica disponível mesmo se a escala mudar durante o jogo.
2. O programa vetorial calcula a expressão, a posição, a normal, a luz e o recorte da pose. O motor só divide uma aresta se ambas as faces foram desenhadas, as duas cópias de cada ponta continuam na mesma posição e as normais correspondentes diferem em até cerca de 14°. Bordas abertas, cortes de material, dobras marcadas e junções de três ou mais faces ficam intactos.
3. Para cada aresta aceita, o motor calcula o ponto médio de uma curva cúbica de um triângulo PN a partir das posições e normais em 3D. O deslocamento fica limitado a 12% do comprimento da aresta e a 20% da menor altura das faces vizinhas. Pontos fora dos limites de projeção ou sem curvatura útil mantêm a aresta reta.
4. Os dois lados recebem a mesma posição projetada. Cada face calcula as próprias coordenadas de textura a partir de `S/Q` e `T/Q`, com o novo valor de `Q`. Isso conserva as duas regiões da textura quando a costura passa por uma aresta. Cor, transparência e névoa também são interpoladas por face. Os vértices originais permanecem nos mesmos lugares.

O [refinamento de superfície](../native/engine/games/slus_20909_crash_twinsanity/hle/graphics/skin_detail.h) gera de um a quatro triângulos por face, preservando a orientação da tira. Um lote original de 64 vértices pode produzir até 248 triângulos, ou 744 entradas na lista de desenho. As listas maiores existem apenas no PC, depois do programa vetorial. Partes com mais de 8.192 vértices de entrada mantêm a malha de origem. A área temporária é reaproveitada por thread.

### Verificações da RC08

Na primeira prévia, com escala 4× e tela 16:9, foram comparados 46 pares de imagens. Doze pares mostram Nina, Cortex e Crash em movimento, onze cobrem o menu e a praia e 23 acompanham a apresentação do primeiro chefe. O menu no quadro 1.388 permaneceu idêntico. Nos outros 45 pares houve mudança na imagem. Os registros de estado e as assinaturas de áudio coincidiram entre as variantes dos cinco percursos, sem desenhos descartados ou malhas recusadas. A comparação de assinaturas verifica o áudio produzido pelo motor e não avalia a reprodução no dispositivo.

Na praia, o perfil da ave e o contorno da calça ficam mais suaves no quadro 2.668. Na apresentação do chefe, é possível acompanhar os dedos de Cortex em 18.690, o nariz de Crash em 18.790 e 19.490 e o focinho de Ripper Roo em 20.490.

Em uma segunda comparação, a geometria e os materiais de personagem foram ligados e desligados em conjunto, com os materiais de cenário mantidos em 4×. As duas execuções produziram 2.462 poses cada, com registros de estado e assinaturas de áudio iguais. Os sete pares de imagens apresentaram diferenças. Os quadros 18.790 e 19.490 mostram o anel verde e os reflexos nítidos com duas expressões diferentes. Essa amostra permite conferir o resultado conjunto em primeiro plano. O [teste de materiais](../tools/test_material_detail.py) verifica separadamente as quatro páginas de personagem.

O [teste isolado](../tools/test_skin_detail.py) compila os testes C++ em uma pasta temporária, usando o compilador local e as bibliotecas já compiladas de `native/build-pc`. Execute na raiz do projeto, indicando uma pasta de saída nova. Para outra compilação do motor, acrescente `--build` com o caminho da pasta que contém `engine`.

```powershell
python -B tools/test_skin_detail.py --out analysis/rc08/modelos/verificacao
```

O arquivo `report.json` reúne os resultados de cada configuração, os tempos de construção e o teste de apresentação. A suíte verifica costuras com UV distintas, animação de textura, deformação facial, junta com dois ossos, recorte, reinício de tiras, orientação das faces e o limite de tamanho. O teste de apresentação inclui 54 comparações de iluminação e 420 quadros de interpolação.

Na versão com as normais calculadas uma vez por vértice da pose, um modelo sintético de 2.048 vértices passou de 1.984 para 5.888 triângulos. Em uma execução com a opção padrão, a montagem na CPU passou de 0,47 para 1,13 ms. A carga do computador afeta a medição. O tempo exclui desenho na GPU e apresentação no monitor.

## Preenchimento de sombras na RC07

Em 2× e 4×, o port calcula a luminosidade da cor de cada vértice da malha articulada. Um material azul muito saturado pode ter um canal claro e ainda parecer escuro na tela. Para reconhecer esses casos, usamos a média ponderada de vermelho, verde e azul na proporção 2, 5 e 1. A luz diminui suavemente até desaparecer na luminância 212. A normal ponderada pelos ossos e o eixo da câmera dão um pouco mais de luz aos ângulos rasantes.

Os três canais recebem um ganho comum, limitado a 24 níveis no mais intenso. Preto, vértices com canal saturado, alfa abaixo de 112, coordenadas de textura, poses e marcações de recorte ficam intactos. O modo leve mantém o caminho anterior. A variável `TE_GFX_SHADOW_DETAIL=0` permite repetir um teste sem essa correção. O ensaio de modelos inclui 54 comparações com um, dois e três ossos, deformação ligada e desligada, três opacidades e três intensidades de luz.

## Base da RC06

O PC continua executando a animação do jogo nos passos da simulação. A cada quadro desenhado, o código Rust chama os serviços de desenho de malha articulada e de malha com deformação por formas. A rota de desktop passa por `SkinGeometry::Build` ou `BuildBlend` no motor. O teste usa os mesmos programas de vetor de uma compilação local. Os ajustes abaixo atuam sobre dados visuais, sem gravar na memória do jogo.

## Iluminação nas juntas

O programa vetorial pondera a posição de cada vértice por até três ossos. Para orientar a normal que determina sua luz, usa apenas o primeiro osso. Isso pode acentuar a divisão entre vértices da mesma dobra. Em 2× ou mais, o port calcula também a direção da normal ponderada pelos mesmos ossos, preserva seu comprimento e aplica ao RGB a diferença de iluminação com as três luzes da cena. A correção segue um ganho comum às três cores e chega a no máximo 16 níveis por canal.

Os vértices com um osso, pesos fora da faixa, normais que se cancelam e materiais cuja cor não corresponde ao modelo de iluminação mantêm o resultado do programa de origem. A modificação preserva posições, coordenadas de textura, transparência e marcações de recorte. Os modelos rígidos mantêm a iluminação anterior. A solução preserva a malha disponível e sua silhueta, sem substituir o trabalho de remodelagem de partes específicas.

## Quadros intermediários

A apresentação acima de 60 FPS já interpolava câmera e objetos rígidos por rotação esférica. Nos personagens, mantinha as coordenadas de textura e a luz do quadro mais recente enquanto deslocava a posição projetada de cada vértice. Isso podia adiantar a aparência em relação ao movimento.

Para partes do mesmo modelo e material, o interpolador usa a profundidade projetiva ao combinar posições e coordenadas S, T, Q. A iluminação por vértice acompanha o tempo da pose nos casos em que a opacidade é estável e a mudança de cor é moderada. Saltos de UV continuam usando a célula atual, protegendo páginas de expressões. Uma rotação em torno do centro pode ficar dentro do limite de movimento e ainda ter vértices que se deslocam bem mais do que o centro do corpo. Nessa situação, a correspondência de todas as UV permite reconhecer a continuidade da peça. Mudanças de câmera, cortes explícitos, deslocamentos excessivos e trocas de topologia conservam as proteções do motor.

## Comparação visual

As duas opções são habilitadas ao iniciar o renderizador em escala 2× ou maior. Em 1× ficam desligadas. Para comparar uma opção por vez na mesma cena, defina as variáveis somente no processo de teste.

| Opção | Efeito |
|---|---|
| `TE_GFX_JOINT_LIGHT=0` ou `1` | Desliga ou liga a correção de luz nas juntas. |
| `TE_GFX_JOINT_TRACE=1` | Conta partes processadas e vértices com alteração de RGB em `[te.skin]`. Os valores contam o trabalho de iluminação antes da montagem dos triângulos visíveis. |
| `TE_GFX_SKIN_INTERP=0` ou `1` | Seleciona o método anterior ou a interpolação projetiva nos quadros intermediários dos personagens. |
| `TE_GFX_INTERP_DIAG=1` | Registra contagens de projeção, variação da luz e correspondência de UV em `[te.gfx.interp] skin`. O diagnóstico afeta o custo da apresentação. |
| `TE_GFX_INTERP_PROBE=1` | Quando a captura de quadros está configurada, permite comparar a fração 0,5 do mesmo par de quadros sem depender do monitor. |

Compare pausas, giros, animações faciais, cutscenes e movimento em profundidade nas duas variantes. Para observar os quadros intermediários em tempo real, mantenha a interpolação ligada e use um limite acima de 60 FPS. Os testes sintéticos não substituem a revisão dos personagens da campanha.

## Custo de apresentar os quadros

Em escala de partida 2× ou maior, o interpolador reutiliza a área de vértices entre quadros. Ele só entrega um trecho depois de preenchê-lo. Uma reprojeção rejeitada deixa o espaço disponível para o próximo objeto. Quando aumenta a capacidade, reserva até 8.192 vértices adicionais, cerca de 224 KiB, para que uma pequena mudança de geometria visível não provoque nova alocação logo em seguida. `TE_GFX_INTERP_REUSE=0` recupera o comportamento anterior. Em 1× a otimização fica desligada.

Na comparação isolada de 420 quadros sintéticos, os 1.057.050 vértices comparados foram idênticos byte a byte. A quantidade de mudanças de capacidade caiu de 99 para 5. Em um ensaio com 60 mil vértices e 160 amostras após o aquecimento, o tempo mediano da interpolação de posição passou de 348 para 260 µs e o P95 de 484 para 319 µs. Esses números medem o trabalho da CPU no teste e variam com a carga do computador.

### Envio antecipado ao OpenGL

No pico da [arena final da RC05](desempenho.md), a primeira passagem registrou 68,269 ms entre exibições. O PresentMon mediu 62,203 ms até o início do trabalho da GPU, 0,695 ms de GPU ativa e 0,073 ms na função de apresentação. As duas solicitações seguintes esperaram 57,567 e 52,411 ms para iniciar na placa. A thread de apresentação também se atrasou, por 56,116 ms na imagem 501.402. O foco permaneceu na janela. A segunda passagem deixou de apresentar esse pico. Os registros mostram espera na fila e não identificam o motivo do atraso nela.

Para comparar uma alternativa, acrescente `--env TE_GFX_PRESENT_FLUSH=1` ao ensaio em tempo real com `tools/bench_live.py`. Trata-se de uma opção experimental do Windows, desativada por padrão. Ela solicita ao driver o envio dos comandos já preparados antes da espera pelo instante de trocar o quadro. Não espera a conclusão do trabalho na GPU. A opção só atua na janela do jogo em escala maior que 1×, sem VSync, com limite de tempo ativo e folga mínima de 0,35 ms. Capturas internas, filmes e apresentações sem janela ficam fora do teste. Quando a opção está ativa, a coluna adicional `flush_ns` de `pacing.csv` informa o tempo da chamada. Zero indica ausência de chamada ou custo abaixo da resolução do relógio.

Compare os tempos de exibição e de espera para início na GPU em passagens repetidas com os mesmos comandos e configurações. A opção não pode impedir atrasos causados por outras tarefas ou pela fila do sistema.

## Reproduzir sem iniciar o jogo

O ensaio a seguir usa um Developer PowerShell de 64 bits para Visual Studio 2022, na raiz do projeto com as bibliotecas locais do motor já compiladas.

```powershell
$root = (Get-Location).ProviderPath
$engine = Join-Path $root 'native/engine'
$compiler = Join-Path $root 'native/build-tools/llvm/bin/clang-cl.exe'
$out = Join-Path $root 'analysis/rc06/models'
New-Item -ItemType Directory -Path $out -Force | Out-Null
$skin = "$engine/games/slus_20909_crash_twinsanity/hle/graphics/skin_geometry.cpp"
$interp = "$engine/engine/platform/ps2e/scene_interpolator.cpp"
$test = "$root/native/platform/nativeee/tests/test_model_presentation.cpp"
$flags = @('/nologo','/std:c++17','/EHsc','/O2','/MD','/DNDEBUG','/DNOMINMAX','/DPS2R_SIMD_DISPATCH=1','/clang:-ffp-contract=off',"-I$engine")
$libs = Get-ChildItem -LiteralPath "$root/native/build-pc/engine" -Recurse -Filter '*.lib' |
    Where-Object Name -Match '^ps2r_(title_vu1_library|vu|gs.*|core|host|platform)\.lib$' |
    Select-Object -ExpandProperty FullName
Push-Location -LiteralPath $out
try {
    & $compiler @flags $skin $interp $test @libs /Fetest_models.exe
    if ($LASTEXITCODE) { throw 'Falhou a compilação de modelos' }
    & ./test_models.exe
    if ($LASTEXITCODE) { throw 'Falhou o teste de modelos' }
    & $compiler @flags $interp "$engine/tests/render/test_scene_interpolator.cpp" /Fetest_interpolator.exe
    if ($LASTEXITCODE) { throw 'Falhou a compilação do interpolador' }
    & ./test_interpolator.exe
    if ($LASTEXITCODE) { throw 'Falhou o teste de interpolação' }
} finally {
    Pop-Location
}
```

As 36 verificações originais do interpolador passaram. O teste de modelos confirmou as posições dos quadros de origem e de uma pose intermediária, a continuidade de UV durante o movimento, a preservação de opacidade, a reação a cortes e a proteção contra tiras reordenadas. Um triângulo com dois ossos e luz lateral ganhou 14 níveis de vermelho na dobra. Com três ossos, a correção foi de 8 níveis. O resultado se repetiu com e sem deformação adicional do modelo. No caso de luz intensa, o ganho parou em 16 níveis, como previsto.
