"""Dependências locais da compilação nativa. Não instala no Windows."""
import hashlib, urllib.request as http, zipfile, tarfile, shutil, concurrent.futures
from pathlib import Path
out=Path(__file__).resolve().parents[1]/'native'/'build-tools'
out.mkdir(parents=True,exist_ok=True)
def fetch(name,url,digest):
    p=out/name
    p.parent.mkdir(parents=True,exist_ok=True)
    if not p.exists():
        print('Obtendo',name,flush=True)
        with http.urlopen(url,timeout=120) as c, p.with_suffix('.part').open('wb') as f:
            shutil.copyfileobj(c,f,1024*1024)
        p.with_suffix('.part').replace(p)
    with p.open('rb') as f:
        h=hashlib.file_digest(f,'sha256').hexdigest()
    if h!=digest:raise RuntimeError(f'Hash diferente para {name} ({h})')
    print('Verificado',name,flush=True)
    if name.endswith('.h'):
        return
    if name.endswith('.zip'):
        with zipfile.ZipFile(p) as z:
            z.extractall(out)
    else:
        with tarfile.open(p,'r|xz',bufsize=1024*1024) as tf:
            for m in tf:
                sub='/'.join(m.name.split('/')[1:])
                if sub.startswith('lib/clang/20/include/') or sub in ['bin/clang.exe','bin/clang-cl.exe','bin/lld-link.exe','bin/llvm-lib.exe']:
                    dst=out/'llvm'/sub
                    if m.isfile() and dst.resolve().is_relative_to(out):
                        dst.parent.mkdir(parents=True,exist_ok=True)
                        with tf.extractfile(m) as src,dst.open('wb') as f: shutil.copyfileobj(src,f)
        if not (out/'llvm/bin/clang-cl.exe').exists():
            shutil.copy2(out/'llvm/bin/clang.exe',out/'llvm/bin/clang-cl.exe')
    print('Instalado no projeto',name,flush=True)
pkgs=[
('include/GL/glcorearb.h','https://raw.githubusercontent.com/KhronosGroup/OpenGL-Registry/main/api/GL/glcorearb.h','65fae555a8b3b5709099837001e0c14228b3e45651e2d0fa2ad22649833921e1'),
('include/KHR/khrplatform.h','https://raw.githubusercontent.com/KhronosGroup/EGL-Registry/main/api/KHR/khrplatform.h','7b1e01aaa7ad8f6fc34b5c7bdf79ebf5189bb09e2c4d2e79fc5d350623d11e83'),
('llvm.tar.xz','https://github.com/llvm/llvm-project/releases/download/llvmorg-20.1.8/clang%2Bllvm-20.1.8-x86_64-pc-windows-msvc.tar.xz','f229769f11d6a6edc8ada599c0cda964b7dee6ab1a08c6cf9dd7f513e85b107f'),
('sdl.zip','https://github.com/libsdl-org/SDL/releases/download/release-2.32.10/SDL2-devel-2.32.10-VC.zip','af347939395a58b365846aaea27391e69f9ec9d4dd650d6ac40802159b418a6e'),
('ffmpeg.zip','https://github.com/FFmpeg-Builds/FFmpeg-Builds/releases/download/latest/ffmpeg-n8.1-latest-win64-lgpl-shared-8.1.zip','0406b07d83ae5c9450d2ee13251467359c23a0875b79b11cd112c7d318ebcd51')]
if __name__=='__main__':
    with concurrent.futures.ThreadPoolExecutor() as pool:
        futures=[pool.submit(fetch,*pkg) for pkg in pkgs]
        for f in concurrent.futures.as_completed(futures): f.result()
