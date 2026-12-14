# Áudio da edição americana no PC

## Retomada das falas na RC07

O treino podia perder uma fala que já estava preparada ao gravar o estado. Na restauração, a seção de áudio tentava buscar o trecho no disco antes de o serviço de arquivos recuperar os seus identificadores. O registro do áudio agora garante a presença do serviço de arquivos e a ordem de restauração. O formato do cartão continua igual.

No ensaio do primeiro chefe, a comparação entre a abertura desde o título e o treino salvo no ciclo 18.030 encontrou os mesmos 1.808.800 pares de amostras, 24 imagens e 11 falas legendadas. O registro da correção está em `analysis/rc07/filmes/cenas.json`. A revisão de arte usa o sinal estéreo de 48 kHz produzido pelo jogo. Uma medição gravada nesse ponto não mede a latência nem a qualidade do alto-falante.

A [análise da mixagem](../analysis/rc07/filmes/mix.json) da rota gravada leu 441.939.200 pares de amostras desde a abertura até o retorno ao laboratório. Todas as 139 visitas tiveram áudio. O pico chegou a 1,0 nos dois canais, sem valores acima de 1,0 em módulo. Esses dados permitem localizar trechos silenciosos e picos. A qualidade das vozes e o equilíbrio entre fala e música ainda requerem escuta. Os 14 filmes da rota tiveram áudio idêntico ao do disco. As diferenças de tempo na saída de um filme estão na [validação](validacao.md).

## Base da RC06

O leitor de filmes agora conserva os pacotes de áudio que aparecem depois da última imagem MPEG. Os testes também cobrem o relógio das vozes curtas, a reação aos comandos e a volta da música após uma morte. A saída de teste foi o dispositivo virtual SDL. A escuta em alto-falantes, a latência física do controle e a comparação auditiva com um PS2 seguem pendentes.

## Som no fim dos filmes

No disco americano, os 22 PSS contêm pacotes de áudio depois do marcador de fim da sequência de vídeo (B7). O [demultiplexador](../native/engine/engine/ipu/hle/pss_demux.cpp) parava nesse marcador. O [cliente de filmes](../native/engine/engine/platform/ps2e/ps2e_movie.cpp) agora usa o modo KeepAudio. A imagem ainda termina em B7. Os pacotes de áudio seguintes podem ser lidos até o fim do programa (B9) ou do arquivo. Não há espera pelo esvaziamento da fila de áudio para mudar de cena. Os demais clientes mantêm o comportamento original.

O [teste isolado dos filmes](../tools/test_audio_movie.py) usou blocos de 131.072 e de 2.053 bytes. A segunda medida força divisões de pacotes fora da fronteira de setor. O teste passou nas duas divisões. Comparou os bytes de vídeo enviados ao decodificador, o momento em que o vídeo termina em cada sequência de blocos e o PCM estéreo do leitor com uma extração independente. Conferiu também os 27.032 quadros com o [inventário](../analysis/fmv.json).

| Medida a 48 kHz | Pares estéreo |
| --- | ---: |
| Leitura interrompida em B7 | 43.189.760 |
| Leitura dos corpos de áudio completos | 43.271.168 |
| Pares recuperados dentro da duração das imagens | 58.880 |
| Pares além da duração das imagens | 22.528 |

Os 58.880 pares somam 1,227 s nos 22 vídeos. A perda por vídeo era de 27 a 71 ms. Parte dos trechos contém silêncio. Em H01_F o pico absoluto recuperado foi 2.491 em 32.768. O excedente de 300 ms em H04_DB chega a 95 em 32.768, os 81 ms em COMPLETE são zeros e os 35 ms em H02_N chegam a 420 em 32.768. A duração visual continua limitando a reprodução. Esses resultados medem o áudio disponível até o último quadro.

Na execução de AV3 com os logotipos e abertura completos, os **2.694.400 pares estéreo** do mixer foram idênticos aos da mídia em ambos os canais. Antes da correção, o contador registrava 2.687.488 pares nas mesmas 1.685 imagens. As seis entradas de legenda de H01_A começaram no tempo especificado em milissegundos.

| Filme | Primeiro ciclo de áudio | Pares conferidos |
| --- | ---: | ---: |
| VIVENDI | 530 | 324.800 |
| TTIDENT | 949 | 576.000 |
| H01_A | 3.709 | 1.793.600 |

## Falas e efeitos

O [teste dos bancos](../tools/test_audio_banks.py) lê 135 arquivos RM2 e os índices MH. A tabela de recursos do jogo usa o bloco 10, subseção 6 para efeitos e 7 para as vozes localizadas da edição americana. As amostras começam após a tabela de descritores, de acordo com SoundTableQueueSamples e GameSound::Read. O teste verificou que cada repetição de um mesmo ID contém os mesmos bytes e o mesmo tom.

| Origem | Entradas testadas |
| --- | ---: |
| Efeitos de fase | 804 IDs |
| Vozes curtas de fase | 33 IDs em 231 ocorrências |
| AMERICAN.MB | 69 posições distintas, com 66 a 32 kHz, duas a 48 kHz e uma a 18 kHz |
| MUSIC.MB | 3 posições mono com cabeçalho MSVp, incluindo uma repetida em AMERICAN.MB |

O [teste nativo das vozes](../tools/test_audio_banks.cpp) reproduziu uma passagem de cada entrada à velocidade base e comparou 84.597.035 pares estéreo com o caminho escalar do port, sem divergência. Conferiu a posição a cada bloco de até 800 pares, uma pausa de 16.000 pares com restauração do estado e o fim na amostra calculada. Essa prova compara duas implementações do port. Ela não cobre a música estéreo intercalada nem a combinação de todos os efeitos em cada fase.

No [serviço de áudio](../native/platform/nativeee/host/audio_service.cpp), SpeechEffectPosition identifica os 33 clipes pela tabela de IDs e tamanhos, separada dos efeitos comuns. Calcula o tempo usando o cursor ADPCM e o tom de autoria. Desconsidera o último bloco de preenchimento, pois os 33 têm o marcador de fim no penúltimo bloco. Ignora vozes pausadas ou encerradas. Se houver sobreposição, devolve a voz menos avançada no relógio de autoria. O [sistema de legendas](../native/platform/nativeee/host/subtitles.cpp) dá prioridade à fala transmitida pelo banco principal. Vocalizações sem fala e efeitos podem ficar sem legenda. Não há dublagem em português.

## Medições com o jogo

O [teste de sincronismo](../tools/test_audio_sync.py) inicia partidas com cartões e diretórios de mods separados. Grava o mixer antes da fila em mix.f32 e a saída da chamada SDL em sdl.f32. Também gera WAVs de 16 bits para revisão local. Cada ciclo NTSC-U representa 800 pares a 48 kHz. As execuções determinísticas são aceleradas, portanto o arquivo do mixer é a referência nesses testes. O dispositivo virtual não acompanha a simulação acelerada.

Nos três percursos da praia na versão optic, os prefixos do mixer coincidiram até o comando. A diferença entre ficar parado e saltar começa 1.661 pares após a entrada. Entre saltar e acrescentar um giro, começa 1.877 pares após a segunda entrada.

| Ação | Ciclo do comando | Primeiro efeito | Primeira diferença no mixer |
| --- | ---: | --- | ---: |
| Salto | 2.710 | IDs 137 e 104 em 2.712 | 34,604 ms |
| Giro | 2.860 | ID 134 em 2.862 | 39,104 ms |

Os dois percursos em tempo real dispararam os mesmos efeitos nos mesmos ciclos. Para testar a apresentação a 120 FPS sem janela, o roteiro ativa a thread de renderização e a interpolação. O primeiro ensaio, audio1, detectou que apenas selecionar 120 deixava a saída sem interpolação. A nova execução, audio2, registrou 57,6 FPS na média geral no modo 60 e 119,9 FPS com 2.860 quadros interpolados no modo 120.

O teste procurou trechos de 192 pares idênticos no arquivo devolvido pela SDL. A distância da posição já consumida até a posição encontrada foi de 75,3 e 74,7 ms no modo 60 e de 26,7 e 41,3 ms no modo 120, respectivamente para salto e giro. A SDL virtual teve preenchimentos e descartes de fila distintos nas duas partidas. Esses valores representam a fila observada em cada execução. Não permitem atribuir a diferença à taxa de apresentação ou estimar a latência no dispositivo do jogador.

### Cenas e eventos em AV3

- O percurso de 23.000 ciclos registrou 1.239 chamadas de efeito aceitas. Não houve duas chamadas com os mesmos ciclo, ID, grupo, volumes, tom e número de repetições. A caixa TNT no ciclo 13.717 pediu o ID 14 em dois grupos diferentes, 1 e 4. Mantivemos os dois pedidos. Houve também efeitos no ciclo de ativação do detonador e das três caixas Nitro seguintes.
- O tutorial tocou a fala de posição 0xABE800 por 5.183 ms. A duração calculada pelo tom era 5.173 ms. A posição do som é verificada a cada ciclo de 16,67 ms.
- A primeira arena iniciou a fala 0x944800 no ciclo 18.380. O comando de pular no ciclo 18.501 a interrompeu no 18.522, antes da volta ao jogo. Sem o comando, o fim natural ocorreu após 36.733 ms para 36.725 ms calculados. As 11 legendas desse trecho começaram com até 15 ms de diferença em relação aos tempos do catálogo.
- Na luta, os efeitos de voz 886 a 891 acionaram sete legendas. Cada primeira legenda apareceu no início do clipe. A segunda do ID 890 entrou 13 ms depois do tempo de autoria.
- No percurso para o mar ocorreram duas mortes, nos ciclos 2.793 e 3.227. O efeito 200 tocou no ciclo seguinte em ambos os casos. Houve pausa, reinício, retomada da música e volta ao controle.

### Falha observada ao pular a abertura na AV3

Na versão AV3, segurar Options do ciclo 3.990 ao 4.060 em H01_A causou duas falhas intermitentes em oito tentativas equivalentes. A primeira retornou 0xC0000005 no ciclo 4.041 e a segunda 0xC0000374 no 4.040. As duas ocorreram na volta de Movie para StartingPlay, após o indicador de pulo e a legenda desaparecerem. O ponto em que o registro terminou não determina a causa. Seis tentativas na versão clock passaram. A repetição bem-sucedida por si só não demonstra correção. Este caso é distinto do pulo da fala da arena.

## Verificação integrada da RC06

Os testes usaram o executável de desenvolvimento `analysis/rc06/integrada/TwinsanityRust.exe` com a ISO americana separada. O SHA-256 do executável foi `924e6fdb4869fee56c6306481bd168d85fc13b4fd0a7bba7aae6408691a3d70f`. As 15 partidas dos relatórios `release`, `scenes`, `skip`, `resume-pt` e `resume-en` passaram nas 222 verificações individuais. Os relatórios ficam em `analysis/rc06/verificacao-audio`.

O salto e o giro alteraram a saída do mixer em 34,604 e 39,104 ms, respectivamente. Tanto a 60 quanto a 120 FPS, os dois efeitos dispararam dois ciclos depois dos comandos e chegaram à saída virtual da SDL. As médias sem janela foram 57,6 e 119,9 FPS, incluindo os carregamentos. O modo 120 gerou 2.836 quadros interpolados. Os ensaios com dispositivo virtual não medem o atraso entre apertar o botão físico e ouvir o som.

O teste `resume` compara a abertura assistida e a pulada. Nas quatro partidas com registro de geometria, duas em português e duas em inglês, o aviso de salvamento automático pausou o jogo dois ciclos após o primeiro estado jogável. O roteiro confirma o aviso com X e usa X novamente para saltar na praia.

| Marco em ciclos da simulação | Assistir | Segurar Options |
| --- | ---: | ---: |
| Primeiro estado jogável | 5.958 | 4.043 |
| Aviso de salvamento | 5.960 | 4.045 |
| Volta ao jogo após confirmar o aviso | 6.129 | 4.214 |
| Liberação do áudio | 6.130 | 4.215 |
| Início da segunda faixa de música | 6.162 | 4.247 |
| Efeitos do salto, IDs 137 e 104 | 6.194 | 4.279 |

Na rota com Options, os 262.400 pares estéreo de H01_A até o ciclo 4.036 coincidiram com a mídia. Os seis ciclos seguintes ficaram em silêncio. Em português, a legenda saiu antes da transição para StartingPlay. Em inglês, o texto em português permaneceu desligado. A reprodução integral conferiu os 1.793.600 pares do filme. Ambas as rotas conferiram também os 900.800 pares dos logotipos. Depois do aviso, os comandos de música e os efeitos do salto respeitaram os mesmos intervalos nas duas rotas. Há variações de tom nos efeitos, por isso a comparação exata de amostras se limita aos vídeos.

Em cada partida com Options, o [renderizador](../native/platform/nativeee/host/graphics.cpp) confirmou o término de 455 trabalhos de geometria antes de reutilizar os buffers. A mensagem apareceu antes do ciclo 4.040 e não ocorreu nas duas aberturas completas. O contador mede trabalhos conferidos pelo renderizador. Alguns já podem ter terminado quando a rotina foi chamada. O [teste de repetição](../tools/test_movie_reset.py) cobre a saída do filme em várias partidas.

A suíte `scenes` repetiu os 1.239 efeitos da rota com comandos, a interrupção da fala na arena, as 11 legendas da cena assistida com desvio máximo de 15 ms e as duas mortes no mar com o efeito 200 no ciclo seguinte. Os testes isolados dos bancos e dos 22 filmes deram as mesmas contagens das tabelas acima, inclusive com os blocos de 2.053 bytes.

## Como reproduzir

Os testes usam Windows x64, Python 3.11 com NumPy, o Clang local e as bibliotecas FFmpeg da compilação de PC. Use caminhos novos para as saídas. O exemplo em PowerShell considera a variável de ambiente TWINSANITY_ISO apontando para o disco NTSC-U e um executável com suporte a TE_AUDIO_EVENTS. O teste dos filmes exige o inventário de vídeo. Se ele ainda não existir, o primeiro comando após as variáveis usa o ffprobe local para criá-lo.

~~~powershell
$iso = $env:TWINSANITY_ISO
$exe = "PC/Crash Twinsanity.exe"
if (!(Test-Path -LiteralPath 'analysis/fmv.json')) {
    New-Item -ItemType Directory -Path 'analysis' -Force | Out-Null
    python -B tools/audit_movies.py
}
python -B tools/test_audio_movie.py --iso "$iso" --out analysis/qa-som/filmes.json
python -B tools/test_audio_movie.py --iso "$iso" --chunk 2053 --out analysis/qa-som/divisoes.json
python -B tools/test_audio_banks.py --iso "$iso" --out analysis/qa-som/bancos.json
python -B tools/test_audio_sync.py --iso "$iso" --exe "$exe" --text portuguese --suite release --out analysis/qa-som/release
python -B tools/test_audio_sync.py --iso "$iso" --exe "$exe" --text portuguese --suite scenes --out analysis/qa-som/cenas
python -B tools/test_audio_sync.py --iso "$iso" --exe "$exe" --text portuguese --suite skip --out analysis/qa-som/pulo
python -B tools/test_audio_sync.py --iso "$iso" --exe "$exe" --text portuguese --suite resume --out analysis/qa-som/retorno-pt
python -B tools/test_audio_sync.py --iso "$iso" --exe "$exe" --text english --suite resume --out analysis/qa-som/retorno-en
~~~

A sequência release inclui effects, paced, movies e speech. A sequência scenes reúne story, boss e water. Para speech, story e boss, o roteiro lê analysis/campaign-start/new-game.padlog ou o caminho fornecido em --pad. Para uma rota própria, use --suite route --pad seguido do arquivo de comandos e --stop seguido do ciclo final. O modo --inspect refaz os relatórios de uma saída existente sem abrir o jogo. Fornecer a ISO permite verificar o PCM diretamente contra a mídia ao assistir ao filme ou pular a abertura.

Na investigação local da RC06, os relatórios numéricos estão em analysis/rc06/audio-audit e os percursos em audio1 a audio8. As capturas e os arquivos de áudio contêm material derivado do disco. Mantenha-os apenas no computador de teste.
