# Câmera de jogo no PC

Na câmera livre, o analógico direito usa a inversão e a precisão escolhidas nas opções. A sensibilidade de cada eixo vai de 25% a 200%, em passos de 25%. Com a sensibilidade padrão de 100% e o analógico no limite, o ajuste de órbita aumenta a velocidade pedida de 120 para 150 graus por segundo na horizontal e de 60 para 72 na vertical. Perto do centro, a resposta muda pouco. Os limites de cada área continuam valendo. Ao soltar o analógico em movimento, a câmera espera 0,46 segundo desde o último comando para voltar a acompanhar a direção da caminhada. Os botões de ombro interrompem essa espera.

O ajuste de órbita se aplica ao personagem a pé, durante o jogo e fora das câmeras com direção imposta. Ele não altera a leitura do analógico para animação, mira ou deslocamento.

## Posição do personagem na RC17

Na RC16, a distância entre a lente e os objetos alterava a frequência de atualização de algumas animações. Até um objeto que saía de cena com o novo enquadramento podia deixar de receber atualizações. Perto do tronco, a mudança afetava a caixa de colisão do personagem em repouso e deslocava o Crash.

Quando o enquadramento muda, o jogo percorre primeiro as células visíveis para a câmera original, inclusive as salas ligadas por portais. Essa passagem registra só a distância e a visibilidade usadas pela simulação. A lente corrigida decide o que aparece na tela, preservando esses registros. Modelos e sombras são desenhados uma vez. Quando o enquadramento é o original, o jogo faz uma única passagem.

No [canto direito do tronco](../analysis/rc17/tronco/b3/prancha.jpg), as linhas “Antes” mostram a câmera original sem correção e as linhas “Atual” mostram a da RC17. A posição do Crash coincide nas duas, inclusive quando o enquadramento original o corta. Consulte a [comparação das cinco rotas](validacao.md).

## Primeiro tronco da praia na RC16

Uma sonda horizontal tocava o tronco mesmo quando a câmera tinha espaço para enxergar por cima. O sistema de quinas reagia a esse contato e começava a procurar uma saída pelo outro lado do personagem. Com os dois analógicos em repouso, a lente podia dar mais de um quarto de volta sozinha.

A câmera livre agora testa o centro e as bordas da lente antes de mudar de lado. Se o jogo já encurtou a distância, o ajuste tenta afastar a câmera preservando a direção do jogador. Na entrada de uma tomada com alvo definido pela fase, a câmera mantém a antecipação que permite passar por uma porta baixa. O giro horizontal do analógico continua com a sensibilidade escolhida no menu e a suavização vertical permanece ativa até o jogador pedir uma mudança de inclinação.

Na margem ao lado do tronco, duas plantas decorativas sem colisão podiam tapar o personagem quando a câmera recuava. O desenho omite cada uma enquanto ela cruza a linha de visão e dá uma pequena margem para que as folhas não pisquem na borda. As plantas continuam no cenário.

## Engrenagem de Ice Climb na RC15

Na primeira engrenagem, a fase indica um alvo para a câmera e permite girar a vista. O jogo já posiciona a lente e pede para dispensar a verificação da linha de visão. A RC14 repetia essa verificação durante o desenho. Quando o objeto móvel cruzava a linha entre a lente e o personagem, o remaster encurtava a distância. Assim que sobravam menos de 2,48 unidades, ele descartava a correção e a lente voltava à posição anterior em um quadro.

A RC15 respeita o sinal `skipsViewCheck` quando há um gatilho ativo e o alvo usa o ponto de câmera da fase. Nessas tomadas, o jogo continua resolvendo as colisões da lente e o remaster suaviza o enquadramento dos pulos. A correção de paredes continua ativa na câmera livre comum. A regra é a mesma em todas as fases e independe de o personagem estar no ar ou sobre a engrenagem.

## Saltos e quinas na RC14

Na praia, a câmera se inclinava de repente na saída do salto e voltava com força na aterrissagem. Ela já acompanhava a altura do chão, mas o ajuste de enquadramento também tentava centralizar Crash a cada quadro. Na RC14, Crash tem espaço para subir e descer na tela. A correção vertical considera a inclinação da lente no quadro anterior e atua separadamente da correção horizontal. Assim, um salto em linha reta não aciona a correção lateral.

Ao passar por uma quina, a câmera limita a mudança de inclinação entre o acompanhamento normal e a vista lateral. O controle manual de inclinação continua respondendo diretamente. A câmera só usa uma posição intermediária se o trajeto até ela estiver livre e se o centro e as bordas da lente tiverem visão do personagem. Quando uma parede obriga a lente a se aproximar, o campo de visão se abre e depois retorna aos poucos. Uma caixa entre a lente e o jogador ainda pode ocupar parte da tela durante o salto.

Os testes reproduziram um salto simples e dois duplos na praia, a caixa de mola e a fenda sob as plataformas de grama no cais. As duas versões receberam os mesmos comandos. O registro da posição e dos movimentos do personagem foi idêntico.

| Medida por ciclo do jogo a 60 Hz | RC13 | RC14 |
|---|---:|---:|
| Maior variação de inclinação da lente na fenda | 14,43° | 1,72° |
| Maior deslocamento da lente na fenda, em unidades do jogo | 1,17 | 0,39 |
| Maior variação de inclinação no centro da imagem nos saltos da praia | ≈ 3,74° | 1,37° |
| Amplitude vertical do centro da imagem nos saltos da praia | ≈ 25,81° | 16,09° |

A medição da fenda usa a direção da lente. A dos saltos inclui o deslocamento do centro de projeção, que pode mudar mesmo com a lente parada. O registro da RC14 inclui esse deslocamento em `[camera.framing]`. O valor da RC13 foi estimado pelas coordenadas arredondadas do registro antigo e pela regra de projeção daquela versão. A comparação cobre os trechos testados, sem estabelecer um limite para todas as fases.

[Comparar a caixa de mola e a fenda](../analysis/rc14/routes/prancha.jpg) · [Comparar os saltos](../analysis/rc14/saltos/final/saltos.jpg)

Em *Totem Hokum*, os 801 registros de movimento coincidiram com os da RC13. A distância física ficou abaixo de cinco unidades em dez dos 381 quadros junto à parede, como na versão anterior. O novo ajuste de campo de visão deixa mais espaço em volta do personagem nessas aproximações. Na câmera dirigida das abelhas, os testes com controle normal e invertido preservaram a distância da fase nos 379 quadros de cada passagem.

Na escola, os quatro percursos pelo corredor e pelo batente mantiveram o rumo da câmera a até 79° da direção usada pelos controles. [Comparar os enquadramentos](../analysis/rc14/camera-dev/school-check.jpg) · [Ver as medições por percurso](../analysis/rc14/camera-dev/school/report.json)

## Perspectiva dirigida

Na perseguição das abelhas em *Abra caminho pro Cortex!* (*Doc Amok*), a câmera mantém a posição e a distância previstas pela fase. Durante a corrida, o analógico direito permite olhar um pouco para os lados, para cima e para baixo. Ao soltá-lo, a imagem volta ao centro. A inversão, a precisão e a sensibilidade das opções também valem aqui. O alcance é menor que na exploração para preservar a visão do caminho. Cenas de transição e enquadramentos que precisam mostrar vários personagens ficam fora desse ajuste.

## Cantos, portas e paredes

Na RC13, ao se aproximar da parede em *Totem Hokum*, a câmera verifica se pode deslizar pela lateral e conservar a distância maior que a fase pediu. Durante a correção, mantém a faixa de distância escolhida ao entrar no canto. Assim, cruzar o limite de outra sala no meio de uma porta estreita não faz a lente subir de repente. Quando o espaço diminui demais, o campo de visão aumenta para manter o corpo do personagem em quadro.

Duas árvores da travessia não têm colisão de câmera. Cada uma deixa de ser desenhada enquanto intercepta a linha entre o jogador e a lente. Há uma pequena margem antes de reaparecer para evitar alternância no limite das folhas. A grama alta ainda pode cobrir os pés.

O corte de objetos fora de quadro e a interpolação usam a projeção efetivamente desenhada. Antes, ao restaurar a câmera da simulação entre desenhos, os quadros intermediários podiam usar a perspectiva errada, abrindo faixas azuis em movimento. [Veja o percurso e compare as versões](../analysis/rc13/comparacao.html).

A câmera de acompanhamento testa o espaço entre o personagem e a lente no centro e em quatro pontos ao redor. Um obstáculo no centro ou em dois pontos laterais aproxima a imagem. A distância volta aos poucos quando o caminho se abre. A verificação usa a colisão do cenário e de objetos como portões. Ela ignora caixas, inimigos e o parceiro do jogador.

Quando a câmera se eleva perto de uma parede, o port começa a procurar espaço lateral antes de ficar diretamente sobre o personagem. Ela mede as distâncias em 16 direções ao redor do alvo e usa o deslocamento recente do personagem para estimar a posição seguinte. A primeira parede ou porta fechada limita o alcance da previsão. Na escolha do lado, a câmera leva em conta tanto a posição atual quanto a prevista.

A velocidade da curva varia aos poucos para evitar trocas bruscas de lado. Se a curva suavizada atingir o batente de uma porta, a câmera testa uma curva mais direta dentro do limite de giro. Em cada posição intermediária, o port verifica novamente o centro da lente, quatro pontos ao redor e o caminho desde a última posição corrigida. A vista lateral procura uma elevação de aproximadamente 45° e nivela o horizonte. A lente pode deslizar para o lado além do ângulo exibido. Uma compensação na projeção aproxima o personagem do centro da tela. Quando o caminho se abre, o enquadramento volta à câmera de acompanhamento.

Na RC11, o giro automático ao entrar no canto usa como referência o rumo de aproximação. Quando o jogador gira a câmera livre pelo analógico direito, a referência acompanha esse comando. A correção limita o desvio da imagem em relação aos eixos de caminhada a 79°. Essa medida usa a orientação óptica, que pode diferir da linha entre o jogador e a posição física da lente.

Quando a câmera original se aproxima da vertical, seu eixo frontal projetado no chão pode até inverter de sentido de um quadro para o outro. Nesse trecho, se a visão lateral estiver ativa e os eixos começarem a divergir, o port escolhe uma referência estável para caminhar. Ela usa o rumo de entrada e um pequeno deslocamento para o lado livre. A escolha permanece fixa durante a curva para impedir que o giro da imagem faça o personagem andar em círculos. Na saída, os eixos voltam à orientação do jogo aos poucos. Uma passagem entre salas conectadas também converte o histórico da câmera para as coordenadas do novo ambiente.

Essa referência só afeta o comando de caminhada durante a partida normal e no teste específico de caminhada. A mira e o áudio mantêm o referencial original. Se o espaço lateral for insuficiente, a câmera ainda pode subir. A correção depende das superfícies de colisão do cenário. Uma peça decorativa sem colisão ou um personagem próximo ainda pode encobrir parte da imagem.

A busca lateral só atua em jogo com a lente de acompanhamento ativa, fora de transições entre câmeras, cenas dirigidas e veículos. Durante a entrada em uma fase, o jogo pode iniciar o controle do personagem antes de posicionar a lente. Para evitar a correção prematura, o teste exige uma distância menor que o dobro do alcance máximo da câmera livre. Depois do desenho, o port restaura também as matrizes de câmera armazenadas na sala e nas salas vizinhas desenhadas.

## Comparação

Defina a variável de ambiente `TE_CAMERA_REMASTER` antes de iniciar o jogo. Não é preciso alterar o arquivo de configuração, a gravação de comandos ou o cartão virtual.

| Execução | Sem variável | `0` | `1` |
|---|---|---|---|
| Partida normal | Correção visual e órbita | Comportamento anterior | Correção visual e órbita |
| Replay determinístico | Comportamento anterior | Comportamento anterior | Só correção visual |
| Speedrun | Comportamento anterior | Comportamento anterior | Comportamento anterior |

Com a correção visual ativa, `TE_CAMERA_CORNERS=0` recupera o comportamento da RC08 e `TE_CAMERA_CORNERS=9` recupera a busca lateral da RC09, com limite de 70° para o giro em relação à câmera de jogo. Use `TE_CAMERA_CORNERS=10` para recuperar a posição centralizada da RC10. Omita a variável ou use `1` para testar o padrão atual.

A variável `TE_CAMERA_TRACE=1` ativa o registro de diagnóstico. Em `[camera.host]`, os valores 8, 16, 32, 64 e 128 indicam correção visual, órbita, diagnóstico, cantos da RC08 e cantos da RC09, respectivamente. As opções de inversão e precisão ocupam os três bits inferiores. Os bits de 8 a 11 e de 12 a 15 representam a sensibilidade horizontal e vertical. Zero indica o padrão de 100%. O registro `[camera.rig]` identifica a câmera e o estado. O registro `[camera.gate]` informa quando o alvo não atende às condições. O registro `[camera.draw]` mostra a posição de referência, a posição usada no desenho e a projeção horizontal das duas direções frontais. O bit 65536 seleciona os cantos da RC10. As linhas `[camera.side]`, `[camera.basis]` e `[camera.walk]` indicam a lateral, a referência calculada para caminhar e os eixos usados ao ler o comando. O registro `[camera.link]` traz a transformação entre salas. O campo `cam` do registro `[probe]` continua descrevendo a câmera da simulação.

## Como verificar

Para repetir a comparação da praia e do cais, execute os comandos abaixo na raiz do projeto com as pastas de referência da RC13 disponíveis. Para criar novas referências, execute antes os mesmos testes com o executável da RC13, uma pasta de saída própria e sem `--against`.

```powershell
$jogo = "PC/Crash Twinsanity.exe"
python -B tools/test_camera_jump.py --exe $jogo --out analysis/rc14/verificacao/saltos --against analysis/rc14/saltos/rc13
python -B tools/test_rc14_routes.py --exe $jogo --out analysis/rc14/verificacao/cais --only fenda mola --against analysis/rc14/rotas/rc13
```

Com as ferramentas de compilação do projeto instaladas e os cabeçalhos da plataforma já gerados, execute o comando em PowerShell na raiz do projeto. Use uma pasta de saída nova.

```powershell
python -B tools/test_camera_remaster.py --out analysis/rc12/camera/verificacao
```

O teste compila em uma pasta temporária os arquivos da câmera e do desenho da cena para WASM. Também compila a matemática da câmera e as regras reais do host para testar a órbita, a inversão, o retorno gradual da distância e da inclinação, o espaço perto de paredes, o rumo em 360 direções e a preservação do enquadramento em 1.000 posições fora do eixo. Nos cantos, ele verifica se a lente cabe dos dois lados, o horizonte continua nivelado e a projeção mantém o personagem no quadro em 4:3 com campo vertical de 45°. Um teste de aproximação a um canto com duas paredes confirma a centralização do alvo e o retorno gradual da câmera ao sair. As combinações incluem as oito sensibilidades por eixo e as opções de retorno à RC08, à RC09 e à RC10. O teste também simula uma passagem pela vertical e verifica as proporções da projeção lateral. Esse teste roda sem carregar o disco e sem abrir a janela do jogo.

Para os dois testes de integração, aponte `$jogo` para um executável do port com os dados do jogo incorporados. Use pastas de saída novas.

```powershell
$jogo = "PC/Crash Twinsanity.exe"
python -B tools/test_manual_orbit.py --exe $jogo --out analysis/rc12/camera/orbita
python -B tools/test_remaster_stages.py --exe $jogo --out analysis/rc12/camera/portas --env TE_CAMERA_REMASTER=1 --env TE_CAMERA_TRACE=1 --compare-env TE_CAMERA_CORNERS=10 --only corredor batente
python -B tools/test_camera_remaster.py --captures analysis/rc12/camera/portas --out analysis/rc12/camera/medidas
```

O primeiro teste mede a órbita na praia em uma partida normal, com e sem o ajuste e com o valor padrão. O segundo repete dois percursos com Cortex na escola e usa o comportamento da RC10 como referência. Para comparar com a câmera original, troque `--compare-env TE_CAMERA_CORNERS=10` por `--compare-env TE_CAMERA_REMASTER=0` e use outra pasta de saída. Compare o enquadramento das oito capturas em `portas/prancha.jpg`.

O último comando confere os registros de movimento e gera `medidas/report.json`. A elevação é o ângulo entre a horizontal e a linha que une o personagem à câmera. O relatório mostra quantas amostras passam de 55° e de 70° de elevação e qual a maior variação entre amostras consecutivas. Também mede a mudança de direção dessa linha no espaço durante a recuperação em cantos e, separadamente, na entrada e saída da correção. O cálculo da aceleração horizontal descarta ângulos acima de 70° em módulo, onde pequenas variações nas posições arredondadas afetam muito o rumo. O cálculo usa as coordenadas de `eye`, `old` e `new` do diagnóstico, arredondadas a duas casas decimais. A análise dos eixos usa os vetores de direção registrados com cinco casas decimais e mede separadamente o rumo e a elevação óptica da imagem.

Para rever o movimento, use o mesmo executável em `camera_motion.py`. O resultado inclui `Câmera em movimento.html`, com os dois percursos sincronizados. A pasta dessa comparação também pode ser passada a `--captures`.

```powershell
python -B tools/camera_motion.py --exe $jogo --reference rc10 --out analysis/rc12/camera/movimento
python -B tools/test_camera_remaster.py --captures analysis/rc12/camera/movimento --out analysis/rc12/camera/medidas-movimento
```

Para testar a saída das duas quinas, execute a comparação de caminhada. Além dos dois perfis de desenho com trajetória fixa, ela inclui uma terceira passagem com `TE_CAMERA_VERTICAL_QA=1`. Essa última ativa a nova referência de caminhada durante o teste e pode levar o personagem por outro caminho. O relatório separa o erro em relação à câmera original do erro em relação aos eixos de caminhada. Também informa em quais quadros a estabilização esteve ativa.

```powershell
python -B tools/test_camera_exit.py --exe $jogo --out analysis/rc12/camera/saidas
```

Para rever a perseguição das abelhas, use a rota de *Doc Amok*. O primeiro comando confere a distância da câmera. A opção `--stick` mantém o analógico direito inclinado entre os quadros 5220 e 5279 e depois o solta. A opção `--inverted` repete esse teste com os dois eixos invertidos. Cada pasta contém a prancha `cena.jpg`, os registros por quadro em `camera.json` e o resultado em `report.json`. Esses testes usam um cartão de teste descartável, sem janela ou áudio.

```powershell
python -B tools/test_camera_bees.py --exe $jogo --out analysis/rc12/camera/abelhas --require-locked
python -B tools/test_camera_bees.py --exe $jogo --out analysis/rc12/camera/olhar --stick
python -B tools/test_camera_bees.py --exe $jogo --out analysis/rc12/camera/inverter --stick --inverted
```

## Resultado da RC11

O teste isolado passou em 22.059 verificações por perfil nos 20 perfis de `analysis/rc12/camera/final/report.json`. As duas saídas laterais do [pacote instalado](../analysis/rc11/saida/report.json) usaram a referência de caminhada da partida normal. Cada percurso registrou 1.062 amostras de desenho. A tabela separa o giro visível desde a entrada até o fim da pausa, o desvio da imagem em relação aos comandos efetivamente lidos e a elevação da imagem durante a correção.

| Percurso | Giro na entrada | Desvio máximo dos comandos | Elevação máxima | Maior giro entre quadros | Maior giro em 0,5 s |
|---|---:|---:|---:|---:|---:|
| Corredor | 87,549° | 77,001° | 44,766° | 2,672° | 80,156° |
| Batente | 87,116° | 79,000° | 51,394° | 5,425° | 82,808° |

Nenhuma das 306 leituras de caminhada com estabilização inverteu o sentido do comando. Os eixos originais da câmera ainda podem virar perto da vertical. O desvio máximo da imagem em relação à lateral original chegou a 178,170° no corredor e 179,433° no batente. Durante a estabilização, a caminhada usa os eixos registrados em `[camera.walk]`.

**Limitação na saída lateral do batente.** Para contornar a parede e reencontrar o rumo do jogo, a câmera ainda faz uma curva longa. Do quadro lógico 3107 ao 3246, ela percorreu 218,475° em cerca de 2,32 segundos. Somando a entrada antes da pausa, o giro chegou a 305,59°. Na saída do corredor, a curva foi de 26,154° depois de converter as coordenadas da sala vizinha. O limite de 79° se refere ao desvio em relação aos comandos em cada instante. O giro acumulado ao longo do percurso pode ser maior.

Na perseguição das abelhas, o teste anterior em `analysis/rc11/abelhas-lab/zoom` registrou uma aproximação indevida em 128 quadros. No quadro 5347, a distância caiu de 20,57 para 2,11 unidades. Na RC11, a câmera manteve 20,57 unidades nesse quadro e preservou a distância prevista em todas as 379 amostras de cada um dos três testes com [analógico em repouso](../analysis/rc11/abelhas/report.json), [movimento direto](../analysis/rc11/olhar/report.json) e [eixos invertidos](../analysis/rc11/inverter/report.json). Nos dois testes com analógico, a imagem respondeu a partir do quadro 5221, girou em sentidos opostos conforme a inversão e voltou ao centro após a soltura.

## Resultado da RC10

O teste isolado passou em 18.328 verificações por perfil nos 16 perfis. O teste no pacote com SHA-256 iniciado por `3ace688770` comparou duas passagens na escola usando `TE_CAMERA_CORNERS=9` como referência. As medidas estão em `analysis/rc10/camera/final/report.json` e os registros de cada percurso em `analysis/rc10/movimento/report.json`.

| Percurso | Elevação máxima na RC09 | Elevação máxima na RC10 | Amostras acima de 55° na RC09 | Amostras acima de 55° na RC10 |
|---|---:|---:|---:|---:|
| Corredor | 84,407° | 44,827° | 49 | 0 |
| Batente | 80,272° | 44,813° | 43 | 0 |

Nas 1.804 amostras, a maior mudança de direção entre quadros consecutivos durante a correção foi de 3,848° no corredor e 3,772° no batente. Na entrada da correção, os maiores passos foram de 3,231° e 3,154°. A elevação mudou no máximo 2,644° e 2,813° por quadro, respectivamente.

Das 96 capturas comparadas, 48 mudaram no batente e 47 no corredor. A vista lateral mostra o corpo de Cortex e mantém o horizonte nivelado. A máscara que acompanha o personagem ainda se sobrepõe a parte da cabeça perto da parede no fim do corredor. As 3.758 amostras de movimento, os comandos, a câmera da simulação, os estados e os registros de áudio coincidiram entre os dois perfis.

## Resultado da RC09

O pacote com SHA-256 iniciado por `d7c725d5` passou em 16.621 verificações por perfil nos 12 perfis isolados. Os relatórios do pacote estão em `analysis/rc09/camera/final/report.json` e `analysis/rc09/movimento/report.json`.

Nos dois percursos da escola, a comparação com a RC08 registrou 902 amostras de desenho por percurso. Os máximos abaixo são variações entre amostras consecutivas da linha entre o personagem e a lente.

| Percurso | Amostras acima de 70° na RC08 | Amostras acima de 70° na RC09 | Maior passo de direção na RC09 | Maior passo de elevação na RC09 |
|---|---:|---:|---:|---:|
| Corredor | 98 | 29 | 3,779° | 3,635° |
| Batente | 54 | 16 | 6,126° | 4,968° |

Os comandos, os registros de áudio, os estados do jogo e as 1.879 amostras de movimento por percurso coincidiram entre as versões. Não houve descarte de campos. A comparação visual reuniu 48 pares de imagens por percurso. Mudaram 32 pares no corredor e 22 no batente.

| Enquadramento de Cortex | Elevação na RC08 | Elevação na RC09 |
|---|---:|---:|
| Corredor, quadro 3240 | 85,91° | 55,50° |
| Corredor, quadro 3300 | 85,95° | 45,17° |
| Batente, quadro 3210 | 85,99° | 54,11° |

Nesses três quadros, a vista mais baixa mostra o corpo de Cortex e mais da passagem. A câmera ainda passa por uma vista quase vertical quando o espaço fecha. No quadro 3216 do corredor, por exemplo, a elevação chegou a 84,2°. O maior passo de direção no batente excedeu em 0,126° a meta de 6°. Os valores usam as posições arredondadas do diagnóstico.
