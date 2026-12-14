# Vetores, orientação e ângulos

`src/math.rs` reúne funções do executável americano usadas em vários subsistemas. Elas permitem calcular uma direção com velocidade, formar uma base de orientação e convertê-la em quaternion. O grupo também contém utilitários de cor. Os nomes são descritivos, inferidos pelos acessos à memória, constantes e chamadores.

```powershell
cargo test --lib math
python tools/verify_math.py
```

O verificador requer `rustc`, Python, `unicorn` e `pyelftools`. Ele autentica a versão com o SHA-256 de `original/SLUS_209.09` antes de usar o segmento carregável do ELF.

## Representação

| Tipo | Layout observado | Consequência |
|---|---|---|
| `Angle` | Um `i32` little-endian. | Uma volta vale 65.536. O campo pode armazenar múltiplas voltas e valores negativos. |
| `Vec4` | Quatro `f32` contíguos, 16 bytes, alinhamento de 16 bytes. | O índice deslocado quatro bits soma 16 bytes por elemento. `copy_from` preserva W. |
| `Matrix` | Quatro linhas `Vec4` nos deslocamentos `0x00`, `0x10`, `0x20` e `0x30`. | A base de orientação usa as três primeiras linhas. A última contém a translação e W. |
| Cor | Quatro bytes na ordem R, G, B, A. | A escala observada é 192 para RGB e 128 para alfa. A instrução `SB` grava os oito bits baixos. |

## Correspondência com o executável

| Endereço virtual | Implementação | Evidência ou limite |
|---|---|---|
| `0x11BFA0` | `Angle::from_unit` | Os seletores 1 e 2 tratam graus e voltas. Os demais usam o fator para radianos. |
| `0x11C008` | `Angle::divided` | O valor inteiro é convertido para `f32` antes da divisão. Uso observado com divisores 1,5, 2, 3 e 6 em `0x110F0C–0x110FB0`. |
| `0x18B738` e `0x18B7F8` | `Angle::acos` e `Angle::asin` | Aproximação polinomial do ELF, seguida de escala e conversão para inteiro. |
| `0x18B918–0x18B934` | `Angle::radians` | Converte o inteiro para radianos antes da operação vetorial. Seno e cosseno ficam fora deste trecho. |
| `0x11C030` | `inverse_length` | O comprimento de XYZ ao quadrado precisa superar o limiar recebido. Compartilhada com `src/routines.rs`. |
| `0x11C098` e `0x11C0A8` | `Vec4::copy_from` e `Vec4::address` | Cópia de 128 bits e aritmética de endereço de 32 bits. O endereço é um número do PS2 e jamais é desreferenciado no host. |
| `0x11C0B8` | `Vec4::inverse_length4` | Inclui W, eleva o limiar ao quadrado e aceita um valor de retorno alternativo. |
| `0x109200–0x1092C0` | `Vec4::direction_from` | Trecho interno de `0x108EF8`. Lê a posição em `s1+0x50` e outra em `a2+0x40`. Normaliza a diferença negada e multiplica por `s4+0x0C`, preservando W em `s1+0xB0`. A identidade do ator não foi determinada. |
| `0x18BA58` | `Matrix::from_columns` | Grava em linhas os componentes correspondentes de quatro vetores. |
| `0x185A40` | `Matrix::facing` | Gera os dois primeiros eixos a partir da direção fornecida. Trata o caso vertical quando `1 − y²` é zero. A direção de entrada é preservada. |
| `0x186900` | `Matrix::quaternion` | Seleciona o ramo pelo traço da matriz e pelo maior elemento diagonal. Usa a permutação 1, 2, 0 de `0x2F5820`. |
| `0x1861A0` | `Vec4::same_rotation` | Aceita tanto diferenças próximas de zero quanto somas próximas de zero, por componente, para tratar `q` e `−q`. |
| `0x11BF10` | `color` | A tabela a partir de `0x2E6FA8` contém 23 palavras identificadas como cores. O Rust retorna `None` fora desse intervalo. |
| `0x11BF30` e `0x101218` | `rgb` e `rgba` | Quatro conversores em `0x101728–0x1017A4` gravam os canais. A primeira rotina fixa o alfa em 1. |

## Validação e limites

Foram comparados **1.024 casos com 67 palavras de 32 bits por caso**. As comparações coincidiram bit a bit. O conjunto inclui vetores nulos e verticais, quaternions iguais e de sinais opostos, matrizes aleatórias, ângulos negativos e os 23 índices de cor.

O verificador compila uma ponte Rust temporária e executa o código da cópia do ELF carregada no Unicorn. A cópia em memória recebe as seguintes adaptações para a CPU MIPS64 de teste.

- Os pares `LQ/SQ` são tratados como cópias de 128 bits. Os dois blocos internos recebem saltos de saída no limite do trecho comparado.
- O operando de `SQRT.S` em `0x186A74` é movido para o campo de registrador esperado pelo MIPS64. `RSQRT.S` em `0x11C108` é expandido para raiz e divisão separadas.
- `Conversion::NearestEven` usa o modo padrão do Unicorn. A variante `TowardZero` é comparada com uma segunda execução na qual a conversão final foi substituída por `TRUNC.W.S`. As operações anteriores conservam o arredondamento do host.

Os ensaios cobrem entradas finitas e divisão com divisor diferente de zero. O resultado não estabelece o arredondamento exato do PS2 real, o tratamento de denormais, o comportamento em overflow ou o desempenho do jogo. A direção recuperada é um cálculo interno. A lógica completa de movimento do personagem depende de outros trechos e do motor.
