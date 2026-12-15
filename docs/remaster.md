# Crash Twinsanity • port para PC e remaster

O objetivo é jogar nativamente no Windows com teclado, mouse ou controle, preservando o estilo, o humor e o ritmo do original. A [validação](validacao.md) separa campanhas gravadas, testes de retomada e medições com imagem e som.

## Estabilidade na RC14

- [x] Suavizar o enquadramento em saltos, passagens estreitas e transições de canto.
- [x] Corrigir o escurecimento intermitente das superfícies com reflexo nos quadros interpolados.
- [x] Reduzir conversões de vértices e chamadas de desenho no Windows. [Conferir desempenho](desempenho.md).

## Remaster HD na RC13

- [x] Separar **Texturas** e **Resolução** em **Opções de vídeo**, com limite de 16× e troca durante a partida.
- [x] Adicionar **Bicúbico** e **Nítido** ao filtro de ampliação.
- [x] Melhorar os contornos do logo, das ilustrações de fase e dos ícones com os desenhos de origem.
- [x] Ajustar a câmera no percurso de *Totem Hokum*, na saída de portas e nos quadros interpolados. [Comparar](../analysis/rc13/comparacao.html).

## Remaster HD na RC12

- [x] Oferecer o início da fase e os [pontos de retorno](checkpoints.md) pelo menu do jogo em português e inglês.
- [x] Liberar Mods após a vitória final e manter uma exceção local para a partida de teste.
- [x] Suspender a gravação automática ao escolher uma fase e permitir salvar pela pausa.
- [x] Ampliar [texturas e interface](texturas.md) até 16× por eixo conforme o material. [Comparar o menu e a abertura](../analysis/rc12/Comparar%20RC12.html).
- [x] Aplicar apenas upscale aos [vídeos do disco](fmv-remaster.md), preservando as cenas, o áudio e as legendas.
- [x] Detectar a frequência do monitor e otimizar a interpolação. A [medição de desempenho](desempenho.md) distingue a taxa de apresentação do relógio de jogo.

## Remaster HD na RC11

- [x] Manter a animação e as expressões ao refinar as curvas e a luz dos [modelos](modelos.md).
- [x] Tratar 34 páginas de [personagens e acessórios](texturas.md), incluindo o uniforme, os olhos e as mãos de Nina e o figurino de Cortex nos diálogos.
- [x] Estabilizar a direção da [câmera de acompanhamento](camera.md) em uma quina e ao se afastar dela. Conferir separadamente a imagem e o movimento com o analógico.
- [x] Preservar a distância e permitir o olhar pelo analógico na travessia com as abelhas.
- [x] Conferir a [interface de Totem Hokum](../analysis/rc11/Detalhes%20RC11.html) e os [vídeos do disco](fmv-remaster.md) em alta resolução.
- [x] Comparar [dez recortes](../analysis/rc11/Comparar%20RC11.html) e [dois percursos em movimento](../analysis/rc11/movimento/C%C3%A2mera%20em%20movimento.html).

## Remaster HD na RC10

- [x] Refinar as [expressões de Crash e Cortex](modelos.md) e tratar [27 páginas de personagens](texturas.md) conforme o material e o recorte.
- [x] Antecipar a [saída lateral da câmera](camera.md) antes do contato com a parede. Verificar o caminho em movimento nas passagens do corredor e do batente.
- [x] Integrar [câmera, botões, teclado e mouse](controles.md) às telas de Opções do jogo. Guardar ajustes por perfil e relê-los ao entrar nas opções depois de carregar um estado.
- [x] Conferir a [galeria da RC10](../analysis/rc10/Comparar%20RC10.html) e o [comparador de câmera](../analysis/rc10/movimento/C%C3%A2mera%20em%20movimento.html) com capturas locais.

## Remaster HD na RC09

- [x] Suavizar as curvas dos [personagens](modelos.md) em movimento e arredondar o contorno dos olhos de Crash, acompanhando as expressões.
- [x] Ajustar a [iluminação](iluminacao.md) conforme o relevo de cada peça e a luz já pintada nos cenários. Separar o rosto do personagem do fundo com luz de contorno.
- [x] Procurar espaço nas laterais ao aproximar a [câmera](camera.md) de uma quina e manter o horizonte nivelado.
- [x] Conferir as mudanças em [dez cenas](../analysis/rc09/Comparar%20RC09.html) e [dois percursos sincronizados](../analysis/rc09/movimento/C%C3%A2mera%20em%20movimento.html). Os testes usam comandos gravados e cartões separados.

## Remaster HD na RC08

- [x] Dar acabamento específico a [571 texturas de cenário](texturas.md) e conservar as bordas das máscaras de transparência. Aplicar a maior escala às 549 texturas sem esse recorte.
- [x] Refinar os contornos das [malhas articuladas](modelos.md) em movimento, as íris e os materiais de roupa e calçados. Preservar vincos, junções entre materiais e a opção de jogar em 1×.
- [x] Melhorar a [órbita manual e a visão perto de paredes](camera.md). Comparar os registros de movimento na praia e nas duas passagens da escola.
- [x] Disponibilizar um [comparador offline](../analysis/rc08f/Comparar%20RC08.html) com dez cenas da RC08. Manter a campanha anterior como referência.

## Remaster HD na RC07

- [x] Oferecer o perfil opcional **Remaster HD** com renderização interna em 4× e redução por área. Manter os perfis automático e leve.
- [x] Melhorar a luz nas partes escuras dos personagens. Comparar a mesma pose em 2×, com a luz anterior e com o preenchimento, e em 4×.
- [x] Revisar os modelos, fundos, sprites, efeitos e textos das fases na [passagem de arte](revisao-artistica.md). Conferir a separação das dicas, do relógio e dos contadores nas cenas alteradas.
- [x] Corrigir a sombra projetada na parede da escotilha do navio e conservar a sombra do piso. Conferir a mixagem da rota gravada e os 14 filmes, registrando a [diferença de tempo na saída de um filme](validacao.md).
- [x] Recuperar a fala já preparada quando se restaura um treino perto do primeiro chefe. Adaptar os avisos de salvamento e de controles ao PC.
- [x] Validar as famílias Xbox, DualShock, DualSense, Switch Pro e USB com dispositivos virtuais. Corrigir direcional e gatilhos de controles genéricos e aceitar um mapa local pelo [guia de controles](controles.md).
- [ ] Avaliar vibração, latência, conforto e reconexão com unidades físicas por cabo e Bluetooth.
- [ ] Revisar as obstruções da câmera em corredores da escola e dos telhados, a duração dos clarões e o desenho de peças que ainda denunciam a malha original. Medir 4× em GPUs de entrada.

## O que mudou na RC06 e na RC06b

- [x] Aplicar [reconstrução de texturas e sprites em 2×](arte.md), melhorar a luz nas articulações e suavizar os quadros intermediários. As três configurações da ilha produziram os mesmos 2.551 registros de posição e câmera.
- [x] Incluir [440 legendas em PT-BR](legendas.md) em 96 sequências. Adaptar opções do PC, nomes das fases, mensagens e dicas. Na RC06b, ajustar títulos longos no [cartão](pt-br.md#telas-de-salvamento).
- [x] Preservar a [cauda do áudio dos filmes](audio-remaster.md). Verificar a abertura, a confirmação do aviso, o pulo na praia e a volta da música. Corrigir o travamento ao avançar na abertura com o desenho 3D ativo.
- [x] Implementar o avanço por pressão contínua e a opção de cancelar. Alinhar a câmera na perseguição da morsa e incluir duas [retomadas locais](retomadas.md) em Boiler Room Doom. Nas partidas normais os novos ajustes estão ativos. O modo speedrun e a reprodução determinística padrão conservam as regras anteriores.
- [x] Repetir [High Seas](high-seas.md) em português e inglês com morte e carregamento. Conferir o cartão anterior e as novas gravações em perfis separados. Corrigir a referência de tempo ao restaurar o treino na arena final.
- [ ] Comparar a resposta do controle físico, a mixagem e os cortes das cenas em sessões completas. Revisar o encaixe das falas e a tradução das piadas no contexto.
- [ ] Ampliar as comparações de resolução para as rotas alternativas e para monitores com proporções diferentes. O processamento em 2× usa os desenhos existentes.
- [ ] Medir em hardware de entrada com gráficos integrados e investigar os intervalos mais longos no modo leve. As medições atuais limitam a afinidade de CPU na máquina disponível.

## Base jogável para PC

- [x] Traduzir para Rust todas as 8.692 funções identificadas pelo IDA no executável americano, registrar os fragmentos externos e conferir a cobertura dos módulos IRX e do código vetorial.
- [x] Compilar o módulo jogável para PC com 8.747 funções em Rust na RC07, usando os dados da ISO americana. O motor, o áudio e os serviços de plataforma ainda incluem C e C++.
- [ ] Conferir as diferenças de comportamento do port de base europeia em relação à edição americana. A [auditoria estrutural](edicao-americana.md) cobriu os 348 comandos e 293 condições dos scripts. Falta comparar os trajetos à execução no PS2.
- [x] Percorrer os 23 capítulos em cinco testes sobrepostos. Conferir a ordem de 137 transições em 120 áreas distintas e o retorno ao laboratório depois dos créditos.
- [x] Concluir os 23 capítulos no executável instalado, em uma partida contínua do título até a volta ao laboratório após os créditos. A RC04 passou nos 19 critérios da campanha com 29 vidas e nenhuma restauração.
- [x] Repetir a campanha em português e inglês na RC05 e na RC06b com as mesmas entradas. Os 518 blocos de movimento e a ordem das áreas coincidiram até o laboratório depois dos créditos.
- [x] Conferir tela cheia sem bordas 16:9, escala 2×, filtro bilinear e sentido dos dois eixos da câmera livre. Conferir os ícones da janela e o pacote com o disco embutido.

A contagem de funções mede cobertura da tradução. A verificação de jogabilidade exige chegar aos objetivos pelo controle. Carregar uma fase, ativar uma cena por comando ou começar a partir de um cartão preparado são testes parciais. Os replays automatizados também precisam de uma avaliação de imagem e som.

## Primeiras mudanças do remaster na RC05

- [x] Em **Options → Game Options → Text Language**, alternar entre **PT-BR** e **EN**. Testar os dois sentidos e a persistência depois de fechar o jogo. Em português, o caminho é **Opções → Opções de jogo → Idioma do texto**.
- [x] Adaptar [166 entradas da interface](pt-br.md) e estender a fonte original para os acentos e a cedilha. Conservar as vozes em inglês.
- [x] Aplicar o [filtro de ampliação](sharp-scale.md) uma vez na saída, com medidas no menu e na praia.
- [x] Melhorar a [reconstrução da cor](fmv-remaster.md) dos vídeos gravados. Conferir amostras dos 22 filmes e testar a reprodução com som desde os logotipos até a primeira cena de Novo Jogo.
- [x] Medir [desempenho em tela cheia](desempenho.md), controlar os intervalos de apresentação e oferecer um modo leve com escala 1× a 60 FPS.
- [x] Reutilizar o buffer de vértices sem realocar a cada volta. Repetir Slip Slide e a chegada a High Seas em tempo real, incluindo a retomada do controle após a cena.

## Critérios para a etapa de remaster

| Item | O que preservar ou melhorar | Como conferir |
|---|---|---|
| Texturas e imagens | Recuperar detalhes sem mudar a paleta, as formas pintadas, a iluminação ou as expressões. Conservar transparência e evitar halos. | Comparar com a imagem do mesmo momento do original, de perto e em movimento. Medir consumo de memória e tempo para trocar de área. |
| Sprites e ícones | Preservar contorno, proporções e pontos de ancoragem do HUD, das frutas, dos menus e das telas de título. | Conferir animação, camadas, legibilidade e bordas em resoluções diferentes. |
| Animações | Suavizar o movimento sem alterar poses-chave, antecipações, impacto das piadas, contato dos pés, saltos ou colisões. | Reproduzir os mesmos comandos na versão base e na nova. Comparar posições e eventos. |
| Cenas em tempo real | Aplicar as melhorias de modelos, materiais, animações e iluminação. Preservar os cortes e as câmeras dirigidas. | Revisar cada corte, expressões, visibilidade dos personagens e devolução do controle. |
| Vídeos gravados | Melhorar a nitidez preservando enquadramento, proporção, textura e duração. Avaliar os campos entrelaçados antes de escolher o tratamento. | Conferir o começo, os cortes, o último quadro, a fala, a música e o retorno ao jogo. |
| Legendas em PT-BR | Usar a fonte do jogo com os caracteres brasileiros que faltarem. Adaptar piadas pelo contexto, respeitar a personalidade de cada personagem e o momento da revelação. Manter o áudio original. | Conferir falas nos vídeos e nas cenas do motor. Revisar acentuação, tempo de leitura, quebras, sobreposição com a interface, pausa, pulo de cena e retomada. |
| Tela cheia | Aproveitar a tela com perspectiva correta, sem alargar rostos, círculos ou letras. Preservar a composição dos vídeos 4:3. | Medir a área útil, verificar bordas, menus, legendas, transições e retorno do Alt+Tab. |
| Câmera | No analógico direito, esquerda olha à esquerda e cima olha para cima. Direita e baixo seguem a mesma regra. | Conferir os dois eixos separadamente e nas diagonais. Revisar trechos com câmera travada e volta ao controle livre. |
| Desempenho | Priorizar PCs modestos, lógica a 60 Hz e exibição com FPS alto quando houver margem. Evitar retrabalho e consumo elevado em cenas estáticas. | Medir taxa efetiva, latência, memória, tempos de quadro e engasgos em combates, carregamentos e vídeos. Comparar opções com e sem interpolação. |
| Entrega | Um único executável do jogo com o ícone original tanto no arquivo quanto na janela. Preservar os saves e deixar os artefatos de desenvolvimento separados. | Testar em uma pasta limpa, sem PCSX2 e sem depender das ferramentas de compilação. Conferir a primeira execução, salvar e reabrir. |

## Histórico dos problemas e critérios de teste

A lista abaixo registra os relatos e as condições de reprodução anteriores à RC06. Consulte o quadro no início deste documento para ver o que já foi corrigido. Os [testes de retomada](retomadas.md) registram as diferenças em relação ao comportamento anterior, inclusive o desvio possível em Rockslide Rumble.

| Prioridade | Tarefa | Como reproduzir e decidir se foi resolvida |
|---|---|---|
| 1 | Impedir travamentos de progresso, perda de itens obrigatórios e mortes por falha de colisão. | Repetir quedas nas bordas, pousos em plataformas móveis, mudanças de área e perseguições, inclusive a de Evil Crash. Conferir se o personagem e o parceiro reaparecem em lugar seguro e se o próximo objetivo ainda é alcançável. Distinguir um salto errado de uma falha de colisão. |
| 1 | Manter a correção de High Seas ao morrer e ao retomar um jogo salvo. As três variações da descida já passaram na RC04. | Reproduzir os três percursos de `analysis/campaign-start/softlock` desde o título. Conferir se Crash e Cortex completam a transição, se a cena termina uma só vez e se é possível seguir até N. Gin. Repetir ao morrer e ao carregar o jogo. |
| 1 | Recuperar efeitos ausentes, cortados, duplicados ou fora de hora. | Gravar áudio e eventos de salto, giro, impacto, caixas, fala e música, inclusive ao morrer, pausar, trocar de área, pular cena e voltar ao jogo. Comparar com o original e medir a diferença entre evento e som em 60 e 120 FPS. Conferir a mixagem de ouvido. Um teste com áudio desligado não valida este item. |
| 2 | Padronizar o início da fuga da morsa. | Comparar as entradas por capítulo, campanha, reinício e jogo salvo. Hoje há uma diferença de 171,9° entre duas câmeras no mesmo ponto. Repetir `analysis/campaign-start/walrus` e conferir também a mudança para a segunda parte da perseguição. |
| 2 | Validar no DualShock 4 físico os dois eixos já corrigidos na câmera livre e melhorar a precisão. | Testar o analógico centralizado, movimentos pequenos, diagonais, salto na borda e mudança entre câmera fixa e livre. Conferir que a mesma direção mantém o sentido e que o FPS de exibição não muda o alcance do salto. Conferir a inversão opcional de cada eixo. |
| 2 | Rever checkpoints que obrigam a repetir trajetos longos ou cenas já vistas. | Medir a distância e o tempo entre a morte e a próxima tentativa. Avaliar retomada após a cena e antes do desafio. Morrer de propósito antes e depois do ponto, repetir e recarregar um save normal. Conferir vidas, itens, progresso, eventos e posição dos parceiros. Evitar duplicar recompensas ou eliminar o desafio. |
| 2 | Permitir pular vídeos e cenas do motor, inclusive nas novas tentativas. | Proposta para o DualShock 4 — manter Options pressionado com indicador de progresso, soltar para cancelar. Preservar a pausa durante a partida. Testar início, meio e fim da cena, inclusive na primeira vez. Comparar com a cena assistida até o fim. Objetivos, chefes, itens, personagens e câmera devem chegar ao mesmo estado. Encerrar as legendas e falas da cena, retomar a música correta e consumir o comando para não abrir o menu. |

### Situação antes das novas retomadas

Em **Boiler Room Doom**, depois das quatro válvulas, uma queda no caminho de volta reiniciou os três segmentos de tubo e recolocou Cortex fora do cano. O replay `boiler-valve-retry` registrou 1 min 51,48 s entre o checkpoint e a queda, incluindo esperas. Avaliar uma retomada ao terminar o alinhamento da tubulação. O teste precisa comprovar que se pode concluir a sala com os dois personagens, inclusive depois de duas quedas seguidas. Medir também o trecho das plataformas giratórias com `boiler-retry`. Manter o comportamento de referência disponível para comparação.

Na sala seguinte, em `boiler-late-retry`, a queda junto à última ponte aconteceu **3 min 29 s** após o checkpoint. O jogo recolocou a dupla na entrada e reiniciou dois tubos. Priorizar um ponto seguro depois que Cortex sai da cápsula, antes do arremesso. Verificar a passagem normal com `boiler-rooms` e repetir a queda perto da ponte em movimento. Confirmar que o novo ponto permite acionar o interruptor e cruzar a ponte.

Em **Rockslide Rumble**, três retomadas com o controle em repouso levaram a colisões com Nitro depois de 2,60 s. A gravação `rock-turn` mostra um desvio possível. Comparar com `rock-nitro` e medir quanto tempo o jogador tem depois que as caixas aparecem na tela. Se for insuficiente, testar um enquadramento que revele a pista mais cedo e uma posição inicial segura, preservando o desafio da descida.

**Registro de cada ocorrência** — versão, capítulo, último checkpoint, passos ou replay de controle, quadro do evento, resultado esperado, resultado obtido, frequência e prova visual ou sonora quando pertinente. Identificar separadamente falhas já presentes no PS2 e regressões do port. As prioridades acima são uma proposta para tratar primeiro o que pode impedir a conclusão da campanha.

O [relato e os comentários no Reddit](https://www.reddit.com/r/crashbandicoot/comments/197ya8y/crash_twinsanity_is_a_broken_buggy_frustratingly/) motivam os testes de mortes, repetição de cenas, checkpoints e perseguição. Outros materiais indicados para conferência são as [avaliações no Metacritic](https://www.metacritic.com/game/crash-twinsanity/user-reviews/) e o [vídeo a partir de 18min17s](https://www.youtube.com/watch?v=q9hfKaX028c&t=1097s). Os relatos orientam as tentativas e ainda precisam de confirmação local.

## Após concluir o remaster principal

- [ ] **Modos de dificuldade** — definir e testar ajustes de vida e agressividade dos inimigos e chefes, mantendo a dificuldade original disponível.
- [ ] **Novo Jogo+ (NG+)** — depois de concluir a campanha, oferecer a opção de recomeçar com dificuldade maior. Aumentar o desafio a cada novo ciclo concluído (NG+, NG+2, NG+3 e seguintes). Definir o que o jogador conserva entre ciclos e testar o equilíbrio de cada capítulo.

## Observações sobre a edição americana

A leitura do arquivo de fonte `Startup\Fonts\Crash.psf` encontrou 141 posições em três páginas, a partir do código 32. O desenho do texto lê um byte por posição. A faixa direta não chega aos códigos Latin-1 das vogais acentuadas nem da cedilha. A extensão da RC05 cobre 26 caracteres em maiúsculas e minúsculas sem substituir ícones e botões do controle.

O inventário textual inicial contabilizou 100 linhas de AgentLab, 228 de Code e 448 de Credits, incluindo linhas vazias. O gerador da RC05 mede a tradução pelas 205 entradas indexadas de Code no banco americano. Elas não constituem um roteiro cronometrado completo. A revisão deve relacionar cada fala ao trecho, ao personagem, ao áudio e ao tempo de exibição.

A ISO tem 22 arquivos PSS, incluindo bônus, logos e material promocional. São 13 em 16:9 e 9 em 4:3, 27.032 quadros no total. Os fluxos de vídeo indicam 30 quadros por segundo e os cabeçalhos do áudio indicam PCM estéreo a 48 kHz. Em `H04_DB.PSS` e `COMPLETE.PSS`, a duração declarada do áudio ultrapassa a contagem de quadros em cerca de 300 ms e 81 ms. Isso pode incluir preenchimento. A [verificação de áudio](audio-remaster.md) conferiu os pacotes depois do fim da imagem nos 22 filmes.

Os inventários em `analysis/fmv.json` e `analysis/preflight.json` vêm da ISO local. Para reproduzir a conferência, na raiz do projeto, use PowerShell 7.

```powershell
cargo run -q --example archive | Set-Content -Encoding utf8NoBOM analysis/archive.tsv
python tools/audit_movies.py
python tools/audit_localization.py
```

