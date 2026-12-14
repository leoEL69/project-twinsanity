"""IDA em lote. Opera sobre a cópia isolada criada pelo validador."""
import ida_auto, ida_funcs, ida_ua, ida_bytes, ida_pro, ida_name, ida_nalt, ida_loader
import csv, traceback, os, runpy
from pathlib import Path
out=Path(os.environ['TW_OUT'])
def extend():
    assert out.name=='ee-final'
    assert Path(ida_loader.get_path(ida_loader.PATH_TYPE_IDB)).resolve()==(out/'image.i64').resolve()
    assert ida_nalt.retrieve_input_file_sha256().hex()=='8d114879fb704d328394771aec6276136bdb4ecf4c5f8de06139b7b42974038f'
    ida_auto.auto_wait()
    with (out/'additions.tsv').open(encoding='utf8') as f:
        rows=list(csv.DictReader(f,delimiter='\t'))
    for r in rows:
        lo,hi=int(r['address'],16),int(r['end_exclusive'],16)
        assert all(not ida_funcs.get_func(a) for a in range(lo,hi,4)),r
        ida_bytes.del_items(lo,ida_bytes.DELIT_SIMPLE,hi-lo)
        p=lo
        while p<hi:
            step=ida_ua.create_insn(p)
            assert step>0 and step%4==0 and p+step<=hi,hex(p)
            p+=step
        assert ida_funcs.add_func(lo,hi),r
        ida_name.set_name(lo,'us_'+r['name'],ida_name.SN_CHECK|ida_name.SN_NOWARN)
        ida_funcs.set_func_cmt(ida_funcs.get_func(lo),r['evidence'],True)
    ida_auto.auto_wait()
try:
    extend()
except BaseException:
    (out/'error.log').write_text(traceback.format_exc(),encoding='utf8')
    ida_pro.qexit(1)
runpy.run_path(str(Path(__file__).with_name('ida_export.py')),run_name='__main__')
