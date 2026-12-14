"""Audita os intervalos do IDA contra a seção .text dos ELF locais."""
from collections import defaultdict
import csv
import hashlib
import json
from pathlib import Path
import re

from elftools.elf.elffile import ELFFile

BASE = Path(__file__).resolve().parents[1]
ANALYSIS = BASE / "analysis"
ASM = re.compile(r"\b__asm(?:__)?\b")


def number(value):
    return f"{value:,}".replace(",", ".")


def percentage(covered, total):
    return f"{100 * covered / total:.3f}".replace(".", ",") + "%"


def write_table(path, fields, rows):
    with path.open("w", encoding="utf-8", newline="") as file:
        table = csv.DictWriter(file, fieldnames=fields, delimiter="\t", lineterminator="\n")
        table.writeheader()
        table.writerows(rows)


def intervals(chunks, start, end):
    """União ordenada de intervalos semiabertos recortados à seção."""
    merged = []
    for lo, hi in sorted(chunks):
        lo, hi = max(start, lo), min(end, hi)
        if lo >= hi:
            continue
        if merged and lo <= merged[-1][1]:
            merged[-1][1] = max(hi, merged[-1][1])
        else:
            merged.append([lo, hi])
    return merged


def measure(chunks):
    return sum(end - start for start, end in chunks)


def complement(merged, start, end):
    cursor = start
    for lo, hi in merged:
        if lo > cursor:
            yield cursor, lo
        cursor = hi
    if cursor < end:
        yield cursor, end


def asm_metrics(folder, entries):
    groups = defaultdict(list)
    for row in entries:
        if row["result"] == "pseudo":
            groups[row["file"]].append((int(row["line"])-1, row["address"]))
    hits = functions = 0
    for file, indices in groups.items():
        lines = (folder / "pseudo" / file).read_text(encoding="utf-8-sig").splitlines()
        indices.sort()
        for (start, address), (end, _) in zip(indices, indices[1:]+[(len(lines), None)]):
            if address not in lines[start]:
                raise ValueError(f"Índice sem correspondência em {folder}/{file}, linha {start+1}")
            count = len(ASM.findall("\n".join(lines[start:end])))
            hits += count
            functions += bool(count)
    return hits, functions


def audit(folder, group):
    meta = json.loads((folder / "meta.json").read_text(encoding="utf-8-sig"))
    directory = {"EE": BASE/"original", "IRX": BASE/"original"/"CRASH6"/"SYS",
                 "ROM": ANALYSIS/"iop"/"rom"}[group]
    binary = directory / meta["input"]
    digest = hashlib.sha256(binary.read_bytes()).hexdigest()
    if digest != meta["sha256"].lower():
        raise ValueError(f"SHA-256 divergente em {binary}")
    with (folder/"functions.tsv").open(encoding="utf-8-sig", newline="") as file:
        entries = list(csv.DictReader(file, delimiter="\t"))
    pseudo = sum(r["result"] == "pseudo" for r in entries)
    if (len(entries), pseudo) != (meta["functions"], meta["pseudocode"]):
        raise ValueError(f"Contagens divergentes em {folder}")
    with binary.open("rb") as file:
        elf = ELFFile(file)
        text = elf.get_section_by_name(".text")
        data = text.data()
        address, offset = text["sh_addr"], text["sh_offset"]
        end = address+len(data)
        vu = elf.get_section_by_name(".vutext")
        vu_bytes = vu["sh_size"] if vu else 0
    if not any(name == ".text" and int(lo,16) == address and int(hi,16) == end
               for name, lo, hi in meta["segments"]):
        raise ValueError(f"Seção .text divergente em {folder}")
    chunks, pseudo_chunks = [], []
    split = 0
    for row in entries:
        parts = [tuple(int(v, 16) for v in chunk.split("-")) for chunk in row["chunks"].split(",")]
        if any(hi <= lo for lo, hi in parts):
            raise ValueError(f"Intervalo inválido em {row}")
        split += len(parts) > 1
        chunks.extend(parts)
        if row["result"] == "pseudo":
            pseudo_chunks.extend(parts)
    merged = intervals(chunks, address, end)
    covered = measure(merged)
    asm_hits, asm_funcs = asm_metrics(folder, entries)
    module = meta["input"]
    gaps = []
    for lo, hi in complement(merged, address, end):
        payload = data[lo-address:hi-address]
        gaps.append(dict(module=module, source=group, start=f"{lo:08X}", end_exclusive=f"{hi:08X}",
                         file_offset=f"{offset+lo-address:08X}", size=hi-lo,
                         all_zero=int(not any(payload)), first_16_bytes=payload[:16].hex()))
    if covered + sum(gap["size"] for gap in gaps) != len(data):
        raise ValueError("Partição incompleta")
    result = dict(module=module, source=group, functions=len(entries), pseudo=pseudo,
                  fallback=meta["asm_fallback"], split_functions=split, chunks=len(chunks),
                  merged_ranges=len(merged), text_bytes=len(data), covered_bytes=covered,
                  covered_pct=f"{100*covered/len(data):.6f}", gaps=len(gaps),
                  gap_bytes=len(data)-covered,
                  zero_gap_bytes=sum(g["size"] for g in gaps if g["all_zero"]),
                  pseudo_bytes=measure(intervals(pseudo_chunks, address, end)),
                  inline_asm_blocks=asm_hits, functions_with_asm=asm_funcs, vutext_bytes=vu_bytes,
                  elf=binary.relative_to(BASE).as_posix(), sha256=digest)
    return result, gaps


def totals(rows):
    keys = ("functions", "pseudo", "fallback", "split_functions", "chunks", "text_bytes",
            "covered_bytes", "gaps", "gap_bytes", "zero_gap_bytes", "inline_asm_blocks",
            "functions_with_asm", "vutext_bytes")
    return {k: sum(row[k] for row in rows) for k in keys}


def report(rows, gaps):
    all_files = totals(rows)
    ee = rows[0]
    iop = totals(rows[1:])
    def table_line(label, row):
        values = [number(row["functions"]), number(row["pseudo"]), number(row["chunks"]),
                  number(row["text_bytes"]), number(row["covered_bytes"]),
                  percentage(row["covered_bytes"], row["text_bytes"]), number(row["gaps"]),
                  number(row["gap_bytes"]), number(row["functions_with_asm"]),
                  number(row["inline_asm_blocks"])]
        return "| " + label + " | " + " | ".join(values) + " |"

    def header():
        return ["| Módulo | Funções | Pseudo | Trechos | .text (B) | Cobertos (B) | Cobertura | Lacunas | Fora (B) | Funções com asm | Blocos asm |",
                "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]

    lines = [
        "# Cobertura da análise estática",
        "",
        f"Nos {len(rows)} ELF, o IDA atribuiu {number(all_files['covered_bytes'])} dos "
        f"{number(all_files['text_bytes'])} bytes de `.text` a funções "
        f"({percentage(all_files['covered_bytes'], all_files['text_bytes'])}). "
        f"O Hex-Rays produziu pseudocódigo para {number(all_files['pseudo'])} funções. "
        f"Em {number(all_files['functions_with_asm'])} delas, o texto conserva pelo menos um bloco `__asm`. "
        "Esses índices medem a análise do binário. A implementação e a validação em Rust são etapas separadas.",
        "",
        *header(),
        table_line("EE", ee),
        table_line("IOP", iop),
        table_line("Total", all_files),
        "",
        "## Como interpretar",
        "",
        f"- O denominador vem da seção `.text` original de cada ELF. Os hashes SHA-256, os limites das seções e as contagens de funções foram conferidos com `meta.json`.",
        f"- Foram lidos os intervalos de `chunks` de cada linha de `functions.tsv`. Há {number(all_files['split_functions'])} funções com trechos separados. A união dos intervalos de cada módulo evita contar bytes compartilhados em duplicidade ou preencher artificialmente espaços entre trechos.",
        f"- As lacunas somam {number(all_files['gap_bytes'])} bytes. Desse total, {number(all_files['zero_gap_bytes'])} pertencem a lacunas inteiramente zeradas. As outras podem incluir instruções, preenchimento, tabelas ou dados. Os intervalos são semiabertos, com fim exclusivo.",
        f"- O campo `inline_asm_blocks` conta ocorrências de `__asm` nos arquivos de pseudocódigo, inclusive blocos com várias instruções. O campo `fallback` conta funções exportadas apenas em assembly. No conjunto, houve {number(all_files['fallback'])} desses casos.",
        f"- O executável do EE também contém {number(ee['vutext_bytes'])} bytes em `.vutext`, fora do cálculo. Os programas de unidades vetoriais e os overlays DVP precisam de análise específica. A porcentagem de `.text` não mede a cobertura deles, dos dados, dos recursos do disco ou da jogabilidade.",
        "",
        "## Por módulo",
        "",
        *header(),
        *(table_line(row["module"], row) for row in rows),
        "",
        "## Maiores lacunas com bytes não nulos no EE",
        "",
        "| Início | Fim exclusivo | Offset no ELF | Bytes |",
        "|---|---|---|---:|",
    ]
    largest = sorted((g for g in gaps if g["source"] == "EE" and not g["all_zero"]),
                     key=lambda g: -g["size"])
    for g in largest[:8]:
        lines.append(f"| `{g['start']}` | `{g['end_exclusive']}` | `{g['file_offset']}` | {number(g['size'])} |")
    if not largest:
        lines.append("| Nenhuma | — | — | 0 |")
    lines += ["", "## Reprodução", "",
              "Execute `python tools/coverage_report.py` com pyelftools instalado. O programa lê as exportações locais sem abrir o IDA. Ele recria este relatório, [o índice de cobertura](../analysis/coverage.tsv) e [a lista de lacunas](../analysis/gaps.tsv). Nos índices, endereços e offsets são hexadecimais. Tamanhos e contagens estão em decimal.", ""]
    (BASE/"docs"/"coverage.md").write_text("\n".join(lines), encoding="utf-8")


def main():
    folders = [(ANALYSIS/"ee", "EE")]
    for name, group in (("disc", "IRX"), ("rom", "ROM")):
        folders.extend((p.parent, group) for p in sorted((ANALYSIS/"modules"/name).glob("*/functions.tsv")))
    if len(folders) != 25:
        raise ValueError(f"Esperados 25 módulos, encontrados {len(folders)}")
    rows, gaps = [], []
    for folder, group in folders:
        row, missing = audit(folder, group)
        rows.append(row)
        gaps.extend(missing)
    write_table(ANALYSIS/"coverage.tsv", list(rows[0]), rows)
    write_table(ANALYSIS/"gaps.tsv",
                "module source start end_exclusive file_offset size all_zero first_16_bytes".split(), gaps)
    report(rows, gaps)
    print(totals(rows))
    print(rows[0])


if __name__ == "__main__":
    main()

