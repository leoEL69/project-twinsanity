"""Benchmark the opening beach route with a hidden OpenGL window and a live clock."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import csv
import json
import os
from pathlib import Path
import re
import shutil
import statistics
import subprocess
from tempfile import TemporaryDirectory
from threading import Event
from time import perf_counter

from campaign_start import ROOT, sha256
from test_remaster_stages import require


@contextmanager
def encode(video, out, startup, preset="veryfast"):
    """Optional simultaneous encode of a supplied clip. Never accesses the desktop."""
    if not video:
        yield
        return
    from imageio_ffmpeg import get_ffmpeg_exe
    cmd = [get_ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-progress", "encoder.log",
           "-stream_loop", "-1", "-re", "-threads", "2", "-i", str(video.resolve(strict=True)),
           "-an", "-c:v", "libx264", "-threads", "4", "-preset", preset, "-f", "null", "-"]
    with (out / "encoder.err").open("wb") as errors:
        proc = subprocess.Popen(cmd, cwd=out, stdin=subprocess.PIPE, startupinfo=startup,
                                creationflags=subprocess.CREATE_NO_WINDOW, stdout=subprocess.DEVNULL, stderr=errors)
        try:
            yield
        finally:
            try:
                proc.communicate(b"q", timeout=8)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
    require(proc.returncode == 0, "Falha no codificador")


@contextmanager
def capture_game(out, startup, env, height, codec="libx264", scratch=None):
    """Read the hidden game's own PPMs and encode them locally. No desktop or network access.

    The renderer synchronously reads GL pixels and writes a PPM after the swap. Its
    measured work therefore includes this export, unlike the separate-video run.
    """
    from imageio_ffmpeg import get_ffmpeg_exe
    active, width = height * 4 // 3, height * 16 // 9
    scale = f"scale={active}:{height},pad={width}:{height}:{(width-active)//2}:0"
    cmd = [get_ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-progress", "encoder.log",
           "-f", "image2pipe", "-framerate", "60", "-vcodec", "ppm", "-threads", "1", "-i", "pipe:0",
           "-an", "-filter_threads", "1", "-vf", scale]
    result = dict(source="game_ppm", codec=codec, output=f"{width}x{height}", rate=60, frames=0)
    if codec == "libx264":
        cmd += ["-pix_fmt", "yuv420p", "-c:v", codec, "-threads", "4", "-preset", "veryfast", "-tune", "zerolatency"]
        result.update(preset="veryfast", threads=4)
    else:
        # Only encoding is offloaded. Readback, RGB conversion and scaling
        # remain on the same CPU set as in the reference capture.
        cmd += ["-pix_fmt", "nv12", "-c:v", codec, "-b:v", "6M", "-maxrate", "6M", "-bufsize", "12M"]
        result.update(bitrate=6000000, pixel_format="nv12")
    cmd += ["-f", "null", "-"]
    done = Event()

    def feed(folder, pipe):
        # The renderer closes each file before opening the next. Keep one file
        # behind until the game exits to avoid reading a partially written PPM.
        first = None
        while True:
            finished = done.is_set()
            files = sorted(folder.glob("frame_*.ppm"))
            if not files and finished:
                break
            if not finished and len(files) < 2:
                done.wait(0.003)
                continue
            result["max_queued"] = max(len(files), result.get("max_queued", 0))
            for path in (files if finished else files[:-1]):
                picture = int(path.stem.split("_")[1])
                if first is None:
                    first = perf_counter()
                    result["first"] = picture
                require(picture == result["first"] + result["frames"], "Lacuna na captura")
                frame = path.read_bytes()
                header = re.match(rb"P6\n(\d+) (\d+)\n255\n", frame)
                require(header, "Cabeçalho PPM inválido")
                w, h = map(int, header.groups())
                require(len(frame) == header.end() + w*h*3, "PPM incompleto")
                result["input"] = f"{w}x{h}"
                pipe.write(frame)
                path.unlink()
                result["frames"] += 1
                result["last"] = picture
        require(first is not None, "Nenhuma imagem capturada")
        result["feed_seconds"] = perf_counter() - first

    # A dedicated temporary directory lets us measure the same capture
    # with the files on a different drive. No existing files are touched.
    with TemporaryDirectory(dir=scratch or out) as tmp, (out / "encoder.err").open("wb") as errors:
        folder = Path(tmp)
        result["scratch_drive"] = folder.resolve().drive
        env.update(TE_GFX_DUMP_DIR=str(folder.resolve()) if scratch else folder.name,
                   TE_GFX_DUMP_EVERY="1", TE_GFX_RENDER_THREAD="1",
                   TE_GFX_HEADLESS="1", TE_GFX_DUMP_TRACE="1")
        with subprocess.Popen(cmd, cwd=out, stdin=subprocess.PIPE, startupinfo=startup,
                              creationflags=subprocess.CREATE_NO_WINDOW, stdout=subprocess.DEVNULL, stderr=errors) as proc:
            with ThreadPoolExecutor(max_workers=1) as pool:
                pending = pool.submit(feed, folder, proc.stdin)
                try:
                    yield result
                finally:
                    done.set()
                    try:
                        pending.result(timeout=15)
                        proc.stdin.close()
                        proc.wait(timeout=15)
                    finally:
                        if proc.poll() is None:
                            proc.kill()
            require(proc.returncode == 0, "Falha na codificação da captura")
    progress = (out / "encoder.log").read_text()
    frames = re.findall(r"^frame=(\d+)", progress, re.M)
    require(frames and int(frames[-1]) == result["frames"], "O codificador perdeu quadros")


def run(args):
    out = args.out
    # Pin the harness *before* launching any processes. Both the game and
    # the encoder inherit this CPU set, including during native worker creation.
    if args.cpus:
        import psutil
        proc = psutil.Process()
        require(set(args.cpus) <= set(proc.cpu_affinity()), "Processador indisponível")
        proc.cpu_affinity(args.cpus)
        require(sorted(set(args.cpus)) == proc.cpu_affinity(), "Falha na afinidade")
    out.mkdir(parents=True)
    for d in ("mods", "mc"):
        (out / d).mkdir()
    shutil.copytree(args.save.parent / "mc-SLUS-20909", out / "mc-SLUS-20909")
    cfg = """game.text_language = english
game.speech_language = english
video.aspect = 4:3
video.scale = 1
video.texture_scale = 1x
video.texture_filter = title
video.vsync = off
video.interp = on
video.frame_rate = 60
display.fps_counter = on
"""
    if args.light:
        # Same CLI override as the Modo leve 60 FPS shortcut. Never load a
        # player's config in place or let the test write to the live file.
        cfg = (ROOT / "PC/userdata/leve.ini").read_text(encoding="utf-8-sig")
    (out / "test.ini").write_text(cfg, encoding="utf-8")
    shutil.copyfile(args.padlog, out / "route.padlog")
    cmd = [str(args.exe.resolve()), "--config", "test.ini", "--mc-dir", "mc", "--mods-dir", "mods",
           "--load-state", str(args.save.resolve()), "--play-pad", "route.padlog", "--trace-player", "10",
           "--no-kbm", "--no-sdl-input", "--skip-movies", "--disc-speed", "console",
           "--stop-at", str(args.stop), "--frame-rate", str(args.rate)]
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("TE_")}
    env.update(TE_GFX_HEADLESS="1", TE_GFX_RENDER_THREAD="1", TE_FRAME_TIMES="frames.csv",
               SDL_AUDIODRIVER="dummy", TE_TICK_LOG_MS="0", TE_TICK_LOG_CAP="0", TE_VERTEX_TRACE="1")
    for option in args.env:
        k, v = option.split("=", 1)
        require(k.startswith("TE_"), "Variável de teste inválida")
        env[k] = v
    startup = subprocess.STARTUPINFO()
    startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startup.wShowWindow = subprocess.SW_HIDE
    encoder = capture_game(out, startup, env, args.capture_height, args.capture_encoder, args.capture_temp) if args.capture else encode(args.encode, out, startup, args.encode_preset)
    flags = subprocess.CREATE_NO_WINDOW
    if args.above_normal:
        flags |= subprocess.ABOVE_NORMAL_PRIORITY_CLASS
    with encoder as capture, (out / "game.log").open("wb") as log:
        subprocess.run(cmd, cwd=out, env=env, startupinfo=startup, creationflags=flags,
                       stdout=log, stderr=subprocess.STDOUT, check=True, timeout=240)
    text = (out / "game.log").read_text(encoding="latin1")
    require(f"--stop-at {args.stop} reached" in text, "Reprodução incompleta")
    with (out / "frames.csv").open() as file:
        samples = list(csv.DictReader(file))
    if capture:
        require(len(samples) == capture["frames"] and int(samples[0]["picture"]) == capture["first"] and
                int(samples[-1]["picture"]) == capture["last"], "A captura não cobriu todas as apresentações")
    all_frames = samples
    samples = samples[args.rate * 2:-10]
    require(len(samples) > 120, "Amostra de quadros insuficiente")
    intervals = [(int(b["finish_ns"]) - int(a["finish_ns"]))/1e6 for a,b in zip(samples,samples[1:])]
    work = [(int(f["finish_ns"])-int(f["begin_ns"])-int(f["sleep_ns"])-int(f["swap_ns"]))/1e6 for f in samples]
    swap = [int(f["swap_ns"])/1e6 for f in samples]
    sleep = [int(f["sleep_ns"])/1e6 for f in samples]
    ticks = [float(v) for v in re.findall(r"tick: boundary \d+ took ([\d.]+) ms", text)][120:-10]

    def stats(xs):
        q = statistics.quantiles(xs, n=100)
        return dict(mean=statistics.mean(xs), p95=q[94], p99=q[98], peak=max(xs))
    data = dict(exe_sha256=sha256(args.exe), pad_sha256=sha256(out/"route.padlog"),
                config_sha256=sha256(out/"test.ini"), env=args.env, rate=args.rate, stop=args.stop,
                frames=len(samples), fps=1000/statistics.mean(intervals), work_ms=stats(work),
                swap_ms=stats(swap), sleep_ms=stats(sleep),
                interval_ms=stats(intervals), tick_ms=stats(ticks) if ticks else None,
                over_25_ms=sum(v>25 for v in intervals),
                end=[s for s in text.splitlines() if s.startswith("[probe]")][-1:])
    clock = re.search(r"clock: (\d+) boundaries, (\d+) fields, (\d+) parks, (\d+) late, (\d+) timeouts", text)
    if clock:
        data["clock"] = dict(zip(("boundaries", "fields", "parks", "late", "timeouts"), map(int, clock.groups())))
        data["clock"]["extra_fields"] = int(clock[2]) - int(clock[1])
    cold = re.search(r"initial black swap: ([\d.]+) ms", text)
    if cold:
        data["initial_black_swap_ms"] = float(cold[1])
    if args.light:
        data["light"] = True
        require("display: aspect 16:9" in text and "scale 1x, texture filter bilinear" in text and
                "frame rate 60" in text, "Perfil leve diferente do esperado")
    if args.cpus:
        data["cpus"] = args.cpus
    data["above_normal"] = args.above_normal
    data["pictures"] = dict(first=int(samples[0]["picture"]), last=int(samples[-1]["picture"]),
                            consecutive=all(int(b["picture"]) == int(a["picture"])+1 for a,b in zip(samples, samples[1:])))
    if args.rate == 60:
        # finish_ns includes any synchronous readback and PPM export. Time
        # the actual swap separately so export jitter is not a dropped frame.
        age = [(int(row["finish_ns"]) - int(row["slot_ns"]))/1e6 for row in samples]
        data["finish_age_ms"] = stats(age)
        data["finish_past_next_tick"] = sum(a > 1000/60 for a in age)
        if "swap_begin_ns" in samples[0]:
            sequence = [int(row["swap_begin_ns"]) for row in all_frames]
            gaps = [(b-a)/1e6 for a,b in zip(sequence, sequence[1:])]
            data["all_swaps"] = dict(first_ms=gaps[0], first_swap_ms=int(all_frames[0]["swap_ns"])/1e6,
                                     first_draw_ms=(sequence[0] - int(all_frames[0]["begin_ns"]))/1e6,
                                     p99_ms=stats(gaps)["p99"], peak_ms=max(gaps),
                                     over_25_ms=sum(x > 25 for x in gaps),
                                     over_33_ms=sum(x > 100/3 for x in gaps),
                                     fps=1000/statistics.mean(gaps))
            stamps = [int(row["swap_begin_ns"]) for row in samples]
            require(all(s > 0 for s in stamps), "Faltam carimbos de apresentação")
            gaps = [(b-a)/1e6 for a,b in zip(stamps, stamps[1:])]
            data["swap_interval_ms"] = stats(gaps)
            data["swap_over_25_ms"] = sum(x > 25 for x in gaps)
            data["swap_age_ms"] = stats([(s - int(row["slot_ns"]))/1e6 for s, row in zip(stamps, samples)])
            data["swap_fps"] = 1000/statistics.mean(gaps)
            data["swap_over_20_ms"] = sum(x > 20 for x in gaps)
            data["swap_over_33_ms"] = sum(x > 100/3 for x in gaps)
            data["swap_jitter_ms"] = stats([abs(x-1000/60) for x in gaps])
            data["swap_min_second_fps"] = min(60e9 / (b-a) for a,b in zip(stamps, stamps[60:]))
    if capture:
        data["encoder"] = capture
    if args.encode:
        progress = (out / "encoder.log").read_text()
        data["encoder"] = dict(file=args.encode.name, codec="libx264", preset=args.encode_preset, threads=4,
                               frames=int(re.findall(r"^frame=(\d+)", progress, re.M)[-1]))
        # The encoder starts before the game. Check coverage over the complete
        # replay, including the warm-up and tail excluded from timing metrics.
        require(data["encoder"]["frames"] > len(all_frames)*0.80*60/args.rate, "Codificação incompleta")
    (out / "report.json").write_text(json.dumps(data, indent=2))
    print(data)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--exe", required=True, type=Path)
    p.add_argument("--save", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--stop", type=int, default=8500)
    p.add_argument("--padlog", type=Path, default=ROOT/"analysis/campaign-start/new-game.padlog")
    p.add_argument("--above-normal", action="store_true", help="A/B de prioridade apenas para o processo de teste.")
    p.add_argument("--rate", type=int, choices=(60, 120, 180), default=60)
    p.add_argument("--light", action="store_true", help="Copia o perfil leve em 16:9 e fixa 60 FPS.")
    p.add_argument("--env", action="append", default=[])
    p.add_argument("--cpus", type=int, nargs="+", help="CPUs lógicas compartilhadas pelo jogo, medidor e codificador.")
    encoding = p.add_mutually_exclusive_group()
    encoding.add_argument("--encode", type=Path, help="Transcodifica um vídeo local em paralelo, sem salvar a saída.")
    encoding.add_argument("--capture", action="store_true",
                          help="Codifica a imagem da janela oculta a 60 FPS e descarta a saída.")
    p.add_argument("--encode-preset", choices=("veryfast", "superfast", "ultrafast"), default="veryfast",
                   help="Preset do x264 para --encode. Não afeta a captura direta do jogo.")
    p.add_argument("--capture-temp", type=Path, help="Pasta existente para a fila temporária de imagens de --capture.")
    p.add_argument("--capture-encoder", choices=("libx264", "h264_amf", "h264_nvenc", "h264_qsv"), default="libx264",
                   help="Codificador H.264 usado com --capture. Requer suporte local ao modo indicado.")
    p.add_argument("--capture-height", type=int, choices=(720, 1080), default=720,
                   help="Altura do vídeo codificado com --capture, em pixels.")
    args = p.parse_args()
    if args.light and (args.rate != 60 or args.capture):
        p.error("--light usa 60 FPS em 16:9. Para carga externa use --encode.")
    if not args.encode and args.encode_preset != "veryfast":
        p.error("--encode-preset requer --encode")
    if args.capture_temp and (not args.capture or not args.capture_temp.is_dir()):
        p.error("--capture-temp requer --capture e uma pasta existente")
    if not args.capture and args.capture_encoder != "libx264":
        p.error("--capture-encoder requer --capture")
    if args.capture and args.rate != 60:
        p.error("--capture requer --rate 60")
    run(args)
