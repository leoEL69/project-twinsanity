# Reconstrução de texturas no PC

Em **Opções → Opções de vídeo → Texturas**, escolha **Auto, 1×, 2×, 4×, 8× ou 16×**. A mudança é salva no perfil e as texturas já carregadas são atualizadas em lotes enquanto o jogo roda. Com 1× o jogo mantém os pixels de origem. Os outros valores fixam o limite de ampliação por eixo. A linha **Resolução** continua a controlar a resolução interna da cena.

Em **Filtro**, use **Original** para respeitar a escolha de cada material ou **Sem filtro** para ver os pixels. **Bilinear** mistura os vizinhos, **Bicúbico** suaviza as transições e **Nítido** preserva bordas mais marcadas. Os dois últimos atuam na ampliação das superfícies 3D. A diferença é mais fácil de ver ao se aproximar de uma superfície com textura pequena.

Quem edita o perfil com o jogo fechado pode usar `video.texture_scale = 16x` e `video.texture_filter = sharp`. Os valores de filtro aceitos no arquivo são `title`, `point`, `bilinear`, `bicubic` e `sharp`. O modo **Auto** segue a resolução inicial da sessão na tabela abaixo. O carregador identifica 571 texturas de cenário, 34 páginas de personagens e acessórios e 63 páginas da interface pela assinatura dos pixels após decodificar a paleta.

| Escala de vídeo inicial | Tratamento padrão das texturas |
|---|---|
| 1× | Pixels de origem. |
| 2× | Até 8× por eixo nas páginas reconhecidas. |
| 3× ou superior | Até 16× por eixo conforme o tamanho e o tipo da página. |

Uma ampliação de 16× ocupa 256 vezes a área original. Por isso o [filtro da RC12](../native/platform/nativeee/host/texture_detail.h) limita cada página de cenário ou personagem a 1.048.576 pixels no nível principal. Os mapas menores dos personagens e os materiais de cenário com até 2.048 pixels podem usar 16×. Os demais materiais opacos ficam em 8×. As páginas com recortes e as que estão fora do catálogo continuam em 2× quando a reconstrução está ativa.

| Páginas testadas em escala de vídeo 4× | Textura 16× | Textura 8× | Textura 2× |
|---|---:|---:|---:|
| Cenários | 89 | 460 | 22 |
| Personagens | 20 | 13 | 1 |
| Títulos e ilustrações | 17 | 1 | 0 |
| Fontes | 0 | 5 | 0 |
| Ícones | 5 | 35 | 0 |
| Fora do catálogo | 0 | 0 | 856 |

Nos materiais 3D o filtro preserva a pintura da RC11 em uma etapa intermediária de 4×. Ele recupera contraste nos dois níveis mais próximos, respeitando o intervalo local de cada canal e preservando a opacidade. Depois interpola a imagem nos centros dos novos pixels até a resolução física final. Cada mipmap gravado no jogo passa pelo mesmo processo em separado. As dimensões lógicas, as coordenadas de textura e o índice de cada nível permanecem iguais.

## Cenários

O [catálogo da edição americana](../native/platform/nativeee/host/surface_catalog.h) contém assinaturas de 64 bits e a classificação dos materiais. O carregador só consulta páginas com mipmaps, de 16 a 128 pixels por eixo, cuja menor dimensão ainda tenha pelo menos um pixel no último nível. Uma alteração de paleta ou de desenho que mude a assinatura para uma desconhecida leva à reconstrução comum.

| Acabamento | Páginas | Detalhe acrescentado |
|---|---:|---|
| Metal | 325 | Escovado e pequenos riscos |
| Rocha e alvenaria | 96 e 12 | Lascas e variação de relevo na pintura |
| Madeira e casca | 50 e 50 | Veios orientados e poros |
| Fibras vegetais e folhagem | 14 e 7 | Fibras e lâminas de folhas |
| Gelo | 10 | Facetas e pontos claros |
| Areia | 7 | Grãos e ondulações |

O [filtro de materiais](../native/platform/nativeee/host/surface_detail.h) interpola a pintura das superfícies opacas com uma curva cúbica limitada pelas cores vizinhas. Sobre ela aplica um padrão periódico de intensidade média próxima de zero. O padrão e o contraste local são mais fortes no nível principal, caem para um terço no primeiro mipmap e ficam desligados nos demais. A variação atua no RGB e não desloca a geometria.

Se algum nível de uma textura de cenário tiver um pixel com alfa abaixo de 224, toda a cadeia mantém a reconstrução comum em 2×. O acabamento só atinge o interior opaco, onde o pixel e seus quatro vizinhos imediatos atendem ao limite de alfa. A cor estendida nas bordas transparentes e a cobertura dos recortes ficam preservadas.

## Personagens e acessórios

O [catálogo de personagens](../native/platform/nativeee/host/surface_detail.h) confere as dimensões e a assinatura da página inteira. Dentro de cada atlas, o filtro escolhe o acabamento pela posição e pela cor da pintura original. Essa distinção importa porque o rosto, a roupa e pequenas peças de metal podem dividir a mesma página.

| Página ou conjunto | Quantidade | Acabamento |
|---|---:|---|
| Olhos de Crash | 2 | Fibras radiais na íris e faixa de luz sob o reflexo original |
| Corpo, roupas e variantes de Crash | 5 | Mechas curtas nas faixas de pelo, trama diagonal no jeans, couro, cadarços e ilhoses |
| Cortex | 3 | Tecido do jaleco, pele, couro e peças metálicas nas versões de jogo e de diálogo |
| Nina | 3 | Pregas e bainha do uniforme, cabelo, calçados, pupila e aros das mãos mecânicas |
| Acabamentos de figurino | 3 | Costuras, couro e contraste nos contornos |
| Outras pupilas | 4 | Contornos mais nítidos, mantendo a cor e o formato próprios |
| Tecidos com costura e atlas da escola | 9 | Fibras, couro e variação suave nas áreas de pele |
| Ferragens e calçados | 5 | Metal escovado, tecido e couro |

O pelo de Crash ocupa uma faixa estreita no canto inferior direito do atlas de 128 × 128. A direção das mechas segue essa faixa. A intensidade é pequena porque o modelo estende parte dela por uma porção grande do corpo. Os últimos 10 × 8 pixels do canto preservam a pintura anterior. Centenas de vértices do rosto e do corpo compartilham poucos pontos dessa área, o que esticaria uma mecha por toda a bochecha. A silhueta e o volume dos pelos continuam definidos pela malha.

A íris ocupa cerca de 16 pixels no centro das duas páginas originais de 32 × 32 e 64 × 64. Nos dois níveis mais próximos, o carregador desenha a pupila, o anel verde e os reflexos em torno do mesmo centro. A RC11 reforçou o arco de luz no verde e acentuou as fibras da íris sem mover a pupila. O jogo continua controlando o movimento do olhar e o piscar. Com vídeo em 4× na RC12 as páginas medem 512 × 512 e 1024 × 1024.

O uniforme e o cabelo de Nina compartilham uma página de 64 × 64. A borda azul do brilho ocupa apenas alguns pixels na lateral direita dessa página. O filtro prolonga o reflexo na direção da sombra, preservando o preto no centro. A bainha e as pregas acompanham a pintura da saia. Os aros seguem a posição das juntas na página de 32 × 32 das mãos mecânicas. A página de olho de 128 × 128 conserva o centro deslocado e a área aproximada da pupila preta.

Cortex usa duas páginas de 128 × 128 muito parecidas, com assinaturas diferentes. A usada na fala antes do primeiro chefe recebe o mesmo acabamento de pele e jaleco que a do personagem jogável. O filtro aplica a trama no gradiente claro do jaleco e preserva as áreas brancas vazias.

Nos outros atlas, o contraste das costuras, inscrições e contornos é limitado pela luminosidade dos vizinhos. O acabamento atua só no RGB de áreas opacas e conserva o alfa da reconstrução. A intensidade cai no primeiro mipmap e o acabamento é desligado nos seguintes. A página compacta de Cortex com transparência usa a reconstrução em 2× em toda a cadeia de níveis.

O [refinamento da malha](modelos.md) arredonda volumes como o nariz e preserva as coordenadas de cada lado das costuras. A pintura da íris melhora o contorno da pupila, enquanto a borda externa do olho ainda acompanha os polígonos do rosto. Os dois recursos podem ser comparados separadamente.

## Interface da RC13

Com limite de 8× ou 16×, o [filtro de contornos](../native/platform/nativeee/host/interface_contours.h) acompanha as diagonais das ilustrações e dos ícones. Leva em conta a transparência nas bordas e preserva a arte, a paleta e a posição de cada elemento. Os glifos mantêm a ampliação própria das fontes. É possível conferir o [logo do título](../analysis/rc13/entrega/ui/titulo/titulo.png) e a [pausa em Totem Hokum](../analysis/rc13/entrega/ui/pausa/pausa.png) lado a lado com o tratamento anterior. As dimensões físicas são iguais nos dois lados. O ganho está no acabamento das bordas. Detalhes que já se perderam na imagem pequena continuam limitados.

## Interface da RC12

Em *Totem Hokum* o [filtro da interface](../native/platform/nativeee/host/interface_detail.h) amplia somente os 128 × 128 pixels da página do jogo. A resolução física chega a **2048 × 2048**, com 16 MiB de pixels RGBA. O jogo determina o tamanho e a posição do desenho na tela. As outras 16 ilustrações quadradas usam o mesmo filtro. A página de título retangular e as cinco páginas de fontes, inclusive a de acentos em português, chegam a 1024 × 2048. Os ícones de 32 pixels de largura recebem ampliação de até 16×, os maiores de até 8×.

A reconstrução trabalha com a cor multiplicada pela opacidade, suaviza diagonais e limita o reforço de contraste ao intervalo das cores vizinhas. Nas letras, o filtro preserva a separação entre caracteres. A ampliação conserva os traços presentes na imagem pequena. Ainda podem aparecer degraus em detalhes finos.

Na [comparação de pausa da RC12](../analysis/rc12/teste-ui/pausa.png), o desenho de *Totem Hokum* conserva a paleta, as proporções e a posição da versão anterior. A torre e os contornos das letras aparecem mais definidos. Os recortes vêm do quadro 5400 de uma reprodução em 1920 × 1080. A terceira coluna amplia as diferenças para facilitar a inspeção.

O [teste da pausa](../tools/test_pause_art.py) usa o mesmo percurso nas duas execuções e desliga o acabamento de cenário e personagem nos dois lados para isolar a interface. As três capturas mostraram ganho de contraste nas bordas do título, das fontes e dos ícones. A energia de borda da região do título aumentou entre 50,75% e 52,64%. Essa medida descreve a variação de luminância entre pixels vizinhos. Ela também pode aumentar com serrilhado. Para avaliar a legibilidade, confira a imagem. Estado do jogo, câmera, registro de áudio e margens do fundo coincidiram entre as duas execuções.

Para repetir o ensaio no pacote local com uma pasta nova, execute `python -B tools/test_pause_art.py --out analysis/rc12/verificacao-pausa`. Acrescente `--verify-only` para reler as capturas com o mesmo executável sem abrir o jogo.

Como registro da RC11, veja a [comparação da pausa](../analysis/rc11/teste-ui/pausa.png) ou use a [divisória interativa](../analysis/rc11/Detalhes%20RC11.html). Para conferir os pares daquela revisão, execute `python -B tools/test_pause_art.py --verify-only --out analysis/rc11/teste-ui`.

## Comparação e validação

Repita a mesma cena em processos separados, mantendo a escala de vídeo, a câmera e a entrada. Altere uma variável de cada vez.

| Variável | Efeito |
|---|---|
| `TE_TEXTURE_DETAIL=0` | Volta ao tratamento da RC11 em todas as páginas. |
| `TE_TEXTURE_DETAIL=8` | Mantém o filtro da RC12 e limita a ampliação a 8× por eixo. |
| `TE_UI_DETAIL=0` | Volta ao filtro comum de 2× da interface da RC10. |
| `TE_SURFACE_DETAIL=0` | Retorna os cenários à reconstrução comum. |
| `TE_ACTOR_FINISH=0` | Restaura o tratamento das 27 páginas da RC10 quando os demais materiais de personagem estão ativos. |
| `TE_ACTOR_DETAIL=0` | Restaura o tratamento de personagens da RC09 quando os materiais estão ativos. As duas páginas de olho e as duas de roupa mantêm o acabamento anterior. |
| `TE_ACTOR_MATERIALS=0` | Retorna todas as páginas de personagem à reconstrução comum. |
| `TE_GFX_MODEL_DETAIL=0` | Mantém os triângulos de origem dos personagens, sem mudar as texturas. |
| `TE_TEXTURE_2X=0` | Desliga toda a reconstrução de texturas, inclusive os acabamentos. |
| `TE_TEXTURE_2X=1` | Força a reconstrução comum mesmo em 1×. Os acabamentos específicos continuam dependendo da escala inicial de pelo menos 2×. |
| `TE_TEXTURE_TRACE=1` | Registra em `[te.surface]` e `[te.ui]` o tipo, a assinatura e as dimensões das páginas reconhecidas. Os registros `[te.texture]` informam custos e estatísticas do cache. |

Para medir a RC12 sem abrir o jogo, use o [teste de resolução](../tools/test_texture_resolution.py). Ele exige o arquivo local do jogo, o índice, as bibliotecas e a fonte de português do projeto. Escolha uma pasta de saída nova.

```powershell
python -B tools/test_texture_resolution.py --out analysis/rc12/verificacao-texturas
```

O teste percorre 1.524 páginas e 3.933 mipmaps. Ele compara a referência da RC11, o perfil de vídeo 2×, o limite opcional de 8× e os perfis de vídeo 3× e 4×. As cadeias completas dos dois perfis mais altos coincidiram. No perfil de vídeo 4× a maior variação da cobertura de alfa nas páginas da interface ficou abaixo de 0,29%. A de *Totem Hokum* ficou em 0,0081%. O arquivo `report.json` contém os totais e `chains.txt` traz dimensões, tamanhos em bytes, tempos de CPU e assinaturas por página.

## Regressão do tratamento da RC11

Os testes de materiais e de interface da RC11 fixam `TE_TEXTURE_DETAIL=0` para comparar os resultados antigos byte a byte. Na comparação manual com a RC09 ou a RC10, combine essa opção com o controle do acabamento de personagem correspondente.

Para reproduzir a cobertura do catálogo sem iniciar o jogo, use o [teste de materiais](../tools/test_material_detail.py) na raiz do projeto. Ele usa o índice local `analysis/archive.tsv`, o arquivo `original/CRASH6/CRASH.BD`, o compilador do projeto e as bibliotecas de `native/build-pc`. Indique uma pasta de saída nova.

```powershell
python -B tools/test_material_detail.py --out analysis/rc11/verificacao-materiais --reference analysis/rc09/materiais/materials.txt --rc10 analysis/rc10/materiais/materials.txt
```

Os parâmetros `--reference` e `--rc10` são opcionais. Quando informados, o teste exige que as assinaturas produzidas com os acabamentos anteriores coincidam byte a byte com os arquivos da RC09 e da RC10, respectivamente.

O ensaio da RC11 passou nas nove configurações de decodificação. Das 1.453 páginas distintas encontradas nos arquivos de fases, 848 conservaram o resultado da reconstrução comum, 571 receberam acabamento de cenário e 34 receberam acabamento de personagem. Em relação à RC10 mudaram 15 páginas de personagem, das quais sete entraram no catálogo nesta versão. Os dois modos anteriores reproduziram todas as assinaturas de referência.

A repetição em 4× confirmou a estabilidade dos resultados. O teste também verificou dimensões, quantidade de mipmaps, cobertura das máscaras, ativação independente de cenário e personagem, a região compartilhada das bochechas de Crash, o brilho e o preto do cabelo de Nina e a área da pupila dela em 2× e 4×. O arquivo `report.json` resume os resultados. As assinaturas de cada página e de seus mipmaps ficam em `materials.txt`, `rc09.txt` e `rc10.txt`. Essa contagem mede a cobertura do catálogo. A revisão visual de poses e expressões em jogo é uma etapa separada.

Na revisão em jogo com a compilação de teste p4 da RC11, comparamos 18 pares de quadros em 1920 × 1080, variando apenas `TE_ACTOR_FINISH`. Os registros de posição e câmera coincidiram nos três trechos. Os 17 pares com mudanças e o quadro sem alteração estão nas pranchas locais de `analysis/rc11/texturas/p4-*.png`. A coluna de diferenças usa ganho de 8× para tornar pequenas variações visíveis.

| Trecho | Amostras | Observação |
|---|---:|---|
| Nina nos telhados | 4 | A borda azul acompanha o salto. Pregas e aros aparecem melhor na pose de braços abertos. O enquadramento de costas não mostra a pupila. |
| Cortex jogável | 4 | O tratamento da pele e do jaleco é discreto à distância, com variação máxima de 5 em 255 por canal. |
| Diálogo antes do chefe | 10 | O quadro 18590 mostra a nova página de Cortex. O 18790 mostra o arco da íris de Crash. O 18390, ainda com o disfarce de Coco, permanece igual. |

## Reconstrução comum da RC06

O tratamento ocorre na CPU, depois da leitura da memória gráfica do PS2 e da paleta, durante a carga ou a restauração de um estado. Abrange as texturas de modelos e cenários, além de páginas de fontes, imagens, sprites e ícones enviados pelo mesmo carregador. Cópias do framebuffer, vídeos e superfícies de desenho do PC continuam independentes. A geometria, as âncoras do HUD e os dados do jogo em memória ficam intactos.

Cada nível de detalhe gravado no disco mantém seu índice e recebe a reconstrução separadamente. A área física de uma textura RGBA normalmente quadruplica. O carregador comunica ao renderizador as dimensões lógicas originais para medir tanto as coordenadas de textura quanto as derivadas usadas na escolha do nível de detalhe. O nível final de uma textura retangular pode manter uma dimensão em um pixel.

O filtro interpola gradientes sem passar dos extremos locais. Só suaviza um degrau forte quando a vizinhança indica uma diagonal que continua nos dois sentidos. Nessa borda calcula as cores com o peso da opacidade e volta ao formato RGBA da placa. Nos pixels inteiramente transparentes junto ao desenho, estende a cor da borda sem aumentar a cobertura, reduzindo a contaminação pela cor de fundo do atlas. É uma reconstrução local, sujeita à resolução e à qualidade de origem. Uma análise visual individual continua necessária para identificar texturas que precisam de redesenho.

O cache da CPU guarda até 512 níveis e 24 MiB somados de pixels de origem e de saída, com descarte dos menos usados. Compara os pixels completos depois de uma assinatura rápida. Só entram níveis com 256 a 262.144 pixels de origem e até 2.097.152 pixels de saída. As ilustrações de 2048 × 2048 passam pelo filtro ao carregar o recurso, sem expulsar as páginas menores do cache. O limite exclui a memória da placa, os temporários de conversão, as estruturas de controle e os dados em trânsito. Os trabalhos usam a fila de decodificação existente. Se os tamanhos forem incompatíveis ou faltar memória durante a reconstrução, o carregador conserva a cadeia original inteira.

## Validação isolada da reconstrução comum

Na raiz do projeto, em um Developer PowerShell de 64 bits para o Visual Studio 2022, estes comandos executam os testes sem abrir o jogo.

```powershell
$root = (Get-Location).ProviderPath
$platform = Join-Path $root 'native/platform/nativeee'
$compiler = Join-Path $root 'native/build-tools/llvm/bin/clang-cl.exe'
$out = Join-Path $root 'analysis/rc06/textures'
New-Item -ItemType Directory -Path $out -Force | Out-Null
$src = "$platform/host/texture_remaster.cpp"
$test = "$platform/tests/test_texture_remaster.cpp"
$flags = @('/nologo','/std:c++17','/EHsc','/O2','/MD','/DNDEBUG','/DNOMINMAX',"-I$platform","-I$platform/host","-I$root/native/engine")
Push-Location -LiteralPath $out
try {
    & $compiler @flags $src $test /Fetest_texture_simd.exe
    if ($LASTEXITCODE) { throw 'Falhou a compilação SSE2' }
    & ./test_texture_simd.exe
    if ($LASTEXITCODE) { throw 'Falhou o teste SSE2' }
    & $compiler @flags /DTE_TEXTURE_SCALAR=1 $src $test /Fetest_texture_scalar.exe
    if ($LASTEXITCODE) { throw 'Falhou a compilação escalar' }
    & ./test_texture_scalar.exe
    if ($LASTEXITCODE) { throw 'Falhou o teste escalar' }
} finally {
    Pop-Location
}
```

Para exercitar também o decodificador do PS2 com um pacote DMA sintético, use as bibliotecas de uma compilação local do motor e as variáveis definidas acima.

```powershell
$libs = Get-ChildItem -LiteralPath "$root/native/build-pc/engine/engine" -Filter '*.lib' -Recurse |
    Where-Object Name -Match '^ps2r_(gs.*|core|host|platform)\.lib$' |
    Select-Object -ExpandProperty FullName
Push-Location -LiteralPath $out
try {
    & $compiler @flags /DTE_TEXTURE_GS_TEST=1 $src "$platform/host/gs_texture.cpp" $test @libs /Fetest_packet.exe
    if ($LASTEXITCODE) { throw 'Falhou a compilação GS' }
    & ./test_packet.exe
    if ($LASTEXITCODE) { throw 'Falhou o teste GS' }
} finally {
    Pop-Location
}
```

Os testes verificaram gradientes, cantos, diagonais transparentes, traços de um pixel, espelhamento, transposição, limites locais de cor, 49 combinações de comprimento e largura com mipmaps, dados inválidos, colisão da assinatura rápida, descarte por memória e concorrência entre oito threads. As versões escalar e SSE2 produziram a mesma assinatura RGBA `7e916a6e123e59ee`. A integração com o decodificador real verificou a transferência PSMCT32 e a preservação do pacote e do cabeçalho.

Em um ensaio SSE2 de nove amostras por tamanho na máquina de desenvolvimento, as medianas para 128², 256² e 512² foram 0,314 ms, 1,022 ms e 4,056 ms na primeira reconstrução. Na repetição pelo cache foram 0,073 ms, 0,179 ms e 0,731 ms. Uma imagem de 1024² sem cache levou 12,470 ms. Essas medidas variam com a carga do sistema e excluem a decodificação GS, o envio à GPU e o tempo de quadro. Para observar o uso de memória do cache e os custos por carga real use `TE_TEXTURE_TRACE=1` em um ensaio separado das medições de desempenho.

A validação visual no executável deve comparar os mesmos quadros com e sem o filtro, incluindo o HUD, o texto do menu, rostos de perto, transparência, superfícies distantes, animação e mudanças de área.
