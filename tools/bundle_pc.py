"""Gera o executável para uso local e verifica a identidade da edição americana."""
from pathlib import Path
import argparse
import hashlib
import json
import struct
from campaign_start import ROOT, ISO

SOURCE = ROOT / "native/build-pc/TwinsanityRust.exe"
MAGIC = b"TWINSANITYISO_01"
SHA1 = "4f1a56f633c1b500bf3e39a0df1fdc8f101018ff"
SIZE = 2108489728

def package(exe, iso, dest):
    if not exe.is_file() or exe.stat().st_size < 100_000_000:
        raise ValueError("Compile o port com tools/build_native.ps1 -Rust -Portable")
    if iso.stat().st_size != SIZE:
        raise ValueError("O disco deve ser SLUS-20909 USA 2.00")
    dest.parent.mkdir(parents=True,exist_ok=True)
    if dest.exists():
        raise FileExistsError(dest)
    tmp = dest.with_suffix(".partial")
    game = hashlib.sha256()
    disc = hashlib.sha1()
    with tmp.open("xb") as out:
        for path in (exe, iso):
            with path.open("rb") as src:
                while block := src.read(4 << 20):
                    if path == iso:
                        disc.update(block)
                    game.update(block)
                    out.write(block)
            if path == exe:
                start = out.tell()
        if disc.hexdigest() != SHA1 or out.tell() - start != SIZE:
            raise ValueError(f"Disco inesperado {disc.hexdigest()}")
        trailer = struct.pack("<16sQQ", MAGIC, start, SIZE)
        game.update(trailer)
        out.write(trailer)
        size = out.tell()
    tmp.rename(dest)
    return dict(exe=str(dest),bytes=size,sha256=game.hexdigest(),offset=start,
                sha1_iso=disc.hexdigest(),iso_bytes=SIZE)

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--exe",type=Path,default=SOURCE)
    p.add_argument("--iso",type=Path,default=ISO)
    p.add_argument("dest",type=Path)
    args = p.parse_args()
    print(json.dumps(package(args.exe, args.iso, args.dest.resolve()), indent=2))

