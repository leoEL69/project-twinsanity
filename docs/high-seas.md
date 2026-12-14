# High Seas após a descida, uma morte e a leitura do cartão

Na RC06b, as três trajetórias testadas devolveram o controle depois da cena de Dingodile. Depois de morrer ou de carregar o jogo, foi possível entrar na segunda área do navio sem repetir a cena. O teste foi feito em **português e inglês** com o pacote de Windows e a edição americana embutida.

## Fim de Slip Slide

Partimos do ciclo 187.580 da campanha de cada idioma, ainda em `l05grind`. As entradas históricas foram mantidas até o ciclo 190.801. A partir daí usamos uma continuação diferente em cada caso. Os números abaixo são ciclos da simulação a 60 Hz.

| Trajetória | Analógico para a esquerda a partir de 187.758 | Entrada em `gpa01` | Cena | Volta ao jogo |
|---|---:|---:|---:|---:|
| `stall`, antigo travamento | Nenhum ciclo | 189.400 | 189.427 | 190.674 |
| `one-tick` | 1 ciclo | 189.326 | 189.352 | 190.600 |
| `pass`, campanha | 27 ciclos | 189.404 | 189.432 | 190.679 |

Todos os percursos cruzaram `l05brawl`. As ações de cena 6261 de Cortex e 6263 de Crash ocorreram uma única vez em cada execução. Na variante de um ciclo, Cortex ainda estava em `l05brawl` ao iniciar a ação. Crash já estava em `gpa01`. A cena terminou normalmente, com 17 vidas nas três trajetórias.

O [registro da falha anterior](validacao.md) explica o que acontecia quando o roteiro de Cortex ficava suspenso. Na RC06b, o início de `Watching` na rota `stall` ocorreu em 189.427. O início em 189.359 pertence à reprodução antiga da falha.

## Três continuações

**Gravar e carregar.** Na rota `stall`, abrimos a pausa em 190.840 e salvamos pelo menu. Comparamos o arquivo `Bank0.bin` com o de uma segunda execução da mesma rota até 192.832, sem abrir o menu. Os arquivos diferiram. Outro processo abriu uma cópia do cartão gravado diretamente pelo menu do jogo, sem usar um estado de teste. O hash do arquivo permaneceu igual ao da gravação manual. Após o aviso inicial, Crash voltou ao controle em 3.070 com 17 vidas e entrou em `gpa02` em 4.518.

Durante a leitura do cartão, entre os ciclos 2.467 e 3.002, a sonda registrou `dead 1` com mapa ausente e estado `LoadingLevel`. O verificador trata esse intervalo separadamente. Exige a ausência de reinício e de perda de vida, além de um personagem ativo depois do carregamento. Assim, o intervalo sem personagem válido não entra na contagem de mortes.

**Morrer e tentar de novo.** Na rota `one-tick`, a continuação da campanha levou Crash a uma caixa de Nitro em 191.693. A morte apareceu em 191.694, as vidas passaram de 17 para 16 em 191.825 e o jogo devolveu o controle em 191.864. A nova tentativa entrou em `gpa02` em 193.308. A cena de Dingodile não se repetiu.

**Prosseguir até N. Gin.** Na rota `pass`, a gravação percorreu as dez primeiras áreas do navio sem morrer. Os três eventos de N. Gin ocorreram em 207.825, 209.386 e 210.994. O evento final ocorreu em 211.268 e a fuga da morsa começou em 212.438 com 18 vidas.

## Comparação entre as compilações

Repetimos as dez execuções após o ajuste dos nomes no cartão. As 44.803 amostras de jogador em português coincidiram com as do inglês, incluindo a execução de controle sem abrir o menu. Comparando a RC06b com a RC06 anterior, os 89.606 registros de posição, câmera, estado e vidas dos dois idiomas coincidiram linha por linha. Os dez arquivos de comandos e os dez arquivos finais `Bank0.bin` também coincidiram com os respectivos arquivos anteriores. A comparação fica em `analysis/rc06b/high-seas/comparison.json`.

O pacote RC06b tem SHA-256 `77b88dd4cc5b47fbc63362a6956f9dde1795f3f05af5aa00f72870c055f0cbb6`. Para cada idioma, a campanha gerou seu próprio estado `at187580.ps2st` com esse pacote. O jogo usou apenas cartões isolados. As execuções foram determinísticas, sem janela, áudio ou controles físicos. O uso de um cartão antigo de jogador, a leitura visual dos nomes no menu e a apresentação em tempo real ficam fora desta medição.

## Como repetir

O [verificador](../tools/test_highseas_resume.py) usa os comandos de `analysis/campaign-start/softlock`, os arquivos `new-game.padlog`, `save.padlog` e `load.padlog` em `analysis/campaign-start`, os estados e cartões de `analysis/rc06b/campanha-pt` e `campanha-en` e as duas continuações em `analysis/rc06/high-seas/routes`. A preparação dessas continuações usou navegação assistida. As dez execuções de prova usam apenas entradas de controle gravadas. O relatório local fica em `analysis/rc06b/high-seas/suite/report.json`.

O verificador confere a assinatura dos comandos das cinco rotas e exige posições consecutivas, inclusive durante o carregamento pelo cartão. Em um ensaio de integridade com os registros originais, rejeitou 15 alterações simuladas em memória. Entre elas estavam uma troca de botão, uma amostra repetida, a perda da ação de Cortex e uma morte durante a partida. A lista está em `analysis/rc06b/high-seas/integrity.json`.

Para conferir os registros atuais, use o primeiro comando. Para repetir a simulação, use o segundo com uma pasta nova. Ambos partem da raiz do projeto.

```powershell
$rc = 'analysis/rc06b'
$exe = 'PC/Crash Twinsanity.exe'
$rotas = 'analysis/rc06/high-seas/routes'
python -B tools/test_highseas_resume.py --exe $exe --campaigns $rc --routes $rotas --out "$rc/high-seas/suite" --inspect --recorded-exe "$rc/pacote/Crash Twinsanity.exe"
python -B tools/test_highseas_resume.py --exe $exe --campaigns $rc --routes $rotas --out "$rc/high-seas/nova-execucao"
```

A opção `--recorded-exe` identifica o caminho de teste que ficou nos registros antes da instalação. O verificador calcula o hash do executável instalado e exige que o relatório original coincida por inteiro. Ao trocar de compilação, gere os estados de campanha novamente com o binário correspondente.
