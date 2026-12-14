"""Teste de integração nativo NTSC-U. Requer Python 3.10+, Pillow e Windows.

python tools/test_native.py --exe native/build-pc/baseline.exe --out analysis/native-baseline
python tools/test_native.py --exe "PC/Crash Twinsanity.exe" --out analysis/native-rust --compare analysis/native-baseline
"""

import argparse
import csv
import hashlib
import json
import math
import os
import re
import subprocess
import shutil
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "native" / "fixtures"
ISO = Path(os.environ.get("TWINSANITY_ISO", ROOT / "original" / "Crash Twinsanity (USA).iso"))
STOP = 2900
STATES = [
    (1280, 7, "Title"), (1293, 8, "MainMenu"), (2397, 10, "NewGame"),
    (2431, 14, "Movie"), (2474, 11, "StartingPlay"), (2476, 12, "Playing"),
    (2478, 15, "Paused"), (2630, 17, "Waiting"), (2647, 12, "Playing"),
]
PROBE = re.compile(
    r"^\[probe\] @(\d+) pos \(([^)]+)\) vel \(([^)]+)\).*? dead (\d+) "
    r".*? gstate (\d+) chunk (.*?) clock (\d+) frame_time (\d+) lives (\d+)$"
)
# As variáveis são passadas pelo ambiente, sem interpolar os caminhos no programa.
LAUNCH = r"""
$ErrorActionPreference = 'Stop'
$cmd = '--iso "' + $env:QA_ISO + '" --deterministic --config none --no-audio --skip-movies --no-sdl-input --no-kbm --trace-state --trace-player 1 --mc-dir mc --mods-dir mods --play-pad walk.padlog --stop-at ' + $env:QA_STOP + ' --harness-out harness'
$p = Start-Process -FilePath $env:QA_EXE -WindowStyle Hidden -WorkingDirectory $env:QA_OUT -RedirectStandardError "$env:QA_OUT\stderr.log" -RedirectStandardOutput "$env:QA_OUT\stdout.log" -ArgumentList $cmd -PassThru
if (-not $p.WaitForExit(180000)) {
    $p.Kill()
    throw 'Tempo limite de 180 s atingido'
}
$p.WaitForExit()
exit $p.ExitCode
"""


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as src:
        while block := src.read(1 << 20):
            digest.update(block)
    return digest.hexdigest()


def replay(exe, iso, out, config=None):
    require(exe.is_file(), f"Executável ausente: {exe}")
    require(iso.is_file(), f"ISO ausente: {iso}")
    out.mkdir(parents=True, exist_ok=True)
    require(not any(out.iterdir()), f"Use uma pasta nova ou vazia para a execução: {out}")
    for name in ("mc", "mods", "harness", "frames"):
        (out / name).mkdir()
    # Pressões da entrada NTSC-U + 180 ciclos de analógico para a frente.
    entry = (FIXTURES / "padlogs/hub_entry_ntsc.padlog").read_text(encoding="ascii")
    pad = entry.split("# end at boundary")[0]
    pad += "2678 0000 128 1 128 128  # forward\n2858 0000 128 128 128 128  # neutral\n"
    (out / "walk.padlog").write_text(pad, encoding="ascii")
    env = {k: v for k, v in os.environ.items() if not k.startswith("TE_")}
    env.update(QA_ISO=str(iso), QA_EXE=str(exe), QA_OUT=str(out), QA_STOP=str(STOP),
               TE_GFX_HEADLESS="1", TE_GFX_DUMP_DIR="frames", TE_GFX_DUMP_EVERY="100")
    launch = LAUNCH
    if config:
        shutil.copyfile(config,out / "settings.ini")
        launch=launch.replace("--config none","--config settings.ini")
    subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", launch],
                   env=env, check=True, creationflags=subprocess.CREATE_NO_WINDOW)


def verify_walk(out):
    samples = {}
    with (out / "player.csv").open("w", encoding="ascii", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow("boundary x y z vx vy vz dead state chunk clock frame_time lives".split())
        for line in (out / "stderr.log").read_text(encoding="utf8", errors="replace").splitlines():
            if not (m := PROBE.match(line)):
                continue
            k, xyz, vel, dead, state, chunk, clock, period, lives = m.groups()
            k = int(k)
            if k < 2647:
                continue
            require(state == "12" and chunk == r"levels\earth\hub\beach" and dead == "0",
                    f"Personagem fora da praia ou morto no ciclo {k}")
            writer.writerow([k, *xyz.split(), *vel.split(), dead, state, chunk, clock, period, lives])
            samples[k] = tuple(map(float, xyz.split()))
    require(list(samples) == list(range(2647, STOP + 1)), "Trajetória da praia incompleta")
    require(samples[2647] == samples[2678], "Movimento inesperado antes do comando")
    distance = math.dist(samples[2678], samples[STOP])
    require(distance > 25 and samples[2888] == samples[STOP], "Falha na caminhada ou parada")

    # O juiz de referência usa os ciclos PAL. A entrada NTSC-U ocorre 18 ciclos depois.
    spec = json.loads((FIXTURES / "judges/hub_walk_forward_oracle.json").read_text())
    with (ROOT / "native" / spec["oracle_trace"]).open() as trace:
        rows = csv.DictReader((s for s in trace if not s.startswith("#")), delimiter="\t")
        oracle = {int(r["frame"]): tuple(float(r[a]) for a in "xyz") for r in rows}
    start, end = spec["window"]
    errors = [math.dist(samples[k + 18], oracle[k + spec["offset"]]) for k in range(start, end + 1)]
    require(len(errors) >= spec["min_compared"] and max(errors) <= spec["max_position_delta"],
            f"Divergência de posição no trecho reto: {max(errors)}")
    return dict(start=samples[2678], end=samples[STOP], displacement=distance,
                oracle_samples=len(errors), max_position_error=max(errors))


def verify(out):
    harness = out / "harness"
    meta = dict(line.split("=", 1) for line in (harness / "run.meta").read_text().splitlines() if "=" in line)
    require(meta["elf"] == "SLUS_209.09" and meta["exit_status"] == "0"
            and meta["finalized"] == "1" and int(meta["boundaries"]) == STOP,
            "Disco incorreto ou execução nativa incompleta")
    states = [(int(k), int(code), name) for k, code, name
              in csv.reader((harness / "state.trace").read_text().splitlines())]
    require(states[-len(STATES):] == STATES, f"Transições inesperadas: {states}")
    hashes = (harness / "frames.fhash").read_text().splitlines()
    require(len(hashes) == int(meta["presents"]) == 2712, "Número de quadros inesperado")
    require(hashes[-1].startswith(f"{STOP},"), "Sem captura final")
    shots = {}
    for name, frame in [("menu", 1200), ("beach", 2500), ("walk", 2600), ("stop", 2700)]:
        ppm = out / "frames" / f"frame_{frame:06}.ppm"
        # Codifica a captura RGB original em PNG, sem alterar os pixels.
        with Image.open(ppm) as picture:
            require(picture.size == (512, 448) and picture.entropy() > 4, f"Captura inválida: {ppm}")
            picture.save(out / f"{name}.png")
        shots[name] = dict(present=frame, boundary=int(hashes[frame-1].split(",")[0]), sha256_ppm=sha256(ppm))
    traces = {name: sha256(out / name) for name in
              ("walk.padlog", "player.csv", "harness/state.trace", "harness/frames.fhash")}
    return dict(build=meta["build_id"], states=states, frames=len(hashes), screenshots=shots, traces=traces)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", required=True, type=Path)
    parser.add_argument("--iso", default=ISO, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--compare", type=Path, help="Pasta da execução de referência")
    parser.add_argument("--config", type=Path, help="Testar uma cópia das configurações de jogo")
    args = parser.parse_args()
    out = args.out.resolve()
    exe = args.exe.resolve()
    digest = sha256(exe)
    replay(exe, args.iso.resolve(), out, args.config)
    result = dict(exe=str(exe), exe_sha256=digest, walk=verify_walk(out), **verify(out))
    (out / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf8")
    print(f"{result['frames']} quadros, {len(result['states'])} transições, praia: {result['walk']}")
    if args.compare:
        reference = json.loads((args.compare / "result.json").read_text(encoding="utf8"))
        for name, digest in result["traces"].items():
            if digest != reference["traces"][name]:
                ours = (out / name).read_text().splitlines()
                theirs = (args.compare / name).read_text().splitlines()
                first = next((i for i, (a, b) in enumerate(zip(ours, theirs), 1) if a != b), None)
                raise ValueError(f"Divergência: {name}, linha {first or 'final ou quebra de linha'}")
        require(sha256(out / "harness/audio.ahash")==sha256(args.compare / "harness/audio.ahash"),
                "Diferença na sequência de hashes do áudio")
        require(reference["screenshots"] == result["screenshots"], "Capturas de tela divergentes")
        print("Entrada, estados, trajetória, hashes por quadro e capturas idênticos à referência.")


if __name__ == "__main__":
    main()
