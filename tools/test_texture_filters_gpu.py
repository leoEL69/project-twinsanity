"""Teste os filtros GLSL do port em um framebuffer fora da tela, sem iniciar o jogo.

Compara a saída RGBA do próprio shader com os 16 pesos bicúbicos independentes
e com o filtro nítido. Verifica também as bordas repetidas e a redução para 1:1.
"""
import argparse
from contextlib import contextmanager
import ctypes as c
import json
from pathlib import Path
import re

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
LIBRARY = ROOT / "native/engine/engine/render/backends/gl/gl_shader_library.cpp"
INT, UINT, PTR, STR = c.c_int, c.c_uint, c.c_void_p, c.c_char_p
GL_TEXTURE_2D = 0x0DE1
GL_FRAMEBUFFER = 0x8D40
GL_RGBA = 0x1908
GL_UNSIGNED_BYTE = 0x1401
VERTEX = b"""#version 410 core
out vec2 uv;
void main() {
    uv = vec2(gl_VertexID == 1 ? 2.0 : 0.0, gl_VertexID == 2 ? 2.0 : 0.0);
    gl_Position = vec4(uv * 2.0 - 1.0, 0.0, 1.0);
}
"""
FRAGMENT = """#version 410 core
uniform sampler2D u_texture;
uniform ivec2 u_mip_ctl;
in vec2 uv;
out vec4 rgba;
%s
void main() {
    rgba = u_reconstruction == 0 ? texture(u_texture, uv) : reconstruct(uv, 0.0, false);
}
"""


@contextmanager
def offscreen(dll):
    sdl = c.CDLL(str(dll.resolve(strict=True)))

    def bind(name, result, *args):
        f = getattr(sdl, "SDL_" + name)
        f.restype, f.argtypes = result, args
        return f

    error = bind("GetError", STR)
    if bind("Init", INT, UINT)(0x20) != 0:
        raise RuntimeError(error())
    window = context = None
    try:
        attr = bind("GL_SetAttribute", INT, INT, INT)
        for key, value in ((17, 4), (18, 1), (21, 1)):
            if attr(key, value):
                raise RuntimeError(error())
        create = bind("CreateWindow", PTR, STR, INT, INT, INT, INT, UINT)
        window = create(b"GL filter QA", 0, 0, 1, 1, 0x02 | 0x08)  # OPENGL | HIDDEN
        if not window:
            raise RuntimeError(error())
        context = bind("GL_CreateContext", PTR, PTR)(window)
        if not context:
            raise RuntimeError(error())
        proc = bind("GL_GetProcAddress", PTR, STR)

        def gl(name, result, *args):
            pointer = proc(("gl" + name).encode())
            if not pointer:
                raise RuntimeError(name)
            return c.WINFUNCTYPE(result, *args)(pointer)

        yield gl
    finally:
        if context:
            bind("GL_DeleteContext", None, PTR)(context)
        if window:
            bind("DestroyWindow", None, PTR)(window)
        sdl.SDL_Quit()


def program(gl, fragment):
    p = gl("CreateProgram", UINT)()
    for stage, data in ((0x8B31, VERTEX), (0x8B30, fragment)):
        shader = gl("CreateShader", UINT, UINT)(stage)
        gl("ShaderSource", None, UINT, INT, PTR, PTR)(shader, 1, c.byref(STR(data)), None)
        gl("CompileShader", None, UINT)(shader)
        ok = INT()
        gl("GetShaderiv", None, UINT, UINT, PTR)(shader, 0x8B81, c.byref(ok))
        if not ok:
            log = c.create_string_buffer(8192)
            gl("GetShaderInfoLog", None, UINT, INT, PTR, PTR)(shader, len(log), None, log)
            raise RuntimeError(log.value)
        gl("AttachShader", None, UINT, UINT)(p, shader)
        gl("DeleteShader", None, UINT)(shader)
    gl("LinkProgram", None, UINT)(p)
    gl("GetProgramiv", None, UINT, UINT, PTR)(p, 0x8B82, c.byref(ok))
    if not ok:
        log = c.create_string_buffer(8192)
        gl("GetProgramInfoLog", None, UINT, INT, PTR, PTR)(p, len(log), None, log)
        raise RuntimeError(log.value)
    return p


def render(gl, src):
    match = re.search(r'R"GLSL\((\s*uniform int u_reconstruction;.*?)\)GLSL"', LIBRARY.read_text(encoding="utf8"), re.S)
    prog = program(gl, (FRAGMENT % match[1]).encode("utf8"))
    gl("UseProgram", None, UINT)(prog)
    mode = gl("GetUniformLocation", INT, UINT, STR)(prog, b"u_reconstruction")
    if mode < 0:
        raise RuntimeError("u_reconstruction")
    vao, frame = UINT(), UINT()
    gl("GenVertexArrays", None, INT, PTR)(1, c.byref(vao))
    gl("BindVertexArray", None, UINT)(vao)
    gl("GenFramebuffers", None, INT, PTR)(1, c.byref(frame))
    gl("BindFramebuffer", None, UINT, UINT)(GL_FRAMEBUFFER, frame)
    gl("Disable", None, UINT)(0x0BD0)  # DITHER
    tex = (UINT * 2)()
    gl("GenTextures", None, INT, PTR)(2, tex)
    bind = gl("BindTexture", None, UINT, UINT)
    upload = gl("TexImage2D", None, UINT, INT, INT, INT, INT, INT, UINT, UINT, PTR)
    for index, side in enumerate((len(src), 128)):
        bind(GL_TEXTURE_2D, tex[index])
        upload(GL_TEXTURE_2D, 0, 0x8058, side, side, 0, GL_RGBA, GL_UNSIGNED_BYTE, src.ctypes.data if not index else None)
        for name in (0x2800, 0x2801):
            gl("TexParameteri", None, UINT, UINT, INT)(GL_TEXTURE_2D, name, 0x2601)
    gl("FramebufferTexture2D", None, UINT, UINT, UINT, UINT, INT)(GL_FRAMEBUFFER, 0x8CE0, GL_TEXTURE_2D, tex[1], 0)
    bind(GL_TEXTURE_2D, tex[0])
    if gl("CheckFramebufferStatus", UINT, UINT)(GL_FRAMEBUFFER) != 0x8CD5:
        raise RuntimeError("FBO")
    for side in (128, 16, 8):
        gl("Viewport", None, INT, INT, INT, INT)(0, 0, side, side)
        for filt in (0, 4, 5):
            gl("Uniform1i", None, INT, INT)(mode, filt)
            gl("DrawArrays", None, UINT, INT, INT)(4, 0, 3)
            dest = np.empty((side, side, 4), dtype=np.uint8)
            gl("ReadPixels", None, INT, INT, INT, INT, UINT, UINT, PTR)(0, 0, side, side, GL_RGBA, GL_UNSIGNED_BYTE, dest.ctypes.data)
            err = gl("GetError", UINT)()
            if err:
                raise RuntimeError(hex(err))
            yield (side, filt), dest


def reference(src, side, filt):
    pos = (np.arange(side) + 0.5) * len(src) / side - 0.5
    i = np.floor(pos).astype(int)
    f = pos - i
    if side > len(src) and filt == 4:
        weights = {-1: (1 - f)**3 / 6, 0: (4 - 6*f*f + 3*f**3) / 6,
                   1: (1 + 3*f + 3*f*f - 3*f**3) / 6, 2: f**3 / 6}
    else:
        if side > len(src) and filt == 5:
            f = f*f*(3 - 2*f)
        weights = {0: 1 - f, 1: f}
    result = np.zeros((side, side, 4))
    for dx, wx in weights.items():
        for dy, wy in weights.items():
            pixels = src[(i[:, None] + dy) % len(src), (i + dx) % len(src)]
            result += pixels * (wy[:, None] * wx)[..., None]
    return np.rint(result).astype(int)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sdl", type=Path, default=ROOT / "native/build-pc/SDL2.dll")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    source = np.random.default_rng(13).integers(0, 256, (16, 16, 4), dtype=np.uint8)
    with offscreen(args.sdl) as gl:
        driver = gl("GetString", STR, UINT)
        info = dict(device=driver(0x1F01).decode(), version=driver(0x1F02).decode())
        captures = dict(render(gl, source))
    results = []
    for (side, filt), image in captures.items():
        error = np.abs(image - reference(source, side, filt))
        changed = np.any(image != captures[side, 0], axis=-1)
        # The GPU may quantize within each bilinear pair before the outer mix.
        ok = error.max() <= 2 and bool(changed.any()) == (side > len(source) and filt != 0)
        results.append(dict(side=side, mode=filt, max_error=int(error.max()), mean_error=round(float(error.mean()), 5),
                            changed_pixels=int(changed.sum()), ok=bool(ok)))
    report = dict(**info, cases=results, ok=all(row["ok"] for row in results))
    (args.out / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="ascii")
    print(json.dumps(report))
    if not report["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
