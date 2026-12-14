"""Check the two icons of the installed game's own hidden SDL window against PE group 101."""
import argparse
import ctypes as c
from ctypes import wintypes as w
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time

ROOT = Path(__file__).resolve().parents[1]
EXE = ROOT / "PC/Crash Twinsanity.exe"
user = c.WinDLL("user32", use_last_error=True)
kernel = c.WinDLL("kernel32", use_last_error=True)
gdi = c.WinDLL("gdi32", use_last_error=True)
callback = c.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)


class Info(c.Structure):
    _fields_ = [("icon", w.BOOL), ("x", w.DWORD), ("y", w.DWORD),
                ("mask", w.HBITMAP), ("color", w.HBITMAP)]


class Bitmap(c.Structure):
    _fields_ = [("kind", w.LONG), ("width", w.LONG), ("height", w.LONG),
                ("pitch", w.LONG), ("planes", w.WORD), ("bpp", w.WORD), ("bits", w.LPVOID)]


def bind(fn, ret, *args):
    fn.argtypes = args
    fn.restype = ret
    return fn


load = bind(kernel.LoadLibraryExW, w.HMODULE, w.LPCWSTR, w.HANDLE, w.DWORD)
free = bind(kernel.FreeLibrary, w.BOOL, w.HMODULE)
load_icon = bind(user.LoadImageW, w.HANDLE, w.HMODULE, w.LPVOID, w.UINT, c.c_int, c.c_int, w.UINT)
destroy = bind(user.DestroyIcon, w.BOOL, w.HANDLE)
enum = bind(user.EnumWindows, w.BOOL, callback, w.LPARAM)
pid_for = bind(user.GetWindowThreadProcessId, w.DWORD, w.HWND, c.POINTER(w.DWORD))
win_class = bind(user.GetClassNameW, c.c_int, w.HWND, w.LPWSTR, c.c_int)
send = bind(user.SendMessageTimeoutW, c.c_ssize_t, w.HWND, w.UINT, w.WPARAM, w.LPARAM,
            w.UINT, w.UINT, c.POINTER(c.c_size_t))
info_for = bind(user.GetIconInfo, w.BOOL, w.HANDLE, c.POINTER(Info))
describe = bind(gdi.GetObjectW, c.c_int, w.HBITMAP, c.c_int, c.POINTER(Bitmap))
copy_bits = bind(gdi.GetBitmapBits, w.LONG, w.HBITMAP, w.LONG, w.LPVOID)
delete = bind(gdi.DeleteObject, w.BOOL, w.HBITMAP)


def bitmap_digest(handle):
    bm = Bitmap()
    if not describe(handle, c.sizeof(bm), c.byref(bm)):
        raise c.WinError(c.get_last_error())
    n = bm.pitch * bm.height
    data = c.create_string_buffer(n)
    if n <= 0 or copy_bits(handle, n, data) != n:
        raise c.WinError(c.get_last_error())
    return [bm.width, bm.height, bm.bpp, hashlib.sha256(data.raw).hexdigest()]


def signature(handle):
    info = Info()
    if not info_for(handle, c.byref(info)):
        raise c.WinError(c.get_last_error())
    try:
        return dict(color=bitmap_digest(info.color), mask=bitmap_digest(info.mask))
    finally:
        for bmp in (info.color, info.mask):
            if bmp:
                delete(bmp)


def resources():
    module = load(str(EXE), None, 0x22)
    if not module:
        raise c.WinError(c.get_last_error())
    result = {}
    try:
        for size, index in (("small", 49), ("large", 11)):
            width, height = (user.GetSystemMetrics(i) for i in (index, index + 1))
            ico = load_icon(module, 101, 1, width, height, 0)
            if not ico:
                raise c.WinError(c.get_last_error())
            try:
                result[size] = signature(ico)
            finally:
                destroy(ico)
    finally:
        free(module)
    return result


def window_icons(pid):
    found = []

    @callback
    def visit(hwnd, param):
        owner = w.DWORD()
        pid_for(hwnd, c.byref(owner))
        if owner.value == pid:
            name = c.create_unicode_buffer(256)
            win_class(hwnd, name, len(name))
            if name.value == "SDL_app":
                found.append(hwnd)
        return True

    enum(visit, 0)
    for hwnd in found:
        result = {}
        for which, size in enumerate(("small", "large")):
            value = c.c_size_t()
            if send(hwnd, 0x007F, which, 0, 2, 250, c.byref(value)) and value.value:
                result[size] = signature(value.value)
        if len(result) == 2:
            return result
    return {}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    folder = parser.parse_args().out.resolve()
    folder.mkdir(parents=True, exist_ok=False)
    for sub in ("mc", "mods"):
        (folder / sub).mkdir()
    expected = resources()
    env = dict(os.environ, TE_GFX_HEADLESS="1", SDL_AUDIODRIVER="dummy")
    env.pop("TE_GFX_NO_DRAW", None)
    si = subprocess.STARTUPINFO()
    si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    si.wShowWindow = 0
    cmd = [str(EXE), "--config", "none", "--deterministic", "--skip-movies", "--no-kbm",
           "--no-sdl-input", "--no-audio", "--mc-dir", "mc", "--mods-dir", "mods", "--stop-at", "3300"]
    observed = {}
    with (folder / "run.log").open("wb") as log:
        with subprocess.Popen(cmd, cwd=folder, env=env, stdout=log, stderr=subprocess.STDOUT,
                              startupinfo=si, creationflags=subprocess.CREATE_NO_WINDOW) as game:
            while game.poll() is None and observed != expected:
                time.sleep(0.05)
                observed = window_icons(game.pid)
            rc = game.wait()
    with EXE.open("rb") as fh:
        sha256 = hashlib.file_digest(fh, "sha256").hexdigest()
    report = dict(exe=sha256, resource=expected, window=observed, exit=rc,
                  ok=rc == 0 and expected == observed)
    (folder / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    return int(not report["ok"])


if __name__ == "__main__":
    raise SystemExit(main())
