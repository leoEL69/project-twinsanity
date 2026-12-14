# Edição americana e base europeia

A versão de PC usa os dados do disco americano `SLUS_209.09` com código derivado da edição europeia `SLES_525.68`. A auditoria encontrou correspondência nos **348 comandos e 293 condições** aceitos pelos construtores de scripts americanos. Encontrou também uma condição extra na base europeia, uma correção necessária no nome do executável em memória e duas opções do port que influem na trajetória do jogador.

A comparação estrutural usou o disco fornecido, o mapa do projeto e o código nativo. As medições de movimento usaram a RC05 de PC com o mesmo disco embutido. Faltam trajetórias de referência obtidas pela execução do jogo americano de PS2 com os mesmos comandos. Não há evidência de equivalência integral quadro a quadro.

## Como conferir o disco e o código

Execute na raiz com Python 3.10 ou mais recente e a árvore `native/` preparada. Substitua o caminho pelo do disco local.

```powershell
python -B tools/check_region.py --iso "D:\caminho\Crash Twinsanity (USA).iso"
```

O [verificador](../tools/check_region.py) lê o disco inteiro, consulta `SYSTEM.CNF`, recompõe os dados do executável com `native/tools/discs/elf_region_map.py` e verifica as referências do código. Ele escreve os resultados no terminal e retorna erro se encontrar uma divergência inesperada. Não requer IDA, rede, compilação, arquivos da pasta `analysis` ou execução do jogo.

| Item | Resultado local |
|---|---|
| Identificação | `BOOT2` aponta para `SLUS_209.09`, versão 2.00, NTSC. Há 39 arquivos no disco. |
| Disco | 2.108.489.728 bytes, CRC-32 `06c5bb4a`, SHA-1 `4f1a56f633c1b500bf3e39a0df1fdc8f101018ff`. Mesmo SHA-1 informado para o DVD embutido em `analysis/pc-link.json`. |
| Executável de PS2 | 2.151.940 bytes, SHA-256 `8d114879fb704d328394771aec6276136bdb4ecf4c5f8de06139b7b42974038f`. A cópia local em `original/SLUS_209.09` coincidiu byte a byte com o ELF extraído em memória. |
| Dados | 42 segmentos, 197.990 bytes copiados. O mapa processou 12.355 palavras, sendo 11.914 por referência de código, 439 pela faixa do endereço e 2 por referência de dados. Nenhuma ficou sem destino. O mapa ainda fornece 13 palavras europeias explícitas. |
| Unidade vetorial | Os 53.568 bytes de `.vutext` do ELF americano em `0x2D9A10` chegam intactos à posição `0x2D9D90` do módulo. Isso mede a cópia dos bytes, sem avaliar a execução vetorial. |

O [mapa de região](../native/launcher/discs/region_map_SLUS-20909.json) foi criado anteriormente com dois executáveis. Sua seção `coverage` registra 1.503 de 1.506 símbolos de dados europeus com correspondência, 146 bytes diferentes em 58 intervalos da imagem de dados e 14 palavras com destinos de código divergentes. Dez destas ficam em uma só tabela de saltos, duas no construtor de condições e duas em outras tabelas. Esses números são metadados do mapa. Não recebemos outro disco europeu para refazer essa comparação. O mapa abrange dados e ponteiros. A lógica executada no PC continua sendo a descrita no [inventário das traduções](usa.md).

## O que muda no carregamento

- **Tempo e imagem.** O disco americano fornece 512 × 448 e `g_Pal = 0` em `0x309744`, `0x309748` e `0x30974C`. A cópia no módulo mantém esses valores em `0x309AE4`, `0x309AE8` e `0x309AEC`. O construtor do relógio em `native/game/src/main.cpp` seleciona a taxa NTSC. O perfil de região de `disc_regions.cpp` usa 60 Hz. O leitor de INI em `native/runner/main.cpp` ignora a preferência de 50 Hz para este disco. A opção explícita de teste `--hz` tem precedência. A frequência de apresentação de vídeo é outra configuração.
- **Idiomas.** A primeira entrada em `0x2E6F00` aponta para `American` e as quatro seguintes são nulas. A camada de compatibilidade de `te_region.cpp` expõe a fonte `Startup\Fonts\Crash.psf` sob o nome europeu `StartUp\Fonts\Crash_Euro.psf`. O índice virtual cresce de 27.376 para 27.381 bytes. A fonte do disco permanece intacta. O [português](pt-br.md) é um pacote de texto do port. A fala usa `American.mb`.
- **Vídeos.** Os 20 registros de `g_Movies` em `0x2E70F8` apontam para arquivos existentes. Os cabeçalhos MPEG-2 conferem com o nome, a resolução e a proporção esperados. Há duas entradas 512 × 448 em 4:3, doze 512 × 288 em 16:9 e seis 640 × 480 em 4:3, todas a 30 quadros por segundo. Cada registro declara uma trilha. `H04_A.PSS` e `SPYRO.PSS` estão fora dessa tabela. Isso não determina se outra rotina os reproduz. O teste de cabeçalhos não avalia som ou sincronismo.
- **Cartões.** O módulo mantém `BA`, `SLUS-20909` e `BASLUS-20909`. A classe em `native/game/src/game/savedevice.cpp` ainda usa `BE` e `SLES-52568` para formar a pasta. O runner separa as regiões acrescentando `-SLUS-20909` à raiz do cartão. O ensaio encontrou `mc-SLUS-20909/mc0/BESLES-52568/BASLUS-20909`, bancos 0 a 3, `Crash.ico` e `icon.sys`. Mantivemos a estrutura para preservar os arquivos existentes. A importação direta de um cartão de PS2 requer outro ensaio.

## Correção restrita do nome do executável na RC06

O mapa lia os quatro bytes finais do nome em `0x3069B8` como o inteiro `0x0039302E` e os convertia em `0x0038362E`. São as sequências ASCII `.09` e `.68`, ambas com terminador nulo. A conversão produzia `SLUS_209.68`. O símbolo `D_003069B0` tem tipo `asciz` no índice nativo.

Em [te_region.cpp](../native/runner/te_region.cpp), `LoadImage` recupera os 12 bytes de `0x207600` no arquivo, endereço virtual americano `0x306600`. Exige o mapa interno, o serial e o SHA-256 acima, a origem correta e a sequência híbrida exata no destino. Somente `0x3069B9` e `0x3069BA` mudam na RAM. A identificação do disco já usa `SYSTEM.CNF`. Não observamos falha de inicialização causada por esse texto. A verificação de disco do PS2 em `src/platform/ps2/stream.cpp` fica fora da lista de fontes do PC.

O ensaio isolado em C++ chamou o carregador real e comparou a memória inteira. Passaram o caso corrigido, um mapa externo, um ELF com SHA diferente e outra sequência no destino. Os três controles preservaram os bytes produzidos pelo respectivo mapa. O código e o registro locais ficam em `analysis/rc06/region/check.cpp` e `check.log`. O verificador Python reproduz a transformação esperada de forma independente. Não chama o C++ modificado.

| SHA-256 da faixa de RAM de `0x2D9D90` até antes de `0x3DB200` | Etapa |
|---|---|
| `b8b2622389d92a04098c9a596affc8cb7a8f5498e61bf19e50265d4f5b867af1` | Após o mapa original, incluindo a área zerada |
| `1449557d9bab717b890286f4837767700acfd9bd3c444ea9c19fe2c7266473e4` | Após restaurar o texto e antes de converter as referências de código para o módulo |

## Decisões dos scripts

| Construtor | Endereço americano | Tabela americana | IDs aceitos | Tabelas virtuais distintas | Extras no código nativo |
|---|---|---|---:|---:|---|
| `BuildScriptCommand` | `0x1017C8` | `0x2EC1E0`, 663 entradas por ID | 348 | 309 | Nenhum |
| `BuildScriptCondition` | `0x106CE8` | `0x2ECC40`, 646 entradas pelo ID mais um | 293 | 284 | 177 |

O verificador lê as tabelas de salto do ELF e descarta as entradas que retornam nulo em `0x106CC8` e `0x108DEC`. Compara os IDs aos `case` em `commands.cpp` e `conditions.cpp`. Para cada ID aceito, segue as cargas de constantes MIPS e a gravação da tabela de métodos pelo construtor, no deslocamento 8 para comandos e 16 para condições. Compara o último endereço encontrado ao símbolo do cabeçalho C++ convertido para o espaço americano. Os comandos 514, 523, 546 e 563 gravam antes a tabela da classe base. Os 641 endereços finais observados coincidiram.

É uma análise estática limitada. O rastreamento ignora funções auxiliares e segue o construtor delegado quando o código o indica. Nos comandos 557, 564, 565 e 582 para na primeira bifurcação, depois da gravação. Faltam comparar os efeitos dos métodos, seus parâmetros, caminhos posteriores e sequências completas dos scripts.

O ID 177 lê `0x108DEC` em `0x2ECF08`, retornando zero na revisão americana. A base europeia cria `FocusInSameChunkCondition`, que testa se o alvo acordado está na mesma área do agente. Não demonstramos que um script original americano use esse ID. Remover o caso pode quebrar conteúdo compatível com a base europeia. Nenhuma mudança foi feita no construtor.

## O que os replays demonstram

Os [relatórios da RC05](validacao.md) em inglês e português registram `slide steering fixed` na linha 7 dos dois `stderr.log`. Os 518 blocos de movimento, 138 transições e marcos coincidem entre as duas partidas de PC. A prova usa 159.601 entradas e 517.021 amostras por idioma. Os cabeçalhos dos controles identificam línguas diferentes. Os testes [do controle](pad.md), [do menu](menu.md) e [do movimento](player.md) comparam trechos recuperados do ELF separadamente.

### Influência da tela no replay

Repetimos as primeiras 3.114 entradas da gravação em inglês até o ciclo 13.120, com cartões vazios e sem restaurar estado. O executável de PC foi o mesmo da campanha RC05, SHA-256 `a6489f62674b671327ed3dd21cccea2d00688ea54cc428175e7ab944312d5069`. A medição compara cada linha de posição, velocidade, direção, câmera, estado e relógio impressa pelo jogo. Valores arredondados do registro não permitem inferir igualdade de toda a memória.

| Opções | Até o ciclo | Resultado contra a campanha original em `fixed` e proporção automática |
|---|---:|---|
| `retail` e `auto` | 13.120 | 11.841 de 11.841 amostras iguais. O rastreamento não detectou deslize de joelhos. |
| `retail` e `4:3` | 3.350 | 2.071 de 2.071 amostras iguais. |
| `retail` e `16:9` | 3.350 | Primeira diferença em 3.172, 179 amostras diferentes. |
| `fixed` e `16:9` | 3.350 | Primeira diferença em 3.172. As 2.071 amostras coincidiram com o ensaio em `retail` e `16:9`. |

A cena da praia começa em 3.138 nos dois formatos. A passagem de `Watching` para `StartingPlay` ocorre em 3.173 no formato automático e 3.177 em 16:9. O jogador volta a `Playing` em 3.175 e 3.179, respectivamente. O primeiro Círculo no controle gravado só aparece em 12.865. O ajuste simples para repetir esse trecho é usar `--aspect auto` com cartão vazio ou `--aspect 4:3`. O ensaio isolou a opção de tela. A causa interna dos quatro ciclos e a sincronização do restante da campanha em `retail` continuam em aberto.

### Deslize de joelhos de Crash

No ELF, `0x143AE8` lê as propriedades 0x2D, 0x2F, 0x31 e 0x2C. A instrução `SUB.S` em `0x143CDC` obtém o tempo restante e `DIV.S` em `0x143CF8` divide o ângulo por esse tempo. O caminho `retail` de `CrouchController::Slide` em [charactermoves.cpp](../native/game/src/game/charactermoves.cpp) preserva esse cálculo. O modo `fixed` limita o divisor a pelo menos meio quadro. É um ajuste do port, distinto da direção da câmera e da descida de gelo.

Numa contraprova controlada, retomamos o estado de teste da praia em 2.668 e usamos o controle da gravação até 2.699. Em 2.700 aplicamos Círculo e analógico esquerdo para a direita. Em 2.718 soltamos tudo. O registro `TE_TRACE_MOVES=1` mostra o mesmo ângulo de −6,965° em 2.709. Em **2.710**, o giro solicitado foi 1.481.423 em `retail` e 178.964 em `fixed`. A orientação passou para **127,748°** e **9,299°**, respectivamente, com direção-alvo de 28,981°. O teste demonstra o efeito das opções de PC. Não medimos o ângulo final no PS2.

### Repetição opcional dos ensaios curtos

O teste abaixo usa os arquivos de validação locais da RC05, inclusive o estado compatível com a mesma versão. Eles não fazem parte do repositório de fontes. A prova estática acima dispensa esses arquivos. O script cria uma pasta nova em `analysis`, usa configurações temporárias, cartões isolados, o pacote instalado com disco embutido e o modo sem janela, sem áudio nem filmes. Cada linha de comparação informa os dois nomes, quantas amostras leu em cada lado, a quantidade de diferenças e o primeiro ciclo diferente, se houver.

```powershell
@'
from datetime import datetime
from pathlib import Path
import sys
sys.path.insert(0, "tools")
import campaign_start as cs
cs.LAUNCH = "$env:TE_TRACE_MOVES='1'\n" + cs.LAUNCH
ref = Path("analysis/rc05/campanha-en")
pad = cs.read_pad(ref / "campaign.padlog")
out = Path("analysis") / datetime.now().strftime("region-%Y%m%d-%H%M%S-%f")
out.mkdir()
def run(tag, mode, aspect, stop, inputs=pad, state=None):
    cfg = (out / (tag + ".ini")).resolve()
    cfg.write_text(f"game.slide_steering = {mode}\ngame.camera_invert_x = on\n"
                   "game.camera_invert_y = on\ngame.hz = 60\ndisc.speed = console\n")
    args = f' --config "{cfg}" --disc-speed console --aspect {aspect}'
    if cs.run(out / tag, inputs, stop, iso=None, state=state, extra=args):
        raise SystemExit(tag)
    return out / tag
def samples(folder, stop):
    with (folder / "stderr.log").open(errors="replace") as f:
        for line in f:
            if line.startswith("[probe] @") and " pos " in line:
                t = int(line.split()[1][1:])
                if t > stop:
                    break
                yield t, line.rstrip()
def compare(a, b, stop):
    x, y = dict(samples(a, stop)), dict(samples(b, stop))
    diff = sorted(t for t in x.keys() | y.keys() if x.get(t) != y.get(t))
    print(a.name, b.name, len(x), len(y), len(diff), diff[:1])
a = run("normal", "retail", "auto", 13120)
compare(a, ref, 13120)
for mode in ("fixed", "retail"):
    compare(run("wide-" + mode, mode, "16:9", 3350), a, 3350)
trial = {k:v for k,v in pad.items() if k < 2700}
trial.update({2700:"2000 255 128 128 128", 2718:"0000 128 128 128 128"})
def slide(mode):
    return run("slide-" + mode, mode, "auto", 2760, trial, ref / "at2668.ps2st")
compare(slide("fixed"), slide("retail"), 2760)
print(out)
'@ | python -B -
```

Os logs de referência locais desta auditoria ficam em `analysis/rc06/region/`, nas pastas `auto-retail`, `short-a43`, `short-aauto`, `short-fix`, `usa-retail`, `slide-fixed` e `slide-retail`. Os testes não gravaram nos cartões ou nas configurações da instalação. A correção de nome foi validada separadamente com o carregador da RC06. A RC05 usada nos ensaios curtos é anterior a ela.
