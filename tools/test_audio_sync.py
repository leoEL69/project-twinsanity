"""QA de áudio no executável NTSC-U. Grava o mixer e o retorno SDL em arquivos locais.

Windows + NumPy. --suite effects compara três partidas. --suite paced mede a
entrega em 60/120 FPS com o relógio ativo. --suite movies inclui os dois logos e
a abertura. --suite speech segue um padlog até uma fala do tutorial. --suite
boss solta o controle ao entrar na primeira arena para assistir à cena inteira.
--suite story segue os comandos da campanha até a luta. --suite water entra no mar.
--suite resume assiste ou pula a abertura e volta a jogar após o aviso de salvamento.
Nenhum modo usa os alto-falantes, o microfone ou o cartão do jogador.
"""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import wave

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "tools"))
from campaign_audio import FRAME, numbers, signal, stats
from campaign_start import PADS, sha256

RATE = 48000
JUMP, SPIN = 2710, 2860
SETS = {"effects": ("idle", "jump", "both"), "paced": ("60", "120"),
        "movies": ("movies",), "speech": ("speech",), "boss": ("boss",), "route": ("route",),
        "story": ("story",), "water": ("water",), "scenes": ("story", "boss", "water"),
        "skip": ("skip",), "films": ("movies", "skip"), "resume": ("movies_resume", "skip_resume")}
SETS["release"] = SETS["effects"] + SETS["paced"] + SETS["movies"] + SETS["speech"]
# Primeiro ciclo Playing no roteiro com a abertura completa e com Options.
FIRST_PLAY = {"movies": 5958, "skip": 4043}


def controls(tag, pad, until):
    resume = tag in SETS["resume"]
    if resume:
        tag = tag.removesuffix("_resume")
    lines = ["# twinsanityevolved padlog v1"]
    if tag in ("speech", "route", "boss", "story"):
        stop = until or {"story": 23000, "boss": 21230}.get(tag, 7100)
        path = pad or ROOT / "analysis/campaign-start/new-game.padlog"
    else:
        stop = {"movies": 6100, "skip": 4400, "water": 4100}.get(tag, 3040)
        path = PADS / "hub_entry_ntsc.padlog"
    for line in path.read_text(encoding="ascii").splitlines():
        fields = line.partition("#")[0].split()
        if not fields:
            continue
        b = int(fields[0])
        if tag == "boss" and b >= 18380:
            lines.append("18380 0000 128 128 128 128")
            break
        if tag in ("movies", "skip") and b > 1:
            if b >= 2627:
                break
            b += 1240  # dois logotipos completos com --disc-speed console
        if b > stop:
            break
        lines.append(" ".join([str(b), *fields[1:]]))
    if tag in ("jump", "both", "60", "120"):
        lines += [f"{JUMP} 4000 128 128 128 128", f"{JUMP+13} 0000 128 128 128 128"]
    if tag in ("both", "60", "120"):
        lines += [f"{SPIN} 8000 128 128 128 128", f"{SPIN+8} 0000 128 128 128 128"]
    if tag == "water":
        lines += ["2678 0000 128 255 128 128", "3380 0000 128 128 128 128"]
    if tag == "skip":
        lines += ["3990 0008 128 128 128 128", "4060 0000 128 128 128 128"]
    if resume:
        # Confirma o aviso e pula na praia com os mesmos atrasos de hub_entry_ntsc.
        first = FIRST_PLAY[tag]
        for offset, button in ((151, "4000"), (154, "0000"), (234, "4000"), (247, "0000")):
            lines.append(f"{first+offset} {button} 128 128 128 128")
        stop = first + 357
    return "\n".join(lines) + "\n", stop


def play(tag, args):
    dest = args.out / tag
    for sub in ("mc", "mods"):
        (dest / sub).mkdir(parents=True)
    script, stop = controls(tag, args.pad, args.stop)
    (dest / "test.padlog").write_text(script, encoding="ascii")
    env = {k: v for k, v in os.environ.items() if not k.startswith("TE_")}
    env.update(TE_GFX_HEADLESS="1", SDL_AUDIODRIVER="dummy", TE_AUDIO_PCM="mix.f32",
               TE_AUDIO_TAP="sdl.f32", TE_AUDIO_LOG_EVERY="10", TE_AUDIO_CENSUS_EVERY="60",
               TE_CUTSCENE_STARTS="1", TE_AUDIO_REJECTIONS="1", TE_AUDIO_EVENTS="1",
               TE_STREAM_TRACE="1", TE_CAPTION_TRACE="1", TE_SKIP_TRACE="1", TE_GFX_RESET_TRACE="1")
    paced = tag in SETS["paced"]
    if paced:
        # O modo sem janela desliga o apresentador assíncrono por padrão.
        # Solicitar 120 sem restaurá-lo só exercitaria a cadência de 60 Hz.
        env.update(TE_GFX_RENDER_THREAD="1", TE_GFX_INTERP="1")
    fps = int(tag) if paced else 60
    exe = args.exe.resolve()
    exe_sha256 = sha256(exe)
    cmd = [str(exe)] + (["--iso", str(args.iso.resolve())] if args.iso else [])
    if not paced:
        cmd += ["--deterministic"]
    if tag not in SETS["films"] + SETS["resume"]:
        cmd += ["--skip-movies"]
    hd = tag == "movies" and getattr(args, "hd_movies", False)
    if hd:
        # Mimic an older player profile with no video.* overrides, using
        # an isolated card. Exercise the portable EXE's own HD defaults.
        (dest/"test.ini").write_text("game.camera_precision = off\n", encoding="ascii")
        env.update(TE_GFX_QA_HD="1", TE_MOVIE_TRACE="1", TE_HARNESS_SAVE="1",
                   TE_HARNESS_KEYS="270,705,1880,2900,3840,3938,3939,4200,4290,4291,4630,4631,4700,5280")
        (dest/"harness").mkdir()
        cmd += ["--harness-out", "harness"]
    cmd += ["--config", "test.ini" if hd else "none", "--mc-dir", "mc", "--mods-dir", "mods",
            "--no-kbm", "--no-sdl-input", "--text-language", args.text, "--speech-language", "english",
            "--disc-speed", "console", "--frame-rate", str(fps), "--trace-state", "--trace-player", "1",
            "--play-pad", "test.padlog", "--stop-at", str(stop)]
    startup = subprocess.STARTUPINFO()
    startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startup.wShowWindow = subprocess.SW_HIDE
    print(f"{tag}: até {stop}, áudio SDL dummy", flush=True)
    with (dest / "stdout.log").open("wb") as stdout, (dest / "stderr.log").open("wb") as stderr:
        result = subprocess.run(cmd, cwd=dest, env=env, stdout=stdout, stderr=stderr,
                                startupinfo=startup, creationflags=subprocess.CREATE_NO_WINDOW,
                                timeout=max(180, stop / 10))
    if sha256(exe) != exe_sha256:
        raise RuntimeError(f"O executável mudou durante a captura de {tag}")
    meta = dict(tag=tag, text=args.text, hd_movies=hd, fps=fps, stop=stop, paced=paced, returncode=result.returncode,
                exe_sha256=exe_sha256, embedded=args.iso is None, pad_sha256=sha256(dest / "test.padlog"))
    (dest / "meta.json").write_text(json.dumps(meta, indent=2), encoding="utf8")


def write_wav(path, data):
    with wave.open(str(path), "wb") as f:
        f.setparams((2, 2, RATE, 0, "NONE", ""))
        for i in range(0, len(data), RATE):
            frames = np.clip(data[i:i+RATE] * 32768.0, -32768, 32767)
            f.writeframes(frames.round().astype("<i2").tobytes())


def align(mix, device, event):
    """Procura blocos idênticos no callback. Mede posição em amostras, sem estimar a latência do hardware."""
    mixed, pulled = event["mixed"], event["pulled"]
    probe = device[pulled:pulled+RATE//2].tobytes()
    matches = []
    for skip in (0, 256, 512, 960, 1600):
        source = mix[mixed+skip:mixed+skip+192]
        if len(source) != 192 or np.abs(source).max() < 1.e-5:
            continue
        needle = source.tobytes()
        where = probe.find(needle)
        if where >= 0 and where % 8 == 0 and probe.find(needle, where+1) < 0:
            matches.append(dict(skip=skip, lead=where // 8 - skip))
    return dict(matches=matches, lead_ms=round(matches[0]["lead"] / 48, 3) if matches else None)


def events(log):
    rows = []
    for kind, line in re.findall(r"\[audio\.(effect|stream|pause)\] ([^\r\n]+)", log):
        item = dict(kind=kind)
        for key, value in re.findall(r"(\w+)=(-?\w+)", line):
            item[key] = int(value) if value.lstrip("-").isdigit() else value
        item["boundary"] = item["mixed"] // FRAME + 1
        rows.append(item)
    return rows


def captions(log):
    # Armazena apenas a chave e o tempo. Textos iguais em mais de uma cena
    # ficam como múltiplas possibilidades, sem escolher uma arbitrariamente.
    header = ROOT / "native/platform/nativeee/host/subtitles_pt.h"
    definitions = re.findall(r"constexpr Cue k(\w+)\[\] = \{(.*?)\};", header.read_text(encoding="utf8"), re.S)
    by_text = {}
    for key, cues in definitions:
        for begin, end, text in re.findall(r'\{(\d+),\s*(\d+),\s*"([^"]+)"\}', cues):
            by_text.setdefault(text, []).append((key, int(begin), int(end)))
    records = []
    last = 0
    for line in log.splitlines():
        if line.startswith("[probe] @"):
            last = int(line.split()[1][1:])
        elif match := re.match(r"\[caption\] (\d+) ms (.+)", line):
            ms, text = int(match[1]), match[2]
            if text == "off":
                records.append(dict(probe=last, ms=ms, keys=["off"]))
                continue
            options = [(key, ms-begin) for key, begin, end in by_text.get(text, ()) if begin <= ms < end]
            records.append(dict(probe=last, ms=ms, keys=[k for k,d in options],
                                from_start_ms=min((d for k,d in options), default=None)))
    return records


def speech_lines(rows):
    streams = {}
    for row in rows:
        if row["kind"] != "stream":
            continue
        streams.setdefault(row["generation"], {})[row["action"]] = row
    lines = []
    for group in streams.values():
        start = group.get("start")
        if not start or start["header"] != 48 or not start["rate"]:
            continue
        end = group.get("end") or group.get("stop") or group.get("fail")
        info = dict(offset=start["offset"], rate=start["rate"], pitch=start["pitch"], first=start["boundary"],
                    samples=start["source_length"], pitch_ok=start["pitch"] == start["rate"] * 4096 // RATE)
        if end:
            nominal = start["source_length"] * 4096 / start["pitch"]
            elapsed = end["mixed"] - start["mixed"]
            info.update(last=end["boundary"], reason=end["action"], elapsed_ms=round(elapsed/48, 3),
                        nominal_ms=round(nominal/48, 3), final_sample=end["source_sample"],
                        early_by_ms=round(max(0, nominal-elapsed)/48, 3))
        lines.append(info)
    return lines


def game_events(log, effects):
    at = {}
    duplicates = []
    for row in effects:
        key = tuple(row[k] for k in ("sound", "group", "left", "right", "pitch", "loops"))
        during = at.setdefault(row["boundary"], [])
        if key in during:
            duplicates.append(row)
        during.append(key)
    deaths, crates, dead = [], [], False
    for line in log.splitlines():
        if line.startswith("[probe] @") and " dead " in line:
            now = " dead 1 " in line
            if now and not dead:
                b = int(line.split()[1][1:])
                deaths.append(dict(boundary=b, sounds_next=[k[0] for k in at.get(b+1, ())]))
            dead = now
        if m := re.match(r"\[cs\.starts\] b (\d+): \S+ (\w*CRATE) r0 runs \d+ <- (?!-)", line):
            b = int(m[1])
            crates.append(dict(boundary=b, crate=m[2], sound_group=[k[:2] for k in at.get(b, ())]))
    return dict(deaths=deaths, crates=crates, duplicates=duplicates)


def movie_pcm(iso, mix, skipped=False):
    # Abertura NTSC-U com a sequência de comandos deste teste. O início e a
    # duração são fixados como regressão. A comparação usa os dois canais.
    from test_audio_movie import Disc, reference
    disc = Disc(iso)
    out = {}
    try:
        # Com Options a reprodução de H01_A termina logo após o ciclo 4036.
        intro = 262400 if skipped else 1793600
        for name, first, length in (("VIVENDI", 530, 324800), ("TTIDENT", 949, 576000), ("H01_A", 3709, intro)):
            pcm = reference(disc.disc_file(f"FMV/{name}.PSS"))
            i = (first-1)*FRAME
            actual = mix[i:i+length]
            out[name] = dict(first=first, frames=length, identical=bool(np.array_equal(actual*32768, pcm[:length])))
    finally:
        disc.close()
    return out


def inspect(dest, iso=None, case=None):
    meta = json.loads((dest / "meta.json").read_text())
    tag = case or meta["tag"]
    if tag != meta["tag"]:
        script, stop = controls(tag, None, None)
        if meta["tag"] != "route" or stop != meta["stop"] or (dest/"test.padlog").read_text() != script:
            raise ValueError("O teste de rota não corresponde à sequência solicitada")
    resume = tag in SETS["resume"]
    if resume:
        tag = tag.removesuffix("_resume")
    log = (dest / "stderr.log").read_text(encoding="utf8", errors="replace")
    rows = events(log)
    cues = captions(log)
    effects = [r for r in rows if r["kind"] == "effect"]
    gameplay = game_events(log, effects)
    pcm = {}
    lines = speech_lines(rows)
    mix, device = (signal(dest / x) for x in ("mix.f32", "sdl.f32"))
    for kind, data in (("mix", mix), ("sdl", device)):
        write_wav(dest / (kind + ".wav"), data)
    info = {k: v for line in log.splitlines() if line.startswith("[twinsanityevolved] audio: ")
            and ("device=" in line or "producer=" in line) for k, v in numbers(line).items()}
    shown = re.search(r"\[twinsanityevolved\] present=(\w+):([\d.]+):(\d+)", log)
    checks = dict(clean_exit=meta["returncode"] == 0 and "--stop-at: exit 0" in log,
                  format="device open (48000 Hz, 2 ch," in log and info.get("device") == 1,
                  clock=info.get("hz") == 60 and len(mix) == meta["stop"] * FRAME,
                  mixer=np.isfinite(mix).all().item() and bool(np.abs(mix).max() > 1.e-5),
                  output=np.isfinite(device).all().item() and bool(np.abs(device).max() > 1.e-5),
                  healthy=all(info.get(k) == 0 for k in ("dropped", "underruns", "overruns")),
                  music=bool(re.search(r"music plays=\d+ .+ errors=0 ", log)),
                  effects=bool(effects) and all(r["result"] == 0 for r in effects))
    if meta["paced"]:
        checks["presenter"] = bool(shown and shown.group(1) == tag and (tag == "60" or int(shown.group(3)) > 0))
    actions = {}
    if tag in ("jump", "both", "60", "120"):
        for name, at in (("jump", JUMP), ("spin", SPIN)):
            if name == "spin" and tag == "jump":
                continue
            if name == "jump":
                checks["airborne"] = any(at <= int(b) < at+30 for b in re.findall(r"\[probe\] @(\d+) .*? standing 0 ", log))
            else:
                checks["spin_graph"] = any(at <= int(b) < at+30 for b in re.findall(r"\[cs\.starts\] b (\d+): .*?act_CRASH r0 runs 37 ", log))
            upcoming = [r for r in effects if at <= r["boundary"] < at+30 and not r["result"]]
            checks[name] = bool(upcoming)
            if upcoming:
                ev = upcoming[0]
                actions[name] = dict(input=at, sounds=[r["sound"] for r in upcoming], first=ev,
                                     ticks_to_command=ev["boundary"] - at)
                if meta["paced"]:
                    actions[name].update(align(mix, device, ev))
                    checks[name + "_in_callback"] = bool(actions[name]["matches"])
    if tag in SETS["films"]:
        m = re.search(r"pcm frames=(\d+) silence=(\d+)", log)
        expected = 1163200 if tag == "skip" else 2694400
        checks["movie_audio"] = bool(m and tuple(map(int, m.groups())) == (expected, 0))
        checks["return_to_play"] = f"game state @ boundary {FIRST_PLAY[tag]}: Playing (12) <- StartingPlay" in log
        if iso:
            pcm = movie_pcm(iso, mix, tag == "skip")
            checks["pcm_from_disc"] = all(r["identical"] for r in pcm.values())
    if tag == "movies":
        m = re.search(r"pictures decoded=(\d+) .*?fields=(\d+)", log)
        checks["movies"] = bool(m and tuple(map(int, m.groups())) == (1685, 3370))
    if tag == "skip":
        checks["movie_closed"] = "opens=3 failed=0 skipped=0 closes=3 unknown=0" in log
        checks["played_after_skip"] = not np.any(mix[4036*FRAME:4042*FRAME]) and checks["return_to_play"]
        checks["music_returns"] = any(r.get("action") == "start" and r["boundary"] > 3990 and
                                       r["offset"] == 19136512 for r in rows)
        if meta["text"] == "portuguese":
            checks["stop_caption"] = (len(cues) == 2 and "H01_A" in cues[0]["keys"] and
                                      cues[1]["keys"] == ["off"] and 3990 < cues[1]["probe"] < 4116)
    if resume:
        first = FIRST_PLAY[tag]
        # O aviso de salvamento também pausa o jogo quando não há pulo de cena.
        # Só a volta ao estado Playing após o aviso confirma o retorno ao controle.
        states = [(int(b)-first, state) for b, state in re.findall(
            r"game state @ boundary (\d+): (\w+) \(\d+\) <- \w+ \(\d+\), next NoState", log) if int(b) >= first]
        checks["notice"] = states == [(0, "Playing"), (2, "Paused"), (154, "Waiting"), (171, "Playing")]
        holds = [(r["boundary"]-first, r["held"]) for r in rows if r["kind"] == "pause" and r["boundary"] >= first]
        checks["release_audio"] = holds == [(1, 0), (2, 1), (172, 0)]
        starts = [(r["boundary"]-first, r["offset"]) for r in rows if r.get("action") == "start" and r["boundary"] >= first]
        checks["beach_music"] = starts == [(1, 19136512), (204, 153747456)]
        tail = mix[(first+171)*FRAME:(first+233)*FRAME]
        checks["before_jump"] = len(tail) == 62*FRAME and bool(np.abs(tail).max() > 1.e-5)
        checks["jump_after_resume"] = [r["sound"] for r in effects if r["boundary"] == first+236] == [137, 104]
        checks["airborne"] = any(first+234 <= int(b) < first+264
                                 for b in re.findall(r"\[probe\] @(\d+) .*? standing 0 ", log))
    if tag == "water":
        checks["deaths"] = len(gameplay["deaths"]) == 2 and all(200 in d["sounds_next"] for d in gameplay["deaths"])
        checks["restarts"] = (log.count(": Restarting (") == 2 and
                              log.count(": Playing (12) <- StartingPlay (11), next NoState") == 3)
    if tag in ("story", "boss"):
        boss = [r for r in lines if r["offset"] == 0x944800]
        checks["arena"] = len(boss) == 1 and boss[0]["first"] == 18380
        checks["crates"] = all(any(c["crate"] == kind and c["sound_group"] for c in gameplay["crates"])
                               for kind in ("CHECKPOINTCRATE", "TNTCRATE", "NITROCRATE", "DETONATOR_CRATE"))
        checks["no_duplicates"] = not gameplay["duplicates"]
        checks["spoken"] = all(line.get("early_by_ms") == 0 for line in lines if line["offset"] != 0x944800)
        if tag == "boss":
            checks["full_scene"] = bool(boss and boss[0].get("reason") == "end" and boss[0]["early_by_ms"] == 0)
            if meta["text"] == "portuguese":
                cues52 = [r for r in cues if "A52" in r["keys"]]
                checks["long_lines"] = len(cues52) == 11 and all(r["from_start_ms"] <= 17 for r in cues52)
        else:
            checks["skip"] = bool(boss and boss[0].get("reason") == "stop" and boss[0]["last"] < 18571)
            short = [e for e in effects if 886 <= e["sound"] <= 891]
            checks["short_sounds"] = [r["sound"] for r in short] == list(range(886,892))
            if meta["text"] == "portuguese":
                checks["short_captions"] = all(any(c["probe"] == r["boundary"]-1 and f"Fx{r['sound']}" in c["keys"]
                                                   and c["ms"] == 0 for c in cues) for r in short)
    if tag == "speech":
        checks["watched"] = "[te.cutscene] watched," in log and " <- Watching (13)" in log
        checks["speech"] = bool(lines) and all(line["pitch_ok"] for line in lines)
        checks["complete_line"] = any(line.get("early_by_ms", 1000) <= 17 for line in lines)
    if meta["text"] == "portuguese" and tag in ("movies", "speech"):
        key, wanted = ("H01_A", 6) if tag == "movies" else ("A60", 2)
        tracked = [r for r in cues if key in r["keys"]]
        checks["captions"] = len(tracked) == wanted and all(r["from_start_ms"] <= 34 for r in tracked)
        checks["captions_end"] = bool(cues) and cues[-1]["keys"] == ["off"]
    if meta["text"] == "english":
        checks["captions_disabled"] = not cues
    if meta.get("hd_movies"):
        checks["hd_profile"] = "at 4x = 2048x1792" in log and "aspect 16:9" in log
        checks["hd_upload"] = "[movie] restored 512x288 -> 2048x1152" in log
    (dest / "events.json").write_text(json.dumps(rows, indent=2), encoding="utf8")
    return dict(meta=meta, counters=info, present=shown.group(0) if shown else None, gameplay=gameplay, pcm_from_disc=pcm,
                reset_builds=[int(n) for n in re.findall(r"\[te.gfx\] reset: finished (\d+) deferred builds", log)],
                mix=stats(mix), sdl=stats(device), actions=actions, speech=lines, captions=cues, checks=checks,
                rejected=[r for r in effects if r["result"]], pauses=[r for r in rows if r["kind"] == "pause"],
                states=re.findall(r"game state @ boundary (\d+): (\w+)", log))


def compare(root, ref, action, at):
    x, y = [signal(root / name / "mix.f32") for name in (ref, action)]
    pos = (at - 1) * FRAME
    delta = y[pos:pos+RATE//2] - x[pos:pos+RATE//2]
    onset = np.flatnonzero(np.any(delta != 0, axis=1))
    first = int(onset[0]) if len(onset) else None
    return dict(prefix_equal=bool(np.array_equal(x[:pos], y[:pos])), first_sample=first,
                boundary=at + first // FRAME if first is not None else None,
                delta_ms=round(first / 48, 3) if first is not None else None, delta=stats(delta))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--exe", type=Path, default=ROOT / "PC/Crash Twinsanity.exe")
    p.add_argument("--iso", type=Path, help="Opcional para executável com mídia embutida")
    p.add_argument("--suite", choices=SETS, default="effects")
    p.add_argument("--hd-movies", action="store_true", help="Verifica a restauração HD no teste movies")
    p.add_argument("--text", choices=("english", "portuguese"), default="english")
    p.add_argument("--pad", type=Path, help="Comandos da campanha para speech ou route")
    p.add_argument("--stop", type=int)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--inspect", action="store_true", help="Recalcula o relatório sem abrir o jogo")
    args = p.parse_args()
    if not args.inspect:
        if args.out.exists() or not args.exe.is_file() or (args.iso and not args.iso.is_file()):
            p.error("Escolha uma saída nova e confira o executável e a ISO")
        if args.suite == "route" and (not args.pad or not args.stop):
            p.error("route requer --pad e --stop")
        args.out.mkdir(parents=True)
        for tag in SETS[args.suite]:
            play(tag, args)
    runs = {}
    for tag in SETS[args.suite]:
        dest = args.out / tag
        if args.inspect and tag in ("story", "water") and not dest.exists():
            dest = args.out / "route"
        runs[tag] = inspect(dest, args.iso, tag)
    comparisons = {}
    errors = [f"{t}.{k}" for t, r in runs.items() for k, ok in r["checks"].items() if not ok]
    if "both" in runs:
        comparisons["jump"] = compare(args.out, "idle", "jump", JUMP)
        comparisons["spin"] = compare(args.out, "jump", "both", SPIN)
        for name, r in comparisons.items():
            if not r["prefix_equal"] or r["first_sample"] is None or r["delta"]["rms"] < 1.e-5:
                errors.append(f"delta.{name}")
    if "120" in runs:
        for name in ("jump", "spin"):
            arms = [runs[tag]["actions"].get(name) for tag in SETS["paced"]]
            if all(arms) and any(arms[0]["first"][k] != arms[1]["first"][k] for k in ("boundary", "sound")):
                errors.append(f"timing.{name}")
    report = dict(runs=runs, changes=comparisons, errors=errors)
    (args.out / "report.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    print(json.dumps(dict(errors=errors, inputs=comparisons), indent=2))
    raise SystemExit(int(bool(errors)))


if __name__ == "__main__":
    main()
