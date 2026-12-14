# Legendas em português do Brasil

Na RC07 as falas deixam espaço para as instruções e para os contadores que o motor já colocou na fila do quadro. O ajuste acompanha a altura da fonte. A sombra da legenda se desloca junto com o texto. Conferimos na trilha a instrução de deslizar e na fazenda a combinação de pontos, cronômetro e fala de Cortex. A dica do dirigível também ficou mais curta para não tocar no indicador lateral.

Em **Options → Game Options → Text Language**, escolha **PT-BR**. As legendas aparecem na parte inferior da tela e acompanham as vozes originais em inglês. Para voltar ao inglês, escolha **Opções → Opções de jogo → Idioma do texto → EN**. Essa escolha também desliga as legendas brasileiras. A [seleção de idioma](pt-br.md) fica salva no perfil em uso.

Nas cenas que permitem avançar, segure **Options** no controle ou **Y** no teclado por cerca de 0,75 s. O indicador de progresso aparece no alto à esquerda. Solte antes de completar para continuar assistindo. O [guia de retomadas](retomadas.md) detalha os limites de cada teste.

Para manter os menus em português e desativar as legendas em uma partida, abra o PowerShell na raiz do projeto e execute

```powershell
$env:TE_CAPTIONS = '0'
& '.\PC\Crash Twinsanity.exe' --text-language portuguese --speech-language english
Remove-Item Env:TE_CAPTIONS
```

## Cobertura da edição americana

O catálogo contém **440 intervalos de legenda** em 96 sequências. Uma sequência pode acompanhar duas cópias idênticas de uma gravação. A contagem inclui os extras com fala, entre eles o vídeo de conclusão e o trailer.

| Origem | Recursos com legenda | Sequências distintas | Intervalos |
|---|---:|---:|---:|
| Banco de voz `AMERICAN.MB` | 58 de 69 | 57 | 231 |
| Vozes curtas das fases | 26 de 33 | 26 | 28 |
| Filmes | 14 de 22 | 13 | 181 |

Os clipes 18 e 19 usam o mesmo áudio. Os filmes `B04_A` e `H04_A` são idênticos. As contagens excluem os recursos classificados como logotipos sem diálogo, música, gritos, risadas, vocalizações, outros efeitos e uma entrada vazia. O catálogo cobre as falas identificadas nesses três grupos. Uma revisão integral de ouvido ainda pode revelar falas adicionais.

A tradução procura manter a preparação e o tempo da piada. Por exemplo, na explicação do Psicótron, Cortex situa uma dimensão entre a nona e a décima primeira. A resposta só aparece na legenda seguinte. Em outra cena, a troca de “minha filha” por “sobrinha” acompanha a hesitação de Cortex. Os nomes das fases e as mensagens de interface ficam no [banco de textos](pt-br.md).

## Exibição e sincronismo

O jogo usa a fonte original com a página adicional de acentos e cedilha. Cada legenda pode ocupar até duas linhas. A marca `~` separa as linhas. A revisão reduziu o pico de leitura de 20,77 para 17,72 caracteres por segundo, preservando os tempos. A legenda mais curta dura 782 ms e a linha mais larga mede 923 texels na fonte. A largura na tela depende da escala de exibição.

O [catálogo](../native/platform/nativeee/host/subtitles_pt.h) define tempos em milissegundos a partir do início de cada gravação. O [leitor](../native/platform/nativeee/host/subtitles.cpp) inclui o instante inicial e exclui o final.

- Nos filmes, o relógio segue o quadro apresentado. Aumentar a taxa de exibição no PC mantém o ritmo do filme de 30 quadros por segundo.
- Nas cenas do motor, a posição vem da amostra em reprodução. As vozes curtas usam o tom de cada clipe. Se houver sobreposição, a legenda ativa do banco de voz tem prioridade.
- Ao acelerar uma cena, o jogo deixa de desenhar as falas. O indicador de pulo funciona também com as legendas desligadas.

### O que foi conferido

Nos relatórios locais de `analysis/rc06/verificacao-audio`, as rotas `resume-pt`, `scenes` e `resume-en` permitiram conferir os casos abaixo. As diferenças medem o tempo do primeiro registro da legenda em relação ao início programado no catálogo. A medição usa o relógio do próprio jogo e áudio virtual. A latência dos alto-falantes e a precisão da tradução em relação à voz exigem uma avaliação separada.

| Trecho | Resultado observado |
|---|---|
| Abertura de Novo Jogo, `H01_A` | As seis legendas entraram nos tempos previstos. Ao pular, a primeira sumiu antes da volta ao jogo. Em inglês, tanto a abertura completa quanto a interrompida ficaram sem legendas em português. |
| Praia e caminho até a primeira arena | As 14 legendas de `A60`, `A63`, `A62`, `A59` e `A25` começaram até 15 ms depois do tempo marcado. |
| Cena completa da primeira arena, `A52` | As 11 legendas começaram com diferenças entre 0 e 15 ms. |
| Presentes na luta, IDs 886 a 891 | A primeira legenda de cada um dos seis clipes começou junto com o som. A segunda frase do ID 890 entrou 13 ms depois da marcação. |

As capturas de desenvolvimento `movie3/harness/frame_005686.thumb.png` e `speech2/harness/frame_006500.thumb.png`, em `analysis/rc06`, mostram uma legenda de duas linhas com o indicador de pulo e uma fala de uma linha na praia. Os textos ficaram dentro da tela nessas duas amostras. Ainda falta conferir visualmente as demais cenas, as resoluções e as sobreposições com a interface.

### Repetir as verificações

Use a ISO americana fornecida e as dependências da [compilação para PC](../README.md). A auditoria dos filmes usa o FFprobe local e prepara `analysis/fmv.json`. Quem já tem esse inventário pode executar diretamente o teste das legendas.

```powershell
$env:TWINSANITY_ISO = (Resolve-Path -LiteralPath (Read-Host 'Caminho da ISO americana')).Path
New-Item -ItemType Directory -Path analysis -Force | Out-Null
python -B tools/audit_movies.py
python -B tools/test_subtitles.py --iso $env:TWINSANITY_ISO
```

O [teste do catálogo](../tools/test_subtitles.py) lê os bancos da ISO, confere os hashes dos 22 vídeos contra o inventário e verifica a associação entre cada gravação e sua sequência. Detecta intervalos sobrepostos ou fora do clipe, glifos ausentes, linhas acima de 935 texels, textos com mais de 63 bytes após a conversão e velocidades superiores a 18 caracteres por segundo. A contagem inclui espaços e a marca de quebra de linha.

Para reproduzir o teste com áudio virtual em uma instalação da RC06, use pastas de saída novas. A suíte `scenes` requer também a gravação local `analysis/campaign-start/new-game.padlog`. Veja o [guia de áudio](audio-remaster.md) para interpretar os relatórios.

```powershell
$exe = '.\PC\Crash Twinsanity.exe'
$destino = 'analysis/legendas-' + (Get-Date -Format 'yyyyMMdd-HHmmss')
python -B tools/test_audio_sync.py --exe $exe --text portuguese --suite resume --out "$destino/resume-pt"
python -B tools/test_audio_sync.py --exe $exe --text english --suite resume --out "$destino/resume-en"
python -B tools/test_audio_sync.py --exe $exe --text portuguese --suite scenes --out "$destino/scenes"
python -B tools/test_caption_frames.py --exe $exe --out "$destino/frames"
python -B tools/test_movie_reset.py --exe $exe --out "$destino/repeticoes"
```

## Abertura na versão instalada

Em 1920 × 1080, com e sem legendas, comparamos oito imagens nos mesmos ciclos. Em cinco falas só os pixels da região do texto mudaram. A frase de duas linhas ocupou a região entre as linhas 911 e 1013, com o indicador de pulo separado no alto à esquerda. As imagens antes da primeira fala, no intervalo e depois do pulo coincidiram pixel a pixel. Os registros estão em `analysis/rc06b/caption-frames`.

O salto da abertura podia interromper um quadro antes do término do preparo da geometria. Agora o renderizador aguarda os trabalhos desse quadro antes de reciclar a memória. Em 12 partidas consecutivas com som virtual e imagem, cada confirmação esperou 455 trabalhos, fechou os três vídeos abertos, apagou a legenda e retomou a música sem travamento. No teste adicional, tanto assistindo quanto pulando o filme, foi possível confirmar o aviso de salvamento e saltar na praia com som. Consulte `analysis/rc06b/movie-reset` e `analysis/rc06b/movie-resume`.
