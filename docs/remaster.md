# Crash Twinsanity • port para PC e remaster

O objetivo é jogar nativamente no Windows com o DualShock 4, preservando o estilo, o humor e o ritmo do original. A RC05 inicia o remaster com menus bilíngues, um filtro de ampliação e a reconstrução horizontal da cor dos filmes. A revisão dos recursos artísticos e do ritmo das cenas continua em aberto.

## Base jogável para PC

- [x] Traduzir para Rust todas as 8.692 funções identificadas pelo IDA no executável americano, registrar os fragmentos externos e conferir a cobertura dos módulos IRX e do código vetorial.
- [x] Compilar o módulo jogável para PC com 8.733 funções em Rust, usando os dados da ISO americana. O motor, o áudio e os serviços de plataforma ainda incluem C e C++.
- [ ] Conferir as diferenças de comportamento do port de base europeia em relação à edição americana. A tradução direta do executável americano é um projeto separado de verificação.
- [x] Percorrer os 23 capítulos em cinco testes sobrepostos. Conferir a ordem de 137 transições em 120 áreas distintas e o retorno ao laboratório depois dos créditos.
- [x] Concluir os 23 capítulos no executável instalado, em uma partida contínua do título até a volta ao laboratório após os créditos. A RC04 passou nos 19 critérios da campanha com 29 vidas e nenhuma restauração.
- [x] Repetir a campanha em português e inglês na RC05 com as mesmas entradas. Os 518 blocos de movimento e a ordem das áreas coincidiram até o laboratório depois dos créditos.
- [x] Conferir tela cheia sem bordas 16:9, escala 2×, filtro bilinear e sentido dos dois eixos da câmera livre. Conferir os ícones da janela e o pacote com o disco embutido.
- [ ] Testar novas retomadas de saves entre capítulos e revisar filmes, som, transições e resposta do DualShock 4 em partidas normais.

A contagem de funções mede cobertura da tradução. A verificação de jogabilidade exige chegar aos objetivos pelo controle. Carregar uma fase, ativar uma cena por comando ou começar a partir de um cartão preparado são testes parciais. Os replays automatizados também precisam de uma avaliação de imagem e som.

## Primeiras mudanças do remaster na RC05

- [x] Em **Options → Game Options → Text Language**, alternar entre **PT-BR** e **EN**. Testar os dois sentidos e a persistência depois de fechar o jogo. Em português, o caminho é **Opções → Opções de jogo → Idioma do texto**.
- [x] Adaptar [166 entradas da interface](pt-br.md) e estender a fonte original para os acentos e a cedilha. Conservar as vozes em inglês.
- [x] Aplicar o [filtro de ampliação](sharp-scale.md) uma vez na saída, com medidas no menu e na praia.
- [x] Melhorar a [reconstrução da cor](fmv-remaster.md) dos vídeos gravados. Conferir amostras dos 22 filmes e testar a reprodução com som desde os logotipos até a primeira cena de Novo Jogo.
- [x] Medir [desempenho em tela cheia](desempenho.md), controlar os intervalos de apresentação e oferecer um modo leve com escala 1× a 60 FPS.
- [x] Reutilizar o buffer de vértices sem realocar a cada volta. Repetir Slip Slide e a chegada a High Seas em tempo real, incluindo a retomada do controle após a cena.
- [ ] Verificar a retomada na arena final em mais partidas. Na medição em tempo real, ocorreu um pico de 68,27 ms em uma das duas tentativas e a gravação perdeu uma vida nas duas. Comparar os comandos com o percurso determinístico.
- [ ] Repetir a medição em hardware de entrada, com gráficos integrados, durante sessões longas. Acompanhar os piores intervalos em novas rotas e comparar com o monitor de referência.
- [ ] Revisar os rótulos adicionais das opções gráficas, textos restantes e encaixe nas telas de salvamento. Preparar a legenda da primeira cena com marcação de tempo, quebra de linhas e revisão de humor antes de estender a solução à campanha.
- [ ] Comparar as primeiras texturas redesenhadas da praia e os ícones do HUD com o material original em movimento. A ampliação atual usa os recursos do disco.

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

## Correções pedidas pelos jogadores

Estas tarefas entram na etapa de remaster. Comparar novas tentativas com a campanha de referência da RC04. **Relato** significa que falta reproduzir o problema nesta versão. Para marcar uma correção como verificada, repetir o trecho antes e depois da mudança e guardar os resultados.

| Prioridade | Tarefa | Como reproduzir e decidir se foi resolvida |
|---|---|---|
| 1 | Impedir travamentos de progresso, perda de itens obrigatórios e mortes por falha de colisão. | Repetir quedas nas bordas, pousos em plataformas móveis, mudanças de área e perseguições, inclusive a de Evil Crash. Conferir se o personagem e o parceiro reaparecem em lugar seguro e se o próximo objetivo ainda é alcançável. Distinguir um salto errado de uma falha de colisão. |
| 1 | Manter a correção de High Seas ao morrer e ao retomar um jogo salvo. As três variações da descida já passaram na RC04. | Reproduzir os três percursos de `analysis/campaign-start/softlock` desde o título. Conferir se Crash e Cortex completam a transição, se a cena termina uma só vez e se é possível seguir até N. Gin. Repetir ao morrer e ao carregar o jogo. |
| 1 | Recuperar efeitos ausentes, cortados, duplicados ou fora de hora. | Gravar áudio e eventos de salto, giro, impacto, caixas, fala e música, inclusive ao morrer, pausar, trocar de área, pular cena e voltar ao jogo. Comparar com o original e medir a diferença entre evento e som em 60 e 120 FPS. Conferir a mixagem de ouvido. Um teste com áudio desligado não valida este item. |
| 2 | Padronizar o início da fuga da morsa. | Comparar as entradas por capítulo, campanha, reinício e jogo salvo. Hoje há uma diferença de 171,9° entre duas câmeras no mesmo ponto. Repetir `analysis/campaign-start/walrus` e conferir também a mudança para a segunda parte da perseguição. |
| 2 | Validar no DualShock 4 físico os dois eixos já corrigidos na câmera livre e melhorar a precisão. | Testar o analógico centralizado, movimentos pequenos, diagonais, salto na borda e mudança entre câmera fixa e livre. Conferir que a mesma direção mantém o sentido e que o FPS de exibição não muda o alcance do salto. Conferir a inversão opcional de cada eixo. |
| 2 | Rever checkpoints que obrigam a repetir trajetos longos ou cenas já vistas. | Medir a distância e o tempo entre a morte e a próxima tentativa. Avaliar retomada após a cena e antes do desafio. Morrer de propósito antes e depois do ponto, repetir e recarregar um save normal. Conferir vidas, itens, progresso, eventos e posição dos parceiros. Evitar duplicar recompensas ou eliminar o desafio. |
| 2 | Permitir pular vídeos e cenas do motor, inclusive nas novas tentativas. | Proposta para o DualShock 4 — manter Options pressionado com indicador de progresso, soltar para cancelar. Preservar a pausa durante a partida. Testar início, meio e fim da cena, inclusive na primeira vez. Comparar com a cena assistida até o fim. Objetivos, chefes, itens, personagens e câmera devem chegar ao mesmo estado. Encerrar as legendas e falas da cena, retomar a música correta e consumir o comando para não abrir o menu. |

### Checkpoints reproduzidos no port

Em **Boiler Room Doom**, depois das quatro válvulas, uma queda no caminho de volta reiniciou os três segmentos de tubo e recolocou Cortex fora do cano. O replay `boiler-valve-retry` registrou 1 min 51,48 s entre o checkpoint e a queda, incluindo esperas. Avaliar uma retomada ao terminar o alinhamento da tubulação. O teste precisa comprovar que se pode concluir a sala com os dois personagens, inclusive depois de duas quedas seguidas. Medir também o trecho das plataformas giratórias com `boiler-retry`. Manter o comportamento de referência disponível para comparação.

Na sala seguinte, em `boiler-late-retry`, a queda junto à última ponte aconteceu **3 min 29 s** após o checkpoint. O jogo recolocou a dupla na entrada e reiniciou dois tubos. Priorizar um ponto seguro depois que Cortex sai da cápsula, antes do arremesso. Verificar a passagem normal com `boiler-rooms` e repetir a queda perto da ponte em movimento. Confirmar que o novo ponto permite acionar o interruptor e cruzar a ponte.

Em **Rockslide Rumble**, três retomadas com o controle em repouso levaram a colisões com Nitro depois de 2,60 s. A gravação `rock-turn` mostra um desvio possível. Comparar com `rock-nitro` e medir quanto tempo o jogador tem depois que as caixas aparecem na tela. Se for insuficiente, testar um enquadramento que revele a pista mais cedo e uma posição inicial segura, preservando o desafio da descida.

**Registro de cada ocorrência** — versão, capítulo, último checkpoint, passos ou replay de controle, quadro do evento, resultado esperado, resultado obtido, frequência e prova visual ou sonora quando pertinente. Identificar separadamente falhas já presentes no PS2 e regressões do port. As prioridades acima são uma proposta para tratar primeiro o que pode impedir a conclusão da campanha.

O [relato e os comentários no Reddit](https://www.reddit.com/r/crashbandicoot/comments/197ya8y/crash_twinsanity_is_a_broken_buggy_frustratingly/) motivam os testes de mortes, repetição de cenas, checkpoints e perseguição. Outros materiais indicados para conferência são as [avaliações no Metacritic](https://www.metacritic.com/game/crash-twinsanity/user-reviews/) e o [vídeo a partir de 18min17s](https://www.youtube.com/watch?v=q9hfKaX028c&t=1097s). Os relatos orientam as tentativas e ainda precisam de confirmação local.

## Observações sobre a edição americana

A leitura do arquivo de fonte `Startup\Fonts\Crash.psf` encontrou 141 posições em três páginas, a partir do código 32. O desenho do texto lê um byte por posição. A faixa direta não chega aos códigos Latin-1 das vogais acentuadas nem da cedilha. A extensão da RC05 cobre 26 caracteres em maiúsculas e minúsculas sem substituir ícones e botões do controle.

O inventário textual inicial contabilizou 100 linhas de AgentLab, 228 de Code e 448 de Credits, incluindo linhas vazias. O gerador da RC05 mede a tradução pelas 205 entradas indexadas de Code no banco americano. Elas não constituem um roteiro cronometrado completo. A revisão deve relacionar cada fala ao trecho, ao personagem, ao áudio e ao tempo de exibição.

A ISO tem 22 arquivos PSS, incluindo bônus, logos e material promocional. São 13 em 16:9 e 9 em 4:3, 27.032 quadros no total. Os fluxos de vídeo indicam 30 quadros por segundo e os cabeçalhos do áudio indicam PCM estéreo a 48 kHz. Em `H04_DB.PSS` e `COMPLETE.PSS`, a duração declarada do áudio ultrapassa a contagem de quadros em cerca de 300 ms e 81 ms. Isso pode incluir preenchimento. Conferir o fim do som antes de qualquer corte.

Os inventários em `analysis/fmv.json` e `analysis/preflight.json` vêm da ISO local. Para reproduzir a conferência, na raiz do projeto, use PowerShell 7.

```powershell
cargo run -q --example archive | Set-Content -Encoding utf8NoBOM analysis/archive.tsv
python tools/audit_movies.py
python tools/audit_localization.py
```

