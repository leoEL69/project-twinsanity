"""Conferência dos índices e dos artefatos de análise ligados à edição americana."""
import csv, hashlib, json
from pathlib import Path
from collections import defaultdict
from elftools.elf.elffile import ELFFile
ROOT=Path(__file__).resolve().parents[1]
A=ROOT/'analysis'
def table(path):
    with (A/path).open(encoding='utf8') as f:return list(csv.DictReader(f,delimiter='\t'))
def meta(path):return json.loads((A/path).read_text(encoding='utf8'))
def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def ensure(success,reason):
    if not success:raise ValueError(reason)
def indexed(kind,files):
    groups=defaultdict(list)
    for row in files:groups[row['file']].append(row)
    for filename,rows in groups.items():
        path=A/(kind+'-rust')/filename
        lines=path.read_text(encoding='utf8').splitlines()
        for r in rows:
            key='// '+r['ee_addr'] if kind=='vu' else 'pub fn '+(r.get('symbol') or r['rust_name'])+'('
            ensure(key in lines[int(r['line'])-1],(path,r))
def main():
    asm=meta('ee-final/summary.json')['ee'];cpu=meta('ee-rust/translation.json')
    elf=ROOT/asm['elf']
    ensure(digest(elf)==asm['sha256'],'ELF')
    with elf.open('rb') as f:
        ee=ELFFile(f);t=ee.get_section_by_name('.text').data();v=ee.get_section_by_name('.vutext').data()
    ensure(hashlib.sha256(t).hexdigest()==cpu['sha256'],'text')
    ensure(len(t)==4*sum(cpu[k] for k in ('code_words','literal_words','unreferenced_code_words','zero_fill_words')),'bytes EE')
    all_cpu=table('ee-rust/functions.tsv');ida=table('ee-final/functions.tsv')
    ensure(len(all_cpu)==len(ida)==len({x['usa'] for x in all_cpu})==asm['functions']==asm['pseudo']==cpu['functions'],'contagem EE')
    ensure({x['usa'] for x in all_cpu}=={y['address'] for y in ida if y['result']=='pseudo'},'endereços EE')
    indexed('ee',all_cpu)
    for k in range(cpu['rust_files']):ensure((A/f'ee-rust/code_{k:02}.obj').stat().st_size>0,'objeto EE')
    mod=meta('iop-rust/summary.json');iop=table('iop-rust/functions.tsv');irx=table('iop-reviewed/functions.tsv')
    ensure(len(iop)==len(irx)==mod['functions'],'contagem IRX')
    ids=lambda r:(r['module'].lower(),r['address'])
    ensure(set(map(ids,iop))==set(map(ids,irx)) and len(set(map(ids,iop)))==len(iop),'endereços IRX')
    indexed('iop',iop)
    irxtext=0
    for row in table('iop-reviewed/coverage.tsv'):
        ensure(digest(ROOT/row['elf'])==row['sha256'],row['elf'])
        ensure(row['pseudo']==row['functions'],row['module'])
        irxtext+=int(row['text_bytes'])
    vu=meta('vu-rust/summary.json');pairs=table('vu-rust/pairs.tsv')
    ensure(hashlib.sha256(v).hexdigest()==vu['section_hash'],'vutext')
    ensure(len(pairs)==vu['pairs']==len({r['ee_addr'] for r in pairs}),'pares VU')
    ensure((len(pairs)+vu['framing_words'])*8==len(v),'bytes VU')
    indexed('vu',pairs)
    folder='rc05/map' if (A/'rc05/map/annotations-verify.json').is_file() else 'rc04/map'
    named=meta(folder+'/annotations-verify.json')
    ensure(named['index']==digest(A/'ee-rust/functions.tsv') and (A/folder/named['database']).exists(),'índice do IDA')
    ensure(named['direct']==len(all_cpu),'ligações IDA')
    linked=meta('pc-link.json')
    # A edição americana não mudou. O novo módulo de PC pode ter movido as
    # funções para outras linhas e outros objetos Rust desde a anotação.
    rust_hash=digest(ROOT/'native/build-pc/rsgen/functions.tsv')
    current=next((p for p in ('rc24/final/map','rc23/final/map','rc22/final/map','rc21/final/map','rc20/final/map','rc19/final/map','rc18/final/map','rc17/map','rc16/final/map','rc15/map','rc14/map','rc13/entrega/map','rc12/map','rc11/map','rc10/map','rc09/map','rc08f/map','rc07f/map','rc06b/map','rc06/map',folder) if (A/p/'summary.json').is_file()
                  and meta(p+'/summary.json')['rust_index_sha256']==rust_hash),None)
    ensure(current is not None,'índice da versão de PC')
    bridge=meta(current+'/summary.json')
    if current!=folder:
        def pairs_for(path):
            rows=table(path+'/usa.tsv')
            return sorted((r['usa_addr'],r['pal_addr'],r['rust_symbol']) for r in rows)
        ensure(pairs_for(current)==pairs_for(folder),'correspondências alteradas desde a anotação')
    ensure(bridge['rust_defined']==linked['game_functions']==linked['rust_definitions'],'módulo do jogo')
    ensure(bridge['imports']==linked['platform_imports'],'importações da plataforma')
    ensure(bridge['strict_matches']==named['comments']==len(table(folder+'/usa.tsv')),'correspondências do IDA')
    named['folder']=folder
    basic=meta('ee-rust/differential.json');mem=meta('ee-rust/branch-memory.json');fp=meta('ee-rust/float-checks/checks.json')
    cp=meta('vu-rust/checks.json')
    ensure(fp['checks_sha256']==digest(A/'ee-rust/checks.dll'),'DLL')
    ensure(basic['failures']==mem['failures']==cp['mismatches']==fp['scalar_helpers']['mismatches']==0,'testes')
    ensure(all(x['mismatches']==0 for x in fp['native']['vectors']),'cop1')
    result=dict(elf=asm['sha256'],ee=dict(functions=len(all_cpu),blocks=cpu['blocks'],function_bytes=asm['covered_bytes'],section_bytes=len(t),outside=asm['gap_bytes']),
      iop=dict(functions=len(iop),modules=mod['modules'],function_bytes=mod['bytes'],section_bytes=irxtext,outside=irxtext-mod['bytes']),
      vu=vu,ida=named,code_comparisons=dict(integer=basic['cases'],memory_and_control=mem['cases'],excluded=sum(mem['excluded'].values()),
      scalar=sum(x['cases'] for x in fp['native']['vectors']),helpers=fp['scalar_helpers']['count'],iop=meta('iop-rust/checks.json')['vectors'],vu=cp['total']),
      pc_module=dict(functions=linked['game_functions'],rust=linked['rust_definitions'],references=bridge['strict_matches'],sha256=linked['sha256'],folder=current),
      scope='Inventário estático e comparações parciais. O jogo para PC usa o módulo derivado da edição europeia. A campanha tem avaliação separada.')
    (A/'us-coverage.json').write_text(json.dumps(result,indent=2,ensure_ascii=False),encoding='utf8')
    print('EE',len(all_cpu),'IOP',len(iop),'pares VU',len(pairs),'IDA',named['database'])
if __name__=='__main__':main()

