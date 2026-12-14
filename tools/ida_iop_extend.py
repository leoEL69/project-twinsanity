"""Executar via iop_gaps.py --run-ida, sempre numa cópia separada."""
import csv
import json
import os
from pathlib import Path
import runpy
import traceback

import ida_auto
import ida_bytes
import ida_funcs
import ida_loader
import ida_nalt
import ida_pro
import ida_ua
import idautils


ROOT = Path(__file__).resolve().parents[1]
OUT = Path(os.environ["TW_OUT"]).resolve()
BASE = (ROOT / "analysis/iop-reviewed").resolve()


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def extend():
    db = Path(ida_loader.get_path(ida_loader.PATH_TYPE_IDB)).resolve()
    check(BASE in OUT.parents and db == OUT / "image.i64", "Banco fora da revisão")
    if OUT == BASE / "rom/LOADCORE/aliases":
        check(not db.samefile(OUT.parent / "image.i64"), "Banco principal")
        ida_auto.auto_wait()
        plan = json.loads((OUT.parent / "plan.json").read_text(encoding="utf-8"))
        check(ida_nalt.retrieve_input_file_sha256().hex() == plan["sha256"], "ELF divergente")
        aliases = []
        for op in plan["actions"]:
            if op["category"] != "uncached":
                continue
            a, b = op["start"], op["end"]
            target = a + 28
            check(list(idautils.Chunks(a)) == [(a, b)] and ida_bytes.get_dword(a+12) == 0x258c0000 | target
                  and ida_bytes.get_dword(a+24) == 0x01800008, "Alias divergente")
            # O alias começa no próprio delay slot do jr. Iniciar o bloco
            # auxiliar logo depois evita que o IDA o trate como terminal.
            check(ida_bytes.get_dword(target) == 0x40806000 and ida_funcs.del_func(a)
                  and ida_funcs.add_func(target + 4, b), "Falha ao isolar continuação")
            aliases.append((a, target, b))
        ida_auto.auto_wait()
        check(len(aliases) == 3 and all(list(idautils.Chunks(t + 4)) == [(t + 4, b)] for a,t,b in aliases),
              "Limites das continuações divergentes")
        (OUT / "entries.json").write_text(json.dumps(aliases), encoding="utf8")
        return
    check(OUT.parent.name in ("rom", "disc"), "Pasta desconhecida")
    source = ROOT / "analysis/modules" / OUT.parent.name / OUT.name
    check(not db.samefile(source / "image.i64"), "Banco original")
    ida_auto.auto_wait()
    plan = json.loads((OUT / "plan.json").read_text(encoding="utf-8"))
    check(ida_nalt.retrieve_input_file_sha256().hex() == plan["sha256"], "ELF divergente")
    with (source / "functions.tsv").open(encoding="utf-8") as f:
        original = {int(r["address"], 16) for r in csv.DictReader(f, delimiter="\t")}
    loaded = set(idautils.Functions())
    planned = {x["start"] for x in plan["actions"]}
    check(original <= loaded <= original | planned, "Banco divergente %s" % sorted(loaded ^ original))
    (OUT / "auto.json").write_text(json.dumps(sorted(loaded - original)),encoding="utf8")
    requested = set(original)
    for span in plan["actions"]:
        a, b = span["start"], span["end"]
        tail = span.get("merge")
        before = span.get("previous_end", a)
        check(0 <= a <= before < b <= plan["text"] and a % 4 == b % 4 == 0, "Faixa inválida")
        f = ida_funcs.get_func(a)
        if a in loaded - original and f and f.start_ea == a and f.end_ea == b:
            requested.add(a)
            ida_bytes.set_cmt(a, span["evidence"], True)
            continue
        if a in original:
            check(f and f.start_ea == a and f.end_ea == before, "Função original divergente")
        else:
            check(f is None, "Início ocupado")
        if tail is not None:
            # Três epílogos de LOADCORE foram reconhecidos como nullsub
            # isoladas. Só unimos o retorno exato, sem chamadas para ele.
            f = ida_funcs.get_func(tail)
            # Na importação IRX, addiu $zero,$zero,N guarda um ordinal.
            # O IDA às vezes apresenta N como um deslocamento para .text.
            refs = [ea for ea in idautils.DataRefsTo(tail)
                    if ea-4 not in plan["stubs"] or ida_bytes.get_dword(ea) != (0x24000000 | tail)]
            check(f and f.start_ea == tail and f.end_ea == b
                  and not list(idautils.CodeRefsTo(tail, False)) and not refs,
                  "Referência independente em %X %s" % (tail,refs))
            if span["category"] == "entry_merge":
                check(a == 0 and before == tail and ida_bytes.get_dword(tail) >> 26 == 3
                      and ida_bytes.get_dword(b - 8) == 0x03E00008, "Entrada divergente")
            else:
                check(OUT.name == "LOADCORE" and b == tail + 8 and ida_bytes.get_dword(tail) == 0x03E00008
                      and ida_bytes.get_dword(tail+4) == 0, "Epílogo não isolado")
            check(ida_funcs.del_func(tail), "Falha ao reunir epílogo")
            requested.remove(tail)
        for ea in range(before, b, 4):
            check(ida_funcs.get_func(ea) is None, "Sobreposição em %X" % ea)
            size = ida_ua.decode_insn(ida_ua.insn_t(), ea)
            # O processador MIPS agrupa sequências em macroinstruções do IDA.
            check(size > 0 and size % 4 == 0 and ea + size <= b, "Instrução inválida em %X, largura %d" % (ea,size))
        check(ida_bytes.get_item_head(before) == before and ida_bytes.get_item_end(b-1) <= b,
              "Item ultrapassa intervalo em %X" % before)
        if not all(ida_bytes.is_code(ida_bytes.get_flags(ida_bytes.get_item_head(p))) for p in range(before, b, 4)):
            ida_bytes.del_items(before, ida_bytes.DELIT_SIMPLE, b - before)
            ea = before
            while ea < b:
                size = (ida_bytes.get_item_size(ea) if ida_bytes.is_code(ida_bytes.get_flags(ea))
                        else ida_ua.create_insn(ea))
                check(size > 0 and size % 4 == 0 and ea + size <= b, "Erro ao criar instrução em %X" % ea)
                ea += size
        if a in original:
            check(ida_funcs.set_func_end(a, b), "Erro ao ampliar %X" % a)
        else:
            check(ida_funcs.add_func(a, b), "Erro ao criar %X" % a)
            requested.add(a)
        ida_bytes.set_cmt(a, span["evidence"], True)
    ida_auto.auto_wait()
    final = set(idautils.Functions())
    check(requested == final, "Inícios inesperados %s" % sorted(requested ^ final))
    for op in plan["actions"]:
        check(list(idautils.Chunks(op["start"])) == [(op["start"], op["end"])],
              "Limite alterado em %X" % op["start"])
    # ida_export.py encerra com qexit, que grava o banco aberto.


try:
    extend()
except BaseException:
    (OUT / "extension_error.log").write_text(traceback.format_exc(), encoding="utf-8")
    ida_pro.qexit(1)
runpy.run_path(str(ROOT / "tools/ida_export.py"), run_name="__main__")

