"""Reproduzir High Seas Hi-Jinks até o começo da luta no dirigível.

O estado inicial e os comandos até desembarcar no laboratório vêm do ensaio
highseas-to-lab em ice_replays.py. Depois da visita ao Psicotrão, o trecho
final se sobrepõe à reprodução lab-to-boiler. O cartão sintético do capítulo
13 usado naquela reprodução não participa deste percurso.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import time

import campaign_drive as cd
from campaign_loss import loss_report
from ice_replays import ROUTES

OUT = cd.ROOT / "analysis/campaign-final"
DRIVE = cd.ROOT / "analysis/campaign-drive"
SOURCE = DRIVE / "ice-proof/highseas-to-lab"
ENTRY = DRIVE / "entries/ice_highseas_gpa01/3200.ps2st"
CASE = "brio-airship"
PAD = OUT / "routes" / (CASE + ".padlog")
STOP = 54500
BRIDGE = [
    (41282, 5495, "act_CRASH"),
    (46256, 6347, "act_CRASH"),
    (46262, 6351, "act_PSYCHETRON_COCO"),
    (48906, 6497, "act_CORTEX_FOLLOW_MANAGER"),
    (53308, 6765, "act_CRASH"),
    (53885, 5259, "act_HUB2_TO_HUB3_CUTSCENE_DIRECTOR"),
    (54247, 1833, "act_TIMER_RELAY8"),
    (54411, 4169, "CORTEXLASER"),
    (54470, 4169, "CORTEXLASER"),
]


def digest(path):
    digest = hashlib.sha256()
    with path.open("rb") as src:
        while block := src.read(1 << 20):
            digest.update(block)
    return digest.hexdigest()


def require(ok, message):
    if not ok:
        raise ValueError("High Seas / " + message)


def verify(folder):
    root = folder / CASE
    metadata = json.loads((root / "result.json").read_text())
    command = metadata["cmd"]
    log = (root / "err.log").read_text(encoding="utf8", errors="replace")
    require(metadata["complete"] and metadata["rc"] == 0 and metadata["end"][0] == STOP
            and metadata["end"][2] == "airship" and f"--stop-at {STOP} reached" in log,
            "fim da reprodução")
    require(command.count("--load-state") == 1
            and Path(command[command.index("--load-state") + 1]).resolve() == ENTRY.resolve()
            and command.count("--play-pad") == 1 and "--autopilot" not in command
            and "[te.test]" not in log, "origem e controle")
    require(digest(root / "route.padlog") == digest(PAD), "gravação de controle diferente")
    prefix = {t: v for t, v in cd.readpad(PAD).items() if t <= 40500}
    require(prefix == {t: v for t, v in cd.readpad(SOURCE / "route.padlog").items() if t <= 40500},
            "controles dos chefes até o desembarque")
    deaths = loss_report(log)
    require(deaths["no_loss"] and not metadata["dead"], "morte ou reinício")
    _, _, rooms, battles = ROUTES["highseas-to-lab"]
    expected = rooms + ["ptcorr", "psycho", "ptcorr", "labext", "airship"]
    passages = [[t, area] for t, _, area, _ in metadata["events"]]
    require([area for _, area in passages] == expected, "ordem dos setores")
    starts = {(int(t), int(g), obj.split("|")[-1])
              for t, g, obj in re.findall(
                  r"^\[cs\.starts\] b (\d+): [^\n]*? runs (\d+) <- (\S+)", log, re.M)}
    for item in battles + BRIDGE:
        require(item in starts, f"evento ausente {item}")
    story = []
    platforms = {}
    for row in re.findall(r"^\[cs\.state\] (\{.*\})$", log, re.M):
        state = json.loads(row)
        t = state["b"]
        chapter = (state["play"] >> 21) & 31
        if not story or story[-1][1] != chapter:
            story.append([t, chapter])
        if 44900 <= t <= 45200 or 51280 <= t <= 51480:
            for chunk in state["chunks"]:
                if not chunk["c"].endswith("labext"):
                    continue
                for actor in chunk["i"]:
                    if "act_PLATFORM_CORTEX_LAB" in actor["n"] and 64 < actor["p"][0] < 65:
                        side = "before" if t < 46256 else "after"
                        platforms[side] = dict(frame=t, position=actor["p"], flags=actor["f"],
                                               behavior=actor["r"][0])
    require(any(k == 12 and t < 46256 for t, k in story) and
            any(k == 13 and 46256 < t < 49315 for t, k in story), "avanço na visita ao Psicotrão")
    require(set(platforms) == {"before", "after"} and
            platforms["before"]["flags"] == 0x4208 and platforms["after"]["flags"] == 0x4618
            and platforms["before"]["behavior"][0][:2] == [6739, 8]
            and platforms["after"]["behavior"][0][:2] == [6739, 9],
            "estado da primeira plataforma antes e depois da visita")
    return dict(scope="Do início de High Seas até os dois primeiros acertos no dirigível. "
                      "A chegada à Academia tem uma reprodução separada em ice_replays.py.",
                source=ENTRY.relative_to(cd.ROOT).as_posix(), state_sha256=digest(ENTRY),
                exe_sha256=metadata["exe_sha256"], pad_sha256=digest(PAD),
                transitions=passages, events=battles + BRIDGE, story=story,
                airship_platform=platforms, survival=deaths, end=metadata["end"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", default=time.strftime("brio-flight-%Y%m%d-%H%M%S"))
    parser.add_argument("--report-only", action="store_true")
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9_-]+", args.run):
        parser.error("Nome de execução inválido")
    folder = OUT / args.run
    if not args.report_only:
        folder.mkdir(exist_ok=False)
        cd.QA = folder
        cd.drive(CASE, STOP, cd.readpad(PAD), state=ENTRY, cs_interval=60,
                 extra=("--disc-speed", "console"))
    case = verify(folder)
    report = dict(scope="Um estado de entrada de teste e controle gravado, sem filmes PSS.",
                  cases={CASE: case})
    target = folder / "summary.json"
    target.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    print("OK", target)


if __name__ == "__main__":
    main()

