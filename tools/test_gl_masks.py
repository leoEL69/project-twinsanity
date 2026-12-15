"""Compare real Windows GL mask writes in a hidden 64x64 SDL context.

Requires the PC build's engine libraries. Compiles the executor from source
and runs only the GL tests. No game, player data or visible window is used.
"""
import argparse
import os
from pathlib import Path
import subprocess
import tempfile


def run(out):
    native = Path(__file__).resolve().parents[1] / "native"
    engine, build = native / "engine", native / "build-pc/engine/engine"
    tools = native / "build-tools"
    sdl = next(tools.glob("SDL2-*"))
    compiler = tools / "llvm/bin/clang-cl.exe"
    sources = [engine / "engine/render/backends/gl/gl_draw_executor.cpp",
               engine / "tests/render/test_gl_device_smoke.cpp",
               Path(__file__).resolve().with_suffix(".cpp")]
    libs = [next(build.rglob(f"ps2r_{lib}.lib")) for lib in
            ("render_gl", "platform", "platform_sdl", "host", "gs_ir", "gs_format")]
    out.mkdir(exist_ok=True, parents=True)
    subprocess.run([compiler, "/nologo", "/EHsc", "/O2", "/MD", "/std:c++17", "/c",
                    "-DNOMINMAX", "-DWIN32_LEAN_AND_MEAN", "-DSDL_MAIN_HANDLED",
                    "-D_CRT_SECURE_NO_WARNINGS", "-D_USE_MATH_DEFINES", f"-I{engine}",
                    f"-I{sdl / 'include'}", f"-imsvc{tools / 'include'}", *sources], cwd=out, check=True)
    env = dict(os.environ, PATH=str(sdl / "lib/x64") + os.pathsep + os.environ["PATH"], TE_GFX_PC_RAW="1")
    env.pop("TE_GFX_PC_MASK_CACHE", None)
    for test in sources[1:]:
        exe = out / (test.stem + ".exe")
        subprocess.run([compiler, "/nologo", "/Fe" + exe.name, test.stem + ".obj", "gl_draw_executor.obj",
                        *libs, sdl / "lib/x64/SDL2.lib", "opengl32.lib", "user32.lib", "gdi32.lib",
                        "winmm.lib", "dbghelp.lib"],
                       cwd=out, check=True)
        if test == sources[1]:
            subprocess.run([exe], cwd=out, env=env, check=True)
        else:
            subprocess.run([exe, "reset.bin"], cwd=out, env=dict(env, TE_GFX_PC_MASK_CACHE="0"), check=True)
            subprocess.run([exe, "cached.bin"], cwd=out, env=env, check=True)
    baseline = (out / "reset.bin").read_bytes()
    if not baseline or baseline != (out / "cached.bin").read_bytes():
        raise ValueError("Different GL results with cached write masks")
    print(f"Identical readbacks ({len(baseline)} bytes)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    if args.out:
        run(args.out.resolve())
    else:
        with tempfile.TemporaryDirectory() as tmp:
            run(Path(tmp))
