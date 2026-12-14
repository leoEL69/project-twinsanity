"""Trajeto contínuo NTSC-U, via NEW GAME, usando somente entradas de controle."""
import argparse
import hashlib
import json
import os
import re
import subprocess
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXE = Path(os.environ["TE_QA_EXE"]).resolve() if os.environ.get("TE_QA_EXE") else ROOT / "PC/Crash Twinsanity.exe"
PADS = ROOT / "native/fixtures/padlogs"
ISO = Path(os.environ.get("TWINSANITY_ISO", ROOT / "original" / "Crash Twinsanity (USA).iso"))
OUT = ROOT / "analysis/campaign-start"
LAUNCH = r"""
$ErrorActionPreference = 'Stop'
$image = if ($env:QA_ISO) { '--iso "' + $env:QA_ISO + '" ' } else { '' }
$cmd = $image + '--deterministic --config none --no-audio --skip-movies --no-sdl-input --no-kbm --trace-state --trace-player 1 --mc-dir mc --mods-dir mods ' + $env:QA_INPUT + ' --stop-at ' + $env:QA_STOP + ' ' + $env:QA_EXTRA
$p = Start-Process -FilePath $env:QA_EXE -WindowStyle Hidden -WorkingDirectory $env:QA_OUT -ArgumentList $cmd -RedirectStandardError "$env:QA_OUT\stderr.log" -RedirectStandardOutput "$env:QA_OUT\stdout.log" -PassThru
if (-not $p.WaitForExit(3600000)) {
    $p.Kill()
    throw 'Limite de 3600 s'
}
$p.WaitForExit()
exit $p.ExitCode
"""


def controls():
    pad = {}
    for log in ["jungle_bungle_walk", "mecha_arena"]:
        for line in (PADS / (log + ".padlog")).read_text().splitlines():
            if line and line[0].isdigit():
                k, cmd = line.split(" ", 1)
                pad[int(k) + (18 if int(k) > 1 else 0)] = cmd
    return pad


def run(out, pad, stop, saves=(), state=None, capture=0, extra="", iso=ISO, exe=EXE, plan=None, card=None, text_language=None):
    out = out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    for name in ["mc", "mods", "frames"]:
        (out / name).mkdir()
    header = "# twinsanityevolved padlog v1\n# language-bank=0\n"
    if text_language:
        if text_language not in ("portuguese", "english"):
            raise ValueError("Unsupported test language")
        header = f"# twinsanityevolved padlog v1\n# text-language={text_language}\n# speech-language=english\n"
        extra += f" --text-language {text_language} --speech-language english"
    (out / "campaign.padlog").write_text(header + "".join(f"{k} {pad[k]}\n" for k in sorted(pad)
                                                            if k <= stop), encoding="ascii")
    env = {k: v for k, v in os.environ.items() if not k.startswith("TE_")}
    env['QA_INPUT']='--play-pad campaign.padlog'
    if plan:
        (out / 'route.plan').write_text(plan, encoding='ascii')
        env['QA_INPUT']='--autopilot route.plan --record-pad driven.padlog --disc-speed console'
    if state and card is not None:
        raise ValueError("Selecione cartão ou estado")
    if state and (state.parent / 'mc-SLUS-20909').is_dir():
        card = state.parent / 'mc-SLUS-20909'
    if card is not None:
        shutil.copytree(card, out / 'mc-SLUS-20909')
    if state:
        extra += f' --load-state "{state.resolve()}"'
    for k in saves:
        extra += f" --save-state at{k}.ps2st@{k}"
    if capture:
        env.update(TE_GFX_DUMP_DIR="frames", TE_GFX_DUMP_EVERY=str(capture))
    else:
        env.update(TE_GFX_NO_DRAW="1")
    env.update(QA_ISO=str(iso) if iso is not None else "", QA_EXE=str(exe), QA_OUT=str(out), QA_STOP=str(stop),
               QA_EXTRA=extra, TE_GFX_HEADLESS="1", TE_CUTSCENE_STARTS="1")
    result = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", LAUNCH],
                            env=env, creationflags=subprocess.CREATE_NO_WINDOW)
    (out / "exit.txt").write_text(str(result.returncode))
    return result.returncode


def read_pad(file):
    pad = {}
    prior = 0
    for line in file.read_text(encoding="ascii").splitlines():
        if not line or line.startswith("#"):
            continue
        k, sample = line.split(" ", 1)
        k = int(k)
        fields = sample.split("#", 1)[0].split()
        if (k <= prior or len(fields) != 5
                or not 0 <= int(fields[0], 16) <= 65535
                or not all(0 <= int(i) <= 255 for i in fields[1:])):
            raise ValueError(f"Entrada de controle inválida em {k}")
        pad[k] = sample
        prior = k
    if not pad or min(pad) != 1:
        raise ValueError("A gravação deve começar no ciclo 1")
    return pad


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while data := stream.read(1 << 20):
            digest.update(data)
    return digest.hexdigest()


def inspect_run(out, stop):
    """Compara o traço inteiro do jogador, dividido em intervalos para localizar desvios."""
    stderr = (out / "stderr.log").read_text(encoding="utf-8", errors="replace")
    files = out / "campaign.padlog"
    states, chunks, lives, deaths, digests = [], [], [], [], {}
    last, samples = None, 0
    first_frame, previous_frame, discontinuities = None, None, 0
    digest = hashlib.sha256()
    for line in stderr.splitlines():
        if m := re.match(r"\[twinsanityevolved\] game state @ boundary (\d+): (\w+)", line):
            if not states or m[2] != states[-1][1]:
                states.append([int(m[1]), m[2]])
        if m := re.match(r"\[probe\] @(\d+) chunk 0x[0-9A-Fa-f]+ '([^']+)'", line):
            if not chunks or m[2] != chunks[-1][1]:
                chunks.append([int(m[1]), m[2]])
        if not line.startswith("[probe] @") or " pos (" not in line:
            continue
        m = re.match(r"\[probe\] @(\d+) pos .*? dead (\d+) .*? lives (-?\d+)", line)
        if not m:
            continue
        frame = int(m[1])
        if first_frame is None:
            first_frame = frame
        elif frame != previous_frame + 1:
            discontinuities += 1
        previous_frame = frame
        if m[2] != "0" and not deaths:
            deaths.append(frame)
        if not lives or lives[-1][1] != int(m[3]):
            lives.append([frame, int(m[3])])
        digest.update((line + "\n").encode())
        samples += 1
        last = line
        if frame % 1000 == 0 or frame == stop:
            digests[str(frame)] = digest.hexdigest()
            digest = hashlib.sha256()
    restarts = [int(k) for k in re.findall(r"game state @ boundary (\d+): Restarting ", stderr)]
    failures = [[int(k), int(g)] for k, g in re.findall(
        r"\[cs\.starts\] b (\d+): [^\n]+ runs (1185|1621) ", stderr)]
    checks = {
        "no_restarts": not restarts,
        "no_docamok_failures": not failures,
        "exit_ok": (out / "exit.txt").read_text().strip() == "0" and "--stop-at: exit 0" in stderr,
        "ntsc_u": "region: NTSC-U SLUS-20909" in stderr,
        "clock_ok": f"clock: {stop} boundaries, {stop} fields, 0 parks, 0 late, 0 timeouts (deterministic 60 Hz)" in stderr,
        "traps_zero": "site; 0 traps)" in stderr,
        "mods_zero": "[twinsanityevolved] mods=0:0:0" in stderr,
        "no_test_actions": "[te.test] b " not in stderr,
        "survived": not deaths and all(a[1] <= b[1] for a, b in zip(lives, lives[1:])),
        "finished": str(stop) in digests,
    }
    return dict(boundaries=stop, samples=samples, checks=checks, pad_sha256=sha256(files),
                probe_range=[first_frame, previous_frame], discontinuities=discontinuities,
                states=states, chunks=chunks, lives=lives, first_death=deaths[0] if deaths else None,
                restarts=restarts, failure_graphs=failures,
                last=last, player_blocks_sha256=digests)


def verify_card(source, out, iso=ISO, exe=EXE, capture=0, text_language=None):
    """Testa a gravação no cartão e a leitura a frio de uma cópia em outro processo."""
    save, load = out / "cardsave", out / "cardload"
    card = Path("mc-SLUS-20909")
    save_stop, load_stop = 117830, 3700
    source = source.resolve()
    before = source.parent / card
    if not before.is_dir() or not source.is_file():
        raise FileNotFoundError("O estado do cais de Iceberg Lab e seu cartão de teste devem estar juntos")
    out.mkdir(parents=True, exist_ok=False)
    rc = run(save, read_pad(OUT / "save.padlog"), save_stop,
             state=source, capture=capture, iso=iso, exe=exe, text_language=text_language)
    if rc:
        raise RuntimeError(f"Erro ao salvar no cartão de teste ({rc})")
    rc = run(load, read_pad(OUT / "load.padlog"), load_stop,
             card=save / card, capture=capture, iso=iso, exe=exe, text_language=text_language)
    if rc:
        raise RuntimeError(f"Erro ao ler o cartão de teste ({rc})")

    def first_bank(root):
        bank, = root.rglob("Bank0.bin")
        return sha256(bank)

    saved, loaded = inspect_run(save, save_stop), inspect_run(load, load_stop)
    sha = [first_bank(root) for root in (before, save / card, load / card)]
    # The complete campaign moves the stick on the very tick of the snapshot.
    # Its queued movement runs once before the neutral save-menu pad takes over.
    # The older, stationary fixture and the snapshot at 115799 do not have it.
    pad = source.parent / "campaign.padlog"
    moving = (source.stem == "at115800" and pad.is_file()
              and read_pad(pad).get(115800, "").partition("#")[0].split() == ["0000", "52", "1", "128", "128"])
    paused_pos = "80.896 -99.155 17.824" if moving else "81.009 -99.155 17.727"
    checks = {
        "save_ok": all(saved["checks"].values()),
        "load_ok": all(loaded["checks"].values()),
        "slot_changed": sha[0] != sha[1],
        "slot_preserved": sha[1] == sha[2],
        "paused_in_ice": (r"gstate 15 chunk levels\ice\hub\labext" in saved["last"]
                          and f"pos ({paused_pos})" in saved["last"] and saved["last"].endswith("lives 15")),
        "no_state_on_load": "savestate: loaded " not in
                            (load / "stderr.log").read_text(encoding="utf-8", errors="replace"),
        "ice_checkpoint": ([2618, r"levels\ice\hub\labext"] in loaded["chunks"]
                           and [3070, "Playing"] in loaded["states"]
                           and r"gstate 12 chunk levels\ice\hub\labext" in loaded["last"]
                           and "pos (75.627 -98.720 24.894)" in loaded["last"]
                           and loaded["last"].endswith("lives 15")),
    }
    if text_language:
        for stage in (save, load):
            with (stage / "stderr.log").open("rb") as stream:
                log = stream.read(100000).decode("utf8", errors="replace")
            checks[stage.name + "_language"] = (f"-> text {text_language} by name:" in log
                                                and "; speech english by name:" in log)
    report = dict(ok=all(checks.values()), checks=checks, source=str(source),
                  embedded=iso is None, text_language=text_language, moving_at_snapshot=moving,
                  exe_sha256=sha256(exe), bank0_sha256=sha, save=saved, load=loaded)
    path = out / "save-reload.json"
    path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(path)
    print(loaded["last"])
    print("OK" if report["ok"] else "Falha em " + ", ".join(k for k in checks if not checks[k]))
    return int(not report["ok"])


def main():
    from datetime import datetime
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, default=EXE)
    disc = parser.add_mutually_exclusive_group()
    disc.add_argument("--iso", type=Path, default=ISO)
    disc.add_argument("--embedded", action="store_true", help="Usar o disco embutido no pacote")
    parser.add_argument("--text-language", choices=("portuguese", "english"))
    parser.add_argument("--out", type=Path, default=OUT / datetime.now().strftime("replay-%Y%m%d-%H%M%S-%f"))
    parser.add_argument("--stop-at", type=int, help="Encerrar antecipadamente, após o título")
    parser.add_argument("--save-state", type=int, action="append", default=[], help="Salvar um estado no ciclo indicado")
    parser.add_argument("--capture-every", type=int, default=0, help="Gerar quadros PPM a cada N apresentações")
    parser.add_argument("--verify-card", type=Path, metavar="ESTADO", help="Testar SAVE GAME e LOAD GAME com o estado do ciclo 115799 ou 115800")
    args = parser.parse_args()
    iso = None if args.embedded else args.iso.resolve()
    if args.verify_card:
        if args.save_state or args.stop_at or args.out.exists() or args.capture_every < 0:
            parser.error("Use --verify-card com uma pasta nova, sem --stop-at ou --save-state e com captura não negativa")
        return verify_card(args.verify_card, args.out.resolve(), iso, args.exe.resolve(),
                           args.capture_every, args.text_language)
    ref = json.loads((OUT / "route.json").read_text(encoding="utf-8"))
    route = OUT / "route.padlog"
    stop = args.stop_at if args.stop_at is not None else ref["boundaries"]
    if not 1280 <= stop <= ref["boundaries"]:
        parser.error(f"--stop-at precisa estar entre 1280 e {ref['boundaries']}")
    if any(k < 1 or k > stop for k in args.save_state):
        parser.error("Ciclo do estado fora do intervalo")
    if args.capture_every < 0:
        parser.error("Intervalo de captura negativo")
    for path in (route, args.exe, iso):
        if path is not None and not path.is_file():
            parser.error(f"Arquivo ausente em {path}")
    if args.out.exists():
        parser.error(f"Escolha uma pasta nova. {args.out} já existe")
    if sha256(route) != ref["pad_sha256"]:
        parser.error("A gravação difere da referência")
    args.out = args.out.resolve()
    run(args.out, read_pad(route), stop, sorted(set(args.save_state)),
        capture=args.capture_every, iso=iso, exe=args.exe.resolve(), text_language=args.text_language)
    report = inspect_run(args.out, stop)
    report["exe_sha256"] = sha256(args.exe)
    report["reference_executable"] = report["exe_sha256"] == ref["exe_sha256"]
    checks = report["checks"]
    for key in ("states", "chunks", "lives"):
        checks[key] = report[key] == [x for x in ref[key] if x[0] <= stop]
    checks["saves"] = all((args.out / f"at{k}.ps2st").is_file() for k in args.save_state)
    blocks = {k: v for k, v in ref["player_blocks_sha256"].items() if int(k) <= stop}
    report["divergent_blocks_ending_at"] = [
        int(k) for k, v in blocks.items() if report["player_blocks_sha256"].get(k) != v
    ]
    checks["trajectory"] = not report["divergent_blocks_ending_at"]
    if stop == ref["boundaries"]:
        checks["samples"] = ref["samples"] == report["samples"]
        checks["last"] = ref["last"] == report["last"]
    report["compared_until"] = max(map(int, blocks), default=0)
    report["ok"] = all(checks.values())
    destination = args.out / "report.json"
    destination.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(destination)
    print(report["last"])
    failed = [key for key in checks if not checks[key]]
    print("OK" if report["ok"] else "Falha em " + ", ".join(failed))
    return int(not report["ok"])


if __name__ == "__main__":
    raise SystemExit(main())

