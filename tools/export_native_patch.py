"""Export only source changes from the pinned development checkout, with an isolated Git index."""
from pathlib import Path
import os, subprocess, tempfile

ROOT = Path(__file__).resolve().parents[1]
BASE = 'fd6840f6d143b9b15036d552f26da3e767810d3f'
ALLOWED = {'.h','.hpp','.cpp','.cc','.c','.in','.rs','.py','.cmake','.def','.txt'}

def main():
    native=ROOT/"native"
    target=ROOT/"patches/native/port.patch"
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        env=dict(os.environ,GIT_INDEX_FILE=str(Path(tmp)/'index'))
        def git(*args):
            return subprocess.check_output(['git','-c','core.autocrlf=input',*args],cwd=native,env=env)
        assert git("rev-parse","HEAD").decode().strip()==BASE, "Wrong upstream revision"
        git('read-tree',BASE)
        paths=(git("diff","--name-only","-z",BASE)+git("ls-files","--others","--exclude-standard","-z")).decode().split("\0")
        changes=[]
        for name in paths:
            if not name or name=="runner/win/UkaUka.ico":continue
            path=native/name
            if (not path.resolve().is_relative_to(native.resolve()) or path.is_symlink() or
                path.suffix not in ALLOWED or path.stat().st_size>1_000_000):
                raise ValueError("Review unexpected file "+name)
            path.read_text(encoding="utf8")
            changes.append(name)
        if not changes: raise RuntimeError('No local source changes')
        git("add","--",*changes)
        patch=git("diff","--no-ext-diff","--no-textconv","--cached","--full-index",BASE)
        if b'GIT binary patch' in patch or b'Binary files ' in patch or b'\0' in patch:
            raise ValueError('Binary contents')
        git("read-tree",BASE)
        subprocess.run(['git','apply','--cached','--check','--whitespace=nowarn','-'],input=patch,env=env,cwd=native,check=True)
        target.write_bytes(patch)
        print(len(changes),"files,",len(patch),"bytes")
if __name__=='__main__':main()
