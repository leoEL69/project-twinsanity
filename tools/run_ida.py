"""Rodar somente com uma instalação local do IDA com suporte a MIPS."""
import sys,os,subprocess
from pathlib import Path
base=Path(__file__).resolve().parents[1]
ida=Path(os.getenv("IDAT",r"C:\Program Files\IDA Professional 9.2\idat.exe"))
def analyze(file,folder):
    dest=base/'analysis'/folder
    dest.mkdir(parents=True,exist_ok=True)
    print(file,flush=True)
    db=dest/'image.i64'
    flags=[] if db.exists() else ['-c','-o'+str(db)]
    p=subprocess.run([str(ida),'-A','-L'+str(dest/'ida.log'), *flags, '-S"'+str(base/'tools/ida_export.py')+'"',str(db if db.exists() else file)],cwd=base,env={**os.environ,'TW_OUT':str(dest)},creationflags=subprocess.CREATE_NO_WINDOW)
    print(folder, p.returncode,flush=True)
    return p.returncode
if __name__=='__main__':
    if 'modules' in sys.argv:
        for src,kind in [('original/CRASH6/SYS','disc'),('analysis/iop/rom','rom')]:
            for f in sorted((base/src).glob('*.IRX'),key=lambda p:p.name!='STREAM.IRX'):
                analyze(f,'modules/'+kind+'/'+f.stem)
    else:
        sys.exit(analyze(base/'original/SLUS_209.09','ee'))
