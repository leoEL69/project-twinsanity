# Entrada do controle de PS2

`src/pad.rs` interpreta os 20 primeiros bytes de uma leitura válida de controle na edição americana. O módulo também modela a negociação com a biblioteca do console. O jogo chama `0x002B2558` em `0x002B22A0` e `0x002B23BC`. O código de abertura da porta em `0x002B3890` usa a biblioteca identificada pelas mensagens de libpad próximas a `0x002C2520`.

## Como usar

```rust
use twinsanity::pad::{Buttons, Report};

let mut packet = Report::default();
packet.0[14] = 255;
let mut state = Buttons::default();
state.advance(Some(&packet));
assert!(state.active(5, true));
state.advance(Some(&packet));
assert!(!state.active(5, true));
assert!(state.active(5, false));
```

A entrada 5 corresponde ao botão X. O primeiro teste detecta o instante em que o botão foi apertado. No segundo quadro, a consulta de borda retorna falso e a de nível continua verdadeira.

## Campos e rotinas

| Endereço virtual | Parte recuperada |
|---|---|
| `0x002B2558` | `Port::poll` mantém os estados 0 a 9 de inicialização, negocia modo, atuadores e pressão e lê o controle por meio de uma função adaptadora. O contador de espera de 60 consultas é compartilhado entre portas. |
| `0x002B29DC` | `Report::buttons` lê bytes 2 e 3 na ordem alta e baixa, invertendo os bits. `edges` calcula as transições. |
| `0x002B2A28` e `0x002B2B88` | `integer_axes` usa centro 128 e zona morta opcional de 32 unidades. `calibrated_axes` aplica ganho e margem. |
| `0x002B19D0` | `strength` lê a intensidade de cada entrada a partir da tabela em `0x003069B0`. A comparação em `0x002B23E8` exige valor superior a 0,05 para ativar o bit lógico. |
| `0x002B1F50` | `axis` lê os quatro eixos dos analógicos e dois do direcional. A tabela em `0x00306A10` acessa os bytes originais, usando centro 127,5 nos analógicos. |
| `0x002B3548` | `button` testa um bit da máscara atual e opcionalmente exige que o mesmo bit estivesse desligado no quadro anterior. |
| `0x002B2FE8`, `0x002B3128`, `0x002B32C0` | `mapped`, `mapped_strength` e `AxisBinding::read` aplicam as tabelas de comandos e os modificadores. Para intensidade e eixo, vale a primeira resposta significativa na ordem da tabela. |
| `0x002B35A0` e `0x002B3998` | `ready` testa o bit 34 do estado da porta. `motors` calcula os dois bytes de vibração quando os bits 32 e 34 estão ativos. |

Os índices a seguir identificam as entradas lógicas, antes da associação com ações da partida. Os nomes físicos seguem a ordem dos bytes do pacote DualShock 2.

| IDs | Entradas em ordem |
|---|---|
| 0–3 | Direcional para cima, baixo, esquerda, direita |
| 4–7 | Triângulo, X, círculo, quadrado |
| 8–11 | Analógico esquerdo para cima, baixo, esquerda, direita |
| 12–15 | Analógico direito para cima, baixo, esquerda, direita |
| 16–23 | L1, L2, L3, R1, R2, R3, Start, Select |

Os eixos 0 a 5 são X e Y do analógico esquerdo, X e Y do direito, X e Y do direcional. Para cima tem sinal positivo. Nos dois eixos do direcional, a direção positiva tem prioridade em caso de pressão simultânea.

## Verificação e limites

```powershell
cargo test --lib pad::
python tools/verify_pad.py
```

O segundo comando requer Python com Unicorn e o arquivo `original/SLUS_209.09`. O verificador compila o próprio módulo com Rust e compara os resultados com instruções do ELF em MIPS64 little-endian. Foram **512 vetores e 25.088 comparações** com Unicorn 2.1.4. Os casos cobrem as seis rotinas de consulta e mapeamento, o trecho inteiro de botões e eixos e transições de inicialização. Os resultados de ponto flutuante das consultas são comparados pelos bits de precisão simples.

Durante a negociação, o teste fornece respostas simuladas de libpad na memória temporária do emulador. O cálculo com instruções específicas MIN.S e MAX.S do R5900 em `calibrated_axes` foi reconstruído por leitura do assembly e tem teste unitário separado. O verificador não mede a precisão do hardware físico nem executa a transferência por DMA. O envio de vibração e a comunicação com o IOP continuam dependendo de um adaptador externo.

