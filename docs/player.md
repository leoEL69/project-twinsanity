# Movimento do jogador de SLUS_209.09

`src/player.rs` calcula em Rust o deslocamento e o giro que chegam a `0x12FD98`. Trata os comandos já interpretados pelo jogo. A posição final depende da colisão e dos eventos seguintes. O módulo pode ser executado isoladamente e não modifica o ELF ou os estados salvos. Os nomes dos campos são inferências a partir das leituras e escritas do executável americano.

## Reprodução

Na raiz do projeto, execute os testes Rust e a comparação com as instruções MIPS. O comparador usa Python com `unicorn` e `pyelftools`, além do compilador `rustc`. A leitura de Zstandard em Python 3.11 usa a DLL local do projeto pelos procedimentos de `tools/position.py`.

```powershell
cargo test --lib player
python -B tools/verify_player.py
```

Para consultar uma cópia descompactada de `eeMemory.bin` do PCSX2, use `cargo run --example player -- caminho/eeMemory.bin`. O exemplo lê os 32 MiB da RAM do EE e faz uma estimativa com o intervalo anterior e conversão para inteiro em direção a zero. O relógio do quadro seguinte e o estado de contato anterior podem mudar. No jogo, `0x137C0C` multiplica os ticks do quadro pelo valor de `0x3097E0`, aproximadamente 1/9000 s.

A captura `game/Praia.p2s` dá a posição `[6.328827, -0.42457336, -39.603394]`, o material 10 e a velocidade `[0, -0.01, 0]`. Reutilizando 0,01655556 s, o deslocamento pedido em Y é −0,00016555555. Esse pequeno valor negativo vem da instrução em `0x136458` mesmo com o personagem parado sobre o chão. A colisão ainda pode corrigi-lo. O título e o menu também carregam um ator, ambos com velocidade zero nas capturas.

## Lógica recuperada

| Endereço do EE | Operação em Rust |
| --- | --- |
| `0x1402C8`, `0x140308`, `0x140338`, `0x140368`, `0x140398` | Os cinco métodos `Commands::set_*` aceitam o primeiro giro, avanço, movimento lateral, impulso e fator de controle no ar. Escritas posteriores do mesmo tipo falham até a limpeza. |
| `0x140170`, `0x140200` | `reset_axes` e `reset_turn` apagam separadamente os bits de validade dos comandos. |
| `0x1302F8` | `Player::step` combina os eixos da pose, escolhe a aceleração, aplica impulso e gravidade, calcula deslocamento e giro e atualiza o bit 4 de movimento acima de 1 em qualquer eixo habilitado. |
| `0x1361F8` | No ar, a aceleração básica é 10 mais 40 vezes o coeficiente do último material. Acima de 30, limita-se a 1500 dividido pela velocidade tridimensional. Sem controlador, a aceleração zera. O modo 9 usa 10³⁰. No solo, registra o novo material e força a velocidade vertical para −0,01. |
| `0x27E2E8` | `Surface::accelerate` calcula o deslizamento pela normal horizontal, limita seu fator ao dobro da inclinação ou 1 e aplica a aceleração até a velocidade de destino somada à deriva do material. |
| `0x12E3B8` | `Player::impulse` recupera as velocidades horizontais pela diferença entre posições no salto a partir do chão. No ar, conserva X e Z e soma o campo `+0x94` ao impulso vertical. |
| `0x13F8C8`, `0x1408C0` | Corrige a posição anterior pelo deslocamento vertical e soma a gravidade se o bit 1 de estado estiver ativo e o bit 2 estiver limpo. |
| `0x133078` | `contact_code` transforma o byte de estado no argumento usado em `0x12FD98`. |
| `0x137F44–0x137FEC` | `Player::cap_speed` reduz a magnitude para 60 quando seu quadrado supera 3600. É uma etapa separada, posterior aos eventos de colisão. |

O giro usa unidades de 1/65536 de volta. Com o bit 53 de comandos, o inteiro obtido por quadro é multiplicado por 0,65 e convertido novamente. A API aceita os dois modos de conversão de `src/math.rs`.

## Dados da RAM

`from_ram` confere a identificação de SLUS e os vínculos entre o ator, seu identificador em `0x30A5A8`, o contexto em `0x30957C` e o estado em `0x309580`. No estado da praia, contexto e estado apontavam para `0xCF7BC0` e `0xD00280`. O despacho `0x137B40` chama a rotina de movimento em `0x137E64`.

| Base | Campos relevantes em hexadecimal |
| --- | --- |
| Contexto | `+00` ator, `+10` estado, `+60` velocidade, `+70` tipo de contato, `+94` ajuste de impulso, `+AC` controlador, `+1B0` último material, `+260` normal, `+278` deslocamento Y, `+280` posição anterior corrigida |
| Estado | `+10` código, `+14` bits de estado, `+18` gravidade na metade baixa e comandos nos bits 48–54, `+20` giro, `+24` avanço, `+28` lateral, `+2C` impulso, `+30` fator |
| Pose do ator em `ator+08` | `+00` eixo lateral, `+20` eixo frontal, `+40` posição ou `+30` com o bit 2 de `+60` ativo |
| Material | `+0C` aceleração, `+10` coeficiente, `+20` força na rampa, `+24` limite da normal Y, `+30` deriva, `+60` identificador de 16 bits |

No contato estático de tipo `0x100`, `0x1356E0` e `0x281E28` localizam o material em `0x3BD890 + 0x90 × índice`. O índice ocupa 16 bits em `contexto+0x1F0`. A direção da gravidade está em `0x30B760`.

## Alcance da verificação

O comparador conferiu o SHA-256 do ELF original. Validou o leitor de RAM de Rust contra uma extração independente em Python das capturas Titulo, Menu e Praia. Reexecutou a etapa de movimento com os campos de cada captura e mais 1.024 entradas sintéticas determinísticas. Comparou **50.323 palavras** bit a bit, 49 por caso, sem divergências. São 15 saídas por modo de conversão, três componentes após o limite de velocidade e 16 verificações dos comandos. Os saltos, rampas e variações de controle são cenários sintéticos, sem gravação de uma sequência jogada.

O Unicorn executa o MIPS64 com adaptação das cópias de 128 bits e da codificação de raiz quadrada do EE. No segundo modo, as duas conversões de giro usam truncamento. O teste fornece a pose e a superfície já resolvidas, omite o reflexo do material em outro ator e intercepta `0x12FD98` para registrar os argumentos e devolver correção angular zero. Assim, os testes não cobrem a resposta a colisões, rotação posterior, sincronização com outro ator ou particularidades numéricas do PS2 físico. A rota especial de `0x1305F0` retorna `None` antes de alterar o jogador. O leitor também rejeita contatos dinâmicos e poses que precisariam ser recalculadas.

