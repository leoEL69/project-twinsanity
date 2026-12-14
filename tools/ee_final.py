"""Verifica as lacunas da edição NTSC-U e recupera os corpos adicionais em banco separado."""
from pathlib import Path
import os, csv, json, shutil, sys, subprocess, collections
import ee_candidates as ee
from map_native import ROOT, read_table, write_table, hx
from coverage_report import audit, write_table as write_report

ORIG=ROOT/'analysis/ee-reviewed'
OUT=ROOT/'analysis/ee-final'
STARTS={
    0x1000E8:(0x1000F0,'exit_callback_syscall_35'),
    0x141340:(0x1413A4,'switch_11_141340'),
    0x1e5a50:(0x1e5af8,'switch_9_1e5a50'),
    0x25a0a8:(0x25a11c,'switch_5_25a0a8'),
    0x281838:(0x2818fc,'switch_5_281838'),
    0x281960:(0x2819c4,'switch_6_281960'),
    0x2d6840:(0x2d685c,'kernel_callback_template'),
    0x2d6880:(0x2d6974,'sdk_exit_tlb_handler'),
    0x2d6980:(0x2d699c,'kernel_indexed_callback_template')
}
def refs(img):
    w=img.word
    # The branch is separated from sltiu by two additional operations at 28184C.
    assert [w(p) for p in range(0x28184c,0x281878,4)]==[
        0x2ce50005,0x00431024,0x00441025,0x10a00026,0xfcc20008,0x3c020030,
        0x00071880,0x24424fe0,0x00621821,0x8c640000,0x00800008]
    targets=[img.literals[0x304fe0+i*4] for i in range(5)]
    img.tables[0x281874]=(0x304fe0,targets)
    for t in set(targets):img.labels[t].append(0x281874)
    src=collections.defaultdict(list)
    for p in range(img.base,img.end,4):
        n=w(p)
        op=n>>26
        if op in (2,3):
            src[(n&0x3ffffff)*4].append(p)
        if (op in (4,5,6,7,20,21,22,23) or op==1 and n>>16&31 in (0,1,2,3,16,17,18,19)
                or op in (16,17,18) and n>>21&31==8):
            src[p+4+4*ee.signed(n)].append(p)
    return src

def lookup(img):
    w=img.word
    direct=refs(img)
    assert img.stack[0x1000e8] and w(0x1000e8)==0x24030023 and w(0x1000ec)==12
    assert img.data[0x2d6880] and w(0x2d6970)==0x42000018
    assert w(0x2d684c)==w(0x2d6990)==0x0020f809 and w(0x2d6858)==12 and w(0x2d6998)==0x03ffffcd
    results=[]
    for p,(end,name) in STARTS.items():
        assert img.gap(p)!=None and end<=img.gaps[img.gap(p)]
        if name.startswith('switch'):
            stop,errors,returns,tails,tables=img.walk(p)
            assert not errors and end==stop and returns and tables and len(tables)==1
            evidence='table '+hx(tables[0][0])+' x '+str(tables[0][1])+'; returns '+','.join(map(hx,returns))
        else:
            evidence={0x1000e8:'address materialized at 00100044',0x2d6880:'data pointer 002EBC4C and ERET',
                      0x2d6840:'JALR + syscall, relocation template; live caller unproven',
                      0x2d6980:'indexed JALR + break, relocation template; live caller unproven'}[p]
        results.append(dict(address=hx(p),end_exclusive=hx(end),name=name,evidence=evidence))
    write_table(OUT,'additions.tsv',results)
    return direct

def leftovers(img,edges):
    evidence=[]
    endstarts={int(f['end_exclusive'],16) for f in img.functions.values()}
    for a,b in sorted(img.gaps.items()):
        prev=img.word(a-8) if a>img.base else 0
        # For these spans IDA has closed control flow. Verify each predecessor.
        reason=('entry_alignment' if a==img.base else 'jr_ra' if prev==ee.RET else
                'jump' if prev>>26==2 else 'eret' if img.word(a-4)==0x42000018 else
                'syscall' if img.word(a-4)==12 else 'break' if img.word(a-4)==0x03ffffcd else
                'after_sceSifRpcLoop' if a==0x1e7fdc and prev==0x0c0b4bde else 'check')
        assert reason!='check', (hex(a),hex(prev))
        for p in range(a,b,4):
            w=img.word(p)
            d=img.data.get(p,[])
            assert not edges.get(p) and not img.stack.get(p) and not img.labels.get(p),hex(p)
            # A .data word 0x100000 is part of the initial memory map, not a new function.
            assert not d or (p==0x100000 and d==[0x2ebd5c]),(p,d)
            if w==0: kind='zero'
            elif reason=='after_sceSifRpcLoop':
                assert [img.word(q) for q in range(a,a+16,4)]==[0xdfb00000,0xdfbf0008,ee.RET,0x27bd0010]
                kind='dead_rpc_epilogue'
            elif w==ee.RET and p in (0x2b1850,0x2d217c):kind='repeated_return'
            elif w>>16==0x27bd and ee.signed(w)>0:kind='orphan_sp_restore'
            else:
                assert p%8==0 and p+4<b and not img.word(p+4),hex(p)
                kind='isolated_instruction'
            evidence.append(dict(address=hx(p),word=hx(w),kind=kind,preceding_flow=reason,span_start=hx(a),span_end=hx(b)))
    write_table(OUT,'residue.tsv',evidence)
    return collections.Counter(x['kind'] for x in evidence)

def main():
    OUT.mkdir(exist_ok=True)
    db=OUT/'image.i64'
    ee.EE=ORIG
    img=ee.Image()
    edges=lookup(img)
    if not (OUT/'functions.tsv').exists():
        if db.exists():raise FileExistsError('IDA database already exists. Preserve it before regeneration.')
        shutil.copy2(ORIG/'image.i64',db)
        ida=Path(os.getenv('IDAT',r'C:\Program Files\IDA Professional 9.2\idat.exe'))
        subprocess.run([str(ida),'-A','-L'+str(OUT/'ida.log'),'-S"'+str(ROOT/'tools/ida_final.py')+'"',str(db)],
                       cwd=ROOT,env={**os.environ,'TW_OUT':str(OUT)},creationflags=subprocess.CREATE_NO_WINDOW,check=True)
    final,missing=audit(OUT,'EE')
    ee.EE=OUT
    expanded=ee.Image()
    assert set(STARTS)<=expanded.functions.keys()
    assert img.functions.keys()<=expanded.functions.keys()
    assert all(expanded.functions[k]['chunks']==r['chunks'] for k,r in img.functions.items())
    counts=leftovers(expanded,edges)
    assert sum(counts.values())*4==final['gap_bytes']
    write_report(OUT/'gaps.tsv',list(missing[0]),missing)
    info={'ee':final,'residual_words':counts,'new':len(STARTS)}
    (OUT/'summary.json').write_text(json.dumps(info,indent=2),encoding='utf8')
    print(info)

if __name__=='__main__':
    main()
