"""Cria e reabre uma cópia anotada do banco americano. Nunca modifica o banco de entrada."""
import sys, csv, json, os, re, shutil, subprocess, traceback
from pathlib import Path

root = Path(__file__).resolve().parents[1]
version = 'final' if '--final' in sys.argv or os.environ.get('TW_FINAL')=='1' else 'reviewed'
release = next((r for r in ('rc04','rc05') if '--'+r in sys.argv), os.environ.get("TW_RELEASE", ""))
if release not in ("","rc04","rc05"): raise ValueError(release)
if release:
    version = 'final'
folder = root/'analysis'/release/'map' if release else root/f'analysis/native-map-{version}'
import hashlib
table=root/'analysis/ee-rust/functions.tsv'
index_sha=hashlib.sha256(table.read_bytes()).hexdigest() if version=='final' else None
db = folder/('Crash_USA.i64' if version!='final' else 'Crash_USA_'+index_sha[:12]+'.i64')

def annotate(mode):
    import ida_auto, ida_funcs, ida_nalt, ida_name, ida_pro, ida_loader, ida_idaapi
    ida_auto.auto_wait()
    assert Path(ida_loader.get_path(ida_loader.PATH_TYPE_IDB)).resolve()==db.resolve()
    summary = json.loads((folder/'summary.json').read_text())
    assert ida_nalt.retrieve_input_file_sha256().hex() == summary['usa_elf_sha256']
    with (folder/'usa.tsv').open(encoding='utf8') as f:
        records=list(csv.DictReader(f,delimiter='\t'))
    direct=0
    if version=='final':
        with (root/'analysis/ee-rust/functions.tsv').open(encoding='utf8') as f:
            for r in csv.DictReader(f,delimiter='\t'):
                ea=int(r['usa'],16)
                func=ida_funcs.get_func(ea)
                assert func and func.start_ea==ea
                old=ida_funcs.get_func_cmt(func,True) or ''
                info=(f"USA direct | {r['symbol']} | {r['blocks']} blocks\n"
                      f"analysis/ee-rust/{r['file']}:{r['line']}")
                if mode=='write' and info not in old:
                    assert ida_funcs.set_func_cmt(func,(old+'\n'+info).strip(),True)
                assert info in (ida_funcs.get_func_cmt(func,True) or '')
                direct+=1
        assert direct==summary['functions_usa']
    names=comments=0
    handwritten={
        'w2c_game_0x28anonymous0x20namespace0x290x3A0x3ATakeOff0x28JumpController0x2A0x2C0x20CharacterPart0x2A0x29': 'jump',
        'w2c_game_Cond565_PlayerIsSpinning_Check': 'spin',
        'w2c_game_Cond566_PlayerIsJumping_Check': 'air',
    }
    for r in records:
        ea=int(r['usa_addr'],16)
        func=ida_funcs.get_func(ea)
        assert func and func.start_ea==ea, r['usa_addr']
        label=r['retail_name']
        name=f"tw_{label}"
        old=ida_funcs.get_func_cmt(func,True) or ''
        info=(f"Twinsanity | USA {r['usa_addr']} -> PAL {r['pal_addr']} {label}\n"
              f"Rust {r['rust_path']}:{r['rust_line']} | function {r['wasm_index']}, slot {r['wasm_table_slot']}\n"
              f"NTSC-U ELF data references verified: {r['references']}")
        if r['rust_symbol'] in handwritten:
            info+=f"\nSource: native/rust-game/gameplay/{handwritten[r['rust_symbol']]}.rs"
        if mode=='write' and info not in old:
            assert ida_funcs.set_func_cmt(func,(old+'\n'+info).strip(),True)
        assert info in (ida_funcs.get_func_cmt(func,True) or ''), r['usa_addr']
        comments+=1
        if re.match(r'(?i)^(?:fun|func|sub)_',label): continue
        current=ida_name.get_name(ea)
        if mode=='write' and (current.startswith('sub_') or not current):
            ida_name.set_name(ea,name,ida_name.SN_CHECK|ida_name.SN_NOWARN)
        if ida_name.get_name(ea)==name:
            names+=1
    assert comments==summary['strict_matches']
    (folder/f'annotations-{mode}.json').write_text(json.dumps(dict(labels=names,comments=comments,direct=direct,index=index_sha,database=db.name),indent=2))

if os.environ.get('TW_ANNOTATE'):
    import ida_pro
    try:
        annotate(os.environ['TW_ANNOTATE'])
    except BaseException:
        (folder/'annotation_error.log').write_text(traceback.format_exc(),encoding='utf8')
        ida_pro.qexit(1)
    ida_pro.qexit(0)
else:
    if db.exists() and '--verify' not in sys.argv:
        raise FileExistsError('Banco anotado já existe. Preserve-o antes de gerar outra cópia.')
    if '--verify' not in sys.argv:shutil.copy2(root/f'analysis/ee-{version}/image.i64',db)
    ida=Path(os.getenv('IDAT',r'C:\Program Files\IDA Professional 9.2\idat.exe'))
    for mode in (['verify'] if '--verify' in sys.argv else ['write','verify']):
        subprocess.run([str(ida),'-A','-L'+str(folder/'ida.log'),'-S"'+str(Path(__file__).resolve())+'"',str(db)],
                       cwd=root,env={**os.environ,'TW_ANNOTATE':mode,'TW_RELEASE':release,'TW_FINAL':str(int(version=='final'))},creationflags=subprocess.CREATE_NO_WINDOW,check=True)
    result=json.loads((folder/'annotations-verify.json').read_text())
    assert result==json.loads((folder/'annotations-write.json').read_text())
    print(result)


