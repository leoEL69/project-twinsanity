"""Propõe inícios EE no .text americano sem modificar a base do IDA.

O consumidor deve filtrar safe == '1' e usar [address, end_exclusive).
As outras linhas registram exclusões, rótulos internos e hipóteses.
"""
import bisect
from collections import Counter, defaultdict
import csv
from io import BytesIO
import json
from struct import unpack_from

from elftools.elf.elffile import ELFFile
from map_native import ROOT, EE, ELF, REGION, OUTPUT, hx, require, read_table, write_table, evidence


DEST = ROOT / "analysis/ee-candidates"
SYMBOLS = ROOT / "native/engine/games/slus_20909_crash_twinsanity/symbols/symbols.tsv"
RET = 0x03E00008


def signed(n):
    return (n & 32767) - (n & 32768)


def maybe(addr):
    return "" if addr is None else hx(addr)


class Image:
    def __init__(self):
        elf = ELFFile(BytesIO(ELF.read_bytes()))
        text = elf.get_section_by_name(".text")
        self.text = text.data()
        self.base = text["sh_addr"]
        self.end = self.base + len(self.text)
        self.offset = text["sh_offset"]
        self.data = defaultdict(list)
        self.literals = {}
        self.stack = defaultdict(list)
        self.jal = defaultdict(list)
        for name in (".rodata", ".data", ".sdata"):
            section = elf.get_section_by_name(name)
            block = section.data()
            for i in range(0, len(block) - 3, 4):
                val = unpack_from("<I", block, i)[0]
                if self.base <= val < self.end and val % 4 == 0:
                    addr = section["sh_addr"] + i
                    self.data[val].append(addr)
                    self.literals[addr] = val
        # Reconstruções de endereço restritas a LUI + ADDIU no mesmo
        # registrador, sem desvio nem escrita nesse registrador no meio.
        for p in range(self.base, self.end, 4):
            n = self.word(p)
            if n >> 26 == 3:
                self.jal[(n & 0x3FFFFFF) * 4].append(p)
            if n >> 21 != 0x1e0 or not 0x10 <= (n & 65535) <= 0x2E:
                continue
            reg = (n >> 16) & 31
            for q in range(p + 4, min(p + 28, self.end), 4):
                k = self.word(q)
                op, rs, rt, rd = k >> 26, (k >> 21) & 31, (k >> 16) & 31, (k >> 11) & 31
                if op == 9 and rs == rt == reg:
                    self.stack[((n & 65535) << 16) + signed(k)].append((p, q))
                    break
                if (op == 0 and (k & 63) in (33, 37, 45) and rd != reg
                        or op in (9, 13, 15) and rt != reg or op in (43, 63)):
                    continue
                break
        self.functions = {}
        self.owners = defaultdict(list)
        for row in read_table(EE / "functions.tsv"):
            fn = int(row["address"], 16)
            self.functions[fn] = row
            for chunk in row["chunks"].split(","):
                start, end = (int(v, 16) for v in chunk.split("-"))
                require(start % 4 == end % 4 == 0, "Chunk EE desalinhado")
                for pc in range(start, end, 4):
                    self.owners[pc].append(fn)
        self.gaps = {}
        for pc in range(self.base, self.end, 4):
            if pc in self.owners:
                continue
            if pc == self.base or pc - 4 in self.owners:
                start = pc
            if pc + 4 == self.end or pc + 4 in self.owners:
                self.gaps[start] = pc + 4
        self.starts = sorted(self.gaps)
        self.tables = {}
        self.labels = defaultdict(list)
        for p in range(self.base + 32, self.end - 4, 4):
            if self.word(p) != 0x00800008:
                continue
            entry = self.switch(p)
            if entry:
                self.tables[p] = entry
                for target in set(entry[1]):
                    self.labels[target].append(p)

    def gap(self, pc):
        i = bisect.bisect_right(self.starts, pc) - 1
        if i >= 0 and pc < self.gaps[self.starts[i]]:
            return self.starts[i]

    def word(self, p):
        return unpack_from("<I", self.text, p - self.base)[0]

    def switch(self, p):
        """Caso observado de sltiu/beq + lui/sll/addiu/addu/lw/jr $a0."""
        w = self.word
        if not (w(p - 4) == 0x8C640000 and w(p - 8) == 0x00621821
                and w(p - 12) >> 16 == 0x2442 and w(p - 20) >> 16 == 0x3C02
                and w(p - 16) & 0xFFE0FFFF == 0x1880):
            return
        idx = (w(p - 16) >> 16) & 31
        base = ((w(p - 20) & 65535) << 16) + signed(w(p - 12))
        for q in (p - 28, p - 32):
            n = w(q)
            if (n >> 26 != 11 or (n >> 21) & 31 != idx
                    or w(q + 4) >> 26 != 4 or (w(q + 4) >> 21) & 31 != (n >> 16) & 31
                    or w(q + 4) & 0x1F0000):
                continue
            count = n & 65535
            if 1 <= count <= 512 and all(base + i * 4 in self.literals for i in range(count)):
                return base, [self.literals[base + i * 4] for i in range(count)]

    def walk(self, start):
        """Limita o fluxo ao intervalo livre incluindo a instrução após cada desvio."""
        end = self.gaps[self.gap(start)]
        seen, touched, pending = set(), set(), {start}
        returns, tails, switches = [], [], []
        issues = set()
        while pending:
            p = pending.pop()
            if p in seen:
                continue
            if not start <= p < end:
                issues.add("outside_gap")
                continue
            seen.add(p)
            touched.add(p)
            ins = self.word(p)
            op, rs, rt = ins >> 26, (ins >> 21) & 31, (ins >> 16) & 31
            branch = (4 <= op <= 7 or 20 <= op <= 23 or
                      op == 1 and rt in (0, 1, 2, 3) or 16 <= op <= 18 and rs == 8)
            jump_reg = op == 0 and ins & 63 in (8, 9)
            if ins == 0x42000018 or (op == 0 and ins & 63 in (12, 13)):
                issues.add("system_transfer")
                continue
            if not (branch or jump_reg or op in (2, 3)):
                pending.add(p + 4)
                continue
            if p + 4 >= end:
                issues.add("missing_delay_slot")
                continue
            touched.add(p + 4)
            if ins == RET:
                returns.append(p)
            elif jump_reg and ins & 63 == 8:
                if p in self.tables:
                    base, targets = self.tables[p]
                    switches.append((base, len(targets)))
                    pending.update(targets)
                else:
                    issues.add("unresolved_jump")
            elif op == 2:
                target = (ins & 0x3FFFFFF) * 4
                if target in self.functions:
                    tails.append(target)
                else:
                    pending.add(target)
            elif branch:
                pending.add(p + 4 + 4 * signed(ins))
                if not (op in (4, 20) and rs == rt):
                    pending.add(p + 8)
            else:  # jal ou jalr
                pending.add(p + 8)
        stop = max(touched) + 4
        if not (returns or tails):
            issues.add("no_return")
        if any(self.word(q) for q in range(start, stop, 4) if q not in touched):
            issues.add("unexplained_bytes")
        return stop, issues, returns, tails, switches

    def syscalls(self):
        w = self.word
        return {p for start, end in self.gaps.items() for p in range(start, end - 15, 4)
                if w(p) >> 16 == 0x2403 and w(p + 4) == 12 and w(p + 8) == RET and w(p + 12) == 0}



def join(values):
    return "|".join(hx(v) for v in sorted(values))


def main():
    region = json.loads(REGION.read_text(encoding="utf-8"))
    code = {int(a, 16): int(b, 16) for a, b in region["code"]}
    hits = evidence(region, code)
    manifest = json.loads((OUTPUT / "summary.json").read_text(encoding="utf-8"))
    require(manifest["usa_elf_sha256"] == region["elf"]["sha256"], "Mapa estrangeiro")
    pal = {int(row["pal_addr"], 16): row for row in read_table(OUTPUT / "pal.tsv")}
    require(len(pal) == manifest["pal_registered"], "Índice PAL incompleto")
    img = Image()
    with SYMBOLS.open(encoding="utf-8-sig") as f:
        symbols = {int(row["address"], 16): row for row in
                   csv.DictReader((s for s in f if not s.startswith("#")), delimiter="\t")}
    regional = {u for u in hits if code[u] in pal} - img.functions.keys()
    stubs = img.syscalls()
    candidates = (regional | set(symbols) | stubs) - img.functions.keys()
    rows, occupied = [], {}
    for p in sorted(candidates):
        region_ok = p in regional
        sym = symbols.get(p, {})
        g = img.gap(p)
        word = img.word(p)
        require(p % 4 == 0 and img.base <= p < img.end, "Fora do texto EE")
        safe = False
        returns, tails, switches = [], [], []
        stop = None
        if g is None:
            kind = "inside_ida"
        elif p in img.labels:
            kind = "switch_label"
        elif p in occupied:
            kind = "inside_candidate"
        elif not word:
            kind = "zero_padding"
        elif sym.get("status") == "sdk_inner_label":
            kind = "inner_label"
        elif p in stubs:
            safe = True
            kind = "syscall_stub"
            returns = [p + 8]
            stop = p + 16
        else:
            limit, issues, returns, tails, switches = img.walk(p)
            if issues:
                kind = "|".join(sorted(issues))
            elif not sym:
                kind = "no_us_symbol"
            elif region_ok:
                safe, kind = True, "regional_pointer"
            elif p in img.data:
                safe, kind = True, "data_pointer"
            elif p in img.jal:
                safe, kind = True, "direct_call"
            elif p in img.stack:
                safe, kind = True, "materialized_address"
            elif switches and word >> 16 == 0x27BD and signed(word) < 0:
                safe, kind = True, "switch_prologue"
            else:
                kind = "symbol_only"
            if safe:
                stop = limit
        if safe:
            require(p < stop <= img.gaps[g] and all(q not in occupied and q not in img.owners
                    for q in range(p, stop, 4)), "Conflito de intervalos")
            require(not any(q in regional and q not in img.labels for q in range(p + 4, stop, 4)),
                    "Início regional dentro de candidato")
            for q in range(p, stop, 4):
                occupied[q] = p
        rows.append(dict(address=hx(p), end_exclusive=maybe(stop), safe=int(safe), type=kind,
                         size=stop-p if safe else 0, gap_start=maybe(g), gap_end_exclusive=maybe(img.gaps.get(g)),
                         first_word=hx(word), elf_file_offset=hx(img.offset + p - img.base),
                         us_symbol=sym.get("v2_name", ""), us_status=sym.get("status", ""),
                         us_name=sym.get("adjudicated_name", ""), regional=int(region_ok),
                         pal_addr=hx(code[p]) if region_ok else "",
                         retail_name=pal[code[p]]["retail_name"] if region_ok else "",
                         regional_sources=join(v[0] for v in hits.get(p, [])) if region_ok else "",
                         data_sources=join(img.data.get(p, [])), jal_sources=join(img.jal.get(p, [])),
                         lui_addiu_sources="|".join(f"{hx(k)}+{hx(j)}" for k, j in img.stack.get(p, [])),
                         returns=join(returns), tail_targets=join(tails),
                         switch_table_count="|".join(f"{hx(t)}x{n}" for t, n in sorted(switches)),
                         switch_jr=join(img.labels.get(p, [])), ida_owner=join(img.owners.get(p, [])),
                         candidate_owner=maybe(occupied[p]) if kind == "inside_candidate" else "",
                         syscall=signed(word) if p in stubs else ""))
    DEST.mkdir(parents=True, exist_ok=True)
    write_table(DEST, "candidates.tsv", rows)
    print(Counter((r["safe"], r["regional"], r["type"]) for r in rows))
    print("safe", sum(r["safe"] for r in rows), "bytes", len(occupied) * 4,
          "in", len({r["gap_start"] for r in rows if r["safe"]}), "gaps")


if __name__ == "__main__":
    main()

