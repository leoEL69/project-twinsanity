"""Inventário das lacunas do IDA. Reconstrói .text sem contar dados ou padding como funções."""
from collections import Counter
from pathlib import Path
import json,hashlib,csv
from capstone import Cs,CS_ARCH_MIPS,CS_MODE_MIPS64,CS_MODE_LITTLE_ENDIAN
from elftools.elf.elffile import ELFFile
from coverage_report import BASE,ANALYSIS,intervals,complement

OUT=ANALYSIS/'ee-reviewed'
def read(path):
    with path.open(encoding='utf8',newline='') as f:
        return list(csv.DictReader(f,delimiter='\t'))

def run():
    dump=OUT/'gaps'
    dump.mkdir(exist_ok=True)
    md=Cs(CS_ARCH_MIPS,CS_MODE_MIPS64|CS_MODE_LITTLE_ENDIAN)
    summary=[]
    for row in read(OUT/'coverage.tsv'):
        path=BASE/row['elf']
        if row['source']=='EE':
            folder=OUT
        else:
            group='disc' if row['source']=='IRX' else 'rom'
            folder=ANALYSIS/'modules'/group/path.stem
        label=row['source']+'-'+path.stem
        with path.open('rb') as f:
            section=ELFFile(f).get_section_by_name('.text')
            data=section.data()
            lo=section['sh_addr']
        hi=lo+len(data)
        pieces=[tuple(int(x,16) for x in part.split('-')) for rec in read(folder/'functions.tsv') for part in rec['chunks'].split(',')]
        covered=intervals(pieces,lo,hi)
        gaps=list(complement(covered,lo,hi))
        assert sum(b-a for a,b in gaps)==int(row['gap_bytes'])
        counts=Counter()
        rebuilt=bytearray(len(data))
        for a,b in covered:
            rebuilt[a-lo:b-lo]=data[a-lo:b-lo]
        listing=dump/(label+'.tsv')
        with listing.open('w',encoding='utf-8',newline='') as f:
            table=csv.writer(f,delimiter='\t',lineterminator='\n')
            table.writerow(['address','bytes_le','kind','possible_instruction'])
            for begin,end in gaps:
                for a in range(begin,end,4):
                    word=data[a-lo:min(a+4,end)-lo]
                    op=int.from_bytes(word,'little')
                    if not op:
                        kind='zero'
                        text=''
                    elif op>>16==0x27bd and 0<(op&0xffff)<0x8000:
                        kind='stack_adjust_pattern'
                        text='addiu $sp, $sp, '+str(op & 0xffff)
                    else:
                        decoded=next(md.disasm_lite(word,a,1),None)
                        kind='unconfirmed' if decoded else 'raw'
                        text=' '.join(decoded[2:]) if decoded else ''
                    table.writerow([f'{a:08X}',word.hex(),kind,text.rstrip()])
                    counts[kind]+=len(word)
        for r in read(listing):
            offset=int(r['address'],16)-lo
            v=bytes.fromhex(r['bytes_le'])
            rebuilt[offset:offset+len(v)]=v
        assert bytes(rebuilt)==data and sum(counts.values())==len(data)-int(row['covered_bytes'])
        summary.append(dict(module=label,text_bytes=len(data),gap_bytes=dict(counts),text_sha256=hashlib.sha256(data).hexdigest()))
    (dump/'audit.json').write_text(json.dumps(summary,indent=2),encoding='utf8')
    print(len(summary),'seções .text conferidas.',summary[0])
if __name__=='__main__':
    run()
