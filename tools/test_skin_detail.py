"""Compile and run isolated character geometry tests without starting the game."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
NATIVE = ROOT / "native"
GAME = Path("games/slus_20909_crash_twinsanity")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="Nova pasta para os resultados")
    parser.add_argument("--eye-state", type=Path, help="Estado de QA local at18030.ps2st para validar as pálpebras")
    parser.add_argument("--build", type=Path, default=NATIVE / "build-pc",
                        help="Compilação nativa existente com as bibliotecas de VU e VU1")
    args = parser.parse_args()
    out = args.out.resolve()
    build = args.build.resolve() / "engine"
    engine = NATIVE / "engine"
    out.mkdir(parents=True, exist_ok=False)
    overrides = {"TE_GFX_MODEL_DETAIL", "TE_GFX_MODEL_TRACE", "TE_GFX_MODEL_REFINE",
                 "TE_GFX_MODEL_PROFILE", "TE_GFX_MODEL_VOLUME", "TE_GFX_MODEL_SHADE"}
    env = {k: v for k, v in os.environ.items() if k.upper() not in overrides}
    report = {}
    with tempfile.TemporaryDirectory(dir=out) as temp:
        env.update(TMP=temp, TEMP=temp, TE_GFX_MODEL_TRACE="1")
        exe = Path(temp) / "test_skin_detail.exe"
        compiler = [NATIVE / "build-tools/llvm/bin/clang-cl.exe", "/nologo", "/std:c++17", "/EHsc", "/O2",
                    "/MD", "/DNDEBUG", "/DNOMINMAX", "/DWIN32_LEAN_AND_MEAN", "/D_USE_MATH_DEFINES",
                    "/D_CRT_SECURE_NO_WARNINGS", "/clang:-Wall", "/clang:-Wextra", "/I" + str(engine)]
        libraries = [build / GAME / "vu1_library/ps2r_title_vu1_library.lib", build / "engine/vu/ps2r_vu.lib"]
        tests = NATIVE / "platform/nativeee/tests"
        source = engine / GAME / "hle/graphics/skin_geometry.cpp"
        subprocess.run([*compiler, "/c", source], cwd=temp, env=env, check=True)
        subprocess.run([*compiler, "skin_geometry.obj", tests / "test_skin_detail.cpp", *libraries, "/Fe:" + str(exe)],
                       cwd=temp, env=env, check=True)
        modes = (("0", None, None, None, None), ("1", "0", None, None, None), ("1", "1", "0", None, None),
                 ("1", "1", "1", "0", None), ("1", "1", "1", "1", "0"), ("1", "1", "1", "1", "1"),
                 (None, None, None, None, None))
        for opt, refine, profile, volume, shade in modes:
            child = dict(env)
            if opt is not None:
                child["TE_GFX_MODEL_DETAIL"] = opt
            if refine is not None:
                child["TE_GFX_MODEL_REFINE"] = refine
            if profile is not None:
                child["TE_GFX_MODEL_PROFILE"] = profile
            if volume is not None:
                child["TE_GFX_MODEL_VOLUME"] = volume
            if shade is not None:
                child["TE_GFX_MODEL_SHADE"] = shade
            command = [exe]
            if (opt is None or profile == "0" or volume == "0") and args.eye_state:
                command.append(args.eye_state.resolve(strict=True))
            result = subprocess.run(command, cwd=temp, env=child, capture_output=True, text=True, timeout=60)
            print(result.stdout, end="")
            if result.returncode:
                raise RuntimeError(result.stderr)
            enabled = opt != "0"
            detailed = enabled and refine != "0"
            rounded = detailed and profile != "0" and volume != "0"
            if (("[te.model]" in result.stderr) != enabled or
                    ("Diffuse interpolation checks passed" in result.stdout) != (rounded and shade != "0") or
                    ("Curved volume checks passed" in result.stdout) != rounded or
                    ("13696 triangles" in result.stdout) != detailed or
                    ("5888 triangles" in result.stdout) != (enabled and not detailed) or
                    ("Skin detail checks passed (enabled)" in result.stdout) != enabled or
                    "Skin detail checks passed" not in result.stdout):
                raise RuntimeError(f"Configuração de malha inesperada ({opt}, {refine}, {profile}, {volume})")
            mode = "rc08" if refine == "0" else "rc09" if profile == "0" else "rc10" if volume == "0" else opt or "default"
            if shade == "0":
                mode = "volume_only"
            report[mode] = dict(enabled=enabled, refine=detailed, profile=detailed and profile != "0",
                                volume=rounded, shade=rounded and shade != "0", output=result.stdout.splitlines(),
                                trace=result.stderr.splitlines())
        # Link the existing playback/pose regression tests against this exact object, never a stale host DLL.
        prior = Path(temp) / "test_model_presentation.exe"
        libraries.extend([build / "engine/platform/ps2e/ps2r_ps2e_draw.lib", build / "engine/platform/ps2r_platform.lib",
                          build / "engine/core/ps2r_core.lib"])
        subprocess.run([*compiler, tests / "test_model_presentation.cpp", "skin_geometry.obj", *libraries,
                        "/Fe:" + str(prior)], cwd=temp, env=env, check=True)
        result = subprocess.run([prior], cwd=temp, env=env, capture_output=True, text=True, timeout=60)
        if result.returncode:
            raise RuntimeError(result.stderr)
        report["presentation"] = result.stdout.splitlines()
        print(result.stdout, end="")
    (out / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
