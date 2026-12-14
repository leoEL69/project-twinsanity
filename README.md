# Crash Twinsanity no PC

## Começar a jogar

Abra **Remaster HD.lnk** para jogar em português, com renderização interna em 4×, tela cheia 16:9 e taxa de quadros automática. Esse perfil tem configuração própria. O cartão da campanha é compartilhado com os outros modos. Veja a [revisão visual](docs/revisao-artistica.md) e o [guia de controles](docs/controles.md).

Para continuar uma partida da versão anterior, selecione **Carregar jogo**. Para abrir o perfil padrão, execute `PC\Crash Twinsanity.exe`. Na tela de título, pressione **Options** no controle ou **Y** no teclado. Escolha **Novo Jogo** ou **New Game** e confirme com **X** ou **Espaço**. Para experimentar os controles sem passar pela abertura, use [Praia Nativa.lnk](analysis/package-04/portable-install/Praia%20Nativa.lnk). Esse atalho carrega a praia com um cartão de memória separado.

Os atalhos abrem **`PC\Crash Twinsanity.exe`**. A versão instalada inclui os dados da ISO americana fornecida. Você pode jogar sem montar a ISO, instalar o PCSX2 ou fornecer uma BIOS. A edição americana tem vozes em inglês. Para alternar os textos, entre em **Options → Game Options → Text Language** ou **Opções → Opções de jogo → Idioma do texto** e use esquerda ou direita. A configuração é salva ao mudar. Consulte o [guia de PT-BR](docs/pt-br.md) para conferir quais menus e mensagens já foram adaptados.

Na **RC12**, abra **Opções → Mods → Escolher fase** no título ou na pausa. Depois de escolher o capítulo, selecione o início ou um dos [pontos de retorno](docs/checkpoints.md). O menu é liberado ao concluir a campanha. Durante a prática, a gravação automática fica suspensa. **Salvar jogo** permite gravar manualmente no cartão da campanha. Se quiser manter sua posição antiga, escolha outro espaço.

[Compare a pausa e a abertura](analysis/rc12/Comparar%20RC12.html) com a RC11. As ilustrações, os ícones, as letras e as texturas recebem ampliação seletiva de até 16×. Os vídeos usam os quadros originais do disco. O monitor define a meta de apresentação, que pode cair em cenas pesadas. A lógica e o áudio continuam no ritmo do jogo americano.

Na **RC11**, a [câmera](docs/camera.md) usa o espaço ao lado do personagem quando uma parede bloqueia a visão. Ao passar perto da vertical, a direção da caminhada permanece estável. As [curvas e a iluminação dos modelos](docs/modelos.md) acompanham as poses originais. A revisão das [texturas](docs/texturas.md) inclui o jaleco de Cortex nos diálogos, as íris de Crash, o uniforme e as mãos mecânicas de Nina.

Na perseguição das abelhas, o analógico direito permite olhar ao redor sem perder de vista a travessia. Ao soltar, a câmera volta ao centro. A [interface](docs/texturas.md#interface-da-rc12) ganhou contornos mais limpos nas letras, ilustrações e ícones. Os [vídeos pré-renderizados](docs/fmv-remaster.md) recebem tratamento durante a reprodução, mantendo a trilha e as legendas.

[Conferir câmera, menu e filmes](analysis/rc11/Detalhes%20RC11.html) · [Comparar RC10 e RC11](analysis/rc11/Comparar%20RC11.html) · [Ver a câmera em movimento](analysis/rc11/movimento/C%C3%A2mera%20em%20movimento.html) · [Configurar o controle](docs/controles.md)

Para personalizar os comandos, abra **Opções → Controles** na tela inicial ou na pausa. Em **Câmera**, inverta cada eixo separadamente ou altere a sensibilidade. Em **Botões** e **Teclado e mouse**, escolha a ação, solte o botão de confirmar e pressione o comando desejado. As alterações ficam no perfil atual.

Na **RC10**, a câmera passou a procurar espaço ao lado do personagem antes de alcançar uma quina. A revisão dos [modelos](docs/modelos.md) suaviza os contornos dos olhos de Cortex e corrige a piscada de Crash. O tratamento das [texturas](docs/texturas.md) passa a cobrir 27 páginas de personagens e acessórios.

[Comparar RC09 e RC10](analysis/rc10/Comparar%20RC10.html) · [Ver a câmera em movimento](analysis/rc10/movimento/C%C3%A2mera%20em%20movimento.html) · [Configurar o controle](docs/controles.md)

A **RC09** suaviza as curvas dos [personagens](docs/modelos.md), acompanha as expressões nas pálpebras de Crash e dá mais definição aos olhos. A [luz do cenário](docs/iluminacao.md) reage ao relevo das superfícies. Ao se aproximar de uma quina, a [câmera](docs/camera.md) procura espaço ao lado do personagem para manter a passagem à vista.

[Comparar dez cenas da RC08 e da RC09](analysis/rc09/Comparar%20RC09.html) · [Ver a câmera em movimento](analysis/rc09/movimento/C%C3%A2mera%20em%20movimento.html)

A **RC08** melhora [571 texturas de cenário](docs/texturas.md) e quatro mapas de personagens. Arredonda os contornos dos [modelos articulados](docs/modelos.md) e recupera a visão quando paredes ou portas encobrem o personagem. A [câmera](docs/camera.md) gira mais rápido no fim do curso do analógico direito e espera um pouco mais antes de voltar a seguir o personagem. [Compare dez cenas antes e depois](analysis/rc08f/Comparar%20RC08.html).

A versão preserva as melhorias da RC07 na luz dos personagens, nas legendas e nos controles USB. Mantém as [440 legendas cronometradas em PT-BR](docs/legendas.md) com a fonte do jogo e vozes em inglês. O idioma **EN** desativa as legendas brasileiras. A versão inclui [reconstrução de texturas e sprites em 2×, iluminação e movimento](docs/arte.md), [ajustes de áudio](docs/audio-remaster.md), [câmera e novos pontos de retomada](docs/retomadas.md).

**Jogar em PT-BR** começa em português e respeita as opções salvas no perfil. **Modo leve** usa escala interna 1× e apresentação automática. Cada perfil guarda o idioma e suas opções em `PC\userdata`. Para criar os três atalhos em uma instalação nova, execute `.\tools\pc_profiles.ps1`.

### Requisitos

Use Windows x64, um driver de vídeo com OpenGL 4.1 Core e permissão para gravar em `PC\userdata`. O programa usa as bibliotecas de execução do Microsoft Visual C++ x64. Se o Windows indicar a falta de `MSVCP140.dll` ou `VCRUNTIME140.dll`, instale o pacote redistribuível x64 da Microsoft.

### Espaço em disco

| Conjunto | Tamanho na RC12 | Conteúdo |
|---|---:|---|
| Arquivo do jogo | 2,23 GB | Executável, imagem americana do disco, ícone e bibliotecas embutidas |
| Pasta PC para jogar | 2,40 GB | Executável, bibliotecas extraídas, treino, cartão e configurações |

Os valores usam GB decimais. A pasta PC já inclui o executável. Os arquivos de desenvolvimento, o disco de origem, as capturas em `analysis` e a cópia de segurança da versão anterior ficam fora dessa conta. Para medir os diretórios do projeto em GiB, rode `python -B tools/project_usage.py`.

Na primeira abertura, o programa extrai cinco DLLs de SDL2 e FFmpeg em `PC\userdata\runtime\sdl2-ffmpeg81`. Os 113 MB dessas bibliotecas já entram nos 2,39 GB. Reserve espaço adicional para as partidas. Se mover a instalação, leve a pasta **PC** inteira e ajuste os atalhos, que usam caminhos absolutos.

### Controles

Conecte um controle Xbox, DualShock 4, DualSense, Switch Pro ou USB. No Xbox, **Menu** inicia ou pausa e **A** confirma. No PS5, use **Options** e **×**. Os ícones do jogo seguem as posições do PlayStation. O [guia](docs/controles.md) explica a troca durante a partida e o mapeamento opcional para controles genéricos.

| Ação ou botão | DualShock 4 | Teclado e mouse |
| --- | --- | --- |
| Iniciar ou pausar | Options | Y |
| Navegar nos menus | Direcional digital | Setas |
| Confirmar ou pular | X | Espaço |
| Giro | Quadrado | Shift esquerdo |
| Voltar | Triângulo | E |
| Círculo, conforme a ação disponível | Círculo | Botão direito do mouse |
| Andar e correr | Analógico esquerdo | W, A, S, D |
| Mover a câmera livre | Analógico direito | Mouse |
| L1, L2, R1, R2 | Botões correspondentes | 1, 2, 3, 4 |
| L3, R3 | Pressionar o analógico | 5, 6 |
| Select | Share | Tab |

Para avançar em cenas compatíveis, segure **Options** ou **Y** por cerca de **0,75 s**. Solte antes de completar a barra para continuar assistindo. O comando anterior em **X** ou **Espaço** continua disponível onde já funcionava. Algumas cenas aguardam o fim do carregamento. Para pausar depois de avançar, solte o botão e pressione de novo.

### Salvar e retomar

Para conservar o progresso entre versões, use **Salvar jogo** ou **Save Game** no menu de pausa. Faça uma cópia de `PC\userdata` com o jogo fechado antes de atualizar o programa.

| Dados | Caminho a partir de `PC\userdata` |
| --- | --- |
| Cartão da campanha | `memcards-SLUS-20909` |
| Cartão de treino | `treino\memcards-SLUS-20909` |
| Estado inicial da praia | `treino\Praia.ps2st` |
| Configurações | `ps2r.ini`, `bilingue.ini`, `remaster.ini`, `leve.ini` e `treino\ps2r.ini` |

**F5** grava um estado rápido e **F8** restaura o estado do mesmo espaço. Esses arquivos dependem da compilação exata do executável. Se recompilar ou reempacotar o jogo, gere um estado novo para o atalho da praia. O atalho já usa o estado da RC12. Para abrir uma partida de outra versão, use o cartão pelo menu **Carregar jogo**.

### Imagem e câmera

O perfil padrão abre em **16:9, tela cheia sem bordas**, com escala interna 4×, filtro bilinear, redução por área, taxa automática e interpolação ligada. O perfil **Remaster HD** usa esses mesmos valores e o **Modo leve** usa 1×. Se já houver valores de vídeo no seu perfil, eles têm prioridade. A taxa efetiva depende do monitor e da máquina. Consulte [desempenho](docs/desempenho.md) para entender a diferença entre FPS de imagem e frequência da simulação. A simulação americana continua a 60 Hz.

Em **Options → Graphic Options**, altere a proporção e o modo de tela. A opção **Widescreen** também atualiza a proporção no INI. O jogo amplia o campo de visão e mantém as proporções da interface e dos filmes. Barras pretas podem aparecer quando o formato do vídeo difere do da tela.

Para ajustar a câmera, use **Opções → Controles → Câmera**. Para quem prefere editar o INI com o jogo fechado, estes valores correspondem ao perfil padrão.

```ini
game.camera_invert_x = off
game.camera_invert_y = off
game.camera_speed_x = 100
game.camera_speed_y = 100
game.mouse_speed = 100
game.camera_precision = on
game.slide_steering = retail
video.aspect = 16:9
video.fullscreen = borderless
video.scale = 4
video.texture_filter = bilinear
video.frame_rate = auto
video.interp = on
```

Com `off`, a visão acompanha o movimento do analógico direito. Use `on` no eixo que quiser inverter. O ajuste atua na câmera livre e no olhar limitado das passagens dirigidas compatíveis. Ele preserva a leitura bruta do controle. O valor `retail` mantém a direção original do deslizamento. Para usar uma janela, defina `video.fullscreen = windowed`.

## O que foi validado

A [validação da RC12](docs/validacao.md) cobre o seletor, a proteção do cartão, a vitória final, a ampliação de texturas e filmes e a apresentação em monitor de alta frequência.

A [validação da RC11](docs/validacao.md) inclui 50 pares de capturas, o trecho das abelhas em três configurações, quatro percursos de saída dos cantos e amostras dos 22 vídeos do disco. Nas entradas testadas, a câmera girou até 87,55°. Ao sair de lado pelo batente, ainda há uma curva longa para retomar o rumo da fase.

A RC10 passou nas [29 verificações da instalação](analysis/rc10/verification.json). Nas duas passagens da escola, a maior elevação da câmera ficou abaixo de 45°. O menu foi testado na abertura e na pausa, inclusive depois de carregar um estado. O [guia de controles](docs/controles.md) explica as opções de inversão, sensibilidade e mapeamento.

A RC09 passou nas [21 verificações da instalação](analysis/rc09/verification.json). Foram comparados 50 pares de imagens com as capturas da RC08. Para isolar a câmera, outros 96 pares mostram dois percursos na escola com a mesma arte em ambos os lados. Os testes confirmaram a leitura de um cartão anterior e a preservação das configurações e dos cartões da instalação. Veja os [resultados e limites dos testes](docs/validacao.md).

A RC08 passou nas [18 verificações da instalação](analysis/rc08f/verification.json). A revisão comparou 50 pares de imagens em dez percursos curtos, com duas passagens específicas pela escola para verificar a câmera. Os testes usaram cartões separados e entradas gravadas. A campanha completa continua documentada na RC06b.

A RC07 passou nas **24 verificações da instalação**. Comparamos 45 momentos em oito trechos, incluindo a sombra do salto no navio, a iluminação da gruta e a posição das legendas. Veja as [comparações interativas](analysis/rc07f/Comparar%20remaster.html). Também confirmamos o áudio da abertura, a retomada do treino da praia, a leitura do [cartão anterior](docs/pt-br.md#telas-de-salvamento), as gravações em português e inglês e os comandos em dez perfis virtuais de controle.

A RC06b passou nas **38 verificações** e percorreu os **23 capítulos em duas partidas contínuas**, uma em inglês e outra em português. Em cada uma, a gravação selecionou Novo Jogo, passou pelos chefes, chegou aos créditos e devolveu o controle no laboratório com 29 vidas. As duas trajetórias coincidiram nas 517.021 amostras. Nenhuma das duas teve mortes, reinícios ou restaurações de estado. Os testes longos usaram comandos gravados, sem desenhar a cena 3D, tocar áudio ou reproduzir vídeos pré-renderizados. Os ensaios de imagem, som e câmera foram separados. O [relatório da campanha](docs/validacao.md) detalha como repetir os testes.

Em [High Seas](docs/high-seas.md), a verificação inclui morte, retomada e leitura do cartão. Consulte as medições com a imagem em tela cheia e o som ativo no [relatório de desempenho](docs/desempenho.md). A versão conserva a [reconstrução de cor dos filmes](docs/fmv-remaster.md) e o [filtro de ampliação](docs/sharp-scale.md).

Ainda podem ocorrer diferenças de física, cenas e renderização em relação ao PS2. Os testes não demonstram equivalência em todas as rotas, conclusão de todos os colecionáveis ou ganho de desempenho causado pelo Rust. O [plano de remasterização](docs/remaster.md) detalha o que ainda exige revisão artística, avaliação humana de falas e testes em hardware de entrada.

## Código do port e análise americana

### Executável de Windows

A base jogável vem de [twinsanity-reversed](https://github.com/Smartkin/twinsanity-reversed), incluída no [TwinsanityEvolved](https://github.com/menaman123/TwinsanityEvolved/tree/fd6840f6d143b9b15036d552f26da3e767810d3f). A base comunitária usa a edição europeia e adapta o acesso aos dados da edição americana **SLUS-20909 v2.00**.

Na RC12, a auditoria encontrou **8.772 definições Rust para 8.772 funções do módulo de jogo**, incluindo funções auxiliares e adaptadores. O compilador produziu 48 arquivos de objeto Rust. O módulo faz 251 importações da plataforma. O gerador lê uma representação intermediária WebAssembly de 32 bits e o Rust produz código x86-64. Durante a partida, o módulo usa 32 MiB de memória linear e dispensa um interpretador WebAssembly.

A maior parte dessas funções foi traduzida automaticamente e ainda usa nomes de registradores e endereços. O motor NativeEE, a integração com o Windows, o áudio e o vídeo usam C, C++ e bibliotecas nativas. A contagem de 8.772 cobre o módulo gerado para PC.

| Para editar ou conferir | Arquivo ou pasta |
| --- | --- |
| Impulso de salto e condições de salto e giro escritas à mão | `native/rust-game/gameplay/jump.rs`, `air.rs`, `spin.rs` |
| Tradução, ponte de chamadas e acesso à memória | `native/rust-game/port.py`, `abi.py`, `prelude.rs` |
| Fontes comunitárias e integração com a plataforma | `native/game/src`, `native/platform/nativeee`, `native/runner` |
| Índice de funções geradas | `native/build-pc/rsgen/functions.tsv` |
| Auditoria da versão instalada | `analysis/pc-link.json` |

A compilação sobrescreve `rsgen/part*.rs`. Para substituir uma rotina por uma função legível, siga os exemplos em `gameplay`, registre a substituição em `GAMEPLAY` no gerador e inclua o arquivo nas dependências do CMake.

### Inventário separado da edição americana

O projeto preserva o ELF `original/SLUS_209.09` e os recursos extraídos em `original/CRASH6`. A análise direta do código de PS2 identificou 8.692 funções do processador principal, 2.379 funções em 24 módulos IRX e 6.682 pares de instruções vetoriais, incluindo 20 posições zeradas. As funções identificadas do processador principal abrangem 98,35% da seção `.text` do ELF. Esse percentual mede intervalos de código identificados.

O banco do IDA registra 4.205 correspondências verificadas com a base de PC. A tradução americana depende de serviços da plataforma e não executa a campanha sozinha. Consulte o [inventário americano](docs/usa.md), a [comparação entre edições](docs/edicao-americana.md), `analysis/us-coverage.json` e `analysis/rc12/map/usa.tsv` para examinar o inventário. Os experimentos em `src` e `examples` usam um projeto Cargo independente.

## Como preparar uma cópia de desenvolvimento

Este repositório contém o código Rust e as ferramentas do projeto. A pasta ``patches/native`` guarda as alterações de código sobre o [TwinsanityEvolved](https://github.com/menaman123/TwinsanityEvolved/tree/fd6840f6d143b9b15036d552f26da3e767810d3f) e os avisos de licença. A ISO, os recursos do jogo, o executável, os cartões, os estados de treino e as provas locais de testes ficam fora do Git. Os resultados de validação descrevem uma instalação local. Alguns testes de regressão precisam de gravações da mesma compilação.

Em um clone novo, com o conjunto de ferramentas descrito em **Conferir e recompilar**, indique o caminho da sua cópia americana em ``TWINSANITY_ISO``. Execute os comandos abaixo a partir da raiz, em PowerShell. O primeiro prepara a revisão do código de origem e aplica o patch. O ícone é gerado localmente a partir do disco.

```powershell
$env:TWINSANITY_ISO = (Resolve-Path -LiteralPath (Read-Host 'Caminho da ISO americana')).Path
.\tools\prepare_native.ps1 -Iso $env:TWINSANITY_ISO
python tools/native_deps.py
.\native\tools\fetch_toolchain.ps1
```

Confira a seção **Conferir e recompilar** para gerar o executável em uma pasta nova. Para desenvolver sobre a pasta ``native`` já existente, mantenha as fontes locais e use ``python tools/export_native_patch.py`` para atualizar o patch antes de versionar. Confira a diferença gerada antes do commit.

## Conferir e recompilar

O SHA-256 do pacote instalado é `91b766822e2981e3161383ae6644de48c21d0f33f18d59a921e318dee61018b2`. Para verificar a instalação atual, execute na raiz do projeto **antes de recompilar**. A auditoria compara o pacote com os objetos e o binário em `native/build-pc` e grava `analysis/pc-link.json`.

```powershell
Get-FileHash -LiteralPath 'PC\Crash Twinsanity.exe' -Algorithm SHA256
python tools/audit_pc.py
python -B tools/us_coverage.py
python -B tools/verify_release.py
```

A compilação local usa PowerShell, Visual Studio 2022 Community com ferramentas C++ x64, Windows SDK, CMake e Ninja, Python 3.11, Rust para MSVC x64 e as dependências já extraídas em `native/build-tools` e `native/tools/toolchain`. As ferramentas de auditoria e comparação usam `pefile`, `numpy` e `Pillow`. Os arquivos compactados de download são dispensáveis para recompilar com essas pastas intactas.

Para gerar outro pacote, mantenha a ISO americana fornecida. O empacotador verifica os 2.108.489.728 bytes do disco e o SHA-1 `4f1a56f633c1b500bf3e39a0df1fdc8f101018ff`. Os comandos abaixo criam uma pasta nova em `analysis` e preservam o executável instalado.

```powershell
$iso = $env:TWINSANITY_ISO
$destino = 'analysis\pacote-' + (Get-Date -Format yyyyMMdd-HHmmss)
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\tools\build_native.ps1 -Rust -Portable -Iso $iso
if ($LASTEXITCODE -ne 0) { throw 'A compilação falhou.' }
python tools/bundle_pc.py --iso $iso "$destino\Crash Twinsanity.exe"
```

O comando de compilação gera `native/build-pc/TwinsanityRust.exe` com as bibliotecas embutidas. O empacotador acrescenta a imagem do disco. Uma recompilação pode gerar um hash diferente. Para recuperar dependências ausentes, use `python tools/native_deps.py` e `native/tools/fetch_toolchain.ps1`. Esses scripts precisam de rede para baixar os pacotes e verificam seus hashes. Se uma publicação mudar, procure a versão exata da dependência.

### Repetir os testes de câmera e tela

Os testes usam Python, NumPy e Pillow, a ISO original e o estado da mesma compilação. Eles criam cartões isolados em `analysis` e guardam imagens, registros e estados temporários. Reserve espaço adicional se decidir repeti-los. Os caminhos explícitos abaixo selecionam a versão instalada.

```powershell
$exe = 'PC\Crash Twinsanity.exe'
$praia = 'PC\userdata\treino\Praia.ps2st'
python tools/test_camera.py --profile direct --exe $exe --save $praia
python tools/test_widescreen.py --exe $exe --save $praia
```

## Licenças e dados locais

Os avisos dos projetos de origem, do NativeEE, do SDL2 e do FFmpeg estão em `PC\userdata\licencas`. O pacote inclui o conteúdo da cópia de Crash Twinsanity fornecida para este projeto. Use o pacote localmente e guarde a ISO de origem para reconstrução e testes.
