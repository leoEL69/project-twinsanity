# Menus em português do Brasil

Na edição americana **SLUS-20909, versão 2.00**, abra **Options → Game Options → Text Language** e selecione **PT-BR**. Para voltar, escolha **Opções → Opções de jogo → Idioma do texto → EN**. A mudança pelo menu recarrega os textos e, quando a gravação das preferências está ativa, registra a escolha no arquivo do perfil atual. Os atalhos Jogar em PT-BR e Modo leve usam preferências separadas e compartilham o cartão da campanha. O áudio permanece em inglês.

Use esquerda ou direita no direcional para alternar. O texto muda imediatamente. Aperte Triângulo duas vezes para voltar ao menu principal. Na próxima abertura, use o mesmo perfil para conservar a escolha.

O programa oferece PT-BR quando encontra o pacote embutido ou uma cópia externa compatível. Uma instalação nova começa em inglês. Para escolher o idioma na inicialização de uma instalação que já inclui o pacote e o disco, execute na raiz do projeto, em PowerShell.

```powershell
& '.\PC\Crash Twinsanity.exe' --text-language portuguese --speech-language english
```

Use `--text-language english` para iniciar em inglês. Os mesmos nomes servem para as chaves `game.text_language` e `game.speech_language` do arquivo de preferências. A seleção de idioma dispensa `--mod` e mantém o cartão de memória normal do jogo.

## O que foi traduzido

| Parte | Cobertura desta versão |
|---|---|
| Interface original | 166 das 205 entradas de `Code` foram alteradas. Incluem o título, o menu principal, opções, pausa, avisos de controle e disco, mensagens de salvar e carregar, além de títulos das galerias. |
| Fases e diálogos | Os nomes das fases continuam em inglês. O pacote preserva as 100 entradas de `AgentLab`, inclusive as falas. |
| Vídeos e voz | As faixas de áudio, os vídeos, as imagens de título e os créditos originais permanecem intactos. Não há dublagem nem legendas novas para as cenas. |
| Recursos do PC | A edição americana mostra um seletor de idioma do texto. Há uma única faixa de voz disponível. Ainda há rótulos em inglês nas opções gráficas adicionais e na página de mods. |

A contagem de entradas se refere às linhas do banco. Vários títulos de galeria compartilham um texto e mudam apenas o número. Essa contagem não mede a porcentagem traduzida da história.

## Embutir o pacote no executável do Windows

Prepare as fontes e as dependências conforme o [guia do projeto](../README.md). Use a sua cópia americana. Os exemplos usam caminhos relativos à raiz do projeto.

```powershell
$iso = (Resolve-Path -LiteralPath (Read-Host 'Caminho da ISO americana')).Path
.\tools\build_native.ps1 -Rust -Portable -Iso $iso
```

[O script de compilação](../tools/build_native.ps1) também aceita o caminho pela variável `TWINSANITY_ISO`. Com `-Rust`, `-Portable` e uma ISO indicada, ele prepara o pacote em `native/build-pc/language/portuguese` e informa a pasta ao CMake por `TE_PTBR_DIR`. O executável gerado, `native/build-pc/TwinsanityRust.exe`, aceita `--iso $iso`. A inclusão da imagem completa do disco é uma etapa independente, descrita no guia do projeto.

A compilação confere os recursos gerados e atualiza somente os arquivos que mudaram na pasta reservada ao CMake. Para revisar textos, edite a tabela `CODE` no gerador e teste uma cópia externa antes de recompilar.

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
| 302 | `data/ptbr.bank` | Guarda as seções `Code` e `AgentLab`. |
| 303 | `data/ptbr.font` | Guarda a página suplementar e a tabela de caracteres. |

O programa verifica a correspondência dos bancos com o inglês do disco antes de oferecer a tradução. Se a seleção voltar ao inglês, confira as mensagens `language packs` e `language` do registro de inicialização. A opção de diagnóstico `--language-bank 0` força o banco original. Para conferir os acentos, `TE_GFX_DIAG_TEXT=1` registra os glifos e o campo `missing`. Uma contagem zero indica que as letras foram encontradas. Para confirmar legibilidade e alinhamento, ainda é preciso observar as telas, em especial quando um item selecionado aumenta de tamanho.

## Por que a escolha de idioma é testada durante o jogo

O motor original usa a ordem dos endereços dos objetos em algumas decisões de colisão. Um aviso do cartão com tamanho diferente mudou o espaço que o jogo reservou para dois textos, o que alterou a posição de uma pedra na fila de colisões em uma caverna. Foi possível reproduzir a diferença com as mesmas entradas no trecho de Nitro Cavern.

O seletor usa a linha estática que ficaria livre na edição com voz única. Os dois bancos originais são lidos na mesma ordem, com os textos traduzidos em uma tabela separada. A fonte suplementar tem armazenamento próprio. O gerador confere a classe de tamanho de cada texto em blocos de 32 bytes. O teste de navegação troca de idioma duas vezes com o direcional e confirma a preferência nas duas reaberturas.

O atlas atual é validado no carregamento. Mudanças no arquivo de fonte exigem nova validação das dimensões, do formato e da assinatura em `graphics_text.cpp`. As mudanças somente de texto preservam esse arquivo.

```powershell
python -B tools/test_languages.py
```
