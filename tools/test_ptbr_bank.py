"""Confere o banco da RC06 diretamente na mídia local. Não inicia o jogo nem grava arquivos."""

import argparse
from pathlib import Path
import re
import sys
from unittest.mock import patch

sys.dont_write_bytecode = True
from ptbr_menu import AGENT, CODE, KEYS, PORT, ROOT, make_bank, make_font, need, read_usa, sha


def verify(iso, pack):
    original, font = read_usa(iso)
    atlas, extended = make_font(font)
    bank = (pack / "data/ptbr.bank").read_bytes()
    need((pack / "data/ptbr.font").read_bytes() == atlas, "Atlas diferente da fonte local.")
    need(bank == make_bank(original, font, extended), "Banco desatualizado.")

    # Leitor independente por fim de linha, como a tabela do host.
    rows = bank.split(b"\r\n")
    need(rows.pop() == b"", "Banco sem CRLF final.")
    actual = {}
    while rows:
        tag, name, count, key = rows.pop(0).decode("ascii").split()
        need(tag == "@@" and name not in actual, "Cabeçalho inválido ou duplicado.")
        group, rows = rows[:int(count)], rows[int(count):]
        need(len(group) == int(count) and all(group), f"Seção truncada em {name}.")
        if name in original:
            source = original[name]
            need(all(len(a)//32 == len(b)//32 for a, b in zip(group, source, strict=True)),
                 f"Alocação diferente em {name}.")
            need(len(group) == KEYS[name][0] and sum(map(len, group)) + 2*len(group) < 8192,
                 f"Seção grande demais em {name}.")
            changes = {i for i, (src, dest) in enumerate(zip(source, group)) if src != dest}
            unchanged = {6, 8, 23, 30, 31, 88, 97} if name == "Code" else {0, 1, 2, 3, 21, 24, 25}
            need(changes == set(range(len(source))) - unchanged, f"Cobertura inesperada em {name}.")
        elif name == "Port":
            source = [label.encode("ascii") for label in PORT]
        else:
            need(name == "Menu", "Seção inesperada.")
            source = [entry.split(b"\t", 1)[0] for entry in group]
            need(len(set(source)) == len(group), "Chave duplicada em Menu.")
        need(sha(b"\n".join(source)) == key, f"Assinatura inválida em {name}.")
        actual[name] = [entry.decode("latin1") for entry in group]

    labels = dict(line.split("\t") for line in actual["Menu"])
    need(len(labels) == 54 and len(actual["Port"]) == 2, "Cobertura de menus do PC incompleta.")
    game = ROOT / "native/platform/nativeee/host"
    selector = (game / "mod_level_select.cpp").read_text(encoding="utf8")
    rows = re.findall(r'^\s*\{"([^"]*)",', selector, re.M)
    need(len(rows) == 26 and all(label in labels for label in rows), "Seletor de fases incompleto.")
    for index, row in enumerate((1, 2, 3, 5, 7, 8, 9, 10, 13, 14, 15, 16, 18, 19, 20, 21)):
        full, slot = actual["Code"][71 + index], actual["Code"][188 + index]
        need(labels[rows[row]] == full and slot.replace(" ", "") == full.replace(" ", ""),
             f"Fase {index} diferente no cartão, no seletor ou na galeria.")
    # Uma edição que apague botões, troque a ordem ou altere o heap deve falhar.
    for mapping, index, invalid in (
        (AGENT, 26, AGENT[26].replace("[", "")),
        (AGENT, 41, AGENT[41].translate(str.maketrans("\\]", "]\\"))),
        (AGENT, 50, "texto longo para passar~para outro bloco de memória"),
        (CODE, 49, CODE[49].replace("(xxx)", "teste")),
        (CODE, 188, "largodemaisparaoespaço"),
        (CODE, 10, "jogo*"),
    ):
        with patch.dict(mapping, {index: invalid}):
            try:
                make_bank(original, font, extended)
            except ValueError:
                continue
        raise ValueError(f"Edição inválida aceita na linha {index}.")
    print(f"OK. 305 linhas de jogo, 56 entradas do PC, 26 itens do seletor e 6 casos negativos. SHA-256 {sha(bank)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--iso", type=Path, required=True)
    parser.add_argument("--pack", type=Path, default=ROOT / "analysis/rc06/localizacao/portuguese")
    args = parser.parse_args()
    verify(args.iso, args.pack)
