# Tradução estática da unidade vetorial em Rust

A biblioteca [analysis/vu-rust/lib.rs](../analysis/vu-rust/lib.rs) reúne as 40 regiões da seção `.vutext` do `SLUS_209.09` americano. O gerador [tools/vu_rust.py](../tools/vu_rust.py) confere o SHA-256 do ELF local, remonta as operações a partir dos operandos e compara todos os 53.568 bytes com a seção original antes de gerar Rust.

| Conteúdo | Contagem | Bytes |
|---|---:|---:|
| Pares com operações identificadas | 6.662 | 53.296 |
| Pares zerados mantidos como posições sem efeito | 20 | 160 |
| Registros de transferência DMA/VIF fora do código | 14 | 112 |

Cada posição tem um trecho de Rust com os operandos explícitos. O índice [pairs.tsv](../analysis/vu-rust/pairs.tsv) liga a posição ao endereço original, à linha do arquivo Rust e às duas operações. [operations.tsv](../analysis/vu-rust/operations.tsv) discrimina as 75 formas superiores e 39 inferiores, incluindo NOP e ZERO. Não há interpretação de opcodes durante a execução da biblioteca.

## Uso

`Layout::install(indice, base)` coloca uma região na memória de microprogramas. A base e `Vu.pc` são medidas em pares de oito bytes. Cada chamada a `Layout::step(&mut vu)` executa um par. Um destino sem região instalada devolve `None`. As 35 regiões `raw_*` têm base dinâmica. Para `mpg_*`, use `PROGRAMS[indice].first` conforme o comando MPG da cadeia selecionada. Instalar uma região substitui as posições sobrepostas. Consulte os [limites e evidências](vu.md) antes de associar regiões ao mesmo carregamento. Os limites de `raw_17` e `raw_18` continuam inferidos da tabela.

[ee/vu_machine.rs](../ee/vu_machine.rs) mantém os registradores, a memória e os resultados pendentes. As duas vias leem o mesmo estado inicial dos vetores e a operação superior usa o valor anterior de I quando há LOI. A escrita superior ocorre depois da operação inferior. Os 224 desvios relativos e os 70 indiretos deixam executar um par de atraso, assim como as 42 marcas E antes da parada. O modelo acompanha as latências de Q, flags e dependências de registradores. A marca M produz um evento de sincronização. XGKICK fornece o endereço do pacote em unidades de 16 bytes. Cabe ao chamador tratar os eventos, alimentar a memória e fornecer TOP.

## Verificação reproduzível

Na raiz do projeto, com Python, pyelftools e Rust, execute `python tools/vu_rust.py --check`. O comando gera o código, compila todas as regiões e executa nove testes. Um dos testes compara toda a memória e os endereços de quatro pacotes de `raw_00` com o caminho de geometria escrito separadamente em [src/vu.rs](../src/vu.rs). Há testes para o atraso do fim e dos desvios, JALR com destino e retorno no mesmo registrador, I anterior, latência e arredondamento de uma soma de magnitudes muito diferentes.

Para comparar também com o intérprete C++ local, execute `python tools/vu_rust.py --reference` no Windows com as bibliotecas do projeto `native/build-pc` compiladas. O script usa o MSVC 2022 Community ou o caminho de `vcvars64.bat` informado pela variável `VCVARS64`. [tools/vu_reference.cpp](../tools/vu_reference.cpp) executa as palavras originais em `VuInterpreterTier` com a unidade VU1, sem saída gráfica. O teste Rust de captura roda separadamente nessa etapa.

| Conjunto | Casos | Divergências |
|---|---:|---:|
| Cada par isolado | 6.682 | 0 |
| Janelas a cada sete posições, até 64 pares e eventual par de atraso | 971 | 0 |
| Cada desvio com dois estados de registradores inteiros, incluindo o destino após o atraso | 588 | 0 |
| Total | 8.241 | 0 |

As capturas de 588 bytes incluem VF, VI, ACC, Q, I, R, status, MAC, CLIP, hash FNV-1a de 32 bits dos 16 KiB de dados e posição do último par executado. Nos testes de desvio um destino fora da região é preenchido com NOP em ambos os modelos. Os hashes dos resultados e a versão do compilador constam em [checks.json](../analysis/vu-rust/checks.json).

Os testes usam dados sintéticos e comparam um modelo de software. Não comprovam equivalência em todos os valores, na precisão do hardware, nos tempos de execução, na sincronização com o EE ou no desenho pelo GS. O tratamento específico da VU0 é parcial. A integração com DMA, VIF, GIF e o executável de PC permanece separada. A cobertura integral se refere aos pares recuperados da seção, sem demonstrar quais caminhos cada fase do jogo executa.
