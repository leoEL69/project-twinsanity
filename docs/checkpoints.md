# Pontos de retorno do seletor de fases

O seletor reúne 31 destinos de jogo, além da tela inicial e dos créditos. Em 27 destinos há também pontos de retorno. O catálogo cobre as **151 caixas de retorno** distribuídas por 95 salas do disco NTSC-U. Madame Amberly, a saída do Psychotron, o dirigível e o laboratório da Ilha Twinsanity têm apenas a entrada.

As opções de início incluem os 24 destinos da lista `Startup\LevelSelect.txt` do disco. Totem Hokum começa no trecho das abelhas. A praia de Totem, o trono de Cortex, o cais da ilha, Henchmania, o dirigível, as salas de Cortex e o laboratório da Ilha Twinsanity têm entradas próprias. Na aldeia, a entrada de Tikimon leva à aproximação da arena após a volta de Totem.

## Como jogar na RC12

Após vencer o último chefe, abra **Opções → Mods → Escolher fase** no título ou na pausa. O cartão também reconhece um jogo salvo com a história no estágio 24. Abrir os créditos pelo seletor ou chegar ao estágio 23 não libera o recurso. O jogo mantém a indicação de conclusão no cartão. A exceção da instalação de teste é local e só vale no título e na partida do espaço indicado.

Selecione o capítulo e confirme **Início da fase** ou um ponto numerado. A lista usa a página, a fonte, a seleção e o comando de voltar do menu do jogo. O aviso **Salvamento manual** indica que a visita suspende a gravação automática. Para registrar a posição, use **Salvar jogo** na pausa, escolha o espaço e confirme. Escolher um espaço ocupado pode substituir a partida anterior. Para voltar à campanha, use **Carregar jogo**. O antigo cartão de prática fica preservado no disco.

O [teste de menu](../analysis/rc12/mods/report.json) cobre o título, a pausa, o bloqueio, a confirmação de gravação, o cancelamento e a retomada. O [teste de rotas](../analysis/rc12/rotas/report.json) verificou 41 seleções no executável da RC12, cobrindo os 31 destinos jogáveis, o último ponto de cada uma das 27 listas e dez inícios. Os 41 cartões permaneceram idênticos. Na saída do Psychotron, o corredor de passagem é `ptexit` e a instância do jogador fica na sala conectada `psycho`.

Para repetir essas duas verificações, use pastas novas.

```powershell
python -B tools/test_mod_checkpoints.py --exe "PC/Crash Twinsanity.exe" --out analysis/rc12/novo-menu
python -B tools/test_checkpoint_menu_routes.py --exe "PC/Crash Twinsanity.exe" --out analysis/rc12/novas-rotas
```

## Como o catálogo identifica cada caixa

O carregamento usa o caminho da sala e o número persistente da instância, chamado `place`. O número é atribuído a cada objeto persistente na ordem em que o jogo lê todas as camadas do cenário. Contar apenas as caixas produziria números incorretos. Por exemplo, a segunda caixa de Nitro está na camada 5 de `nitrocav`, com `place = 4`.

| Tipo no jogo | Quantidade |
| --- | ---: |
| `CHECKPOINTCRATE` | 117 |
| `LEVELCRATE` | 29 |
| `INVISIBLE_CHECKPOINT_CRATE` | 5 |

Cada par de sala e `place` aparece uma única vez em `native/platform/nativeee/host/checkpoint_catalog.h`. Salas e arenas podem ter caixas próximas, com identificadores diferentes. O jogo distingue essas instâncias. Há 92 pontos de Crash sozinho, 42 de Crash acompanhado por Cortex, 11 de Nina e 6 de Cortex sozinho.

`Count(row)` informa a quantidade, e `At(row, index)` escolhe um ponto com índice começando em zero. `Start(row)` fornece dados adicionais para os chefes Mecha-Bandicoot, Tikimon, Madame Amberly, Gêmeos do Mal e para o dirigível. As outras entradas usam os dados de `mod_level_select.cpp`. O valor `0xffff` pede a entrada original da sala. Os textos em português usam Latin-1 na interface do jogo.

Cada ficha inclui personagem, acompanhante, modo da dupla, área atual, estágio da história e última área aberta. A gravação da campanha em `analysis/rc07/arte43/stderr.log` mostra todas as 151 instâncias e o bit de ativação em 143 delas. Os seis campos foram observados na sala correspondente em 149 casos. Para os dois pontos do cais `shipent`, o perfil foi inferido da ligação entre o laboratório e o navio e conferido por carga independente.

## Verificação local

Na raiz do projeto, o comando abaixo lê o catálogo, o índice `analysis/archive.tsv`, o arquivo `original/CRASH6/CRASH.BD` e o registro da campanha. Gera `catalog.json` sem iniciar o jogo.

```powershell
python -B tools/test_checkpoint_catalog.py --out analysis/rc12/checkpoints
```

Para repetir as cargas, use uma pasta nova com `--play`. A ferramenta cria uma cópia independente do cartão de testes de `analysis/native-baseline` por opção, por meio de `native/tools/warp_save.py`. Executa um jogo por vez, com janela oculta, sem renderização, áudio ou leitura dos controles. O executável pode incluir o disco ou receber o caminho por `--iso`.

```powershell
python -B tools/test_checkpoint_catalog.py --out analysis/rc12/nova-serie --play --restarts --exe "PC/Crash Twinsanity.exe"
python -B tools/test_checkpoint_catalog.py --out analysis/rc12/checkpoints --verify-only --restarts --exe "analysis/rc11/pacote/Crash Twinsanity.exe"
```

`--verify-only` relê os registros da série sem abrir o jogo. O arquivo `report.json` compara a posição em `StartingPlay` com a da caixa, antes que a física ou a dupla desloque o jogador. Confere os seis campos, a presença da caixa e do seu bit de ativação, a entrada em `Playing` e a retomada depois de dispensar o aviso de carga. Uma cena iniciada imediatamente gera uma segunda execução mais longa, com ambos os resultados no relatório.

`--restarts` prolonga também os casos em que o jogador morre por ficar parado. A ferramenta procura a sequência `Restarting → StartingPlay → Playing` e confere a sala, a posição e os dados de progresso no reaparecimento.

No pacote RC11, as 151 cargas chegaram ao jogo e as posições registradas diferiram das posições do disco em no máximo 0,000147 unidade. Duas caixas iniciaram cenas imediatamente, na trilha de Jungle Bungle e no navio. Após essas cenas o jogo retomou o controle. Foram observados 15 retornos em oito pontos com queda ou ataque durante o teste parado, entre eles o quinto telhado de Nina e os dois trechos de descida com Cortex. A sala, a posição e os seis campos coincidiram em todos os retornos.

Essas cargas exercitam o mecanismo de retorno do jogo. A navegação do seletor, a campanha inteira a partir de cada caixa e o estado individual de todos os quebra-cabeças exigem testes próprios. O teste isolado `native/platform/nativeee/tests/test_checkpoint_catalog.cpp` cobre os limites e a unicidade das fichas sem precisar do disco.
