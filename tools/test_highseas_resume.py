"""High Seas na edição americana. Requer o pacote com disco e a gravação local da campanha."""
import argparse
import hashlib
import json
from pathlib import Path
import re

import campaign_start as qa

RC = qa.ROOT / "analysis/rc06"
CARD = "mc-SLUS-20909"
FIRST = 187580
AFTER = 190801
NEUTRAL = "0000 128 128 128 128"
TIMES = {"stall": (189427, 190674), "one-tick": (189352, 190600), "pass": (189432, 190679)}
STOP = {"neutral": 192832, "stall": 192832, "card": 4800, "one-tick": 193500, "pass": 212438}
# Assinatura dos cinco conjuntos de comandos da RC06, sem comentários ou idioma.
CONTROL_SHA256 = "10ef12823e81acd1a27912989832e13c1db39edd598b277311d0b9f758bf54b6"


def controls(keys):
    return {t: cmd.partition("#")[0].strip() for t, cmd in keys.items()}


def pad(path):
    return controls(qa.read_pad(path))


def verify_controls(cases):
    signature = hashlib.sha256()
    for name, keys in sorted(cases.items()):
        signature.update(f"{name}\n".encode("ascii"))
        for tick, values in sorted(controls(keys).items()):
            signature.update(f"{tick} {values}\n".encode("ascii"))
    if signature.hexdigest() != CONTROL_SHA256:
        raise ValueError("As entradas de controle divergem das cinco rotas de referência")


def commands(routes):
    # As três variantes coincidem com os arquivos históricos até b190801.
    # Dali em diante as entradas de prova têm objetivos diferentes.
    base = qa.OUT / "softlock"
    refs = json.loads((base / "comparison.json").read_text())["controls"]
    variants = {}
    for name in TIMES:
        path = base / name / "campaign.padlog"
        if qa.sha256(path) != refs[name]["pad_sha256"]:
            raise ValueError(f"{name} difere da gravação original")
        keys = pad(path)
        held = keys[max(t for t in keys if t <= FIRST)]
        variants[name] = {1: held} | {t: cmd for t, cmd in keys.items() if FIRST < t <= AFTER}

    game = pad(qa.OUT / "new-game.padlog")
    save = {AFTER+t-115799: c for t, c in pad(qa.OUT / "save.padlog").items() if t > 1}
    death = {t: c for t, c in game.items() if AFTER < t < 191700} | {191700: NEUTRAL}
    cases = {
        "neutral": variants["stall"],
        "stall": variants["stall"] | save,
        "card": qa.read_pad(qa.OUT / "load.padlog") | {3200+t: c for t, c in pad(routes / "card.padlog").items()},
        "one-tick": variants["one-tick"] | death | {191990+t: c for t, c in pad(routes / "death.padlog").items()},
        "pass": variants["pass"] | {t: c for t, c in game.items() if AFTER < t <= STOP["pass"]},
    }
    verify_controls(cases)
    return cases


def inspect(folder, exe, state, language, name, keys):
    log = (folder / "stderr.log").read_text(encoding="utf8", errors="replace")
    data = qa.inspect_run(folder, STOP[name])
    if not data["last"]:
        raise ValueError(f"Sem amostras em {folder}")
    first = 1280 if name == "card" else FIRST + 1
    ticks = [int(n) for n in re.findall(r"^\[probe\] @(\d+) pos ", log, re.M)]
    if len(ticks) != data["samples"] or ticks != list(range(first, STOP[name]+1)):
        raise ValueError(f"Sequência incompleta de posições em {folder}")
    states = data["states"]
    path = [[t, area.split("\\")[-1]] for t, area in data["chunks"]]
    checks = data["checks"].copy()
    checks.update(
        inputs=pad(folder / "campaign.padlog") == controls(keys),
        language=f"-> text {language} by name:" in log and "; speech english by name:" in log,
        embedded=f"disc overlay over {exe}: layers region:SLUS-20909" in log,
        controlled="--autopilot" not in log and "[autopilot]" not in log,
        ended=" dead 0 " in data["last"],
    )
    actors = [[int(t), area.split("\\")[-1], actor, int(action)] for t, area, actor, action in re.findall(
        r"\[cs\.starts\] b (\d+): (\S+) \S*act_(CORTEX|CRASH) r0 runs (6261|6263) ", log)]
    if name != "card":
        watch, play = TIMES["stall" if name == "neutral" else name]
        checks.update(
            source=log.count("savestate: loaded ") == 1 and f"savestate: loaded {state} (boundary {FIRST}," in log,
            slide=[area for _, area in path[:3]] == ["l05grind", "l05brawl", "gpa01"],
            scene=[[t, s] for t, s in states if t <= AFTER and s in ("Watching", "Playing")] ==
                  [[FIRST+1, "Playing"], [watch, "Watching"], [play, "Playing"]],
            both_actors=[(who, act) for _, _, who, act in actors] == [("CORTEX", 6261), ("CRASH", 6263)]
                        and all(watch <= t < play for t, _, _, _ in actors),
            returned=bool(re.search(rf"\[probe\] @{AFTER} pos .* dead 0 .* gstate 12 chunk "
                                    r"levels\\ice\\highseas\\gpa01 .* lives 17\b", log)),
        )
    if name == "neutral":
        checks["no_menu"] = states[-1] == [190674, "Playing"] and data["lives"] == [[FIRST+1, 17]]
    elif name == "stall":
        checks["saved_from_pause"] = states[-1] == [190840, "Paused"] and data["lives"] == [[FIRST+1, 17]]
    elif name == "card":
        # Durante LoadingLevel, o ponteiro do personagem ainda não é válido.
        # Aceitar dead=1 apenas nesse intervalo sem mapa e sem perda de vida.
        dummy = re.findall(r"\[probe\] @(\d+) pos .*? dead 1 .*? gstate (\d+) chunk (\S+)", log)
        checks["survived"] = (all(2467 <= int(t) < 3003 and s == "9" and area == "-" for t, s, area in dummy)
                              and data["lives"] == [[1280, 5], [2223, 17]] and not data["restarts"])
        checks.update(
            cold="savestate: loaded " not in log and [2170, "LoadingLevel"] in states and [3070, "Playing"] in states,
            no_repeat=not actors and not any(s == "Watching" for _, s in states),
            progress=path[-2:] == [[3003, "gpa01"], [4518, "gpa02"]] and data["last"].endswith("lives 17"),
        )
    elif name == "one-tick":
        # Neste ramo a morte e uma única retomada são o próprio caso de teste.
        del checks["survived"], checks["no_restarts"]
        checks.update(
            nitro=bool(re.search(r"b 191693: \S+ NITROCRATE r0 runs 57 <- \S*act_CRASH", log))
                  and data["first_death"] == 191694,
            retry=data["restarts"] == [191861] and states[-1] == [191864, "Playing"]
                  and not any(t > AFTER and s == "Watching" for t, s in states)
                  and data["lives"] == [[FIRST+1, 17], [191825, 16]],
            progress=path[-1] == [193308, "gpa02"] and data["last"].endswith("lives 16"),
        )
    else:
        events = re.findall(r"b (\d+): \S+ \S+ r0 runs (2991|6799) <- \S*act_NGIN\b", log)
        checks.update(
            ship=[area for _, area in path[2:]] == [f"gpa{i:02}" for i in range(1, 11)],
            ngin=events == [("207825", "2991"), ("209386", "2991"), ("210994", "2991"), ("211268", "6799")],
            chase=states[-1] == [212438, "Playing"] and data["last"].endswith("lives 18"),
        )
    return dict(checks=checks, states=states, path=path, actors=actors, lives=data["lives"],
                samples=data["samples"], pad_sha256=data["pad_sha256"], last=data["last"],
                blocks=data["player_blocks_sha256"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, default=qa.ROOT / "PC/Crash Twinsanity.exe")
    parser.add_argument("--recorded-exe", type=Path, help="Caminho histórico no log para conferir um pacote realocado")
    parser.add_argument("--routes", type=Path, default=RC / "high-seas/routes")
    parser.add_argument("--campaigns", type=Path, default=qa.ROOT / "analysis/rc06b")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--inspect", action="store_true", help="Conferir registros existentes sem iniciar o jogo")
    args = parser.parse_args()
    exe = args.exe.resolve()
    recorded = exe
    if args.recorded_exe:
        if not args.inspect or not (args.out / "report.json").is_file():
            parser.error("--recorded-exe requer --inspect e o relatório original com o hash do pacote")
        recorded = args.recorded_exe.resolve()
    cases = commands(args.routes)
    if not args.inspect:
        args.out.mkdir(parents=True, exist_ok=False)
    report = dict(exe_sha256=qa.sha256(exe), languages={}, checks={})
    for code, language in (("pt", "portuguese"), ("en", "english")):
        state = (args.campaigns / f"campanha-{code}" / f"at{FIRST}.ps2st").resolve()
        root = args.out / code
        runs = {}
        for name, keys in cases.items():
            folder = root / name
            if not args.inspect:
                source = dict(card=root / "stall" / CARD) if name == "card" else dict(state=state)
                if qa.run(folder, keys, STOP[name], iso=None, exe=exe, text_language=language, **source):
                    raise RuntimeError(f"Falha de execução em {folder}")
            run = runs[name] = inspect(folder, recorded, state, language, name, keys)
            bad = [k for k, v in run["checks"].items() if not v]
            report["checks"][f"{code}/{name}"] = not bad
            print(code, name, bad or "OK", flush=True)
        # A campanha de origem pode continuar gravando. A referência é outra
        # execução da mesma rota, até o mesmo ciclo, sem abrir o menu de pausa.
        slots = [qa.sha256(root / name / CARD / "mc0/BESLES-52568/Bank0.bin")
                 for name in ("neutral", "stall", "card")]
        report["checks"][f"{code}/card-write-read"] = slots[0] != slots[1] == slots[2]
        report["languages"][code] = dict(state_sha256=qa.sha256(state), bank0_sha256=slots, runs=runs)
    for name in cases:
        pt, en = (report["languages"][lang]["runs"][name] for lang in ("pt", "en"))
        report["checks"][f"same/{name}"] = pt.pop("blocks") == en.pop("blocks") and pt["samples"] == en["samples"]
    report["ok"] = all(report["checks"].values())
    target = args.out / "report.json"
    if args.inspect and target.exists():
        if report != json.loads(target.read_text(encoding="utf8")):
            raise ValueError("Os registros diferem do relatório existente")
    else:
        with target.open("x", encoding="utf8") as stream:
            json.dump(report, stream, indent=2)
            stream.write("\n")
    print("OK" if report["ok"] else "Falha", target)
    return int(not report["ok"])


if __name__ == "__main__":
    raise SystemExit(main())
