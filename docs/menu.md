# Do título a New Game

O módulo `src/menu.rs` reconstrói a lógica de seleção e de mudança de estado da edição americana. Recebe comandos do controle, relógio e respostas externas. Devolve pedidos de exibição, vídeo, carregamento e preparação da cena por meio de `Effect`. Para observar as decisões sem abrir o emulador, execute na raiz do projeto.

```powershell
cargo run --example menu
cargo test --lib menu::
python tools/verify_menu.py
```

O exemplo simula Start, X, a conclusão do pedido de início e o salto da abertura com X. O estado final 12 indica que o fluxo de controle chegou à partida. O exemplo mostra a sequência no terminal. Não há renderização nem simulação da fase nesse executável.

## Evidências dos estados salvos

Nos três arquivos, o endereço EE `0x0030950C` aponta para o objeto em `0x0098C140`. A palavra de 64 bits no início reúne os campos anterior, atual e pendente nos bits 38–43, 44–49 e 50–55. O código 24 significa que nenhuma mudança está agendada. O controlador em `0x00177168` incrementa o quadro em +0x10 e processa a operação externa antes de aplicar o estado pendente. Se houver mudança, salva o quadro em +0x18 e o relógio em +0x1C.

| Arquivo | Anterior | Atual | Pendente |
|---|---:|---:|---:|
| Titulo.p2s | 8 | 7 | 24 |
| Menu.p2s | 7 | 8 | 24 |
| Praia.p2s | 17 | 12 | 24 |

Essas capturas mostram pontos separados da execução. A sequência entre eles foi reconstruída pelas funções do ELF. A imagem de Menu.p2s confirma a ordem **New Game**, **Load Game**, **Options**. Nesse estado, o primeiro painel ativo de `0x00171740` está em `0x0098E424`, o menu em `0x00B8E760` e a tabela de sete comandos em `0x00B935D0`.

## Fluxo recuperado

| Estado | Rotinas | Decisão |
|---|---|---|
| 7 | `0x00173F38` | Ao entrar, limpa seis posições e prepara a cena. Nos quadros seguintes, a borda de Start abre o menu. Após 450.000 unidades, agenda o filme 13 se Start estiver ausente. |
| 8 | `0x00174108`, `0x00257CC0`, `0x00257778` | O direcional ou o analógico esquerdo move a seleção circular. X confirma. Triângulo ou Start volta. A seleção usa o foco do painel ativo. |
| 8 → 10 | `0x001664A0`, `0x0017BEB0`, `0x00173238`, `0x00175E20` | New Game ativa a tarefa 5 e inicia o pedido 3 com prazo de 18.000 unidades. A resposta positiva solicita o estado 10. |
| 10 | `0x00174478` | Aguarda o estado 3 do painel de transição, pede a preparação do nível e agenda o filme 1. |
| 14 | `0x00172B60`, `0x0017B868`, `0x0017B980` | O filme 1 é H01_a. O início exige tempo decorrido estritamente superior ao atraso mais 900 unidades. X pode pular a reprodução. O estado anterior define o destino. |
| 11 → 12 | `0x001745D0`, `0x00174A70` | Solicita a preparação da cena, o início da partida e a exibição dos indicadores após 2.250 unidades. |
| 15 → 17 | `0x00176470`, `0x00174C70`, `0x00177168` | Os botões de ombro percorrem as páginas da pausa conforme o progresso. A retomada aguarda 2.250 unidades. |

A frequência observada em `0x003097DC` é 9.000 unidades por segundo. A entrada usa as máscaras do módulo `pad`. O campo `Signals::main_panel` deve estar ativo quando a lista principal recebe comandos. O adaptador fornece `Transfer` para o pedido e informa `MovieStatus::Playing` em cada quadro do vídeo em andamento.

## Verificação e limites

O teste diferencial requer Python 3.11, Unicorn 2.1.4, o Rust, os três arquivos em `game`, a DLL local `runtime/zstd.dll` e o ELF em `original/SLUS_209.09`. Ele lê as capturas e restaura a seção de instruções original apenas em uma cópia da RAM no Unicorn. Compara o módulo Rust compilado com as instruções originais. O ensaio local passou em **2.582 vetores e 6.454 campos**. Os cinco testes Rust incluem o caminho integrado até a partida e o limite de tempo da demonstração.

O verificador interrompe o despachante em `0x0017774C` antes do processamento gráfico e usa respostas simuladas para serviços externos. Os ensaios de seleção exercitam separadamente as funções de controle, foco, lista e abertura das tarefas. A contagem representa comparações de campos, sem estimar uma porcentagem do jogo.

Ainda faltam a execução interna de E/S, animação dos painéis, seleção de arquivos, tela de opções, reprodução de vídeo, gerenciamento de objetos e construção da cena. As mensagens de erro, a navegação entre listas interligadas e as demais páginas de pausa estão parciais. Os estados fora da rota implementada geram `Effect::ExternalState` para que o chamador possa identificá-los.

