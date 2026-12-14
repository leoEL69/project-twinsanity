"""Revisão local dos IRX do disco SLUS_209.09. Ver docs/iop-reviewed.md."""
import argparse
from collections import Counter, defaultdict
import csv
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import re
import shutil
from struct import unpack_from
import subprocess

from elftools.elf.elffile import ELFFile

from coverage_report import audit, write_table, totals

BASE = Path(__file__).resolve().parents[1]
INPUT = BASE / "analysis/modules"
ROOT = BASE / "analysis/iop-reviewed"
IDAT = Path(os.getenv("IDAT", r"C:\Program Files\IDA Professional 9.2\idat.exe"))
RET = 0x03E00008


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def table(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def hx(x):
    return f"{x:08X}"


def runs(words):
    first = prev = None
    for p in sorted(words):
        if prev != p - 4:
            if prev is not None:
                yield first, prev + 4
            first = p
        prev = p
    if first is not None:
        yield first, prev + 4


def owners(path):
    functions, mapping = {}, {}
    for row in table(path / "functions.tsv"):
        addr = int(row["address"], 16)
        functions[addr] = row
        for span in row["chunks"].split(","):
            a, b = [int(v, 16) for v in span.split("-")]
            check(a % 4 == b % 4 == 0 and a < b, "Chunk inválido")
            for p in range(a, b, 4):
                check(p not in mapping, "Chunk repetido")
                mapping[p] = addr
    return functions, mapping


class Module:
    def __init__(self, row):
        self.kind = row["source"]
        self.path = BASE / row["elf"]
        self.name = self.path.stem
        self.src = INPUT / ("disc" if self.kind == "IRX" else "rom") / self.name
        self.dest = ROOT / self.src.relative_to(INPUT)
        self.sha = digest(self.path)
        self.db_sha = digest(self.src / "image.i64")
        check(self.sha == row["sha256"] == json.loads((self.src / "meta.json").read_text())["sha256"],
              "Hash de entrada divergente")
        e = ELFFile(BytesIO(self.path.read_bytes()))
        section = e.get_section_by_name(".text")
        self.code = section.data()
        self.offset = section["sh_offset"]
        self.entry = e.header.e_entry
        check(section["sh_addr"] == 0 and len(self.code) == int(row["text_bytes"]), "Layout inesperado")
        self.ida, self.occupied = owners(self.src)
        self.gaps = set(range(0, len(self.code), 4)) - self.occupied.keys()
        check(len(self.gaps) * 4 == int(row["gap_bytes"]), "Lacunas divergentes")
        self.relocs = [(r["r_offset"], r["r_info_type"]) for r in e.get_section_by_name(".rel.text").iter_relocations()]
        self.references = defaultdict(list)
        self.info = {}
        self.actions = []
        self.relocations()
        self.libraries()
        self.analyze()

    def w(self, addr):
        return unpack_from("<I", self.code, addr)[0]

    def relocations(self):
        """Pares reais de relocação, rejeitando placeholders que não sejam LUI."""
        w = self.w
        for i, (p, t) in enumerate(self.relocs):
            n = w(p)
            if t == 2:
                self.references[n].append(f"R_MIPS_32@{hx(p)}")
            elif t == 4 and n >> 26 == 3:
                self.references[(n & 0x3ffffff)*4].append(f"jal@{hx(p)}")
            elif t == 6 and i and self.relocs[i-1][1] == 5:
                h = self.relocs[i-1][0]
                if w(h) >> 26 == 15 and n >> 26 == 9 and (n >> 21) & 31 == (w(h) >> 16) & 31:
                    target = ((w(h) & 0xffff) << 16) + (n & 32767) - (n & 32768)
                    self.references[target].append(f"HI16/LO16@{hx(h)}+{hx(p)}")

    def mark(self, a, b, category, note):
        for p in range(a, b, 4):
            check(p in self.gaps and p not in self.info, f"Sobreposição {self.name} {hx(p)}")
            self.info[p] = category, note

    def libraries(self):
        w = self.w
        ptr = {p for p, t in self.relocs if t == 2}
        self.stubs = []
        for i in range(0, len(self.code) - 20, 4):
            if w(i) not in (0x41E00000, 0x41C00000):
                continue
            name = self.code[i+12:i+20].split(b"\0", 1)[0].decode("ascii")
            check(re.fullmatch("[a-zA-Z0-9_]+", name), "Biblioteca inválida")
            note = f"{name} v{w(i+8):04X}"
            p = i + 20
            if w(i) == 0x41E00000:
                self.mark(i, p, "import_header", note)
                while w(p) == RET and w(p+4) >> 16 == 0x2400:
                    check(p in self.ida and int(self.ida[p]["size"]) == 8, "Stub fora das funções")
                    self.stubs.append(p)
                    p += 8
                check(w(p) == w(p + 4) == 0, "Fim de importação inválido")
                self.mark(p, p + 8, "import_end", note)
            else:
                self.mark(i, p, "export_header", note)
                while p in ptr:
                    check(0 <= w(p) < len(self.code) and w(p) % 4 == 0, "Exportação fora da seção")
                    self.mark(p, p + 4, "export_pointers", note)
                    p += 4
                check(w(p) == 0, "Fim de exportação inválido")
                self.mark(p, p + 4, "export_end", note)
        if self.name == "STREAM":
            # 20 palavras auxiliares após o último par de zeros das importações.
            usage = Counter(self.relocs)
            start = max(self.stubs) + 16
            check(start == len(self.code) - 80 and usage[start, 5] == 302, "Trailer HI16 inesperado")
            self.mark(start, start + 4, "relocation", "R_MIPS_HI16 x302")
            for p in range(start + 4, len(self.code), 4):
                check(usage[p, 6] == 1 and w(p) <= 0xffff, "Trailer LO16 inesperado")
                self.mark(p, p+4, "relocation", "R_MIPS_LO16 x1 por palavra")

    def flow(self, a, b, alias=False):
        """Percorre os dois caminhos das condições, inclui delay slots e verifica limites."""
        work, seen, reached = {a}, set(), set()
        while work:
            p = work.pop()
            if p in seen:
                continue
            check(a <= p < b, f"Desvio externo {self.name} {hx(a)} -> {hx(p)}")
            seen.add(p)
            reached.add(p)
            n = self.w(p)
            op = n >> 26
            jump = op == 0 and n & 63 in (8, 9)
            if not (jump or 1 <= op <= 7):
                work.add(p + 4)
                continue
            check(p + 4 < b, "Delay slot ausente")
            reached.add(p + 4)
            if n == RET:
                continue
            if jump and n & 63 == 8:
                check(alias and n == 0x01800008 and self.w(p-12) == 0x258c0000 | (p+4)
                      and self.w(p-8) == 0x3c01a000 and self.w(p-4) == 0x01816025,
                      "Salto indireto sem destino")
                work.add(p + 4)
            elif op == 2:
                target = (n & 0x3ffffff) * 4
                if not (self.name == "LOADCORE" and p == 0x1c and target == 0x30):
                    work.add(target)
            elif op == 3 or jump:
                work.add(p + 8)
            else:
                work.add(p + 4 + 4 * ((n & 32767) - (n & 32768)))
                if n >> 16 != 0x1000:
                    work.add(p + 8)
        check(all(q in reached or not self.w(q) for q in range(a, b, 4)), f"Lacuna interna {hx(a)}")

    def add(self, a, b, note, category="new_function", merge=None):
        previous = int(self.ida[a]["end_exclusive"], 16) if a in self.ida else a
        evidence = ", ".join([note] + self.references[a])
        item = dict(start=a, end=b, previous_end=previous, evidence=evidence, category=category)
        if merge is not None:
            check(self.w(merge) == RET and not self.w(merge + 4) and not self.references[merge]
                  and int(self.ida[merge]["size"]) == 8 and b == merge + 8, "Retorno divergente")
            item["merge"] = merge
        self.mark(previous, merge or b, category, evidence)
        if category != "epilogue":
            self.flow(a, b, merge is not None)
        self.actions.append(item)

    def analyze(self):
        w = self.w
        # Seis entradas ELF estão divididas exatamente antes do primeiro jal.
        # A segunda metade restaura o mesmo quadro criado pela primeira.
        if self.name in {"CDVDMAN", "EESYNC", "FILEIO", "LOADFILE", "MODLOAD", "STDIO"}:
            split = int(self.ida[0]["end_exclusive"], 16)
            end = int(self.ida[split]["end_exclusive"], 16)
            check(self.entry == 0 and w(0) >> 16 == 0x27bd and w(split) >> 26 == 3
                  and w(end-8) == RET and w(end-4) >> 16 == 0x27bd and (w(0)+w(end-4)) & 65535 == 0
                  and all(w(q) >> 26 in (9, 15, 43) for q in range(0, split, 4))
                  and not self.references.get(split), "Divisão da entrada sem confirmação")
            self.flow(0, end)
            self.actions.append(dict(start=0, end=end, previous_end=split, merge=split,
                                     evidence="ELF entry with continuous prologue, first jal and matching frame",
                                     category="entry_merge"))
        if self.name == "LOADCORE":
            check(self.entry == 0 and self.references[0] and w(0x1c) == 0x0800000c, "Boot desconhecido")
            self.add(0, 0x24, "ELF entry, tail jump 00000030", "boot_entry")
            self.add(0x30, 0x67c, "Boot stack frame, terminal loop 00000670", "boot_body")
            for a, ret in ((0x1bf0, 0x1cec), (0x1cf4, 0x1df0), (0x1df8, 0x1e38)):
                check(self.references[a], "Falta exportação")
                self.add(a, ret + 8, "KSEG1 alias, local continuation and return", "uncached", ret)
        if self.name in ("SDRDRV", "THREADMAN"):
            a, p = (0xc14, 0xc88) if self.name == "SDRDRV" else (0x8a4, 0x928)
            check(w(a) >> 16 == 0x27bd and w(p+12) >> 16 == 0x27bd
                  and (w(a) + w(p+12)) & 65535 == 0 and w(p+8) == RET
                  and w(p) >> 16 == 0x8fbf and w(p) - 0x8fbf0000 + 0xafbf0000
                  in [w(q) for q in range(a, p, 4)], "Epílogo sem prólogo correspondente")
            self.add(a, p+16, "Matching frame after " + ("jal" if self.name == "SDRDRV" else "break"),
                     "epilogue")
        for a, b in runs(self.gaps - self.info.keys()):
            while a < b and w(a) == 0:
                a += 4
            while b > a and w(b-4) == 0 and w(b-8) != RET and w(b-8) >> 26 != 2:
                b -= 4
            if a == b:
                continue
            starts = sorted(p for p in self.references if a <= p < b and self.references[p])
            if not starts and self.name in ("MODLOAD", "ROMDRV"):
                check(w(a-8) == w(b-8) == RET, "Função sem limite comprovado")
                self.add(a, b, "Isolated leaf bounded by returns, no static reference", "isolated_leaf")
                continue
            check(starts and starts[0] == a, f"Trecho sem entrada {self.name} {hx(a)}")
            for p, end in zip(starts, starts[1:] + [b]):
                check(w(end-8) == RET or w(end-8) >> 26 == 2, "Sem retorno ou laço final")
                note = "Return and delay slot" if w(end-8) == RET else "Closed loop with delay slot"
                self.add(p, end, note)
        for p in self.gaps - self.info.keys():
            check(w(p) == 0 and not self.references.get(p), f"Palavra sem classificação {self.name} {hx(p)}")
            self.mark(p, p + 4, "zero_fill", "Zero word outside verified code/data")
        check(set(self.info) == self.gaps, "Classificação incompleta")
        self.actions.sort(key=lambda x: x["start"])


    def run(self, force=False):
        self.dest.mkdir(exist_ok=True, parents=True)
        check(self.dest.resolve().is_relative_to(ROOT.resolve()), "Pasta fora da revisão")
        plan = self.dest / "plan.json"
        data = json.dumps(dict(sha256=self.sha, db_sha256=self.db_sha, text=len(self.code),
                               stubs=self.stubs, actions=self.actions), indent=2) + "\n"
        if not force and plan.exists() and plan.read_text(encoding="utf8") == data and self.ready():
            return
        plan.write_text(data, encoding="utf8")
        db = self.dest / "image.i64"
        if db.exists():
            check(not db.samefile(self.src / "image.i64"), "Mesmo banco de origem")
        shutil.copy2(self.src / "image.i64", db)
        if not self.actions:
            for name in ("functions.tsv", "calls.tsv", "strings.tsv", "meta.json", "status.log"):
                shutil.copy2(self.src / name, self.dest / name)
            shutil.copytree(self.src / "pseudo", self.dest / "pseudo", dirs_exist_ok=True)
            return
        print("IDAPython", self.name, len(self.actions), flush=True)
        cmd = [str(IDAT), "-A", "-L" + str(self.dest / "ida.log"),
               '-S"' + str(BASE / "tools/ida_iop_extend.py") + '"', str(db)]
        result = subprocess.run(cmd, cwd=BASE, env={**os.environ, "TW_OUT": str(self.dest)},
                                creationflags=subprocess.CREATE_NO_WINDOW, timeout=180)
        check(digest(self.src / "image.i64") == self.db_sha, "O banco de origem mudou")
        if result.returncode or not self.ready():
            err = self.dest / "extension_error.log"
            print(err.read_text() if err.exists() else "Verificar " + str(self.dest / "ida.log"), flush=True)
            return False
        (self.dest / "extension_error.log").unlink(missing_ok=True)
        return True

    def ready(self):
        meta = self.dest / "meta.json"
        if not meta.exists() or not (self.dest / "functions.tsv").exists():
            return False
        record = json.loads(meta.read_text(encoding="utf8"))
        if "pseudocode" not in record or record["sha256"] != self.sha:
            return False
        targets, covered = owners(self.dest)
        return all(targets.get(a["start"], {}).get("end_exclusive") == hx(a["end"])
                   and all(p in covered for p in range(a["start"], a["end"], 4)) for a in self.actions)


def modules():
    review = BASE / "analysis/ee-reviewed/coverage.tsv"
    if not review.exists():
        review = BASE / "analysis/coverage.tsv"
    result = [Module(r) for r in table(review) if r["source"] in ("IRX", "ROM")]
    check(len(result) == 24, "Esperados os 24 módulos IOP")
    return result



def aliases(module, run, force):
    """Análise alternativa dos corpos após transferência para KSEG1."""
    out = module.dest / "aliases"
    out.mkdir(exist_ok=True)
    db = out / "image.i64"
    if run and (force or not (out / "functions.tsv").exists()):
        check(out.resolve() == ROOT.resolve() / "rom/LOADCORE/aliases" and
              (not db.exists() or not db.samefile(module.dest / "image.i64")), "Banco auxiliar inválido")
        shutil.copy2(module.dest / "image.i64", db)
        cmd = [str(IDAT), "-A", "-L" + str(out / "ida.log"),
               '-S"' + str(BASE / "tools/ida_iop_extend.py") + '"', str(db)]
        subprocess.run(cmd, cwd=BASE, env={**os.environ, "TW_OUT": str(out)},
                       creationflags=subprocess.CREATE_NO_WINDOW, timeout=180, check=True)
    functions, _ = owners(out)
    rows = []
    for a, t, end in json.loads((out / "entries.json").read_text()):
        r = functions[t + 4]
        check(r["result"] == "pseudo" and int(r["end_exclusive"], 16) == end,
              "Continuação sem pseudocódigo")
        lines = (out / "pseudo" / r["file"]).read_text(encoding="utf8").splitlines()
        check(lines[int(r["line"]) - 1].startswith("// " + hx(t + 4)), "Linha auxiliar inválida")
        rows.append(dict(function=hx(a), alias=hx(t | 0xa0000000), offset=hx(t+4), end_exclusive=hx(end),
                         file=(out / "pseudo" / r["file"]).relative_to(BASE).as_posix(), line=r["line"]))
    write_table(ROOT / "aliases.tsv", list(rows[0]), rows)
    return rows



CODE = {"new_function", "isolated_leaf", "boot_entry", "boot_body", "uncached", "epilogue"}


def verify_lines(module, funcs, index, warnings):
    """Compara os limites do índice com todos os cabeçalhos emitidos pelo IDA."""
    by_file = defaultdict(list)
    for addr, row in funcs.items():
        by_file[row["file"]].append((int(row["line"]), addr))
    check(set(by_file) == {p.name for p in (module.dest / "pseudo").glob("*.c")}, "Arquivos inesperados")
    count = 0
    for name, expected in sorted(by_file.items()):
        path = module.dest / "pseudo" / name
        lines = path.read_text(encoding="utf-8").splitlines()
        count += len(lines)
        expected.sort()
        headers = [(n, int(found[1], 16)) for n, line in enumerate(lines, 1)
                   if (found := re.match(r"^// ([0-9A-F]{8})  ", line))]
        check(headers == expected, f"Índice ou cabeçalho divergente {path}")
        for (first, addr), (stop, _) in zip(expected, expected[1:] + [(len(lines) + 1, 0)]):
            r = funcs[addr]
            body = lines[first:stop-1]
            check(any(line.strip() for line in body), "Corpo ausente")
            for i, line in enumerate(body, first + 1):
                if "__asm" in line or "wrong!" in line or "JUMPOUT(" in line or "MEMORY[0xA0001" in line:
                    warnings.append(dict(module=module.name, address=hx(addr),
                                         path=path.relative_to(BASE).as_posix(), line=i, text=line.strip()))
            index.append(dict(module=module.name, address=hx(addr), end_exclusive=r["end_exclusive"],
                              size=r["size"], status=r["result"], is_import=int(addr in module.stubs),
                              path=path.relative_to(BASE).as_posix(), line=first, last_line=stop-1))
    return count


def report(items, auxiliary):
    before, after, changes, parts, warnings, index, gaps = [], [], [], [], [], [], []
    byte_counts = Counter()
    for m in items:
        check(m.ready(), f"Falta revisão de {m.name}. Execute com --run-ida")
        check(digest(m.src / "image.i64") == m.db_sha and digest(m.path) == m.sha, "Entrada mudou")
        manifest = json.loads((m.dest / "plan.json").read_text(encoding="utf-8"))
        check(manifest["db_sha256"] == m.db_sha and manifest["actions"] == m.actions, "Plano divergente")
        old, _ = audit(m.src, m.kind)
        r, new_gaps = audit(m.dest, m.kind)
        gaps.extend(new_gaps)
        funcs, owners_now = owners(m.dest)
        additions = {op["start"] for op in m.actions if op["start"] not in m.ida}
        combined = {op["merge"] for op in m.actions if "merge" in op}
        check(set(funcs) == (set(m.ida) - combined) | additions, "Entradas divergentes")
        acquired = {p for p, (typ, _) in m.info.items() if typ in CODE}
        check(set(owners_now) == set(m.occupied) | acquired, "Bytes divergentes")
        check(not any(p in owners_now for p in m.gaps - acquired), "Dados classificados como função")
        check(r["covered_bytes"] == old["covered_bytes"] + 4 * len(acquired), "Contagem de bytes")
        lines = verify_lines(m, funcs, index, warnings)
        auto = set(json.loads((m.dest / "auto.json").read_text())) if m.actions else set()
        check(auto <= additions, "Início automático inesperado")
        for op in m.actions:
            a, b = op["start"], op["end"]
            row = funcs[a]
            check(int(row["end_exclusive"], 16) == b, "Limite da revisão divergente")
            changes.append(dict(module=m.name, address=hx(a), end_exclusive=hx(b), kind=op["category"],
                                new_start=int(a in additions), recognized_on_reload=int(a in auto),
                                previous_end=hx(op["previous_end"]) if a in m.ida else "",
                                absorbed_entry=hx(op["merge"]) if "merge" in op else "",
                                gained_bytes=4 * sum(p in acquired for p in range(a, b, 4)),
                                path=(m.dest/"pseudo"/row["file"]).relative_to(BASE).as_posix(),
                                line=row["line"], evidence=op["evidence"]))
        for p in sorted(m.gaps):
            typ, note = m.info[p]
            byte_counts[typ] += 4
            owner = hx(owners_now[p]) if p in owners_now else ""
            if (parts and parts[-1]["module"] == m.name and parts[-1]["end_exclusive"] == hx(p)
                    and (parts[-1]["category"], parts[-1]["evidence"], parts[-1]["function"]) == (typ, note, owner)):
                parts[-1]["end_exclusive"] = hx(p + 4)
                parts[-1]["size"] += 4
            else:
                parts.append(dict(module=m.name, start=hx(p), end_exclusive=hx(p + 4), size=4,
                                  file_offset=hx(m.offset+p), category=typ, function=owner, evidence=note))
        r.update(before_functions=old["functions"], new_starts=len(additions), combined=len(combined),
                 auto_starts=len(auto), stubs=len(m.stubs), gained_bytes=len(acquired)*4,
                 export_lines=lines, database_sha256=digest(m.dest / "image.i64"),
                 original_database_sha256=m.db_sha)
        before.append(old)
        after.append(r)
    check(sum(p["size"] for p in parts) == sum(r["gap_bytes"] for r in before), "Partição incompleta")
    check(sum(r["gained_bytes"] for r in after) == sum(c["gained_bytes"] for c in changes), "Duplicação")
    check(sum(r["export_lines"] for r in after) == sum(r["last_line"] - r["line"] + 1 for r in index),
          "Linhas de exportação divergentes")
    for filename, rows in [("coverage", after), ("gaps", gaps), ("classification", parts), ("extensions", changes),
                           ("functions", index), ("warnings", warnings)]:
        write_table(ROOT / f"{filename}.tsv", list(rows[0]), rows)
    summary = dict(modules=len(items), rerun_modules=sum(bool(m.actions) for m in items),
                   before=totals(before), after=totals(after), original_gap_bytes=dict(sorted(byte_counts.items())),
                   extra_aliases=len(auxiliary), **{field: sum(r[field] for r in after)
                   for field in ("new_starts","combined","auto_starts","stubs","gained_bytes","export_lines")})
    (ROOT / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf8")
    print(json.dumps(summary, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-ida", action="store_true", help="Cria as cópias e executa a revisão")
    parser.add_argument("--rebuild", action="store_true", help="Regenera somente as cópias de revisão")
    args = parser.parse_args()
    if args.rebuild and not args.run_ida:
        parser.error("--rebuild requer --run-ida")
    items = modules()
    if args.run_ida:
        failed = [m.name for m in items if m.run(args.rebuild) is False]
        check(not failed, f"Falha na análise de {failed}")
    core = next(m for m in items if m.name == "LOADCORE")
    check(core.ready(), "Primeira execução requer --run-ida")
    aux = aliases(core, args.run_ida, args.rebuild)
    report(items, aux)


if __name__ == "__main__":
    main()

