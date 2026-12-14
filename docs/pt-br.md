# Menus em português do Brasil

Na edição americana **SLUS-20909, versão 2.00**, abra **Options → Game Options → Text Language** e selecione **PT-BR**. Para voltar, escolha **Opções → Opções de jogo → Idioma do texto → EN**. A mudança pelo menu recarrega os textos e, quando a gravação das preferências está ativa, registra a escolha no arquivo do perfil atual. Os atalhos Remaster HD, Jogar em PT-BR e Modo leve usam preferências separadas e compartilham o cartão da campanha. O áudio permanece em inglês.

Use esquerda ou direita no direcional para alternar. O texto muda imediatamente. Aperte Triângulo duas vezes para voltar ao menu principal. Na próxima abertura, use o mesmo perfil para conservar a escolha.

O programa oferece PT-BR quando encontra o pacote embutido ou uma cópia externa compatível. Uma instalação nova começa em inglês. Para escolher o idioma na inicialização de uma instalação que já inclui o pacote e o disco, execute na raiz do projeto, em PowerShell.

```powershell
& '.\PC\Crash Twinsanity.exe' --text-language portuguese --speech-language english
```

Use `--text-language english` para iniciar em inglês. Os mesmos nomes servem para as chaves `game.text_language` e `game.speech_language` do arquivo de preferências. A seleção de idioma dispensa `--mod` e mantém o cartão de memória normal do jogo.

## O que foi traduzido na RC06

| Parte | Cobertura desta versão |
|---|---|
| Interface original | 198 das 205 entradas de `Code` mudaram. Incluem título, menu principal, opções, pausa, avisos, mensagens de salvar e carregar, galerias e nomes das 16 fases. Os textos que permaneceram iguais são Mono, Dolby Pro Logic II, Extras, dois grupos de ícones, as interrogações e 100%. |
| Textos dos scripts | 93 das 100 entradas de `AgentLab` mudaram. Incluem dicas, comandos, transições e falas curtas. Seis posições com `zzz` e o nome de Crash Bandicoot foram preservados. |
| Recursos do PC | Duas entradas de `Port` e 54 de `Menu` cobrem títulos de idioma, vídeo, opções, ajuda, mods e os 26 itens do seletor de fases. Razões de aspecto mostram 4:3, 16:9, 16:10, 21:9 ou 32:9. Identificadores, teclas e nomes de arquivos continuam iguais. |
| Vídeos e voz | As vozes originais em inglês acompanham [440 legendas em PT-BR](legendas.md) para filmes e diálogos da campanha. Arte de título e créditos permanecem como no disco. |

A RC05 tinha 166 alterações em `Code`. As 32 novas entradas de `Code` na RC06 são os 16 títulos de fase e suas versões para o cartão. A contagem mede linhas do banco. Um mesmo nome aparece em várias telas e nem toda linha está visível durante uma campanha. Os comandos de `commandsgame.cpp` usam o número de cada entrada de `AgentLab` para desenhar a mensagem. Eles continuam recebendo os mesmos números.

## Embutir o pacote no executável do Windows

Prepare as fontes e as dependências conforme o [guia do projeto](../README.md). Use a sua cópia americana. Os exemplos usam caminhos relativos à raiz do projeto.

```powershell
$iso = (Resolve-Path -LiteralPath (Read-Host 'Caminho da ISO americana')).Path
.\tools\build_native.ps1 -Rust -Portable -Iso $iso
```

[O script de compilação](../tools/build_native.ps1) também aceita o caminho pela variável `TWINSANITY_ISO`. Com `-Rust`, `-Portable` e uma ISO indicada, ele prepara o pacote em `native/build-pc/language/portuguese` e informa a pasta ao CMake por `TE_PTBR_DIR`. O executável gerado, `native/build-pc/TwinsanityRust.exe`, aceita `--iso $iso`. A inclusão da imagem completa do disco é uma etapa independente, descrita no guia do projeto.

A compilação confere os recursos gerados e atualiza somente os arquivos que mudaram na pasta reservada ao CMake. Para revisar textos, edite as tabelas `CODE`, `LEVELS`, `AGENT`, `PORT`, `VIDEO`, `HELP` e `MODS` do gerador conforme a tela. Teste uma cópia externa antes de recompilar.

## Testar um pacote externo

Para testar alterações sem embuti-las de novo, use um executável que já tenha suporte aos acentos em português. Execute os comandos abaixo depois de definir `$iso` como no exemplo anterior.

```powershell
$mods = Join-Path (Get-Location).Path ('analysis\idiomas-' + (Get-Date -Format yyyyMMdd-HHmmss))
python -B .\tools\ptbr_menu.py --iso $iso --out $mods
if ($LASTEXITCODE -ne 0) { throw 'Falha ao preparar os menus.' }
& '.\native\build-pc\TwinsanityRust.exe' --iso $iso --mods-dir $mods --text-language portuguese --speech-language english
```

Passe a `--mods-dir` a **pasta que contém** `portuguese`. O programa procura primeiro os pacotes externos. Uma pasta reconhecida com o mesmo identificador pode ocultar a versão embutida, inclusive se o banco externo for incompatível. Sem `--mods-dir`, a pasta padrão de mods fica junto ao arquivo de preferências, salvo configuração específica. Com `--config none`, indique a pasta externa explicitamente.

Ao gerar um pacote externo, [o gerador](../tools/ptbr_menu.py) exige destino explícito e recusa sobrescrever uma subpasta `portuguese` existente. Dentro do projeto, aceita saídas em `analysis` e em `native/build-pc/language`. O banco e a fonte contêm dados derivados do disco. Mantenha esses arquivos e o executável para uso local, fora do controle de versão.

## Como funciona

O gerador confere as assinaturas SHA-256 da fonte e dos dois bancos da edição americana. Aplica a tradução por índice, conserva a ordem das linhas e verifica os símbolos dos botões, os marcadores de substituição e uma estimativa de largura. Os textos usam Latin-1, um byte por letra. O jogo interpreta `~` como quebra de linha.

A fonte americana não cobre as letras acentuadas do português. A ferramenta lê as seis letras de base da fonte do jogo e compõe 13 desenhos com acentos e cedilha, mapeados para 26 caracteres entre maiúsculas e minúsculas. A página suplementar conserva a largura original e reserva oito texels acima da letra sem aumentar o espaçamento entre linhas. O caminho de texto do jogo só consulta essa página para o pacote português ativo e para textos que precisam dela.

Na versão portátil, o CMake grava três recursos binários do Windows. O carregador lê os bytes diretamente em memória.

| Recurso | Arquivo relativo a `portuguese` | Função |
|---|---|---|
| 301 | `mod.json` | Identifica o idioma, o banco e a fonte. |
| 302 | `data/ptbr.bank` | Guarda as seções `Code`, `AgentLab`, `Port` e `Menu`. |
| 303 | `data/ptbr.font` | Guarda a página suplementar e a tabela de caracteres. |

O programa verifica a correspondência dos bancos com o inglês do disco antes de oferecer a tradução. Se a seleção voltar ao inglês, confira as mensagens `language packs` e `language` do registro de inicialização. A opção de diagnóstico `--language-bank 0` força o banco original. Para conferir os acentos, `TE_GFX_DIAG_TEXT=1` registra os glifos e o campo `missing`. Uma contagem zero indica que as letras foram encontradas. Para confirmar legibilidade e alinhamento, ainda é preciso observar as telas, em especial quando um item selecionado aumenta de tamanho.

O PC lê os rótulos de `Menu` em pares separados por tabulação. O cabeçalho identifica a sequência de chaves em inglês pelo SHA-256. Para uma chave desconhecida ou uma versão antiga sem essa seção, o carregador mantém o rótulo que receberia do motor. Os textos de vídeo voltam aos mesmos buffers ao abrir a página. Os de mods são atualizados na mudança de idioma, inclusive quando o jogador já abriu o seletor de fases.

## Por que a escolha de idioma é testada durante o jogo

O motor original usa a ordem dos endereços dos objetos em algumas decisões de colisão. Um aviso do cartão com tamanho diferente mudou o espaço que o jogo reservou para dois textos, o que alterou a posição de uma pedra na fila de colisões em uma caverna. Foi possível reproduzir a diferença com as mesmas entradas no trecho de Nitro Cavern.

O seletor usa a linha estática que ficaria livre na edição com voz única. Os dois bancos originais são lidos na mesma ordem, com os textos traduzidos em tabelas separadas de 8 KiB. A fonte suplementar tem armazenamento próprio. O gerador confere a classe de tamanho de cada texto em blocos de 32 bytes, inclusive durante a montagem de rótulos com valores como o tipo de som. As tabelas `Port` e `Menu` ficam no PC, fora da memória do jogo.

Nos espaços do cartão, o jogo troca cada espaço por uma quebra de linha. Os títulos adaptados têm até três palavras e nenhuma ultrapassa o maior termo do original, de 304 texels. A medição é uma estimativa. A inspeção visual deve incluir o arquivo selecionado, o nome da fase, os ícones, o tempo de jogo, as vidas, os cristais e a porcentagem.

O atlas atual é validado no carregamento. Mudanças no arquivo de fonte exigem nova validação das dimensões, do formato e da assinatura em `graphics_text.cpp`. As mudanças somente de texto preservam esse arquivo.

### Testes

O primeiro comando verifica o pacote local sem iniciar o jogo. O segundo usa um arquivo de preferências temporário, um cartão vazio e comandos de controle. Ele troca de idioma pelo menu nos dois sentidos, abre vídeo e mods sem ativar opções e confirma o idioma nas duas reaberturas. As imagens, os comandos e o relatório ficam sob `analysis/rc06`. Use um diretório novo a cada execução.

```powershell
python -B tools/test_ptbr_bank.py --iso $iso --pack (Join-Path $mods 'portuguese')
python -B tools/test_languages.py --pages --exe '.\PC\Crash Twinsanity.exe'
```

O teste local da RC06 confirmou as 305 posições dos bancos do disco, as 56 entradas do PC, os 26 itens do seletor e a detecção de seis alterações inválidas. Na RC06b, o teste com `--pages` também confirmou as duas trocas de idioma, a reabertura e os rótulos de vídeo e mods. Os registros estão em `analysis/rc06b/languages`.

## Telas de salvamento

O pacote com SHA-256 iniciado por `77b88dd4` ajusta o tamanho do título de cada fase no cartão. O [menu](../native/game/src/game/oleg.cpp) considera a largura da palavra mais longa e o número de linhas. Os contadores conservam o tamanho original.

| Título no primeiro espaço | Versão anterior `d882870f` | Pacote `77b88dd4` |
| --- | --- | --- |
| Laboratório Glacial | A primeira palavra invadia os ícones da fase e das vidas. | A largura medida passou de 128,3 para 79,7 pontos. O nome ficou inteiro, com cerca de 4 pixels livres à esquerda e 19 à direita. |
| Caça ao Bandicoot | A primeira das três linhas encostava na borda da pergunta **Onde deseja salvar?**. | As letras começam 12 pixels mais abaixo. As três linhas ficam entre a pergunta e os contadores. |

Essas medidas vêm de capturas de 512 × 448 com a imagem 16:9 centralizada. Conferimos a seleção antes e depois do destaque no primeiro espaço. A confirmação de substituição, as opções **Sim** e **Não**, os avisos de gravação, leitura e salvamento automático e o botão **Continuar** ficaram legíveis. Os avisos ainda mencionam o console e o cartão de memória do jogo original. Os outros nomes de fase e os demais espaços não passaram pela mesma inspeção visual.

Testamos a leitura direta de uma cópia do cartão anterior e duas gravações a partir da campanha atual, uma sobre cada título da tabela. Cada carregamento começou em outro processo, pelo menu principal. Nos três casos, o arquivo `Bank0.bin` e as cinco imagens do carregamento coincidiram. O cartão mostrou **Laboratório Glacial**, 31 minutos, 16% de progresso, três cristais e 14 vidas extras. A simulação conta 15 vidas com a atual. O jogo devolveu o controle no laboratório no ciclo 3.070.

O [teste visual](../tools/test_save_visual.py) usa NumPy, janela oculta, um pacote com disco embutido e os comandos de `analysis/campaign-start/save.padlog` e `load.padlog`. A opção `--pad-dir` permite indicar outra pasta com essas gravações. Use uma saída nova para cada ensaio. O programa copia o cartão antes de iniciar o jogo, verifica a posição das letras nas capturas e guarda as imagens PPM em `harness` para inspeção visual.

```powershell
$exe = '.\PC\Crash Twinsanity.exe'
$estado = 'analysis/rc06b/campanha-pt/at115800.ps2st'
$anterior = 'analysis/rc06/save-pt/cardsave/mc-SLUS-20909'
$caca = 'analysis/rc06/save-visual/isolado/origem/mc-SLUS-20909'
$qa = 'analysis/rc06b/save-visual-' + (Get-Date -Format yyyyMMdd-HHmmss)
python -B tools/test_save_visual.py --exe $exe --card $anterior --out "$qa/antigo"
python -B tools/test_save_visual.py --exe $exe --state $estado --out "$qa/novo"
python -B tools/test_save_visual.py --exe $exe --state $estado --card $caca --out "$qa/caca"
```

Os relatórios e imagens da verificação local estão em `analysis/rc06b/save-visual/{antigo,novo,caca}`. Os ciclos 116.564 da gravação e 1.910 do carregamento mostram o primeiro espaço selecionado. As imagens anteriores ficam em `analysis/rc06/save-visual`.
