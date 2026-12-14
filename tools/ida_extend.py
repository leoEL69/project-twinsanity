"""Segunda passagem somente em uma cópia de análise, com intervalos já verificados."""
import csv, os, runpy, traceback
from pathlib import Path
import ida_auto, ida_bytes, ida_funcs, ida_nalt, ida_pro, ida_ua, idautils

base = Path(__file__).resolve().parents[1]
out = Path(os.environ["TW_OUT"])
def extend():
    assert out.resolve() != (base/'analysis/ee').resolve()
    assert ida_nalt.retrieve_input_file_sha256().hex() == '8d114879fb704d328394771aec6276136bdb4ecf4c5f8de06139b7b42974038f'
    ida_auto.auto_wait()
    orig = set(idautils.Functions())
    with (base/'analysis/ee/functions.tsv').open(encoding='utf-8') as f:
        expected={int(r['address'],16) for r in csv.DictReader(f,delimiter='	')}
    (out/'initial.txt').write_text(f"loaded={len(orig)} expected={len(expected)} added={len(orig-expected)} missing={len(expected-orig)}")
    assert len(expected)==7504 and expected.issubset(orig)
    with (base/'analysis/ee-candidates/candidates.tsv').open(encoding='utf-8-sig') as f:
        spans = sorted((int(r['address'],16), int(r['end_exclusive'],16))
                       for r in csv.DictReader(f,delimiter='\t') if r['safe']=='1')
    assert spans and all(0x100000<=a<b<=0x2d9a08 and a%4==b%4==0 for a,b in spans)
    assert all(prev[1]<=cur[0] for prev,cur in zip(spans,spans[1:]))
    with (out/'extensions.tsv').open('w',encoding='utf8',newline='') as f:
        table = csv.writer(f, delimiter='\t',lineterminator='\n')
        table.writerow(('address','end_exclusive','status'))
        for start, end in spans:
            words = range(start,end,4)
            status = ''
            if any(ida_funcs.get_func(e) for e in words):
                status = 'occupied'
            elif (ida_bytes.get_item_head(start)<start or ida_bytes.get_item_end(end-1)>end) and any(
                    ida_bytes.is_code(ida_bytes.get_flags(e)) for e in [start,end-1]):
                status = 'boundary'
            else:
                # O IDA pode unir LUI + ADDIU ou LUI + carga numa macro de 8 bytes.
                # Decodifique por instrução do IDA, preservando também os delay slots.
                cursor = start
                while cursor < end:
                    length = ida_ua.decode_insn(ida_ua.insn_t(),cursor)
                    if length<=0 or length%4!=0 or cursor+length>end:
                        status = f'decode_{cursor:08X}_{length}'
                        break
                    cursor += length
                if not status:
                    ida_bytes.del_items(start,ida_bytes.DELIT_SIMPLE,end-start)
                    cursor = start
                    while cursor < end:
                        length = ida_ua.create_insn(cursor)
                        if length<=0 or length%4!=0 or cursor+length>end:
                            status = f'instruction_{cursor:08X}_{length}'
                            break
                        cursor += length
                if not status:
                    status = 'created' if ida_funcs.add_func(start,end) else 'rejected'
            table.writerow((f'{start:08X}',f'{end:08X}',status))
    ida_auto.auto_wait()
    assert orig.issubset(set(idautils.Functions()))
    # IDA saves the copied database on qexit after the export.
try:
    extend()
except BaseException:
    (out/'extension_error.log').write_text(traceback.format_exc(),encoding='utf8')
    ida_pro.qexit(1)
runpy.run_path(str(base/'tools/ida_export.py'),run_name='__main__')
