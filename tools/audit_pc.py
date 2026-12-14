"""Verifica os corpos Rust no arquivo COFF e compara o binário entregue com o build."""
from pathlib import Path
import argparse, csv, hashlib, json, struct
import pefile

BASE = Path(__file__).resolve().parents[1]
BUILD = BASE/'native/build-pc'
GEN = BUILD/'rsgen'
PC = BASE/'PC/Crash Twinsanity.exe'

def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def external_defs(body):
    machine, _, _, table, count = struct.unpack_from('<HHIII', body)
    assert machine == 0x8664
    strings = table + count*18
    i = 0
    while i<count:
        p = table + i*18
        name, _, section, _, storage, aux = struct.unpack_from('<8sIhHBB',body,p)
        i += 1+aux
        if section<=0 or storage!=2:
            continue
        if not any(name[:4]):
            start = strings+int.from_bytes(name[4:],'little')
            name = body[start:body.index(b'\0',start)]
        yield name.rstrip(b'\0').decode('ascii')

def archive(data):
    assert data[:8]==b'!<arch>\n'
    pos=8
    while pos<len(data):
        assert data[pos+58:pos+60]==b'\x60\n'
        size = int(data[pos+48:pos+58])
        yield data[pos+60:pos+60+size]
        pos+=60+size+(size%2)
    assert pos==len(data)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--exe',type=Path,default=PC)
    parser.add_argument('--report',type=Path,default=BASE/'analysis/pc-link.json')
    args=parser.parse_args()
    pc=args.exe.resolve()
    build=BUILD/'TwinsanityRust.exe'
    if not pc.exists() and pc==PC:
        pc=BASE/'PC/TwinsanityRust.exe' 
    with (GEN/'functions.tsv').open() as f:
        rows=list(csv.DictReader(f,delimiter='\t'))
    names={r['symbol'] for r in rows}
    report=json.loads((BUILD/'wasm/module_report.json').read_text())
    assert len(names)==len(rows)==report['functions'] and not report['problems']
    library={hashlib.sha256(x).hexdigest() for x in archive((BUILD/'tegame.lib').read_bytes())}
    seen=set()
    for i in range(48):
        obj=GEN/f'part{i:02}.obj'
        assert sha(obj) in library
        defs=set(external_defs(obj.read_bytes())) & names
        expected={r['symbol'] for r in rows if r['file']==obj.with_suffix('.rs').name}
        assert defs==expected and not seen.intersection(defs), obj
        seen.update(defs)
    assert seen==names
    glue=BUILD/'CMakeFiles/tegame.dir/rsgen/glue.c.obj'
    assert sha(glue) in library and not names.intersection(external_defs(glue.read_bytes()))
    for old in (BUILD/'CMakeFiles/tegame.dir/w2c').glob('game_*.c.obj'):
        assert sha(old) not in library
    layout={}
    if pc.stat().st_size==build.stat().st_size:
        assert sha(pc)==sha(build)
    else:
        from bundle_pc import SIZE, MAGIC, SHA1
        with pc.open('rb') as src, build.open('rb') as ref:
            while block:=ref.read(1<<20):
                assert block==src.read(len(block)), 'Image mismatch'
            offset=src.tell()
            h=hashlib.sha1()
            for i in range(0,SIZE,4<<20):
                h.update(src.read(min(4<<20,SIZE-i)))
            assert h.hexdigest()==SHA1, 'Disc mismatch'
            assert src.read()==struct.pack('<16sQQ',MAGIC,offset,SIZE)
        layout=dict(bytes=pc.stat().st_size,code=offset,dvd=SIZE,sha1_dvd=SHA1)
    with pefile.PE(str(build),fast_load=True) as exe:
        exe.parse_data_directories(directories=[1,2,13])
        assert exe.FILE_HEADER.Machine==0x8664
        dlls=sorted(it.dll.decode('ascii') for it in exe.DIRECTORY_ENTRY_IMPORT)
        assert not any('pcsx' in s.lower() or 'wasmtime' in s.lower() for s in dlls)
        delayed=sorted(it.dll.decode('ascii') for it in getattr(exe,'DIRECTORY_ENTRY_DELAY_IMPORT',[]))
        if layout:
            assert delayed==['SDL2.dll','avcodec-62.dll','avutil-60.dll','swscale-9.dll']
            assert not set(delayed)&set(dlls)
            resources={e.id:[f.id for f in e.directory.entries] for e in exe.DIRECTORY_ENTRY_RESOURCE.entries}
            assert resources[14]==[101] and len(resources[3])==8 and resources[10] in ([201,202,203,204,205],[201,202,203,204,205,301,302,303])
            layout.update(icons=len(resources[3]), runtime_resources=resources[10][:5], delayed=delayed)
            if 301 in resources[10]:
                entries=next(e for e in exe.DIRECTORY_ENTRY_RESOURCE.entries if e.id==10)
                data={r.id:r.directory.entries[0].data.struct for r in entries.directory.entries}
                layout['pt_br']={}
                for index,part in enumerate(('mod.json','data/ptbr.bank','data/ptbr.font'),301):
                    body=exe.get_data(data[index].OffsetToData,data[index].Size)
                    assert body==(BUILD/'language/portuguese'/part).read_bytes()
                    layout['pt_br'][part]=hashlib.sha256(body).hexdigest()
    record=dict(sha256=sha(pc),arch='x86_64',rust_objects=48,package=layout,
                game_functions=len(rows),rust_definitions=len(seen),platform_imports=len(report['imports']),
                dynamic_libraries=dlls)
    args.report.write_text(json.dumps(record,indent=2),encoding='utf8')
    print(record)

if __name__=='__main__':
    main()
