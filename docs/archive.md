# Arquivos de dados e áudio de SLUS_209.09

O módulo `src/archive.rs` recupera a leitura do índice de recursos, a busca por nome e a escolha do banco de áudio. Os números abaixo correspondem à ISO americana fornecida. Os nomes das funções Rust são descritivos e os endereços são virtuais do ELF.

## Uso

Execute na raiz do projeto com os seis arquivos em `original/CRASH6`. O primeiro comando lista os recursos em ordem de gravação. O segundo lista os IDs de áudio com o banco efetivamente escolhido. O terceiro copia um recurso para um destino novo. Se o arquivo já existir, a operação falha sem sobrescrevê-lo.

```powershell
cargo run --example archive
cargo run --example archive -- audio
cargo run --example archive -- extrair 'Language\Code\American.txt' 'American.txt'
cargo test --lib archive:: -- --include-ignored
```

O exemplo aceita também barras normais. A função interna usa as barras invertidas presentes no disco. A extração copia os bytes originais, sem converter os formatos de modelos, texturas ou áudio.

## Índice CRASH.BH

A rotina em `0x002B4D18` anexa os sufixos `.BH` e `.BD`. A tabela virtual em `0x00306AD8` aponta para o leitor em `0x002B43A0`. Essa função consome uma palavra inicial e testa a posição do cursor contra o tamanho do cabeçalho em `0x002B4574`. A primeira palavra vale 1281 nesta edição. Sua finalidade permanece desconhecida.

Após a palavra inicial, cada registro contém quatro campos contíguos. Todos os inteiros no disco são de 32 bits em ordem little-endian.

| Campo | Tamanho | Interpretação |
|---|---:|---|
| Comprimento | 4 bytes | Número de bytes do nome |
| Nome | Variável | Caminho ASCII sem terminador |
| Deslocamento | 4 bytes | Posição inicial relativa a CRASH.BD |
| Tamanho | 4 bytes | Número de bytes do recurso |

O laço em `0x002B44DC` converte em maiúsculas os caracteres marcados com o bit 1 da tabela em `0x003081A1`. Para o conjunto ASCII, são precisamente as letras de a até z. A rotina em `0x002B65A8` mantém as chaves em ordem decrescente, substituindo chaves já existentes. O Rust guarda a ordem física e monta um índice ordenado separado. Na busca, `0x002B69C0` coloca o nome solicitado em maiúsculas, remove a primeira ocorrência de `HOST0:` por meio de `0x00203E30` e chama a busca binária em `0x002B4F50`.

Na cópia analisada, os **612 registros** ocupam todos os 27.376 bytes do BH e cobrem o BD sem lacunas ou sobreposições, do primeiro byte até o limite exclusivo de **890.851.747 bytes**. Há 302 recursos em Extras, 268 em Levels, 34 em Language e 8 em Startup. O teste `usa_disc` consulta cada nome e confere as faixas em ordem contra o tamanho real do BD.

## Bancos MUSIC e AMERICAN

`0x00173B44` e `0x00173B4C` iniciam os dois carregamentos. A rotina compartilhada em `0x002AB160` carrega o arquivo MH e abre o MB correspondente. O cabeçalho MH tem a quantidade de entradas e um segundo inteiro que vale 65.536 e participa do cálculo do tamanho de buffer em `0x001E65E4`. Cada entrada ocupa 20 bytes.

| Deslocamento na entrada | Conteúdo |
|---|---|
| +0 | Tipo 0 mono, 1 estéreo ou 2 redirecionamento para idioma |
| +4 | Tamanho em bytes |
| +8 | Deslocamento em bytes no MB |
| +12 | Frequência em Hz |
| +16 | Parâmetro enviado a `0x001E7800`, com finalidade ainda incerta |

`0x002AD530` usa o menor valor entre o ID pedido e o último índice. Os caminhos em `0x001DD7D0` e `0x001DDC70` consultam primeiro MUSIC. Se o tipo é 2, buscam o mesmo ID em AMERICAN. A interpretação de mono e estéreo vem do número de canais alocados a partir de `0x001E09B8`. O trecho em `0x001E0B20` passa o deslocamento e o tamanho para a transferência. A função em `0x001E7480` desloca a frequência 12 bits à esquerda em uma palavra de 32 bits e divide o resultado com sinal por 48.000. A taxa de 32 kHz produz 2730 e a de 48 kHz produz 4096.

Cada banco possui **143 entradas**. Há 68 redirecionamentos para AMERICAN. Vários IDs apontam para a mesma faixa. O teste com o disco verifica a seleção de todos os IDs e a validade dos intervalos nos dois arquivos MB. Os leitores também rejeitam cabeçalhos truncados e faixas além do fim do arquivo. A equivalência com a execução no console ainda não foi medida.

