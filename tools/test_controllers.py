"""Run real SDL input code with isolated virtual gamepads, without opening the game."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
NATIVE = ROOT / "native"
SDL = NATIVE / "build-tools/SDL2-2.32.10"
CPP = Path(__file__).with_suffix(".cpp").resolve()
BACKEND = NATIVE / "engine/engine/platform/sdl/input/gamepad_backend.cpp"
EXPECTED = {
    **{key: ("SDL", 63) for key in ("Xbox360", "XboxOne", "XboxSeries", "DualShock4", "DualSense")},
    "SwitchPro": ("SDL", 59), "DualAction": ("SDL", 59), "USB-POV": ("generic", 59),
    "USB-buttons": ("generic", 62), "USB-override": ("file", 59),
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path, help="Pasta nova de evidências")
    parser.add_argument("--build", type=Path, default=NATIVE / "build-pc")
    parser.add_argument("--backend-source", action="store_true",
                        help="Compilar o backend atual separadamente durante o desenvolvimento")
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    library = args.build.resolve() / "engine/engine/platform/sdl/ps2r_platform_sdl.lib"
    dll = SDL / "lib/x64/SDL2.dll"
    artifacts = {"platform_lib": library, "SDL2": dll, "test": CPP}
    if args.backend_source:
        artifacts["backend_cpp"] = BACKEND
    hashes = {k: digest(p) for k, p in artifacts.items()}
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        folder = Path(tmp)
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith("SDL_")}
        env.update(TEMP=tmp, TMP=tmp)
        test = folder / "controllers.exe"
        cmd = [NATIVE / "build-tools/llvm/bin/clang-cl.exe", "/nologo", "/std:c++17", "/O2", "/EHsc", "/MD",
               "/I" + str(SDL / "include"), "/I" + str(NATIVE / "engine"), CPP]
        if args.backend_source:
            cmd.append(BACKEND)
        cmd.extend([library, dll.with_suffix(".lib"), "/Fe:" + test.name])
        subprocess.run(cmd, cwd=folder, env=env, check=True)
        shutil.copyfile(dll, folder / dll.name)
        r = subprocess.run([test], cwd=folder, env=env, capture_output=True, timeout=60)
        (out / "input.log").write_bytes(r.stderr)
        (out / "samples.tsv").write_bytes(r.stdout)
        mapping = folder / "gamecontrollerdb.txt"
        if mapping.exists():
            shutil.copyfile(mapping, out / mapping.name)
        if r.returncode:
            raise RuntimeError(r.stderr.decode(errors="replace")[-450:])

    profiles, sources, version = {}, {}, None
    for line in r.stdout.decode().splitlines():
        row = line.split("\t")
        if row[0] == "SDL":
            version = row[1]
        elif row[0] == "mapping":
            sources[row[1]] = row[2]
        elif row[0] == "pass":
            if row[1] in profiles:
                raise ValueError("Perfil duplicado")
            profiles[row[1]] = (row[2], int(row[3]))
        else:
            raise ValueError("Saída inesperada do teste de controles")
    checks = {
        "SDL": version == "2.32.10",
        "profiles": profiles == EXPECTED,
        "mappings": set(sources) == {k for k, (kind, _) in EXPECTED.items() if kind == "SDL"},
        "hotplug": r.stderr.count(b"preferred pad reconnected -> selected") == len(EXPECTED),
        "override": b"1 mappings loaded from gamecontrollerdb.txt" in r.stderr,
        "consistent_inputs": hashes == {k: digest(p) for k, p in artifacts.items()},
    }
    report = dict(ok=all(checks.values()), checks=checks, sdl=version, profiles=profiles, mappings=sources,
                  virtual=True, samples=sum(row[1] for row in profiles.values()),
                  backend="source" if args.backend_source else "compiled", sha256=hashes)
    (out / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(len(profiles), "perfis,", report["samples"], "amostras,", report["backend"], checks)
    return int(not report["ok"])


if __name__ == "__main__":
    raise SystemExit(main())
