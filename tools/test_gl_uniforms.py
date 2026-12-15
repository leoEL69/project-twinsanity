"""Exercise the Windows GL uniform cache against a simulated driver without starting the game.

Uses the project's clang-cl toolchain. Pass --out to keep the generated snippets,
test executable and report. By default all artifacts live in a temporary directory.
"""
import argparse
import os
from pathlib import Path
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[1]
ENGINE = ROOT / "native/engine"
GL = ENGINE / "engine/render/backends/gl"
TOOLCHAIN = ROOT / "native/build-tools"


def snippets(out):
    # Compile the actual desktop branch and constants against recording stubs.
    # Fail if their structure changes, rather than testing a stale copy.
    executor = (GL / "gl_draw_executor.cpp").read_text(encoding="utf-8")
    bind = executor.index("bool GlDrawExecutor::BindPs2Program(")
    start = executor.index("    (void)s;", bind)
    end = executor.index("#endif", executor.index("    return false;", start))
    branch = executor[start:end]
    if not all(token in branch for token in ("u.Sync(", "UseProgram(", "s.reflection_depth")):
        raise ValueError("Review test fixture for the current BindPs2Program implementation")
    (out / "desktop.inc").write_text(branch, encoding="utf-8")

    shaders = (GL / "gl_shader_library.cpp").read_text(encoding="utf-8")
    start = shaders.index("struct FastConstantSpec {")
    table = shaders.index("const FastConstantSpec kFastConstants[] = {", start)
    end = shaders.index("};", table) + 2
    (out / "constants.inc").write_text(shaders[start:end], encoding="utf-8")


def run(out):
    out.mkdir(exist_ok=True, parents=True)
    snippets(out)
    compile_cmd = [
        TOOLCHAIN / "llvm/bin/clang-cl.exe", "/nologo", "/TP", "/EHsc", "/O2", "/MD", "/std:c++17",
        "/clang:-Wall", "-Wextra", "-Werror", "-DGL_SILENCE_DEPRECATION", "-DNOMINMAX",
        "-DWIN32_LEAN_AND_MEAN", "-D_CRT_SECURE_NO_WARNINGS", "-D_USE_MATH_DEFINES",
        f"-I{ENGINE}", f"-I{out}", f"-imsvc{TOOLCHAIN / 'include'}",
    ]
    subprocess.run([*compile_cmd, "/Zs", GL / "gl_draw_executor.cpp", GL / "gl_shader_library.cpp"],
                   cwd=out, check=True)
    subprocess.run([*compile_cmd, "/Feuniform_test.exe", Path(__file__).with_suffix(".cpp").resolve(),
                    GL / "gl_uniform_cache.cpp"], cwd=out, check=True)
    result = subprocess.run([out / "uniform_test.exe"], cwd=out, check=True, text=True,
                            env=dict(os.environ, TE_GFX_UNIFORM_CHECK="1"), stdout=subprocess.PIPE)
    (out / "report.txt").write_text(result.stdout, encoding="utf-8")
    print(result.stdout, end="")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    if args.out:
        run(args.out.resolve())
    else:
        with tempfile.TemporaryDirectory() as tmp:
            run(Path(tmp))
