# Máquina de estados da máscara

O módulo `src/routines.rs` recupera as decisões de jogo, a posição XYZ e parte dos efeitos externos da máscara a partir do executável americano `SLUS_209.09`. O exemplo mostra um ciclo fictício no terminal, da primeira máscara até a perda da invencibilidade e a saída. Os rótulos em inglês vêm do jogo.

```powershell
cargo run --release --example routines
cargo test --lib routines
python tools/verify_routines.py
```

Os dois primeiros comandos usam apenas Rust. O último requer Python com `pyelftools` e `unicorn`, além de `rustc` e do ELF em `original/SLUS_209.09`. A validação foi executada com Python 3.11 e Unicorn 2.1.4.

## Como as funções foram identificadas

A rotina `0x116F38` lê o byte `+0x0C` e consulta a tabela `0x2EDB50`. Os destinos referenciam as strings entre `0x2EDAD8` e `0x2EDB40`. Em seguida a rotina acrescenta `HP `, em `0x309568`, e o valor formado pelos bits 6 a 13 da palavra em `+0x14` do registro global do jogador. O despacho `0x117070` usa o mesmo byte e a segunda tabela, `0x2EDB70`. Essas referências associam os seis nomes aos manipuladores abaixo. Consulte também `analysis/ee/pseudo/00116000.c`, `00117000.c`, `00118000.c` e `00121000.c`.

| Byte | Rótulo do ELF | Entrada | Regra principal, com o mesmo dono |
|---|---|---|---|
| 0 | INACTIVE | `0x121AE8` | Inicia a chegada apenas para HP 2, 3 ou 4. |
| 1 | ARRIVING | `0x117488` | Soma `4 × dt` à fase. Ao atingir 1, entra no estado 3. |
| 2 | LEAVING | `0x118958` | Soma `dt` à fase. Ao atingir 1, desativa. |
| 3 | GOT MASK | `0x118310` | HP menor que 2 inicia a saída. HP maior ou igual a 3 ativa a máscara reforçada. |
| 4 | GOT BOOSTED MASK | `0x118D78` | HP menor que 3 leva a 3. Caso contrário, o bit `0x400` do campo `+0x10` do jogador leva a 5. |
| 5 | INVINCIBLE | `0x117AD8` | HP menor que 2 inicia a saída. Sem o bit `0x400`, volta a 4. Com o bit ativo, aproxima a máscara e solicita o encaixe ao concluir a fase. |

Cada ciclo executa um manipulador. Por exemplo, a perda de todo o HP no estado 4 leva primeiro ao estado 3 e só no ciclo seguinte ao 2. A troca do dono da máscara desativa os estados 1 a 5. IDs desconhecidos produzem `INVALID` e não têm manipulador.

## Funções auxiliares e representação

- `0x115EA8` reserva `0x6E0` bytes antes de `0x116D48`. O construtor grava a tabela `0x2EE218`, inicializa os identificadores e chama `0x2348D0` para 14 subobjetos de `0x70` bytes. `construct_mask` conserva bytes e bits intocados na memória de entrada. `destruct_mask` reproduz a alteração de tabela em `0x11E018` e informa se seria solicitada a liberação. O destrutor dos subobjetos em `0x23E8B0` recebe, neste caminho, valores cujo bit de liberação é zero.
- `Mask` agrupa apenas os campos de execução recuperados. `Frame` recebe os dados que dependem do motor. O registro em `+0x670` define o dono. A função `set_owner_kind` reproduz a decisão após a consulta externa em `0x116E70`. O byte `+0x0D` guarda os bits de controle. O despacho trata os modos globais 7 e 13 antes de consultar o estado.
- `0x117268`, `0x118828` e `0x1178E8` preparam a chegada, a saída e a entrada na invencibilidade. `0x121B80`, `0x121BD0`, `0x121C50` e `0x1181D8` aplicam as outras transições. Os eventos registram a ordem e determinados argumentos das chamadas externas.
- `0x11C030` calcula o inverso do comprimento quando a norma ao quadrado supera o limiar. A interpolação usa as operações na ordem observada em `0x1175DC`, `0x118A70` e `0x117D88`. `0x1183D8` recebe um alvo transformado ou calcula o ponto médio de dois vetores e adiciona o deslocamento local.

## O que foi testado

O verificador checa o SHA-256 do ELF antes de mapeá-lo na memória do Unicorn. Compila uma ponte Rust temporária e compara os dois resultados para os mesmos dados determinísticos.

| Ensaio | Casos aprovados | Saídas comparadas |
|---|---:|---|
| Atualização da máscara | 2.688 | Rótulo com HP, ID, controle, flags da entidade, fase, distância, quatro vetores XYZ e sequência de eventos selecionados. |
| Construção e destruição | 128 | Todos os `0x6E0` bytes após cada etapa e a decisão de liberar o objeto. Inclui memória inicialmente zerada, toda em `0xFF` e aleatória. |

Os testes de atualização começam em `0x116F38`, `0x116E70` e `0x117070`. O verificador executa os ramos internos do ELF em MIPS64 little-endian. Ele substitui em memória as instruções `LQ` e `SQ` de 128 bits por cópias equivalentes e simula funções externas de consulta, transformação, texto, alocação e comunicação com o motor. Para texto, confere os argumentos das chamadas e monta a representação decimal no verificador. O arquivo original permanece intacto.

A comparação dos floats é bit a bit para as entradas ensaiadas. A aritmética do Unicorn pode divergir do Emotion Engine real. A simulação usa dados sintéticos e cobre um ciclo por caso. Orientações, buffers de transformação, atualização de efeitos, emissão de áudio, processamento vetorial e consequências internas das chamadas externas ainda dependem do restante do motor. O exemplo serve para inspecionar a lógica isoladamente.
