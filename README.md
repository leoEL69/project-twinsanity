# Crash Twinsanity no PC

## Começar a jogar

Abra **Jogar em PT-BR.lnk** para começar em português ou **Jogar Nativo.lnk** para usar o perfil padrão. Na tela de título, pressione **Options** no controle ou **Y** no teclado. Escolha **Novo Jogo** ou **New Game** e confirme com **X** ou **Espaço**. Para experimentar os controles sem passar pela abertura, use **Praia Nativa.lnk** da pasta de entregas. Esse atalho carrega a praia com um cartão de memória separado.

Os atalhos abrem **`PC\Crash Twinsanity.exe`**. A versão instalada inclui os dados da ISO americana fornecida. Você pode jogar sem montar a ISO, instalar o PCSX2 ou fornecer uma BIOS. A edição americana tem vozes em inglês. Para alternar os textos, entre em **Options → Game Options → Text Language** ou **Opções → Opções de jogo → Idioma do texto** e use esquerda ou direita. A configuração é salva ao mudar. Consulte o [guia de PT-BR](docs/pt-br.md) para conferir quais menus e mensagens já foram adaptados.

**Jogar em PT-BR** começa em português com as configurações automáticas. **Modo leve** usa escala interna 1× e 60 FPS, sem interpolação. Cada um tem seu próprio arquivo de configuração em `PC\userdata` e usa o cartão da campanha. A escolha de idioma fica salva no respectivo perfil. Para criar esses dois atalhos em uma instalação nova, execute `.\tools\pc_profiles.ps1`.

### Requisitos

Use Windows x64, um driver de vídeo com OpenGL 4.1 Core e permissão para gravar em `PC\userdata`. O programa usa as bibliotecas de execução do Microsoft Visual C++ x64. Se o Windows indicar a falta de `MSVCP140.dll` ou `VCRUNTIME140.dll`, instale o pacote redistribuível x64 da Microsoft.

### Espaço em disco

| Conjunto | Tamanho na RC05 | Conteúdo |
|---|---:|---|
| Arquivo do jogo | 2,23 GB | Executável, imagem americana do disco, ícone e bibliotecas embutidas |
| Pasta PC para jogar | 2,39 GB | Executável, bibliotecas extraídas, treino, cartão e configurações |
| Projeto completo | 9,67 GB | Pasta PC, fontes, ferramentas, arquivos extraídos da ISO e testes preservados |

Cada linha inclui a anterior. Os tamanhos estão em GB decimais. O Explorador do Windows pode mostrar cerca de 9,01 GB para o projeto por usar múltiplos de 1.024. Os antigos 460 GB incluíam milhares de estados temporários de testes. Os registros compactados permitem consultar as tentativas sem manter todas as cópias. A ISO de origem, a versão anterior e os 19,08 GB de testes e pacotes intermediários movidos para backup ficam fora dessa conta. O backup continua ocupando espaço no mesmo disco do projeto. O espaço para novas texturas e vídeos dependerá da resolução e da compressão escolhidas.

Na primeira abertura, o programa extrai cinco DLLs de SDL2 e FFmpeg em `PC\userdata\runtime\sdl2-ffmpeg81`. Os 113 MB dessas bibliotecas já entram nos 2,39 GB. Reserve espaço adicional para as partidas. Se mover a instalação, leve a pasta **PC** inteira e ajuste os atalhos, que usam caminhos absolutos.

### Controles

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

Em cenas que permitem avançar, pressione **X** ou **Espaço**. Algumas cenas precisam chegar ao fim para completar os eventos da fase.

### Salvar e retomar

Para conservar o progresso entre versões, use **Save Game** no menu de pausa. Faça uma cópia de `PC\userdata` com o jogo fechado antes de atualizar o programa.

| Dados | Caminho a partir de `PC\userdata` |
| --- | --- |
| Cartão da campanha | `memcards-SLUS-20909` |
| Cartão de treino | `treino\memcards-SLUS-20909` |
| Estado inicial da praia | `treino\Praia.ps2st` |
| Configurações | `ps2r.ini`, `bilingue.ini`, `leve.ini` e `treino\ps2r.ini` |

**F5** grava um estado rápido e **F8** restaura o estado do mesmo espaço. Esses arquivos dependem da compilação exata do executável. Se recompilar ou reempacotar o jogo, gere um estado novo para o atalho da praia.

### Imagem e câmera

O jogo abre em **16:9, tela cheia sem bordas**, com escala interna 2×, filtro bilinear e taxa automática de apresentação. O teto depende do monitor e da capacidade disponível. Consulte [desempenho](docs/desempenho.md) para entender a diferença entre FPS de imagem e frequência da simulação. A simulação americana continua a 60 Hz. A interpolação cria imagens intermediárias. A taxa efetiva depende da máquina. Se notar artefatos em movimento, experimente 60 quadros por segundo com a interpolação desligada.

Em **Options → Graphic Options**, altere a proporção e o modo de tela. A opção **Widescreen** também atualiza a proporção no INI. O jogo amplia o campo de visão e mantém as proporções da interface e dos filmes. Barras pretas podem aparecer quando o formato do vídeo difere do da tela.

Para ajustar os dois eixos separadamente, feche o jogo e edite o INI da campanha ou do treino. Altere as linhas existentes ou acrescente apenas as que faltarem. Estes valores reproduzem os ajustes da versão instalada.

```ini
game.camera_invert_x = off
game.camera_invert_y = off
game.slide_steering = retail
video.aspect = 16:9
video.fullscreen = borderless
video.scale = 2
video.texture_filter = bilinear
video.frame_rate = auto
video.interp = on
```

Com `off`, a visão acompanha o movimento do analógico direito. Use `on` no eixo que quiser inverter. O ajuste atua na câmera livre e preserva a leitura bruta do controle. O valor `retail` mantém a direção original do deslizamento. Para usar uma janela, defina `video.fullscreen = windowed`.

## O que foi validado

A RC05 foi testada com o disco lido diretamente do executável. Um processo chegou ao título e outro retomou a praia no ciclo 2.668. Os dois usaram cartões de teste isolados. A RC04 também concluiu as três variantes da cena de entrada em High Seas, incluindo a que antes prendia o jogador na cena.

A RC05 percorreu os **23 capítulos em duas partidas contínuas**, uma em inglês e outra em português. Em cada uma, a gravação selecionou Novo Jogo, passou pelos chefes, chegou aos créditos e devolveu o controle no laboratório com 29 vidas. As duas trajetórias coincidiram nas 517.021 amostras. Nenhuma das duas teve mortes, reinícios ou restaurações de estado. Os testes longos usaram comandos gravados, sem desenhar a cena 3D, tocar áudio ou reproduzir vídeos pré-renderizados. Os ensaios de imagem, som e câmera foram separados. O [relatório da campanha](docs/validacao.md) detalha como repetir os testes.

A RC05 controla o instante de apresentação ao monitor. As medições com o som ligado e a imagem em tela cheia estão no [relatório de desempenho](docs/desempenho.md). A atualização também inclui [reconstrução de cor dos filmes](docs/fmv-remaster.md), [filtro de ampliação](docs/sharp-scale.md) e [menus em português](docs/pt-br.md).

Ainda podem ocorrer diferenças de física, cenas e renderização em relação ao PS2. Os testes não demonstram equivalência em todas as rotas, conclusão de todos os colecionáveis ou ganho de desempenho causado pelo Rust. Esta versão é uma base jogável para o [trabalho de remasterização](docs/remaster.md). A revisão artística e a conversão manual completa do código continuam pendentes.

## Código do port e análise americana

### Executável de Windows

A base jogável vem de [twinsanity-reversed](https://github.com/Smartkin/twinsanity-reversed), incluída no [TwinsanityEvolved](https://github.com/menaman123/TwinsanityEvolved/tree/fd6840f6d143b9b15036d552f26da3e767810d3f). A base comunitária usa a edição europeia e adapta o acesso aos dados da edição americana **SLUS-20909 v2.00**.

Na RC05, a auditoria encontrou **8.733 definições Rust para 8.733 funções do módulo de jogo**, incluindo funções auxiliares e adaptadores. O compilador produziu 48 arquivos de objeto Rust. O módulo faz 241 importações da plataforma. O gerador lê uma representação intermediária WebAssembly de 32 bits e o Rust produz código x86-64. Durante a partida, o módulo usa 32 MiB de memória linear e dispensa um interpretador WebAssembly.

A maior parte dessas funções foi traduzida automaticamente e ainda usa nomes de registradores e endereços. O motor NativeEE, a integração com o Windows, o áudio e o vídeo usam C, C++ e bibliotecas nativas. A contagem de 8.733 cobre o módulo gerado para PC.

| Para editar ou conferir | Arquivo ou pasta |
| --- | --- |
| Impulso de salto e condições de salto e giro escritas à mão | `native/rust-game/gameplay/jump.rs`, `air.rs`, `spin.rs` |
| Tradução, ponte de chamadas e acesso à memória | `native/rust-game/port.py`, `abi.py`, `prelude.rs` |
| Fontes comunitárias e integração com a plataforma | `native/game/src`, `native/platform/nativeee`, `native/runner` |
| Índice de funções geradas | `native/build-pc/rsgen/functions.tsv` |
| Auditoria da versão instalada | `analysis/rc05/pc-link.json` |

A compilação sobrescreve `rsgen/part*.rs`. Para substituir uma rotina por uma função legível, siga os exemplos em `gameplay`, registre a substituição em `GAMEPLAY` no gerador e inclua o arquivo nas dependências do CMake.

### Inventário separado da edição americana

O projeto preserva o ELF `original/SLUS_209.09` e os recursos extraídos em `original/CRASH6`. A análise direta do código de PS2 identificou 8.692 funções do processador principal, 2.379 funções em 24 módulos IRX e 6.682 pares de instruções vetoriais, incluindo 20 posições zeradas. As funções identificadas do processador principal abrangem 98,35% da seção `.text` do ELF. Esse percentual mede intervalos de código identificados.

O banco do IDA registra 4.205 correspondências verificadas com a base de PC. A tradução americana depende de serviços da plataforma e não executa a campanha sozinha. Consulte `docs/usa.md`, `analysis/us-coverage.json` e `analysis/rc05/map/usa.tsv` para examinar o inventário. Os experimentos em `src` e `examples` usam um projeto Cargo independente.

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

O SHA-256 do pacote instalado é `a6489f62674b671327ed3dd21cccea2d00688ea54cc428175e7ab944312d5069`. Para verificar a instalação atual, execute na raiz do projeto **antes de recompilar**. A auditoria compara o pacote com os objetos e o binário em `native/build-pc` e grava `analysis/pc-link.json`.

```powershell
Get-FileHash -LiteralPath 'PC\Crash Twinsanity.exe' -Algorithm SHA256
python tools/audit_pc.py
python -B tools/verify_release.py
```

A compilação local usa PowerShell, Visual Studio 2022 Community com ferramentas C++ x64, Windows SDK, CMake e Ninja, Python 3.11, Rust para MSVC x64 e as dependências já extraídas em `native/build-tools` e `native/tools/toolchain`. A auditoria Python usa `pefile`. Os arquivos compactados de download são dispensáveis para recompilar com essas pastas intactas.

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
