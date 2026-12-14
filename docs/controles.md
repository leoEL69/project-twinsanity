# Controles no Windows

Conecte o controle e abra **Remaster HD**. Também é possível conectar ou trocar de controle durante a partida. O port usa a SDL2 incluída no pacote e mantém teclado e mouse disponíveis. A RC06b já aceitava controles Xbox, DualShock 4, DualSense, Switch Pro e outros modelos reconhecidos pela SDL. A atualização da RC07 corrige controles USB sem perfil e permite instalar um mapeamento local.

## Configurar no jogo

Abra **Opções → Controles** no menu principal ou ao pausar. Em inglês, o caminho é **Options → Controls**. Cada perfil guarda os próprios ajustes. Ao abrir o executável diretamente, o arquivo é `PC\userdata\ps2r.ini`. No Remaster HD é `PC\userdata\remaster.ini`. As mudanças valem assim que você volta a jogar.

### Câmera

Escolha uma linha com o direcional e use esquerda ou direita para mudar o valor. Você também pode confirmar para avançar. Se preferir voltar ao início, selecione **Restaurar padrão** e confirme **Sim**. A restauração só afeta a página aberta.

| Opção | Efeito |
|---|---|
| Inverter eixo X | Com **Não**, empurre para a direita para olhar à direita. **Sim** troca os lados. |
| Inverter eixo Y | Com **Não**, empurre para cima para olhar para cima. **Sim** troca os sentidos. |
| Sensibilidade X e Y | Ajuste separadamente a velocidade horizontal e vertical, de 25% a 200%. Ambas começam em 100%. |
| Modo preciso | Reduz a resposta no centro do analógico. Começa ligado. |
| Mouse | Ajusta o movimento do mouse antes de aplicar a velocidade dos dois eixos. Começa em 100%. |

Os ajustes valem para a [câmera livre](camera.md) e para o olhar limitado nas passagens dirigidas compatíveis. Em *Abra caminho pro Cortex!*, por exemplo, use o analógico direito para deslocar a visão. Ao soltá-lo, a imagem volta ao centro. O jogo ainda controla a distância para mostrar o trajeto. As cenas de transição conservam o enquadramento original. Na retomada de um estado rápido, abrir a página de controles consulta as opções atuais do perfil.

### Botões e teclado

Em **Botões**, destaque uma ação, aperte **×** e solte. Aperte o botão que vai executar essa ação. Em **Teclado e mouse**, use **Espaço**, solte e pressione a nova tecla ou o botão do mouse. Se o novo comando já executava uma ação, as duas trocam de lugar. O jogo preserva as direções do movimento no teclado.

Você pode cancelar a captura com **Start** ou **Esc**. O pedido também expira após cerca de dez segundos. É possível trocar os quatro botões da frente, os quatro superiores e os cliques dos analógicos. No teclado, também é possível trocar as quatro direções de movimento. Estão disponíveis letras exceto Y, números, Espaço, Enter, Shift, Ctrl e os três botões principais do mouse. A tecla Y continua pausando. O direcional, Start e Select permanecem disponíveis para navegação.

Os menus continuam usando os comandos da tabela abaixo. Durante a partida, as dicas mostram os símbolos das ações originais. Por exemplo, depois de trocar pulo e giro, o símbolo de **×** na dica de pulo corresponde ao botão escolhido para pular.

![Telas do jogo](../analysis/rc10/controles-rc10.jpg)

## Botões

Os ícones na tela seguem o controle de PlayStation. Esta tabela usa os nomes do mapeamento padrão do pacote. No Switch Pro, confira a **letra** do botão, pois as posições são diferentes das do Xbox.

| No jogo | PS4 e PS5 | Xbox | Switch Pro | Teclado e mouse |
|---|---|---|---|---|
| Começar ou pausar | Options | Menu ou Start | + | Y |
| Confirmar ou saltar | × | A | A | Espaço |
| Girar | Quadrado | X | X | Shift esquerdo |
| Voltar | Triângulo | Y | Y | E |
| Ação do círculo | Círculo | B | B | Botão direito |
| Navegar | Direcional | Direcional | Direcional | Setas |
| Andar e correr | Analógico esquerdo | Analógico esquerdo | Analógico esquerdo | W, A, S, D |
| Câmera livre | Analógico direito | Analógico direito | Analógico direito | Mouse |
| L1 e R1 | L1 e R1 | LB e RB | L e R | 1 e 3 |
| L2 e R2 | L2 e R2 | LT e RT | ZL e ZR | 2 e 4 |
| L3 e R3 | Clique nos analógicos | Clique nos analógicos | Clique nos analógicos | 5 e 6 |
| Select | Share ou Create | View ou Back | − | Tab |

Para avançar em uma cena compatível, mantenha o botão de pausa pressionado por cerca de **0,75 s**. Solte antes de a barra encher para cancelar. Para pausar depois da cena, solte e aperte outra vez. Consulte [Retomadas de fase e câmera](retomadas.md).

Por padrão, o port combina os controles conectados no mesmo jogador. Cada botão pode vir de qualquer dispositivo e cada eixo usa o movimento de maior amplitude. Se outro controle estiver interferindo, desconecte-o. Um controle analógico em repouso tem uma zona morta radial de 15%. Os gatilhos analógicos funcionam como botões depois de um quarto do curso normalizado. Os gatilhos digitais também funcionam.

## Controle USB sem perfil

Se a SDL já reconhecer o dispositivo, o jogo usa o mapeamento dela. A alternativa para modelos desconhecidos consulta os eixos, botões e direcionais disponíveis. Na RC06b, um controle com quatro eixos, 12 botões e um direcional do tipo POV podia aparecer com L2 pressionado em repouso e ignorar as setas. A correção usa o POV para as direções e os botões 6 e 7 para os gatilhos nesse formato. Também evita ligar os gatilhos a eixos ausentes. Outros modelos genéricos podem ter ordens de botões diferentes.

Se o modelo precisar de um ajuste próprio, coloque um arquivo de texto **`gamecontrollerdb.txt`** ao lado do INI usado para jogar. Os atalhos de campanha usam `PC\userdata\gamecontrollerdb.txt`. Para o treino da praia, o lugar é `PC\userdata\treino\gamecontrollerdb.txt`. Feche e abra o jogo depois de alterar o arquivo. Remova ou renomeie o arquivo para voltar aos padrões.

Cada linha segue o formato de mapeamento SDL2 para Windows. O primeiro campo é o identificador de 32 dígitos hexadecimais do dispositivo. Para controles sem perfil, esse valor aparece no registro de inicialização após `input: unmapped gamepad`. Use o identificador e o mapeamento do próprio modelo. Um arquivo personalizado pode substituir um perfil conhecido. Os números de botões e eixos começam em zero. A linha abaixo exemplifica o formato de uma placa de quatro eixos e 12 botões com o direcional em POV. Substitua `GUID` e adapte as posições ao controle.

```text
GUID,Controle USB,a:b1,b:b2,x:b0,y:b3,back:b8,start:b9,leftstick:b10,rightstick:b11,leftshoulder:b4,rightshoulder:b5,lefttrigger:b6,righttrigger:b7,leftx:a0,lefty:a1,rightx:a2,righty:a3,dpup:h0.1,dpright:h0.2,dpdown:h0.4,dpleft:h0.8,platform:Windows,
```

Na partida normal, o programa procura o arquivo uma vez ao iniciar a entrada SDL com um perfil ativo. Execuções determinísticas, a opção `--config none` e sessões com `--no-sdl-input` dispensam esse arquivo.

## O que foi testado

Na RC10, o [teste do menu](../analysis/rc10/menu/report.json) trocou pulo e giro, atribuiu K ao pulo e restaurou apenas os ajustes da câmera. O [teste de teclado na praia](../analysis/rc10/vivo/report.json) conferiu o comando gerado por K, a liberação de Espaço, o giro e o movimento. O [teste da pausa](../analysis/rc10/pausa/report.json) abriu um estado de treino, alterou o eixo Y e retomou a partida. Os [testes de sensibilidade](../analysis/rc10/axes/report.json) comparam a posição da câmera a 50%, 100% e 150%. Os [dez perfis virtuais](../analysis/rc10/controles/report.json) passaram nas 613 amostras.

O [teste de controles](../tools/test_controllers.py) usa a SDL2 2.32.10 do projeto e o [código nativo de entrada](../native/engine/engine/platform/sdl/input/gamepad_backend.cpp). Ele cria dispositivos virtuais com eixos, botões e POV independentes. Nos sete perfis de fábrica, o teste consulta os mapeamentos da própria DLL e substitui somente o identificador pelo do dispositivo virtual. Os valores esperados de cada botão e eixo ficam definidos separadamente no [ensaio em C++](../tools/test_controllers.cpp).

| Origem | Perfis | Amostras |
|---|---|---:|
| Xbox via XInput | Xbox 360, One e Series | 189 |
| PlayStation | DualShock 4 e DualSense | 126 |
| Nintendo e Logitech | Switch Pro e Dual Action | 118 |
| USB sem perfil | Quatro eixos com POV e seis eixos com direcional em botões | 121 |
| Perfil local | USB com botões de confirmar e círculo trocados por arquivo | 59 |

Na revisão da RC07, os dez perfis passaram nas **613 amostras** com o novo código. A biblioteca anterior reproduziu o L2 preso no teste USB com POV. O ensaio confere repouso, pressão, retenção, soltura, toque curto, diagonais, curso dos dois analógicos, gatilhos e reconexão com o botão de pausa pressionado. O registro do jogo nesta máquina também mostrou um controle de PS4 conectado.

O teste virtual cobre a leitura e conversão de comandos pela SDL e pelo port até a amostra entregue ao jogo. Ainda falta testar os comandos nos aparelhos físicos por USB e Bluetooth. O teste também não mede a latência dos dispositivos nem avalia vibração, gatilhos adaptativos ou troca de ícones por fabricante.

### Repetir a conferência

Com o jogo recompilado em `native/build-pc`, execute na raiz do projeto. O teste usa a biblioteca `ps2r_platform_sdl.lib` da compilação. Ele roda sem abrir a janela do jogo e grava os registros em uma pasta nova.

```powershell
$saida = 'analysis/rc07/controles/teste-' + (Get-Date -Format yyyyMMdd-HHmmss)
python -B tools/test_controllers.py --out $saida
```

O arquivo `report.json` registra os mapeamentos, as verificações e as assinaturas da biblioteca, DLL e ensaio. A opção `--backend-source` recompila o arquivo do controle isoladamente para comparar uma correção em desenvolvimento com a biblioteca anterior. Nesse caso o relatório identifica `backend` como `source`. A conferência da biblioteca compilada registra `compiled`.
