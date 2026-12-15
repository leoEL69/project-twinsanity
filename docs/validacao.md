# Crash Twinsanity • validação do port para PC

## v1.0.0 · Verificações para Windows x64

Os relatórios locais usam o identificador interno `rc24`. A referência é a RC23. O ZIP de distribuição traz apenas o executável. O SHA-256 do executável extraído é `1a3b21fbc0f01b1f68e61c09942dd03cf8b729fbc97831e3ee7782e228357bd4`. O do arquivo ZIP é `2fac4bfb616f081ed8fbef20b6f7eb48eb7e40e3811833b28384869560524447`.

### Reflexos do robô e consistência entre execuções

Na RC23, duas repetições de uma sequência de 32 quadros divergiram nos quadros 14980 e 14999, apesar de os 214 registros de posição e câmera coincidirem. A variação também ocorreu com a preparação paralela de malhas desativada. Os dados enviados para desenho eram idênticos. O problema foi reproduzido em uma Radeon RX 9060 XT.

A versão para Windows identifica materiais com um passe de reflexo que usa a mesma geometria da base. Os dois passes seguem o mesmo caminho de profundidade. O programa de fragmentos escreve o valor de profundidade interpolado, sem arredondamento adicional. O reflexo continua ativo. O teste do cache intercala materiais com e sem essa marca, mantendo os mesmos parâmetros do shader.

- O teste dirigido comparou 33 quadros em 15 rodadas. As 495 imagens coincidiram entre as execuções, incluindo três rodadas sem o caminho RAW.
- No executável empacotado, oito rodadas consecutivas dos quadros 14976 a 15007 deram os mesmos 32 hashes e as mesmas 214 amostras por rodada. O verificador exige pelo menos cinco rodadas e cruza o quadro 14986 com o ensaio de combate.
- Na primeira comparação dos seis trechos, a RC23 variou em 118 pixels no quadro 16030. As três variantes da v1.0.0 coincidiram com a referência arquivada da RC23. Uma segunda execução completa manteve o critério de igualdade estrita e coincidiu nos 48 quadros e nas 1.331 amostras por variante.

Para repetir o teste dirigido em uma cópia de desenvolvimento com o pacote, os estados do trono e os comandos da partida disponíveis localmente, use uma pasta de saída nova.

```powershell
python -B tools/test_cortex_repeat.py --release rc24 --out analysis/rc24/repeticao-local --runs 8
```

### Câmera, geometria e captura

- Nos troncos da praia, o giro automático em repouso foi de 0°. Na órbita manual o maior passo foi de 2,115° e a menor distância foi de 5,4313 unidades. O teste incluiu movimento fino, diagonais, repouso e o curso completo do analógico. As rotas dirigidas, as abelhas, as engrenagens, a escola e os saltos fazem parte dos testes de regressão.
- As variantes SSE2 e AVX2/FMA coincidiram com a referência escalar em 6.144 casos e 509.628 vértices. Os filtros original, bilinear e nítido coincidiram com suas referências em 16 imagens por filtro com escala interna 4× e texturas 16×.
- A reprodução de controle na RC22 descartou 15 desenhos durante a liberação de texturas. A v1.0.0 preservou todos e coincidiu com o controle sem descartes nos sete quadros examinados.
- Os testes de retomada repetiram 16 partidas a 50 Hz e 16 a 60 Hz. Cada uma verificou 32 campos do relógio.

### Instalação e verificações finais

As 162 verificações do pacote e as 164 verificações da cópia instalada passaram. Entre os 40 arquivos comparados com o backup feito após a partida, mudaram apenas o executável e o estado de treino da praia. Os cartões e os arquivos de configuração coincidiram com a cópia anterior. A verificação não exige que o ensaio suplementar de vídeo externo em um núcleo físico consiga codificar em tempo real.

O teste do atalho Original 60 FPS abriu uma cópia do perfil do usuário em janela oculta e restaurou um estado do Mecha. A primeira retomada teve um intervalo inicial de 209,90 ms e uma espera de 199,38 ms pela imagem restaurada. A repetição teve intervalo máximo de 21,53 ms desde o início. Ambas completaram os 456 quadros sem campos extras ou perdidos, com média de 60,00 FPS após o aquecimento.

Os resultados cobrem percursos selecionados. A validação desta versão não repetiu a campanha inteira. Consulte [as medições de desempenho](desempenho.md) para as condições de captura e os limites do teste.

Os links históricos para `analysis` e atalhos `.lnk` nas seções a seguir apontam para arquivos da máquina de desenvolvimento. Essas evidências locais ficam fora do repositório e do ZIP do jogo.

## RC23 · Verificações de imagem, câmera e tempo

- **Imagem e movimento.** Na [comparação completa](../analysis/rc23/pictures/report.json), os quatro caminhos coincidiram em 48 quadros de 1920 × 1080 e em 1.331 amostras por caminho. Foram comparados a RC21 e os caminhos da RC23 com AVX2/FMA e duas variantes SSE2. Os [testes dos filtros](../analysis/rc23/final/stream/report.json) comparam 16 imagens por filtro em escala 4× e texturas 16×.
- **Ressalva visual.** Uma [passagem anterior](../analysis/rc23/pictures-parallel/report.json) divergiu em 327 pixels na articulação do robô ao fundo no quadro 14986 do Cortex. Houve variações localizadas nesse quadro também nas versões de referência. As posições coincidiram. A causa dessa variação intermitente segue em aberto.
- **Texturas em 16:9.** A reprodução síncrona aguardou o fim do desenho para liberar texturas. O [teste dirigido](../analysis/rc23/retire/report.json) da perseguição passou de 15 comandos descartados a zero em 1.568.607 envios. Os sete quadros comparados coincidiram com a renderização em outra thread. Os descartes anteriores não mudavam os pixels visíveis nessa amostra.
- **Câmera.** Os testes de saída de salas, troncos, salto, abelhas, inversão e órbita foram repetidos. A revisão de desempenho preserva os controles e a lógica de câmera. O [teste do relógio](../analysis/rc23/resume/report.txt) conferiu 32 ciclos de partida e retomada a 50 e 60 Hz.
- **Reprodução.** O [kit para outro computador](../analysis/rc23/Medir-combates-RC23.zip) contém os estados dos seis trechos e o medidor. Requer o executável da RC23. Use os perfis Original e Leve separadamente. Para aferir transmissão, compare rodadas com e sem o programa de transmissão no mesmo computador. O medidor mantém os relatórios locais.

A [auditoria da candidata](../analysis/rc23/final/staged.json) passou em 161 verificações. A primeira auditoria sinalizou uma alteração de configuração enquanto a RC21 estava em uso. O [registro anterior](../analysis/rc23/antes-da-instalacao/auditoria-anterior.json) e a configuração alterada foram preservados antes de atualizar a referência. O teste da [cópia separada](../analysis/rc23/final/pacote/Original%2060%20FPS.lnk) confirmou escala 1×, proporção 4:3, configuração de 60 Hz e 456 apresentações no Mecha, sem campos extras.

A RC23 substituiu a RC21 na pasta PC. A [verificação da instalação](../analysis/rc23/final/verification-clean.json) passou nos 163 itens após a limpeza. A comparação dos 40 arquivos com a cópia feita após a última partida confirmou que mudaram somente o executável e o treino da praia. O teste do atalho Original conferiu os 456 quadros do Mecha e a configuração de vídeo. Estados rápidos F5 de outras compilações são incompatíveis. Use **Carregar jogo** para retomar a campanha pelo cartão.

A limpeza conservou os relatórios de versões anteriores e as referências usadas pela validação atual. Parte das imagens brutas, dos binários intermediários, dos estados automáticos de testes e dos arquivos de áudio temporários das versões antigas foi removida. Para repetir ensaios antigos que dependam desses arquivos, gere novamente os dados da versão correspondente.

## RC21 · O que foi conferido

A [comparação de desempenho](../analysis/rc21/combates.html) usa os seis trechos com eventos registrados, os mesmos comandos por trecho e estados específicos de cada binário. O ensaio principal é individual. Os ensaios de sobrecarga usam outras instâncias concorrentes e conjuntos distintos de CPUs lógicas. Veja os [resultados e limites](desempenho.md) antes de comparar as versões.

- **Imagem e trajetória.** Em 1080p, os quatro caminhos testados produziram as mesmas 48 imagens e 1.331 amostras de posição, velocidade, câmera e relógio por caminho. Foram comparados a RC20, a RC21 com AVX2/FMA e as duas variantes da RC21 com SSE2 e envio dinâmico de vértices. Os filtros original, bilinear e nítido tiveram 16 imagens idênticas cada em escala 4× e texturas 16×.
- **Sombras.** Cada um dos três caminhos (escalar, SSE2 e AVX2/FMA) conferiu 65.536 sombras e 16.384 vistas de partículas. A verificação da geometria também inclui 509.628 vértices por modo. A exportação de diagnóstico conferiu 16 quadros RGB com inversão vertical, largura irregular e último bloco incompleto. Também rejeitou oito entradas truncadas.
- **Câmera.** A verificação considera separadamente ângulos, distância e identidade do movimento do personagem. Foram conferidos a praia, os troncos, os saltos, a passagem das abelhas com as duas inversões, a perseguição, os corredores da escola, a engrenagem, a fenda e a mola.
- **Contagem dos quadros.** O medidor confere a sequência desde a primeira apresentação, a meta de 60 Hz, o contador do relógio e os tempos do arquivo `frames.csv`. Nenhum quadro reapresentado conta para atingir a meta nessa série. Um ensaio pode ter todos os quadros em ordem e ainda conter atrasos. O relatório inclui os atrasos e o primeiro intervalo separadamente. O tempo de inicialização da janela está no campo `initial_black_swap_ms` do relatório local.

### Como comparar uma transmissão no PC de destino

O [kit de medição da RC21](../analysis/rc21/Medir-combates-RC21.zip) inclui os seis estados, os comandos e o medidor. Use o executável correspondente da RC21 ao lado do arquivo `medir_combates.ps1`. Cada cena usa um cartão de teste. O medidor não grava nem transmite a tela e não envia dados. O relatório permanece na máquina e inclui CPU, adaptador gráfico, memória, perfil e janela.

Execute uma vez antes da transmissão e uma vez durante a transmissão, mantendo o perfil e a janela. As duas rodadas salvam resultados em pastas separadas. O modo de comparação usa os dois caminhos e não abre o jogo.

```powershell
.\medir_combates.ps1 -Perfil Original
.\medir_combates.ps1 -Base 'pasta sem transmissão' -Transmissao 'pasta com transmissão'
```

Para testar apenas a perseguição, use `-Trecho chase`. O perfil `Leve` seleciona 16:9 e filtro bilinear. O perfil `Original` seleciona 4:3, texturas 1× e filtro do jogo. Se o processador gráfico, o perfil, a versão ou o tamanho da janela forem diferentes, o comparador avisa. Confira a linha de campos e ciclos para distinguir os atrasos com avanço extra da simulação. Uma diferença na última amostra de posição também é indicada quando os percursos acabam no mesmo ciclo.

### Instalação e teste do executável

A [verificação da instalação](../analysis/rc21/final/install.json) passou nos quatro itens e a [verificação completa](../analysis/rc21/final/verification.json) passou nos 144 itens. Dos 40 arquivos da pasta PC, mudaram apenas o executável e o estado de treino da praia. Os dois atalhos mantiveram os perfis esperados. As configurações e os cartões de memória conferem com o backup da RC20.

Uma partida de teste do Mecha com o executável instalado usou os argumentos do atalho Original, janela oculta em 1920 × 1080, som desativado e cartão separado. O primeiro intervalo foi de 28,03 ms. Depois do aquecimento, a média foi de 60,00 FPS e o pior intervalo foi de 16,87 ms. O jogo apresentou 456 quadros sem repetição nem avanço extra do relógio. Esse teste é separado das capturas da série principal.

## RC20 · Saída de vídeo e tempo dos quadros

O [relatório da RC20](../analysis/rc20/combates.html) compara a captura dos seis trechos de combate com a RC19. Também mostra o perfil leve com a saída em 1920 × 1080 e codificação de outro vídeo, além de testes de captura do próprio jogo com codificação pela CPU e pela GPU. A [análise de desempenho](desempenho.md) distingue os resultados após o aquecimento das medidas desde a abertura de cada estado.

### Instalação e atalhos

O [atalho Original 60 FPS](../Original%2060%20FPS.lnk) seleciona 4:3, escala interna e texturas 1×, filtro original e VSync desligado. O [Modo leve 60 FPS](../Modo%20leve%2060%20FPS.lnk) usa 16:9 e filtro bilinear. O executável mantém as preferências anteriores quando é aberto diretamente. Na criação do novo perfil, a precisão da câmera e o mapeamento de botões foram copiados do perfil principal. O script de criação foi testado no Windows PowerShell 5.1 e no PowerShell 7.

Os quatro testes de instalação passaram. A [verificação completa](../analysis/rc20/final/verification.json) registrou **114 de 116** verificações positivas. As duas falhas de desempenho e trajetória pertencem à mesma captura de diagnóstico nos troncos. Foram preservadas após as três confirmações. A RC20 foi instalada com essa ressalva. A comparação com o backup da RC19 conferiu 39 arquivos preexistentes. Apenas o executável e o estado de treino da praia foram atualizados. O novo arquivo `original60.ini` é independente dos demais. Os cartões da campanha e as configurações anteriores mantiveram os mesmos hashes.

O teste com o executável instalado usou os argumentos do novo atalho e uma cópia do perfil, com cartões isolados e saída oculta de 1920 × 1080. No trecho do Mecha foram apresentados os 456 quadros esperados, sem avanço extra do relógio. O intervalo máximo foi 28,45 ms incluindo o carregamento e 16,83 ms no recorte. A média do recorte foi 60,00 FPS. A medição dispensa transmissão e usa áudio simulado.

### Medir no PC de destino

O [kit da RC20](../analysis/rc20/Medir-combates-RC20.zip) traz o medidor, os estados e os comandos das seis cenas. O executável fica separado. Extraia o kit e coloque uma cópia de `Crash Twinsanity.exe` da RC20 ao lado de `medir_combates.ps1`. Na pasta extraída, rode uma vez sem transmissão e uma segunda vez durante o compartilhamento de tela. Mantenha o mesmo perfil nas duas rodadas.

```powershell
.\medir_combates.ps1 -Perfil Original
```

Use `-Perfil Leve` para 16:9 e filtro bilinear ou `-Trecho nina` para medir somente a Nina. Na árvore de desenvolvimento, o comando equivalente é `.\tools\medir_combates.ps1 -Perfil Original`. O medidor usa cartões de teste isolados e confere a versão e os comandos antes de abrir o jogo. Por padrão cada cena roda em janela visível com áudio. A opção `-Oculto` desliga o áudio e exige que o motor confirme a superfície de 1920 × 1080. Com `-WhatIf` o script só valida os arquivos.

Cada pasta de resultados inclui o resumo, o modelo da CPU, a memória visível ao sistema, o adaptador de vídeo e os registros de cada cena. O medidor não grava nem transmite a tela. O mínimo móvel usa 60 intervalos consecutivos. O recorte exclui os primeiros 120 quadros e os dez finais. As colunas de total incluem cada quadro desde o carregamento.

### Integridade

- Os testes da projeção mantiveram 509.628 vértices iguais nos caminhos escalar, SSE2 e AVX2/FMA. O teste de cadência cobre a retomada com o primeiro quadro sem referência de tempo, trocas de modo e interrupções do relógio.
- A comparação de combate em 1080p cobre 48 quadros, oito por trecho, e 1.331 amostras de posição, velocidade e câmera por caminho. A RC19 e os dois caminhos de uso normal da RC20 coincidiram. Na primeira execução simultânea, o caminho antigo de diagnóstico `dynamic-explicit` apresentou uma diferença de imagem no ciclo 14.986 do Cortex. O teste isolado e a repetição dos seis combates com salvamento das imagens coincidiram integralmente nos quatro caminhos. O relatório original permanece em `analysis/rc20/pictures/report.json`, com as repetições em `isolated` e `repeat`. A causa da divergência no controle permanece indeterminada.
- Os cinco percursos da câmera verificam o controle em repouso, o movimento e os saltos nos troncos. Também foram conferidas as abelhas, a inversão, as engrenagens, a escola, a mola e a fenda. As 48 imagens de teste dos três filtros, com escala interna 4× e texturas 16×, coincidiram nas comparações.
- A [primeira captura dos troncos](../analysis/rc20/final/capture/report.json) falhou em desempenho e trajetória. A primeira auditoria comparava as posições finais das repetições com a da rodada que travou. A verificação atual compara todas as rodadas com o controle sem captura e com a codificação externa, incluindo 164 amostras por percurso e o relógio. A auditoria completa continua marcando as duas falhas da primeira rodada. O campo `confirmed_720p` indica se as três repetições posteriores passaram individualmente pelos critérios de integridade, desempenho e trajetória.
- O teste de desempenho usa os registros de apresentação e os eventos observados em cada combate. Uma medição íntegra ainda pode conter picos reais. A verificação da sequência e das configurações é separada dos resultados de desempenho.

Para conferir a instalação, execute `python -B tools/verify_release.py --release rc20`. Para reconstruir os gráficos, execute `python -B tools/report_combat.py --release rc20`.

## RC19 · Grupos de inimigos, chefes e compatibilidade

A RC19 usa os seis roteiros e os ciclos descritos na seção da RC18. Os [resultados de desempenho](desempenho.md) separam a primeira rodada, as repetições com a Nina, os testes com codificação externa e as medições com afinidade reduzida. O [relatório interativo](../analysis/rc19/combates.html) inclui os picos desde o primeiro quadro. Os testes foram direcionados aos combates, ao desenho e aos percursos da câmera. A campanha completa já havia sido percorrida.

### Repetir os combates

Na raiz do projeto, execute no PowerShell com o jogo fechado.

```powershell
.\tools\medir_combates.ps1
```

O [medidor](../tools/medir_combates.ps1) verifica a versão, os estados e os comandos gravados antes de abrir o jogo. Cada cena usa uma pasta e um cartão de teste próprios. A execução normal abre janelas com áudio, em 16:9, com o perfil leve a 60 Hz. Use `-Trecho basicos` para as formigas, a perseguição e o Cortex ou selecione `ants`, `chase`, `dingodile`, `nina`, `cortex` ou `mecha`. A opção `-Oculto` mede sem janela visível e sem áudio. `-WhatIf` confere as entradas sem iniciar o jogo.

Para comparar a carga da transmissão, execute os mesmos trechos duas vezes na máquina de destino, com a transmissão desligada e ligada. O medidor não abre uma transmissão. Ele salva `resumo.txt`, `resumo.json`, `frames.csv` e `game.log` em uma pasta por rodada. Confira se a sequência ficou íntegra e compare o P99 e o pior intervalo. Por padrão os resultados do projeto ficam em `analysis/rc19/teste_medidor`.

### Testes de regressão

- `tools/test_combat_render.py` repetiu os seis combates com relógio fixo na RC18, na RC19 com AVX2 e FMA e na RC19 com SSE2 e buffers dinâmicos. Coincidiram as 48 imagens selecionadas e os 1.331 registros de personagem e câmera de cada execução completa.
- `tools/test_pc_mesh.ps1` comparou o caminho escalar aos caminhos SSE2 e AVX2 com FMA. Em 6.144 casos coincidiram 73.097 chamadas de desenho e 509.628 vértices de 34 bytes. Os três modos de visibilidade passaram em 288 mil casos cada.
- A expansão de 512.008 desenhos e 11.345.832 triângulos coincidiu byte a byte com a referência. Os quadros interpolados conservaram a cópia dos vértices.
- `tools/test_gl_masks.py` conferiu 1.183.744 bytes de cor, profundidade, stencil e apresentação. No caso sintético de 512 desenhos, as chamadas às duas funções de máscara passaram de 2.048 para quatro. Os 30 testes do dispositivo OpenGL passaram.
- `tools/test_pc_stream.py` conferiu 48 imagens em escala 4× e texturas 16× com os três filtros. Os cinco percursos dos troncos mantiveram as 52 imagens da RC18. Posição, velocidade e câmera coincidiram nas comparações com a câmera de referência. Também foram verificados saltos, abelhas, inversão, engrenagens, escola e Totem Hokum.

A auditoria completa usa `python -B tools/verify_release.py --release rc19` após a instalação. Para gerar o gráfico, use `python -B tools/report_combat.py --release rc19`.

## RC18 · Combates e computadores com poucos núcleos

A [auditoria da RC18](../tools/verify_rc18.py) confere a identificação do executável, os estados de treino, os comandos reproduzidos e a sequência de imagens. Os testes dirigidos usam a edição americana. O ensaio cobre seis trechos de combate, com os mesmos comandos nas duas versões. A campanha completa já tinha sido percorrida anteriormente.

| Trecho | Ciclos do roteiro | O que identifica a cena |
|---|---:|---|
| Caverna do Caos | 48.720 a 50.380 | Três grupos de três soldados, transição para o controle do jogador |
| Totem Hokum | 94.200 a 96.000 | Cinco grupos de perseguidores com 2, 2, 2, 1 e 4 ativações |
| Dingodile | 5.300 a 8.100 | Duas ações de Crash na sala da caldeira |
| Chefe final com Nina | 8.860 a 13.305 | Seis ativações dos geradores |
| Chefe final com Cortex | 13.920 a 16.056 | 129 ativações do comportamento do alvo |
| Chefe final com Mecha | 16.861 a 17.317 | 31 ativações do comportamento do Mecha |

Os registros contam ações do jogo. Um personagem pode executar a mesma ação várias vezes. O [analisador de combates](../tools/combat_timing.py) sincroniza a numeração das imagens e dos ciclos de cada estado, confere a sala e as ações esperadas e mede a vizinhança de três quadros antes e depois de cada ação. Essas janelas indicam proximidade temporal. Também medimos o trecho inteiro para incluir perseguições entre ondas, mudanças de câmera e efeitos que continuam após o disparo. Veja [os tempos de apresentação](desempenho.md).

Nos ensaios com relógio fixo, a posição, a velocidade, a direção, o contato, a câmera e o relógio coincidiram em 166 amostras da caverna e 180 da perseguição. Em tempo real, o jogo pode avançar o relógio após um quadro atrasado. Na RC17 com captura, as três primeiras ondas de Totem Hokum chegaram 11, 4 e 1 ciclos antes do roteiro. A análise usa os instantes de cada execução.

A câmera manteve a trajetória de referência nos 3.338 ciclos das cinco aproximações ao tronco. A comparação de 52 imagens da praia com a RC17 não encontrou diferenças. O teste de renderização em 16:9, escala 4× e texturas 16× também obteve a mesma imagem em 16 instantes por filtro, com Original, Bilinear e Nítido. Ele alterna o envio de parâmetros dos shaders, o caminho de geometria, o cálculo das sombras e o modo de envio de vértices. O segundo caminho usa SSE2. A checagem das sombras registra uma comparação bem-sucedida e falha se houver divergência.

Para reproduzir uma medição em uma pasta nova, gere os estados com [prepare_mobs.py](../tools/prepare_mobs.py) ou [prepare_boss.py](../tools/prepare_boss.py). A preparação usa registros locais, com cartões de teste isolados. Cada arquivo de estado depende da versão exata do executável. O exemplo pressupõe que as CPUs lógicas 0 e 2 estejam disponíveis.

```powershell
$exe = '.\PC\Crash Twinsanity.exe'
$dir = Join-Path 'analysis' ('medicao-' + (Get-Date -Format yyyyMMdd-HHmmss))
python -B tools/prepare_mobs.py --exe $exe --out "$dir/mobs"
python -B tools/bench_beach.py --exe $exe --save "$dir/mobs/chase/start.ps2st" --padlog "$dir/mobs/chase/stage.padlog" --out "$dir/chase" --stop 96000 --env TE_CUTSCENE_STARTS=1 --cpus 0 2 --capture
python -B tools/combat_timing.py "$dir/chase" chase
```

## RC17 · Posição do Crash e captura a 60 FPS

O [teste do tronco](../tools/test_camera_log.py) repetiu os mesmos comandos em 4:3 com o gráfico Original. O [teste de referência](../tools/test_camera_rig.py) desligou a correção da câmera tanto no executável da RC15 como no da RC17. A [verificação da RC17](../tools/verify_rc17.py) compara cada ciclo com as duas referências e exige que todos os trajetos coincidam. O teste rejeita comandos diferentes, trechos incompletos e alterações nos registros do personagem.

| Trajeto | Ciclos conferidos | Maior diferença de posição na RC16 | Maior diferença na RC17 |
|---|---:|---:|---:|
| [Passagem principal](../analysis/rc17/tronco/report.json) | 791 | 0 | 0 |
| [Canto direito](../analysis/rc17/tronco/b3/report.json) | 786 | 0,1676 | 0 |
| [Outra aproximação](../analysis/rc17/tronco/b4/report.json) | 536 | 0 | 0 |
| [Folhagem](../analysis/rc17/tronco/b5/report.json) | 637 | 0 | 0 |
| [Outra margem](../analysis/rc17/tronco/b6/report.json) | 588 | 0 | 0 |

Os 3.338 ciclos coincidem em posição, velocidade, direção, contato com o solo, estado e relógio. As coordenadas do registro têm três casas decimais. Em relação à RC15 **com** o ajuste antigo ligado, ainda existe uma diferença máxima de 0,04818 no canto direito em 59 ciclos. A [própria RC15](../analysis/rc17/classic/b3/report.json) apresentou esse desvio contra a câmera original a partir do ciclo 7652. A auditoria mantém a comparação histórica em `vs_rc15_remaster`.

A [auditoria do pacote](../analysis/rc17/verification.json) também inclui saltos, escola, fenda, mola, engrenagem, órbita, abelhas, inversão, Totem Hokum, filtros e [desempenho com captura](desempenho.md). Esta rodada usa trechos selecionados da campanha.

## RC16 · Câmera junto aos troncos e desempenho em 4:3

O [teste da praia](../tools/test_camera_log.py) usa resolução interna 1×, proporção 4:3, filtro original e texturas 1×. Primeiro, o jogador passa pelo tronco e para por 187 ciclos, depois gira a câmera nos dois sentidos por 431 ciclos. A [comparação visual](../analysis/rc16/final/tronco/prancha.jpg) mostra a mesma cena na RC15 e na RC16.

| Medida com os analógicos em repouso | RC15 | RC16 |
|---|---:|---:|
| Maior desvio horizontal da posição da lente em relação à câmera da fase | 140,83° | 0,00° |
| Distância mínima entre a lente e o alvo | 4,34 | 8,98 |
| Inclinação máxima para baixo | 44,77° | 29,11° |
| Ciclos com reposicionamento de quina | 182 | 0 |

O [relatório](../analysis/rc16/final/tronco/report.json) separa a avaliação da câmera da igualdade exata da simulação. A câmera passou nos cinco percursos. No principal, com o analógico direito em uso, o desvio horizontal máximo da lente caiu de 140,13° para 0,12°. O teste de [visibilidade na margem](../analysis/rc16/final/tronco/b5/prancha.jpg) verifica se as folhas encobrem o personagem.

**Diferença de simulação.** Quatro percursos mantiveram os registros do personagem idênticos. No [canto direito do tronco](../analysis/rc16/final/tronco/b3/report.json) o personagem permaneceu encostado com velocidade horizontal zero. A posição divergiu por 327 ciclos a partir do 7384, com diferença máxima de 0,1676 unidade. Direção, velocidade, contato com o chão e estado do jogo coincidiram. As duas versões registraram o deslocamento em instantes diferentes. A distância usada para atualizar objetos visíveis e a sequência aleatória da cena mudaram antes dessa divergência. A causa exata do deslocamento continua em aberto. O teste estrito de igualdade de toda a trajetória registra a divergência.

A [auditoria da instalação](../analysis/rc16/final/verification.json) verifica o pacote e registra essa diferença em `identical_replay`. Também cobre os quatro testes da escola, a mola, a fenda, a engrenagem de *Ice Climb*, as abelhas com e sem inversão, *Totem Hokum* e o treino. A campanha inteira não foi repetida. Consulte as [medições com codificação simultânea](desempenho.md).

## RC15 · Zoom na engrenagem de Ice Climb

O [teste da engrenagem](../tools/test_camera_gear.py) abre o terceiro ponto de controle do capítulo 8, sobe as plataformas e solta os analógicos sobre a primeira roda. A comparação cobre 691 quadros, do ciclo 3110 ao 3800. A RC14 e a RC15 receberam os mesmos comandos e produziram os mesmos registros de posição, velocidade, direção e estado do personagem.

| Medida na engrenagem | RC14 | RC15 |
|---|---:|---:|
| Distância mínima da câmera ao alvo, em unidades do jogo | 2,13 | 7,71 |
| Maior deslocamento da lente em um quadro | 6,01 | 0,11 |
| Maior deslocamento vertical da lente em um quadro | 2,56 | 0,02 |
| Maior variação estimada do tamanho do personagem em um quadro | 67,21% | 2,10% |

O tamanho aparente é uma estimativa pela escala de projeção dividida pela distância ao alvo. A [comparação visual](../analysis/rc15/gear/after/prancha.jpg) mostra a aproximação e o recuo nos ciclos 3699 a 3702. Consulte também as [medidas das duas versões](../analysis/rc15/gear/after/report.json).

Em um [segundo percurso](../analysis/rc15/gear/manual/report.json), o analógico direito girou a vista em 66,72° antes do retorno. Durante dois pulos, Crash subiu cerca de 2,29 unidades e a câmera manteve a altura na precisão do registro. A variação estimada de tamanho ficou em até 1,28% por quadro.

A [verificação da instalação](../analysis/rc15/verification.json) inclui a fenda, a mola, os pulos na praia, a órbita, as abelhas com e sem inversão e *Totem Hokum*. A campanha inteira não foi repetida. Para reproduzir o teste principal com o executável instalado, use uma pasta de saída nova e mantenha o registro local `analysis/campaign-start/new-game.padlog`.

```powershell
python -B tools/test_camera_gear.py --out analysis/rc15/repeticao --against analysis/rc15/gear/before --require-smooth
```

## RC14 · Câmera, reflexos e tempo por quadro

A [verificação do pacote instalado](../analysis/rc14/verification.json) usa testes dos trechos relatados, com perfis e cartões separados. As configurações e o cartão da campanha foram conferidos antes e depois da instalação. A passagem da tela inicial até a praia gerou um estado de treino compatível com o executável. A campanha inteira não foi repetida nesta revisão.

- A [fenda do cais](../analysis/rc14/rotas/try4-cam/fenda.jpg) e os [saltos na praia](../analysis/rc14/saltos/final/saltos.jpg) receberam os mesmos comandos nas duas versões. Veja as [medidas da câmera](camera.md). A perseguição das abelhas preservou a distância da câmera dirigida, inclusive com inversão dos dois eixos. Os quatro percursos da escola passaram nos testes de entrada e saída das quinas.
- Em [Iceberg Lab](../analysis/rc14/gelo/comparacao-final.jpg), uma cópia do piso usada para preencher bordas recortadas podia ficar na frente do reflexo atual. A correção recua apenas a profundidade dessa cópia. Em 45 quadros intermediários, a proporção média da faixa abaixo dos pés que ficou mais de 15 níveis de brilho abaixo de ambos os quadros vizinhos caiu de [44,22%](../analysis/rc14/gelo/old/report.json) para [0,081%](../analysis/rc14/gelo/final/report.json). A medição cobre uma faixa do chão e mantém o efeito de reflexo.
- O [teste de geometria](../analysis/rc14/stream/report.json) obteve os mesmos hashes em 16 momentos por filtro, com Nítido e Bilinear, ao ligar e desligar as otimizações de envio. As [medições de desempenho](desempenho.md) separam o custo de renderização, a cadência de jogo e a apresentação na tela.

Para repetir as verificações dos registros locais, execute `python -B tools/verify_release.py`. Para gravar novas amostras, use pastas de saída novas. O parâmetro `--against` indica uma referência gravada previamente com a RC13.

```powershell
$jogo = 'PC/Crash Twinsanity.exe'
python -B tools/test_rc14_routes.py --exe $jogo --out analysis/rc14/reteste/rotas --against analysis/rc14/rotas/rc13
python -B tools/test_camera_jump.py --exe $jogo --out analysis/rc14/reteste/saltos --against analysis/rc14/saltos/rc13
python -B tools/test_ice_reflections.py --exe $jogo --out analysis/rc14/reteste/gelo
python -B tools/test_pc_stream.py --exe $jogo --save analysis/rc14/campanha-en/at2668.ps2st --out analysis/rc14/reteste/stream
```

## RC13 · Totem Hokum, câmera e opções de vídeo

A [comparação interativa](../analysis/rc13/comparacao.html) reúne as capturas de jogo, o logo, a pausa e três pares de filtros. O vídeo é uma reprodução determinística de 13,4 segundos em 1920 × 1080 a 15 quadros por segundo, sem áudio. As imagens de filtros vieram da compilação de desenvolvimento. Câmera, título e pausa usam o executável empacotado. O foco desta revisão são os trechos relatados pelo jogador.

- **Parede e árvores**. O [percurso de Totem](../tools/test_camera_totem.py) usa uma cópia isolada da partida no ponto de retorno. A distância entre a câmera e o alvo ficou abaixo de cinco unidades em 10 das 381 amostras da parede. Eram 369 na RC12. Nos 801 instantes comparados, a posição do jogador permaneceu idêntica. A vegetação baixa ainda pode esconder os pés.
- **Interpolação**. O [teste em 180 Hz simulados](../tools/test_totem_interpolation.py) compara quatro imagens intermediárias com a matriz anterior e a corrigida. Nenhum comando de desenho foi descartado. O erro de projeção medido caiu a zero. O critério estrito de zero pixels azuis falhou em um quadro da grama. Ficaram 15 pixels em uma única linha, sem bloco de 2 × 2. A [auditoria](../tools/verify_rc13.py) registra esse resultado separadamente e distingue a linha residual de buracos na cena. [Ver a comparação](../analysis/rc13/entrega/totem/interpolacao/comparacao.jpg).
- **Controle**. As verificações da praia incluem os dois eixos independentes, a precisão com o analógico perto do centro e o curso completo. Na escola, o [ensaio de saída](../tools/test_camera_exit.py) compara quatro percursos em três modos. Nas 8.496 amostras das duas modalidades com a nova câmera, o maior desvio entre a imagem e os eixos de caminhada foi de 79°. A maior mudança de direção entre dois quadros medidos foi de 5,425°. A perseguição das abelhas conservou a distância prevista pela fase nas 379 amostras de cada teste, com e sem inversão. A câmera voltou ao centro nos dois casos.
- **Opções de vídeo**. O [teste pelo menu](../tools/test_video_settings.py) passa por seis limites de textura e cinco filtros, grava 16× e Nítido e reabre o perfil. Na pausa, cinco mudanças rápidas resultaram na atualização da última seleção nos 255 recursos de Totem e nos 312 da praia. [Ver o menu de Totem](../analysis/rc13/entrega/video/totem/pause/4080.png).
- **Interface**. A comparação usa o mesmo executável com o tratamento de contornos desligado e ligado. A medida de irregularidade de borda caiu cerca de 24% no logo e de 21% a 27% na ilustração de Totem. Em três capturas a linha escura no aro da fruta passou de 14 amostras a zero. O conteúdo das fontes foi preservado.

## RC12 · Escolha de fase, ampliação e frequência da tela

A [verificação instalada](../analysis/rc12/verification.json) confere o pacote americano, o cartão, o atalho de treino, os registros de testes e os ícones da janela. A campanha integral já tinha sido percorrida. Esta rodada usou trechos selecionados e cartões de teste. A comparação de arquivos reflete o momento da instalação. Jogar, mudar as opções ou gravar depois pode alterar o resultado.

| Ensaio | Resultado observado |
|---|---|
| [Catálogo](checkpoints.md) | 151 posições em 95 salas. As cargas isoladas da RC11 verificaram as 151 posições. A RC12 passou em 41 rotas pelo menu, incluindo os 31 destinos jogáveis. |
| [Gravação](../analysis/rc12/mods/report.json) | A prática e o cancelamento preservaram o cartão. A confirmação manual modificou apenas o índice e o espaço escolhido. A carga convencional voltou à posição da segunda caixa de Treta no Totem. |
| [Final](../analysis/rc12/vitoria/report.json) | A história passou de 23 a 24 pela luta. O cartão registrou a conclusão. Os créditos terminaram e o jogador voltou ao laboratório com controle de movimento. |
| [Texturas](texturas.md) | 131 páginas a 16×, 514 a 8× e 879 a 2×. A arte de Totem passou de 512 × 512 na RC11 para 2.048 × 2.048 na RC12. |
| [Vídeos](fmv-remaster.md) | 88 amostras dos 22 vídeos. Três reproduções de abertura, com áudio e legendas comparados no mesmo percurso. |
| [Câmera](../analysis/rc12/orbit/report.json) | Movimento horizontal e vertical na praia, respostas finas, curso completo e estabilidade em repouso. |
| [Monitor e desempenho](desempenho.md) | O jogo detectou a tela de 180 Hz. A simulação manteve cerca de 60 ciclos por segundo. O Windows recusou o pedido de foco. As quatro medições completas têm restrição de foco e não comprovam 180 FPS sustentados. |

A auditoria separa o funcionamento da detecção de tela do resultado dos testes de desempenho em primeiro plano. A seção `monitor_samples` mantém os valores de `focused`, `target_reached` e `benchmark_passed` de cada ensaio. Os dados da instalação, os vídeos, os cartões e a galeria ficam no computador.

## RC11 · Travessia, controles, interface e vídeos

As [43 verificações da instalação](../analysis/rc11/verification.json) passaram. Os ensaios usaram trechos curtos e gravações locais. A campanha completa já tinha sido percorrida e ficou fora desta rodada. O teste de cartão carregou uma cópia da partida anterior. Os arquivos de configuração e do cartão em `PC\userdata` coincidiram com o [backup feito após a partida](../analysis/rc11/preservado/userdata-before.json). Gravar outra partida ou mudar as configurações altera essa comparação.

| Ensaio | Resultado |
|---|---|
| [Câmera nas abelhas](../analysis/rc11/Detalhes%20RC11.html) | No ciclo 5347, a distância caiu de 20,57 para 2,11 na RC10. A RC11 manteve os 20,57. A distância acompanhou a fase em todas as 379 amostras de cada perfil. O analógico deslocou a visão nos dois sentidos e ela voltou ao centro. |
| [Cantos](../analysis/rc11/movimento/report.json) e [saídas](../analysis/rc11/saida/report.json) | O giro de entrada diminuiu de 281,91° para 87,12° no batente e de 198,10° para 87,55° no corredor. Houve quatro trajetos de saída, cada um em três configurações. Na saída lateral do batente ainda existe uma [curva de 218,48°](camera.md#resultado-da-rc11) em cerca de 2,32 s. |
| [Câmera livre](../analysis/rc11/orbita/final/report.json) e [controles](../analysis/rc11/axes/report.json) | Órbita na praia em tempo real, inversão independente, velocidade de cada eixo, gravação pelo menu, remapeamento no teclado e no controle e mudança de eixo pela pausa. A validação usa comandos gravados e simulados. O teste exclusivo de teclado isola o controle físico para evitar comandos simultâneos. |
| [Interface](../analysis/rc11/interface/final/report.json) e [pausa](../analysis/rc11/teste-ui/report.json) | 63 páginas verificadas, incluindo a fonte em português. Nos três pares de imagens da pausa em Totem Hokum mudaram o título, os ícones e a fonte. Os comandos, as 4.009 amostras de simulação, os registros de câmera e as 909 assinaturas de áudio coincidiram entre os dois testes. |
| [Vídeos](../analysis/rc11/video/report.json) e [reprodução](../analysis/rc11/filmes/report.json) | Quatro quadros de cada um dos 22 vídeos. Teste de reprodução no pacote com três resoluções de origem, seis entradas de legenda, áudio e retorno ao jogo. |
| [Modelos](../analysis/rc11/modelos/pacote/report.json), [texturas](../analysis/rc11/materiais/report.json) e [galeria](../analysis/rc11/Comparar%20RC11.html) | 120 poses e 241 direções de luz no ensaio da malha. A verificação de materiais contou 34 páginas de personagens e acessórios. Os testes visuais compararam 50 pares de capturas com a RC10. |

Execute `python -B tools/verify_release.py` na raiz do projeto para conferir os relatórios e as imagens novamente. Para omitir a releitura das imagens, use `--installation-only`.

## RC10 · Personagens, câmera e controles

Confira o [registro da instalação da RC10](../analysis/rc10/verification.json). A verificação relê os relatórios e compara as capturas com a RC09. A opção `--installation-only` ignora a releitura das imagens. Cartões e preferências são comparados aos arquivos guardados antes da instalação. O uso normal do jogo pode mudar o resultado posterior de `userdata`.

| Ensaio | Resultado |
|---|---|
| [Modelos de personagens](../analysis/rc10/modelos/final/report.json) | O teste conferiu 417 junções faciais, 80 posições nos olhos de Crash e 88 nos olhos de Cortex em 120 poses. |
| [Texturas](../analysis/rc10/materiais/report.json) | 26 páginas de personagem tratadas em 4× e uma com recorte em 2×. O modo de comparação recupera as 1.453 assinaturas da RC09. |
| [Praia](../analysis/rc10/cenas/praia/report.json), [primeiro chefe](../analysis/rc10/cenas/chefe/report.json), [outras áreas](../analysis/rc10/cenas/locais/report.json) e [passagens](../analysis/rc10/cenas/portas/report.json) | 47 dos 50 pares mudaram. O menu e dois quadros de transição permaneceram iguais. Os registros de movimento, estado e áudio coincidiram entre as versões. |
| [Câmera](../analysis/rc10/camera/final/report.json) | Sobre 902 leituras por trajeto, os picos de elevação ficaram em 44,83° no corredor e 44,81° no batente. Nenhum dos 3.758 registros de movimento divergiu. Em uma quina, a direção de visão pode se afastar da direção de controle. |
| [Menu](../analysis/rc10/menu/report.json), [pausa](../analysis/rc10/pausa/report.json) e [teclado](../analysis/rc10/vivo/report.json) | Atribuição de ações no menu, troca de botões ocupados, persistência entre aberturas, retorno isolado ao padrão da câmera, mudança do eixo Y ao pausar e verificação de teclas durante a partida. |
| [Câmera livre](../analysis/rc10/freecam/report.json) e [sensibilidade](../analysis/rc10/axes/report.json) | Controle padrão, direto, invertido e cada eixo invertido separadamente. As medições na praia conferiram a velocidade em 50%, 100% e 150%. |
| [Controles virtuais](../analysis/rc10/controles/report.json) | Foram 613 amostras em dez perfis SDL. A aplicação dos comandos do teclado foi conferida no jogo com entradas programadas. |

Os ensaios utilizaram percursos curtos e cartões separados. A campanha completa continua documentada na RC06b. O registro `campaign_checked` é falso. Esta revisão não mediu FPS no monitor, latência de um controle físico nem todas as combinações de cenário e personagem.

## RC09 · Personagens, iluminação e câmera

O [relatório da instalação](../analysis/rc09/verification.json) registra 21 verificações aprovadas. Com a RC09 instalada, rode `python -B tools/verify_release.py --release rc09`. Use `--installation-only` para pular a releitura das imagens. O item `userdata` compara os arquivos com a cópia feita antes da troca de versão. Jogar ou mudar uma opção pode alterar esse resultado.

A RC09 reutilizou os comandos e as imagens guardadas da RC08. O teste de abertura parou na praia em inglês e na chegada ao primeiro chefe em português. Para os demais cenários, os testes partiram do seletor de fases. A [campanha integral da RC06b](#histórico-da-rc06b) continua como registro histórico. O campo `campaign_checked` é falso nesta versão.

| Ensaio | Resultado |
|---|---|
| [Geometria](../analysis/rc09/modelos/final/report.json) | Em 120 poses, as 20 arestas das pálpebras de Crash mantiveram os 80 pontos de encontro dos dois materiais na mesma posição. Na piscada de perfil do quadro 18.890, ainda aparece uma pequena parte da íris. |
| [Luz](../analysis/rc09/luz/report.json) e [materiais](../analysis/rc09/materiais/report.json) | 14.443 verificações da luz de cenário e personagem. O inventário de 1.453 recursos identificou 571 de cenário e quatro dos personagens, incluindo duas íris. |
| [Praia](../analysis/rc09/cenas/praia/report.json), [primeiro chefe](../analysis/rc09/cenas/chefe/report.json), [seis áreas](../analysis/rc09/cenas/locais/report.json) e [duas passagens da escola](../analysis/rc09/cenas/portas/report.json) | A RC09 mudou 49 dos 50 pares em 4×. O menu permaneceu idêntico. Os comandos, o movimento, os estados e as assinaturas de áudio do motor coincidiram. |
| [Cantos apertados](../analysis/rc09/camera/final/report.json) | Em 902 amostras por passagem, a elevação passou de 70° em 29 amostras no corredor e 16 no batente. Com a correção anterior eram 98 e 54. Os 1.879 registros de movimento coincidiram em cada trecho. O maior passo da direção no batente foi de 6,13°. |
| [Órbita manual](../analysis/rc09/orbita/final/report.json) | Comandos gravados na praia, com o relógio normal do jogo. O giro horizontal no limite continuou em 49,66° em 20 ciclos. Na [primeira execução](../analysis/rc09/orbita/paralelo/report.json) houve dois campos extras com outros testes em paralelo. A repetição isolada passou nos mesmos critérios. |
| [Cartão](../analysis/rc09/cartao-anterior/report.json) e [instalação](../analysis/rc09/verification.json) | O jogo leu uma cópia de teste de um cartão antigo. Os cartões e os perfis existentes conservaram os hashes. A instalação atualizou o executável e o estado de treino da praia. |

O [comparador de imagens](../analysis/rc09/Comparar%20RC09.html) apresenta dez recortes. O teste de interface conferiu as duas imagens de cada cena, a divisória em quatro posições, o avanço e a barra de espaço. O [comparador da câmera](../analysis/rc09/movimento/C%C3%A2mera%20em%20movimento.html) mantém a arte da RC09 nos dois lados. O [teste de reprodução](../analysis/rc09/teste-pagina/report.json) conferiu 48 pares sincronizados em cada passagem. Os ensaios usaram cartões isolados e saídas de diagnóstico sem controle físico, medição de FPS no monitor ou avaliação auditiva.

## RC08 · Testes direcionados

O [relatório da instalação](../analysis/rc08f/verification.json) registra 18 verificações aprovadas. Com a RC08 instalada, rode `python -B tools/verify_release.py --release rc08f` na raiz do projeto. Ele lê o executável instalado e os registros dos testes, sem jogar novamente. A opção `--installation-only` pula a releitura das capturas. Depois de jogar, alterações legítimas nos arquivos do cartão ou nos perfis podem fazer o item `userdata` divergir da cópia feita imediatamente antes da troca de versão.

Os testes usaram a imagem americana embutida no executável e cartões separados. Os percursos gravados param na praia ou na entrada da primeira luta. O seletor de fases dá acesso a seis áreas e duas passagens específicas. A [campanha integral da RC06b](#histórico-da-rc06b) permanece como registro histórico. O campo `campaign_checked` é falso na RC08.

| Ensaio | Resultado da RC08 |
|---|---|
| [Texturas](../analysis/rc08f/materiais/report.json) | 1.453 recursos únicos. 549 de cenário com ampliação 4× no perfil HD, 22 de cenário em 2× com máscara, quatro de personagens e 878 com o tratamento anterior. |
| [Malhas](../analysis/rc08f/modelos/report.json) | Três modos da subdivisão, 54 comparações de luz e 420 quadros sintéticos de interpolação. |
| [Praia](../analysis/rc08f/arte-fixa/praia/report.json) e [chefe](../analysis/rc08f/arte-fixa/chefe/report.json) | 18 pares de imagens. O menu permaneceu idêntico. Os outros 17 quadros mudaram. Coincidiram os registros de movimento, estado e áudio do motor entre as versões da arte. O teste de áudio compara assinaturas digitais. |
| [Seis trechos](../analysis/rc08f/locais/final/report.json) | 24 pares com o mesmo movimento e os mesmos comandos nos pacotes RC07 e RC08. Os testes cobrem escola, sala de aula, laboratório, telhados com Nina, arena de Cortex e ilha. |
| [Obstáculos](../analysis/rc08f/camera/report.json) | Oito pares de imagens e 1.879 registros iguais de movimento por percurso. A maior mudança de elevação entre amostras consecutivas passou de 94,49° para 2,93° no corredor e de 5,57° para 2,50° na porta. A vista ainda pode ficar quase vertical em uma quina. |
| [Órbita manual](../analysis/rc08f/orbita/final/report.json) | Com o eixo horizontal no limite por 20 ciclos, a rotação passou de 39,66° para 49,66°. No ensaio vertical, o pico de altura após soltar passou de 7 para 27 quadros. Entradas gravadas, relógio normal de jogo, sem controle físico. |
| [Cartão anterior](../analysis/rc08f/cartao-anterior/report.json) | O executável carregou uma cópia de um cartão de teste de versão anterior. A instalação preservou os cartões e configurações existentes e substituiu o estado de treino da praia pelo da nova versão. |

Uma prévia da câmera tentava corrigir a lente antes de ela estar posicionada durante a abertura. Isso adiantava em cinco ciclos o fim do tutorial pulado. Com a correção, as três variantes terminaram a transição no ciclo 3.177 e os 3.013 registros de movimento da praia coincidiram. A comparação da câmera com a mesma arte manteve as oito imagens idênticas. Os [testes da câmera](camera.md) explicam a diferença entre os ajustes disponíveis em replays e em uma partida normal.

O [comparador](../analysis/rc08f/Comparar%20RC08.html) apresenta dez recortes dos 50 pares. A conferência de interface abriu as dez cenas no navegador, verificou as dimensões e testou quatro posições da divisória em cada cena. Os ensaios do jogo rodaram sem janela visível. Não houve medição de FPS no monitor nesta rodada.

## RC07 e Remaster HD

Consulte a [revisão artística](revisao-artistica.md) para ver as comparações, a cobertura das fases e os limites do ensaio. A RC07 usa a campanha já gravada como referência. O levantamento de imagem e áudio usa pacotes de desenvolvimento, enquanto a verificação da versão instalada mede as cenas alteradas diretamente no executável de entrega.

Com a RC07 instalada, o comando correspondente é `python -B tools/verify_release.py --release rc07f`. A opção `--installation-only` deixa de fora o levantamento independente. A chave `art_review_checked` identifica a conferência desse levantamento. A chave `campaign_checked` continua falsa para a RC07 porque a campanha integral da versão instalada foi validada anteriormente na RC06b.

### Resultados da RC07

As [24 verificações da instalação](../analysis/rc07f/installation.json) e os quatro critérios da revisão de arte passaram. O [resultado consolidado](../analysis/rc07f/verification.json) distingue os dois executáveis pelos seus hashes. O pacote instalado e a cópia usada nas comparações curtas têm o mesmo SHA-256. O levantamento longo foi feito numa compilação de desenvolvimento com os comandos gravados anteriormente.

| Ensaio | Resultado |
|---|---|
| Imagem da RC07 | Foram comparados 45 momentos em oito trechos, em três configurações. Preservamos os movimentos e a câmera. A [projeção do navio](../analysis/rc07f/parede.json) passou na comparação com a sombra ligada e desligada. |
| Arte da campanha | O [índice](../analysis/rc07/arte43/review/index.json) reúne as 839 imagens previstas. Há amostras de 139 visitas e 71 cenas, além dos créditos e da volta ao laboratório. |
| Apresentação com som | A reprodução automática em segundo plano chegou ao ciclo 552.424. As 951 capturas incluem oito pontos de cada um dos 14 filmes da rota. Os 17.062 quadros foram apresentados na ordem prevista. A [mixagem estéreo](../analysis/rc07/filmes/mix.json) cobre o título e todas as visitas. O áudio dos filmes coincidiu com os 27.297.600 pares de amostras do disco. |
| Cenas opcionais | A gravação avançava cinco cenas do motor. Nos [ensaios separados](../analysis/rc07/filmes/cenas.json), as cinco terminaram e devolveram o controle. O treino próximo ao primeiro chefe recuperou a fala que já estava preparada ao salvar. |
| Comandos | Dez perfis virtuais passaram em 613 amostras. A [conferência](controles.md) inclui diagonais, gatilhos, analógicos e reconexão. Faltam medições em aparelhos físicos. |

**Diferença de tempo na saída de um filme.** A [comparação estrita](../analysis/rc07/filmes/final.json) registrou `complete=true` e `strict_match=false`. Nos ciclos 412.657 a 412.661, durante a saída de `H03_F`, o campo `frame_time` valeu zero. A gravação sem os filmes tinha 450. O relógio do mundo ficou parado no mesmo ponto nas duas versões. No ciclo 412.662, os dois registros voltaram a 750. Posição, câmera, vidas e trajetória coincidiram nas 517.021 amostras. Todos os tempos fora dos filmes também coincidiram. O verificador estrito dos filmes retorna código 1 por essa diferença. A conferência de arte registra a ressalva e avalia separadamente o movimento e a apresentação.

O teste com filmes gravou o áudio do jogo diretamente em 48 kHz e renderizou a imagem em uma superfície fora da tela. O teste preserva a sequência de eventos, mas não mede o atraso de um alto-falante nem a taxa de quadros do perfil HD numa partida normal.

## Histórico da RC06b

O pacote de Windows x64 tem SHA-256 `77b88dd4cc5b47fbc63362a6956f9dde1795f3f05af5aa00f72870c055f0cbb6`. O executável da pasta PC e a cópia de teste com o disco embutido têm o mesmo hash. O jogo instalado usa um único executável. Os ensaios de gravação usaram cartões separados dos arquivos do jogador.

### Resultado das campanhas

A RC06b passou nos **38 critérios da versão**, incluindo os 28 critérios da instalação. Em dois processos, um com textos em inglês e outro com textos em português, o jogo completou os 23 capítulos sem mortes, reinícios ou restaurações. Cada gravação passou nos 20 critérios da campanha. Os créditos começaram no ciclo 503.617. O controle voltou no laboratório no ciclo 517.775, com 29 vidas. O último ciclo foi 518.300.

As 159.601 entradas de controle coincidiram. Para cada idioma, o verificador leu os registros do jogador desde o ciclo 1.280 e confirmou 517.021 amostras consecutivas, sem repetição nem lacuna. Os 518 blocos de movimento, os marcos e a ordem das áreas coincidiram. Cada partida registrou 123 caminhos de área distintos e 138 mudanças de área.

Usamos comandos gravados, o disco embutido e dois cartões de teste vazios. A execução acelerada desliga a saída 3D e de áudio e pula os filmes pré-renderizados. Os ensaios em tempo real com som e imagem cobrem trechos selecionados. A prova de campanha cobre a rota que chega aos créditos. Colecionáveis, caminhos alternativos, configurações de hardware e todas as combinações de comandos ficam fora dessa garantia.

Os [resultados da auditoria](../analysis/rc06b/verification.json) acompanham as campanhas em [português](../analysis/rc06b/campanha-pt/report.json) e [inglês](../analysis/rc06b/campanha-en/report.json). As configurações e os cartões do jogador conservaram seus hashes. O estado de treino da praia foi gerado novamente para a versão instalada.

### Ensaios específicos

- **Abertura e legendas.** A [suíte da abertura](legendas.md) confirmou o encerramento dos filmes, a retirada do texto e a retomada da música em 12 avanços consecutivos. Oito imagens em 1080p com e sem texto permitiram medir a região das legendas. Ao assistir e ao pular, o teste confirmou o aviso de salvamento e devolveu o controle na praia.
- **Gravação e leitura.** O teste chegou ao laboratório de gelo, gravou no cartão e abriu o jogo em outro processo, sem carregar estado rápido. As duas línguas retornaram ao laboratório com 15 vidas e a mesma assinatura de `Bank0.bin`. A [verificação visual do cartão](pt-br.md#telas-de-salvamento) compara três origens de save, mede os títulos antes e depois da seleção e confere as cinco imagens de leitura.
- **Movimento e câmera.** Nas [três variantes de renderização](arte.md), as 2.551 amostras de personagem e câmera coincidiram. O teste do analógico cobre o centro, pequenas inclinações, diagonais e o curso completo. As posições vêm de comandos gravados.
- **High Seas.** As dez execuções passaram nos [17 critérios](high-seas.md), com entrada normal, variações do trecho que bloqueava o progresso, morte e retorno após gravar no cartão.
- **Arena final.** O [ensaio de desempenho](desempenho.md) separa o combate da sequência que inclui o filme. Foram testadas a entrada da arena, a morte e as retomadas específicas do capítulo 23. As 16 amostras do combate e as 40 do trecho com a cena coincidiram com a referência determinística. A partida de teste manteve cinco vidas.
- **Retomadas e áudio.** As [47 execuções de retomada](retomadas.md) e as [verificações de áudio virtual](audio-remaster.md) documentam compilações de integração. As campanhas determinísticas preservam a trajetória anterior e desativam por padrão a mudança de câmera da morsa e os novos pontos das caldeiras. Esses dois ajustes foram testados separadamente com as regras da partida normal.

## Referência histórica da RC05

As duas partidas contínuas passaram pelos 23 capítulos e voltaram ao laboratório depois dos créditos. Uma usou os textos em inglês e a outra em português, ambas com o banco de voz em inglês. O seletor também foi testado pelo menu nos dois sentidos, com fechamento e reabertura para conferir a preferência gravada.

| Medida | EN | PT-BR |
|---|---:|---:|
| Critérios atendidos na campanha | 19 de 19 | 20 de 20 |
| Entradas gravadas | 159.601 | 159.601 |
| Amostras do jogador | 517.021 | 517.021 |
| Caminhos de área distintos | 123 | 123 |
| Transições observadas | 138 | 138 |
| Vidas no fim da partida | 29 | 29 |
| Mortes, reinícios e restaurações de estado | 0 | 0 |

O teste em português acrescenta uma verificação de idioma. Os comandos, os 518 blocos de movimento, as mudanças de área e os marcos coincidiram. Em ambas as partidas, Novo Jogo começou no ciclo 2.397, os créditos em 503.617 e o retorno ao laboratório em 517.775. As gravações terminaram no ciclo 518.300. A reprodução usou cartões vazios separados, comandos gravados e o mesmo arquivo de jogo da instalação, verificado por SHA-256.

A campanha foi acelerada com a saída 3D, os vídeos pré-renderizados e a saída de áudio desativados. Os [ensaios em tempo real](desempenho.md) usaram o jogo visível e som ativo em trechos selecionados. Cada uma das 517.021 amostras de movimento também coincidiu com a rota de referência da RC04. A gravação não cobre todos os colecionáveis, espaços de salvamento, finais de cena nem combinações de comandos.

A câmera livre, os ícones de janela e as capturas de menu e praia foram conferidos separadamente. Os testes de tela e proporção passaram em 18 verificações de geometria, 29 de execução e 22 de resultado esperado. Os cartões e as configurações anteriores do jogador mantiveram os mesmos hashes.

Os resultados locais ficam em `analysis/rc05/campanha-en/report.json`, `analysis/rc05/campanha-pt/report.json` e `analysis/rc05/verification.json`. A auditoria final confirmou os 29 critérios da versão. O pacote da RC05 tinha SHA-256 `a6489f62674b671327ed3dd21cccea2d00688ea54cc428175e7ab944312d5069`.

## Referência histórica da RC04

**A RC04 completou os 23 capítulos em uma partida contínua.** O teste partiu do título, selecionou New Game em um cartão vazio, completou a luta final, chegou aos créditos e devolveu o controle no laboratório. O contador passou de 5 para 29 vidas. O registro tem 517.021 amostras do jogador, nenhuma morte, nenhum reinício e nenhuma restauração de estado. As 19 verificações da campanha passaram.

Usei comandos de controle gravados e um cartão de teste isolado. O jogo leu o disco incorporado ao executável. A reprodução não usou comandos para liberar objetivos ou mudar de fase. Para acelerar o teste, desativei o desenho 3D, a saída de áudio e a reprodução de vídeos pré-renderizados. Esse percurso confirma a progressão da história pela rota testada. Ele não cobre todos os colecionáveis, combinações de comandos e cenas, nem serve para medir FPS no monitor.

### Marcos da partida contínua da RC04

| Evento | Ciclo da simulação |
|---|---:|
| Seleção de New Game | 2.397 |
| Entrada na região de gelo | 115.381 |
| High Seas | 189.404 |
| Boiler Room Doom | 243.740 |
| Telhados com Nina | 347.009 |
| Travessia do Psicotrão para a dimensão alternativa | 393.565 |
| Início de Rockslide Rumble | 400.890 |
| Entrada em Ant Agony | 437.613 |
| Sala do tesouro | 487.989 |
| Arena do chefe final | 492.342 |
| Créditos | 503.617 |
| Retorno ao laboratório | 517.775 |
| Controle liberado | 517.777 |
| Última amostra, em pé, no chão e com 29 vidas | 518.300 |

O roteiro de referência exige 137 transições em 120 nomes curtos de área. O registro da partida contém 138 transições em 123 caminhos distintos. As duas dimensões reutilizam os nomes `psycho`, `ptexit` e `labext`. A passagem do Psicotrão da região de gelo para o da dimensão alternativa aparece como uma transição adicional no caminho completo. O verificador conferiu também essa passagem.

A prova está em `analysis/rc04/campaign/report.json`. A segunda conferência releu os eventos, comparou a sequência de comandos e os resumos de blocos da partida, conferiu os arquivos da instalação e guardou o resultado em `analysis/rc04/verification.json`. As 14 verificações passaram. Os primeiros 244.000 ciclos também coincidiram com o trecho de referência nos blocos comparados.

| Arquivo conferido | SHA-256 |
|---|---|
| `PC\Crash Twinsanity.exe` | `4865fc54842de161b5adfb92a458ea05e532894cbce3f26a4b75cd27717b5441` |
| `analysis/campaign-start/new-game.padlog` | `17cd08d19abba66d7cabb277fe2e12cb60fc6176c98097033dca0bbe31a108d5` |

### Câmera, apresentação e som na RC04

- A câmera livre acompanha o analógico nos dois eixos. Em 30 ciclos na praia, direita e esquerda giraram a visão 42,54° em cada direção. Para cima, a visão subiu 18,79°. Para baixo, desceu 20,99°. O teste usa entradas gravadas. Câmeras dirigidas pelo roteiro têm controles próprios.
- A projeção 16:9 abre o campo de visão. Os testes de cenário, interface, pausa, logo e abertura passaram em 18 verificações de geometria, 29 de execução e 22 de comportamento esperado. O jogo abre em tela cheia sem bordas, com resolução interna 2× e filtro bilinear. Os filmes mantêm a proporção original e podem mostrar barras. A captura foi feita em uma superfície de teste. Não houve inspeção do monitor físico do jogador.
- O ícone do arquivo tem oito tamanhos. Comparei as imagens e máscaras de 16 × 16 e 32 × 32 pixels que o Windows recebeu da janela oculta com as do ícone do executável. As duas coincidiram. Resultado em `analysis/rc04/icon/report.json`.
- A cena que bloqueava o controle em High Seas voltou a funcionar nas três variações de entrada. Na rota que travava, a cena iniciou no ciclo 189.359 e devolveu o controle em 190.674. O conserto mantém Cortex junto da transição de área no fim da descida.
- O ajuste de volume de Tiki Mon agora limita o ganho antes de converter para o formato inteiro. O registro até o ciclo 187.580 contém 13.535 pedidos de som e nenhuma recusa. A contagem não confirma a mixagem audível. O efeito de reverberação e a sincronização ainda precisam de revisão.
- A inicialização do tempo de repouso da mira do robô foi corrigida. O tempo de espera de 15,41 segundos ocorreu numa gravação anterior. O percurso de teste inclui esquivas e disparos até o encerramento.

As evidências ficam em `analysis/rc04/freecam`, `screen`, `visual`, `softlock` e `bench`. Os ensaios de apresentação que usam o estado da praia foram feitos com o executável instalado. Nos testes de diagnóstico e de desempenho, o programa antes de anexar o disco foi conferido byte a byte com a parte executável do pacote.

### Ensaio histórico de FPS na RC04

A irregularidade na exibição motivou a revisão do controle de apresentação na RC05. Foram medidos 840 ciclos de uma sequência curta em janela oculta no Ryzen 7 5700X3D com Radeon RX 9060 XT. O ensaio usa saída de áudio virtual, escala 2× e filtro bilinear.

| Limite | Quadros apresentados por segundo | Lógica por segundo | Tempo de atualização no percentil 99 |
|---:|---:|---:|---:|
| 60 | 59,94 | 60,01 Hz | 5,26 ms |
| 120 | 119,05 | 60,00 Hz | 8,11 ms |
| 144 | 143,06 | 60,01 Hz | 5,95 ms |

A última coluna mede a atualização da lógica. As medições com o monitor e o áudio real foram feitas na RC05 e aparecem no [relatório de desempenho](desempenho.md). A posição final diferiu em aproximadamente 0,12 unidade entre os ensaios de 60 e 120 FPS. O teste curto não explica a causa dessa diferença. Acima de 60 FPS há interpolação. O desempenho de máquinas mais modestas continua em aberto.

## Histórico dos testes anteriores às correções

Os primeiros testes atravessaram os 23 capítulos em cinco sessões que se sobrepõem. A sequência cobriu 137 transições em 120 áreas. Esses resultados descrevem a versão de desenvolvimento. Alguns problemas relatados nas seções abaixo já foram corrigidos no pacote atual, conforme registrado acima.

O executável usado nas sessões anteriores foi `PC\TwinsanityRust.exe`, SHA-256 `cd2a2adee14d6306fcf3e18998671bb3c21606eec2521d00a4bb3cbd1e4695ab`. Essa versão lia a ISO americana local. Os testes a seguir reproduzem comandos do controle em pastas isoladas. Preservam os saves do jogador.

| Percurso | Resultado comprovado | Limite da prova |
|---|---|---|
| New Game → Uka Uka → Slip Slide → High Seas | 190.801 ciclos sem mortes nem reinícios. Passou por Tiki Mon, pela viagem de barco e pelas engrenagens de Ice Climb. Venceu Uka Uka e passou pelo Psicotrão e completou Slip Slide. A cena de Dingodile terminou no ciclo 190.679. | O teste começou com cartão vazio e usou os padrões do motor. A direção na descida ainda precisa ser conferida com a configuração instalada. |
| High Seas → laboratório → Academia → Boiler Room Doom | Os percursos `chship5` e `chship6` continuaram a partida até o ciclo 244.110, sem mortes nem reinícios. N. Gin, a fuga da morsa, N. Brio e N. Tropy, o Psicotrão e a viagem de dirigível foram concluídos. | Uma nova execução desde o título confirmou as 242.831 amostras de jogador, sem restaurações intermediárias. O ensaio pulou os filmes e desligou o áudio. |
| Caldeiras → Dingodile → Academia | A reprodução desde a entrada das caldeiras até a arena de Dingodile teve 43.135 amostras idênticas, sem perder vidas, até 287.245. Nos trechos seguintes, a cena de vitória começou em 298.068. O controle foi devolvido a caminho do elevador em 298.634. A partida chegou à biblioteca em 308.908 e ao controle de Cortex em 317.207. | Testes por trechos da mesma partida. A partida contínua da RC04 passou pelo mesmo trecho. |
| Classroom Chaos → Rooftop Rampage | Na mesma partida desde New Game, o controle passou para Nina. A rota alcançou o quinto setor dos telhados em 361.164. | O teste da campanha usa gravações de comandos e estados intermediários. |
| Salvar e carregar em Iceberg Lab | O menu confirmou a gravação. Uma nova sessão carregou o slot e devolveu o controle no checkpoint. A leitura preservou os bytes do cartão. | O teste de gravação usou uma cópia isolada da partida no ciclo 115.800. O slot indicou 16%, três cristais e 14 vidas em reserva. |
| Doc Amok → Totem Hokum → fazendeiro | 11 áreas. Os 35.634 registros comparáveis coincidiram, incluindo 15 ações com Cortex e o evento de conclusão de Whack-a-Worm. | Começa por Load Game em cartão de teste. |
| Região do gelo | Uma gravação liga a luta de Uka Uka à descida completa de Slip Slide e ao início de High Seas. Outra cobriu N. Gin, a fuga, N. Brio e N. Tropy até a volta ao laboratório. Um terceiro percurso passou pelo dirigível e pela Academia até as caldeiras. | Usam entradas preparadas para cada trecho. |
| High Seas → laboratório → dirigível | Do ciclo 3.200 ao 54.500, sem morte nem reinício. O retorno ao Psicotrão e o encontro com Coco liberaram a plataforma de embarque. Foram registrados dois acertos no combate aéreo. | O estado inicial foi criado em High Seas. A continuação do combate está em outra gravação. |
| Boiler Room Doom | 43.151 amostras coincidiram de Load Game até a entrada do setor de Dingodile. Inclui 14 válvulas, quatro interruptores de Cortex e as duas passagens pela máquina de retirar a cápsula. | O ensaio de 43.151 amostras termina antes da luta. |
| Boiler Room Doom → Dingodile → elevador | 54.794 amostras coincidiram. Crash pegou o cristal, venceu os quatro ciclos da luta e chegou ao checkpoint de saída com cinco vidas. | A rota parte do começo do capítulo 15. Inclui o ensaio das 43.151 amostras. |
| Caldeiras → Classroom Chaos | A gravação `boiler-classroom` prolongou os dois testes anteriores até a segunda sala de aula. Foram 57.549 amostras coincidentes, sem perder vidas, incluindo a volta pelo elevador, o pátio e o detonador das caixas Nitro. | O jogador precisa aguardar o elevador cobrir o ácido. O período observado foi de aproximadamente seis segundos. |
| Dingodile → Classroom Chaos → Madame Amberly | 97.080 ciclos, os cinco setores de telhados com Nina, a perseguição do ônibus e a vitória sobre Madame Amberly com 11 vidas restantes. | Começou em cartão do capítulo 15, na luta de Dingodile. |
| Dingodile → início de Rockslide Rumble | O percurso anterior foi estendido para 113.930 ciclos, 39 caminhos de setor, 12 vidas no fim. Inclui a volta de dirigível, o Psicotrão e o encontro com Evil Crash. | O teste termina no começo da descida. |
| Rockslide Rumble → ilha | A gravação `rock-island` atravessou cinco setores da descida, o túnel de saída e a entrada da ilha. As 17.144 amostras coincidiram. O contador passou de cinco a sete vidas, sem mortes. | O percurso começa por Load Game no capítulo 20 e inclui o trecho de `rock-slide`. |
| Rockslide Rumble → casa de Evil Crash → início da perseguição | A gravação `rock-doc` inclui o trecho anterior, a cena da casa e o caminho até a entrada de `altdoc`. As 21.791 amostras coincidiram sem perda de vidas. | A perseguição em si é testada a partir do capítulo 21. |
| Início de Rockslide → perseguição de Evil Crash → Ant Agony | As 34.642 amostras de posição, morte, sala e estado coincidiram. A dupla completou as cinco áreas de descida, a ilha e os três trechos de perseguição até a entrada da fortaleza. | A gravação começou no estado salvo em Rockslide durante o teste de Dingodile, no ciclo 113.809. |
| Perseguição de Evil Crash → Ant Agony | A gravação `chase-core` atravessou os três setores da perseguição, pegou o cristal, abriu o portão e entrou em `corea`. As 19.468 amostras coincidiram sem reinício e com cinco vidas. Inclui as 14.398 amostras de `evil-crash` e as 9.798 de `doc-pistons`. | O cartão de teste começa no capítulo 21. A entrada na fortaleza não comprova a travessia completa de Ant Agony. |
| Ant Agony → sala do tesouro → arena final | O replay `ant-agony` passou pelos quatro setores principais, obteve o cristal no ciclo 43.524, encaixou as duas esferas, atravessou o tesouro e chegou à arena no ciclo 54.502. O teste termina em 55.000 sem mortes. | Começou pelo cartão do capítulo 22. O percurso ampliado até os créditos está na linha seguinte. |
| Ant Agony → créditos → laboratório | A gravação contínua do capítulo 22 chegou ao laboratório no ciclo 78.723 e acabou em 79.220, sem mortes. No chefe final, Nina destruiu seis geradores, Cortex acertou 128 impactos e o robô deu 31 tiros. | Começou em cartão de teste e pulou os vídeos pré-renderizados. |
| Fim da história | As três partes da luta final foram concluídas. A sequência de encerramento chegou aos créditos e à retomada no laboratório. | Começou em cartão do capítulo 23. O progresso desde o início foi conferido depois na RC04. |

O verificador em `tools/campaign_order.py` confere a sequência de salas no registro de cada processo e a identidade da área nas duas pontas de cada junção. As junções são entrada das caldeiras, arena de Dingodile, início de Rockslide e entrada de Ant Agony. Nenhuma das cinco execuções selecionadas perdeu vidas ou usou comandos para liberar objetivos. As junções não comprovam que todos os objetos e estados da história sejam os mesmos nos dois lados. A lista fica em `analysis/campaign-start/segments.json`.

As sequências sobrepostas não devem ser somadas para estimar um percentual. A cobertura das 8.692 funções identificadas no ELF americano é uma medida de tradução estática. O módulo jogável tem uma base de código própria, derivada da versão europeia. Comparar o comportamento com o disco americano continua sendo uma etapa separada.

### Perda de controle na entrada de High Seas na versão anterior

Duas tentativas partiram do mesmo ponto de Slip Slide, com 17 vidas. Na primeira, a cena de Dingodile começou no ciclo 189.359. O jogo continuava em cena no ciclo 195.000, **94,02 segundos** depois. A pausa respondia. Na segunda, o analógico foi para a esquerda no fim da descida e o comando para a frente começou três ciclos antes. A cena começou em 189.432 e devolveu o controle em 190.679, após **20,78 segundos**.

Quando a cena não terminou, Cortex recebeu o comando 715 na área anterior e o comando 6261 não apareceu no registro. Na tentativa bem-sucedida, os dois comandos ocorreram em High Seas. No trecho com falha, o jogo para de atualizar o roteiro de Cortex quando ele fica duas áreas atrás. A solicitação para iniciar a ação 6261 se perde e o diretor da cena continua esperando a resposta. O diagnóstico está em `analysis/campaign-start/softlock/diagnose.md`. A correção na RC04 trata a passagem de Cortex pelo portal. Falta comparar essa situação com o PS2.

Uma terceira variante chamada `one-tick` mantém todos os comandos da tentativa com falha, exceto o analógico esquerdo totalmente à esquerda no ciclo 187.758. A cena começou em 189.352 e terminou em 190.600, após 20,80 s. Esse teste isola uma diferença de um ciclo, sem exigir que um jogador acerte esse instante para progredir. As três rotas foram repetidas com sucesso na RC04.

Comparei as duas compilações desde o título, sem carregar estados intermediários. Na rota que travou, os **193.721 registros** até o ciclo 195.000 coincidiram entre C++ e Rust. Na rota que terminou a cena, coincidiram todos os **189.522 registros** até o ciclo 190.801. A comparação em `tools/check_highseas.py` inclui posição, câmera, sala e estado. A coincidência indica que a falha não é exclusiva do módulo Rust. Os dois executáveis usam o mesmo motor de PC.

As três sequências de controle estão em `analysis/campaign-start/softlock`. O script `repro.py` usa um cartão de teste. A opção `--case all` executa as três variantes. A opção `--cold` reproduz a partida desde o título. O campo `playing` indica se o jogo devolveu o controle.

### Câmera na praia antes da correção

Com Crash parado, mantive cada posição do analógico direito por 30 ciclos e comparei o vetor de visão com o de repouso. Na versão anterior às melhorias, a direita girou a visão 42,54° para a esquerda e a esquerda girou 42,54° para a direita. Empurrar para cima fez a visão descer 20,99°. Empurrar para baixo fez subir 18,79°. Os cinco testes estão em `analysis/campaign-start/camera/before/report.json`. O sinal dos eixos brutos do controle estava correto. A inversão acontece no cálculo da câmera que segue o personagem. O comportamento na perseguição é um caso separado.

### Direção na perseguição da morsa

Logo após a cena de N. Gin, a câmera apontou em direções separadas por **171,9°** dependendo da entrada. Fiz quatro ensaios com a mesma sequência de 1.143 comandos, variando a origem da partida e a configuração da descida. Nos dois ensaios vindos do capítulo, mover o analógico esquerdo para baixo acelerou Crash no sentido da fuga. Nos dois vindos da campanha, esse comando o levou para a morsa. A opção da descida não mudou o resultado em nenhum dos estados.

A partida continuou sem morte ao mudar o sentido do movimento. Ainda falta isolar a causa da diferença de enquadramento. Esse caso é separado da inversão da câmera livre no analógico direito. O roteiro e os registros ficam em `analysis/campaign-start/walrus`.

### Checkpoint nas plataformas de Boiler Room Doom

A gravação de controle `boiler-retry` foi reproduzida sem carregar estados intermediários. O salto de saída da segunda plataforma giratória terminou em queda. É uma tentativa de referência para medir a repetição. O teste isolado não demonstra um defeito de colisão.

| Ciclo | Acontecimento |
|---:|---|
| 12.875 | A caixa de checkpoint em `boiler_x` foi ativada. |
| 13.966 | Primeiro registro de morte após o salto. |
| 14.061 | O contador baixou de cinco para quatro. |
| 14.097 | O jogo iniciou a reposição da dupla. |
| 14.100 | O jogo voltou ao estado de controle no mesmo setor, junto à caixa de checkpoint. |

A 60 ciclos por segundo, foram 18,18 s do checkpoint à queda e 2,23 s da queda ao retorno ao estado jogável. São tempos da simulação. A execução automatizada não mede a espera real de uma pessoa nem quanto ela demora para refazer o salto. No replay `boiler-bridge`, o salto terminou na plataforma e a dupla alcançou a próxima caixa sem perder vidas. Os dois resultados se repetiram em sessões independentes.

O verificador observa o estado de morte, o contador de vidas, os reinícios e eventos de falha de Crash e Cortex. Em uma tentativa nos canos, a queda de Cortex provocou um reinício enquanto o indicador de morte de Crash permaneceu zerado. Por isso uma partida com zero mortes registradas só passa quando as demais verificações também forem atendidas.

### Checkpoint das quatro válvulas em Boiler Room Doom

O replay `boiler-valve-retry` repetiu as 26.801 amostras da rota até o retorno do controle. Depois de abrir o checkpoint em `boiler_4` no ciclo 21.168, Crash acionou as quatro válvulas e caiu no caminho de volta, antes de liberar Cortex. O jogo registrou a morte em 27.857, descontou uma vida em 27.952 e retomou o controle em 27.991. Na recarga, os três segmentos de tubo voltaram ao estado inicial e Cortex reapareceu fora da tubulação.

A tentativa durou **1 min 51,48 s** entre o checkpoint e a queda, incluindo esperas do roteiro. A retomada em si levou 2,23 s. A principal questão para o remaster é quanto do quebra-cabeça precisa ser refeito. Testar uma retomada após a quarta válvula, mantendo os tubos alinhados e Cortex na posição correta. Conferir se é possível concluir a sala, morrer de novo e prosseguir sem reativar as quatro válvulas nem duplicar recompensas.

### Ponte depois das oito válvulas

Na quinta sala, a tentativa `boiler-late-retry` ativou o checkpoint no ciclo 31.022 e o interruptor de Cortex em 43.509. A ponte começou a se mover em 43.510. Crash caiu e o jogo registrou a morte em 43.563, descontou uma vida em 43.658 e devolveu o controle na entrada em 43.697. Os dois segmentos retos voltaram ao estado inicial. Foram **3 min 29,02 s** entre a caixa e a queda, com as esperas incluídas, e 2,23 s até o retorno. A reprodução coincidiu com as 42.511 amostras do percurso.

Na tentativa `boiler-rooms`, Crash se afastou da borda enquanto a ponte se movia e atravessou com Cortex até o setor da luta. Para a revisão dos checkpoints, testar uma retomada em piso firme após a saída de Cortex da cápsula, antes de arremessá-lo. Revisar o contato da ponte em movimento com o personagem. Os registros ainda não permitem atribuir a queda a um erro de colisão.

### Retomada na descida de Rockslide Rumble

Nos testes `rock-nitro` e `rock-turn`, a dupla atingiu uma caixa de Nitro no ciclo 8.791. O controle voltou em 8.995. Com o analógico em repouso, o jogo registrou outras colisões em 9.151, 9.511 e 9.871. Após cada retorno ao controle foram **156 ciclos, ou 2,60 s**, até a colisão seguinte. A última tentativa termina antes da reposição da dupla. Não se deve contar quatro vidas perdidas no registro de três descontos.

A segunda gravação desviou o analógico esquerdo no ciclo 9.073 e voltou ao centro em 9.147. Com o mesmo cartão e a mesma trajetória inicial, a dupla passou do obstáculo e chegou ao ciclo 9.290. A reprodução confirmou 8.464 amostras na primeira tentativa e 7.864 na segunda, sem divergência. O teste mostra uma rota de saída. Para avaliar se a retomada é justa, medir em vídeo quando as caixas se tornam visíveis e quanto tempo resta para escolher uma direção.

### Áudio da versão de referência

Foram executados oito testes com saída virtual SDL. Repetir um trecho parado produziu os mesmos dados de áudio. No teste de salto e no de giro, as amostras começaram a diferir do repouso dois ciclos após cada comando. A cena do laboratório, o encerramento, os dois filmes de teste e os créditos produziram áudio. Isso mede o sinal do mixer e da saída virtual. Ainda é preciso ouvir as cenas e comparar os efeitos com o jogo original.

Na partida que foi do título às caldeiras, o motor registrou 670 pedidos de reverberação sem aplicar o efeito. O mixer recusou o som 603 três vezes no ataque de Tiki Mon, nos ciclos 105.055, 107.575 e 110.082. O roteiro pede volume 2,5. Depois da multiplicação por 16.383 o valor inteiro 40.957, lido com sinal em 16 bits, se torna −24.579. A análise do motor mostra a causa da recusa. Ainda falta comparar a reprodução com o console. No teste com ritmo real, o ajuste da fila descartou 4.992 amostras estéreo. Falta verificar se isso é audível na saída física. Dados em `analysis/campaign-start/audio/proof/report.json` e `analysis/campaign-start/journey22/stderr.log`.

### Mira no chefe final antes da correção

Em uma partida que chegou à fortaleza pela perseguição, os primeiros disparos do Mecha atingiram o chão. O estado salvo antes da luta mostrou um temporizador de mira de 15,41 segundos. Após esquivar e esperar o realinhamento, a partida terminou com os créditos em 81.878 e a volta ao laboratório em 96.038. O registro de `dec-to-credits` contém 88 disparos. A outra tentativa iniciada direto no capítulo 22 teve 31. A duração e a posição inicial são relevantes para reproduzir o problema.

### Desempenho da versão de referência

Teste curto na praia com renderização OpenGL em janela oculta, Ryzen 7 5700X3D e Radeon RX 9060 XT. A interpolação foi habilitada na cópia da configuração do teste. A configuração do jogador foi preservada. O áudio usou uma saída de teste.

| Limite de exibição | FPS medidos | Lógica do jogo | Tempo de atualização no percentil 99 |
|---:|---:|---:|---:|
| 60 | 59,93 | 60,00 Hz | 5,72 ms |
| 120 | 119,94 | 60,00 Hz | 5,33 ms |
| 144 | 143,70 | 60,01 Hz | 6,72 ms |
| 240 | 236,52 | 60,01 Hz | 7,33 ms |

As 840 amostras do percurso e quatro impressões digitais de quadros coincidiram em todos os limites. O motor indicou cerca de 3,3 ms de latência de apresentação a 60 FPS e 24 a 25 ms nos modos acima de 60. Falta medir o atraso do controle até a imagem em tela cheia. Antes de escolher o padrão, repetir o ensaio em hardware modesto, com cenas mais pesadas e áudio real. A taxa de atualização lógica e o tempo de apresentação são medidas diferentes.

## Como conferir no projeto

Na raiz do projeto, estes comandos conferem o pacote, os índices da edição americana, a gravação da campanha, os cinco percursos históricos e as vinte rotas complementares. O verificador da versão instalada confere a arte, a câmera e os registros dos trechos curtos sem executar o jogo. Os dois últimos comandos conferem registros históricos.

```powershell
python -B tools/audit_pc.py
python -B tools/us_coverage.py
python -B tools/verify_release.py
python -B tools/campaign_order.py
python -B tools/ice_replays.py
```

Para repetir a campanha com o executável instalado, escolha um diretório de saída novo. Essa execução ignora os controles físicos e usa um cartão vazio em uma pasta de teste. O argumento `--embedded` seleciona os dados do jogo no executável. A partida normal usa os ajustes do jogador. A execução determinística usa ajustes de referência, pula os filmes pré-renderizados e desliga a saída de áudio e o desenho 3D.

```powershell
python -B tools/campaign_proof.py --embedded --exe "PC/Crash Twinsanity.exe" --padlog analysis/campaign-start/new-game.padlog --stop-at 518300 --finish return --text-language english --out analysis/repeticao-01
python -B tools/verify_release.py --release rc06b --campaign analysis/repeticao-01
python -B tools/campaign_proof.py --embedded --exe "PC/Crash Twinsanity.exe" --padlog analysis/campaign-start/new-game.padlog --stop-at 518300 --finish return --text-language portuguese --out analysis/repeticao-pt-01
```

O verificador com `--campaign` compara o teste em inglês fornecido com a campanha em português registrada em `analysis/rc06b/campanha-pt`. Para uma nova comparação, confira os blocos de movimento, as transições e os marcos nos dois relatórios criados pelo comando de campanha.

Para repetir o teste de ícones em uma pasta nova, execute `python -B tools/test_window_icons.py --out analysis/icones-01`. O teste abre uma janela oculta, lê os ícones da janela do próprio jogo e encerra a partida automaticamente.

### Arquivos de regressão

O [inventário da RC06b](../analysis/rc06b/intermediarios.jsonl) registra 913 arquivos intermediários movidos para uma pasta externa de backup, incluindo o executável da RC06. Os 19,18 GB permanecem no mesmo disco. Cinco cópias de teste redundantes, que somavam 6,79 GB, foram removidas após comparar os hashes com os exemplares preservados. A cópia da instalação da RC05 fica na pasta externa de backup, em `RC05\PC`. Para recuperar uma captura bruta antiga, consulte os campos `Origem` e `Destino` do inventário.

Os replays por capítulo usam versões específicas do jogo. Para repetir esses testes antigos, o executável anterior está no backup local da versão anterior, em `PC\TwinsanityRust.exe`. Os arquivos `analysis/historico-testes.zip` e `analysis/regressao-legado.zip` conservam comandos, relatórios e dados de comparação. Os arquivos compactados guardam os caminhos relativos à pasta `analysis`. Eles não são necessários para jogar. Para examinar uma tentativa, extraia apenas os dados dela em uma pasta separada. Para comparar o trecho de High Seas com a RC03, restaure os logs correspondentes de `regressao-legado.zip` nos caminhos originais, sem sobrescrever arquivos novos.

Nas versões anteriores, a maioria dos estados temporários, as cópias de cartões de teste, os mapas de colisão descartáveis e as imagens intermediárias foram removidos. As instruções históricas que esperavam as pastas de tentativas originais podem exigir a recriação da tentativa. Os comandos acima usam as provas mantidas nesta versão.

Para orientar os percursos, foram consultados o [guia no SuperCheats](https://www.supercheats.com/playstation2/walkthroughs/crashtwinsanity-walkthrough02.txt) e a [discussão de estratégias no GameFAQs](https://gamefaqs.gamespot.com/ps2/920120-crash-twinsanity/answers/150907-what-is-the-best-strategy-for-nsanity-island). As medições acima vêm de execuções locais.

