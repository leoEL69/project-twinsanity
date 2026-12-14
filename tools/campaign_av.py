"""Reproduz a campanha com apresentação completa e grava o sinal estéreo do motor.

O modo de referência é apenas para a comparação da arte com o replay antigo.
Por padrão o teste reproduz os filmes. Não usa o cartão do jogador.
"""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import time

from campaign_start import ROOT, EXE, sha256


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, default=EXE)
    parser.add_argument("--iso", type=Path)
    parser.add_argument("--pad", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--keys", type=Path, required=True)
    parser.add_argument("--stop", type=int, required=True)
    parser.add_argument("--save", type=int, nargs="+", default=[])
    parser.add_argument("--reference", action="store_true", help="Apenas para o roteiro histórico com filmes pulados")
    parser.add_argument("--live", action="store_true", help="Janela e áudio do sistema em tempo real")
    parser.add_argument("--base-art", action="store_true")
    parser.add_argument("--profile", choices=("original", "desktop"), default="desktop",
                        help="original reproduz a projeção e o controle usados ao gravar o roteiro")
    args = parser.parse_args()
    folder, game = args.out.resolve(), args.exe.resolve(strict=True)
    keys = sorted(set(map(int, args.keys.read_text(encoding="ascii").strip().split(","))))
    if args.live and args.reference:
        parser.error("O ensaio em tempo real deve incluir os filmes.")
    if args.save and not args.reference:
        parser.error("O estado rápido não conserva o relógio da reprodução com filmes.")
    if not keys or keys[0] < 1 or keys[-1] > args.stop:
        parser.error("Intervalo de captura inválido")
    folder.mkdir(parents=True)
    for name in ("mc", "mods", "harness"):
        (folder / name).mkdir()
    shutil.copyfile(args.pad, folder / "campaign.padlog")
    original = args.profile == "original"
    profile = ("video.aspect = 4:3\ngame.slide_steering = fixed\n"
               "game.camera_invert_x = on\ngame.camera_invert_y = on\ngame.camera_precision = off\n"
               if original else "video.aspect = 16:9\ngame.slide_steering = retail\n")
    (folder / "video.ini").write_text(profile +
        "video.fullscreen = borderless\nvideo.fit_mode = fit\n"
        "video.scale = 2\nvideo.texture_filter = bilinear\nvideo.frame_rate = 60\n"
        "video.vsync = off\nvideo.interp = off\ngame.text_language = portuguese\n"
        "game.speech_language = english\n", encoding="ascii")
    args_game = [str(game), "--config", "video.ini", "--mc-dir", "mc", "--mods-dir", "mods",
                 "--play-pad", "campaign.padlog", "--trace-player", "1", "--trace-state",
                 "--disc-speed", "console", "--text-language", "portuguese", "--speech-language", "english",
                 "--no-kbm", "--no-sdl-input", "--stop-at", str(args.stop), "--harness-out", "harness"]
    if args.iso:
        args_game += ["--iso", str(args.iso.resolve(strict=True))]
    for tick in sorted(set(args.save)):
        if not 0 < tick < args.stop:
            parser.error("Ciclo de salvamento fora do trajeto")
        args_game.extend(("--save-state", f"at{tick}.ps2st@{tick}"))
    if args.reference:
        args_game += ["--skip-movies"]
    env = {k: v for k, v in os.environ.items() if not k.startswith("TE_") and k != "SDL_AUDIODRIVER"}
    settings = dict(TE_HARNESS_KEYS=",".join(map(str, keys)), TE_HARNESS_SAVE="1",
                    TE_CUTSCENE_STATE="240", TE_CUTSCENE_STARTS="1", TE_AUDIO_PCM="mix.f32",
                    TE_GFX_SUMMARY_EVERY="3600", TE_MOVIE_TRACE="1", TE_CAPTION_TRACE="1",
                    TE_TEXTURE_TRACE="1", TE_AUDIO_CENSUS_EVERY="600", TE_AUDIO_REJECTIONS="1")
    if args.base_art:
        settings.update(TE_TEXTURE_2X="0", TE_GFX_JOINT_LIGHT="0")
    args_game += ["--deterministic"]
    if not args.reference:
        settings.update(TE_QA_MOVIE_REPLAY="1")
    if not args.live:
        settings.update(TE_GFX_HEADLESS="1", TE_GFX_QA_HD="1", SDL_AUDIODRIVER="dummy")
    else:
        from bench_live import window
        settings.update(TE_QA_REALTIME="1", TE_AUDIO_TAP="device.f32", TE_AUDIO_LOG_EVERY="600",
                        TE_GFX_RENDER_THREAD="0", SDL_AUDIODRIVER="wasapi")
        env.pop("SDL_VIDEODRIVER", None)
    env.update(settings)
    meta = dict(command=args_game, exe_sha256=sha256(game), settings=settings,
                pad_sha256=sha256(folder / "campaign.padlog"), stop=args.stop, started=time.time(),
                config_sha256=sha256(folder / "video.ini"))
    def write():
        (folder / "meta.json").write_text(json.dumps(meta, indent=2), encoding="utf8")
    write()
    with (folder / "stderr.log").open("wb") as log, (folder / "stdout.log").open("wb") as out:
        proc = subprocess.Popen(args_game, cwd=folder, env=env, stderr=log, stdout=out,
                                creationflags=subprocess.CREATE_NO_WINDOW)
        meta["pid"] = proc.pid
        write()
        print("pid", proc.pid, folder, flush=True)
        if args.live:
            start = time.monotonic()
            with (folder / "windows.jsonl").open("w", encoding="utf8") as observed:
                while proc.poll() is None:
                    row = [round(time.monotonic() - start, 3), window(proc.pid)]
                    print(json.dumps(row), file=observed, flush=True)
                    time.sleep(.5)
            meta["duration"] = time.monotonic() - start
        code = proc.wait()
    meta.update(exit=code, finished=time.time(), same_exe=sha256(game) == meta["exe_sha256"])
    write()
    (folder / "exit.txt").write_text(str(code), encoding="ascii")
    return code or int(not meta["same_exe"])


if __name__ == "__main__":
    raise SystemExit(main())
