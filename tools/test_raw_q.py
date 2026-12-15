"""Check raw Q handling on Windows GL against CPU-converted draws in a hidden SDL window.

Uses prebuilt engine libraries and compiles the active vertex shader source
and test only. Run without arguments for an isolated temporary directory.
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
    libs = [next(build.rglob(f"ps2r_{lib}.lib")) for lib in
            ("render_gl", "platform", "platform_sdl", "host", "gs_ir", "gs_format")]
    out.mkdir(exist_ok=True, parents=True)
    exe = out / "test_raw_q.exe"
    subprocess.run([compiler, "/nologo", "/EHsc", "/O2", "/MD", "/std:c++17",
                    "-DNOMINMAX", "-DWIN32_LEAN_AND_MEAN", "-DSDL_MAIN_HANDLED",
                    "-D_CRT_SECURE_NO_WARNINGS", "-D_USE_MATH_DEFINES", f"-I{engine}",
                    f"-I{sdl / 'include'}", f"-imsvc{tools / 'include'}",
                    Path(__file__).resolve().with_suffix(".cpp"),
                    engine / "engine/render/backends/gl/gl_shader_sources.cpp",
                    "/Fe" + exe.name, *libs, sdl / "lib/x64/SDL2.lib", "opengl32.lib",
                    "user32.lib", "gdi32.lib", "winmm.lib", "dbghelp.lib"], cwd=out, check=True)
    env = dict(os.environ, PATH=str(sdl / "lib/x64") + os.pathsep + os.environ["PATH"],
               TE_GFX_PC_RAW="1")
    for ring in ("persistent", "dynamic"):
        for fast in ("1", "0"):
            subprocess.run([exe], cwd=out, env=dict(env, TE_VERTEX_RING=ring, TE_GFX_PS2_FAST=fast), check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    if args.out:
        run(args.out.resolve())
    else:
        with tempfile.TemporaryDirectory() as tmp:
            run(Path(tmp))
