"""Liga pelo controle a chegada em altdoc pelo capítulo 20 à entrada de Ant Agony."""
import argparse
from pathlib import Path
from campaign_drive import QA,drive
from campaign_plans import plans
from campaign_resume import trace, read_pad, dense, steering

ROUTE = "chase-core"
STOPS = [3288, 3540, 3790, 4090, 4690, 4980, 5180, 5620, 5970, 6230,
         6330, 6585, 6780, 6860, 7550, 7780, 8375, 9070, 9640, 10566, 10925,
         11288, 12583, 12898, 13125, 13382, 13836, 14511, 15680, 16194, 18650, 20300, 20532]


def timeline(t, offset):
    return t + offset + (0 if t <= 9070 else 3 if t <= 9640 else 6 if t <= 10566 else 32)


def arrival(offset):
    # A câmera chega virada para a esquerda quando a ilha foi atravessada a pé.
    folder = QA / ROUTE
    ref = trace(folder / "err.log", 3289, 4980)
    keys = dense(read_pad(folder / "route.padlog"), 3289, 4980)
    for t in (4786, 4787):
        keys[t] = "4000 " + keys[t].split(" ", 1)[1]
    return (f"goto 91.49 -157 0.21 320\nat {3289 + offset}\n"
            + steering(ref, keys, 1.5, offset))


def script(tick):
    offset = tick + 328 - 3288

    def part(a, b, lag=0):
        return plans(ROUTE, a, b, offset + lag).removesuffix("wait 240\n")

    # Pequenos ajustes do salto sobre a caixa, do giro dos fusíveis e dos pistões.
    plan = arrival(offset)
    plan += part(4980, 9070).replace("-66.7 -102.1", "-66.7 -103.1")
    plan += (part(9070, 9640, 3)
             .replace("goto -164.7 14.55 0.33 34","dash -164.7 14.55 35 10 52 10 1")
             .replace("goto -164.7 44.27", "goto -166.2 44.27"))
    plan += part(9640, 10566, 6).replace("wait 190", "wait 216")
    plan += "goto -164.7 109 0.4 26\n" + part(10566, 20300, 32)
    plan += "wait 600\n"
    return plan, [timeline(t, offset) for t in STOPS]


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("source", type=Path)
    ap.add_argument("name")
    ap.add_argument("--sparse", action="store_true")
    args = ap.parse_args()
    plan, saves = script(int(args.source.stem.removeprefix("at")))
    report = drive(args.name, saves[-1], state=args.source, plan=plan,
                   saves=saves[-1:] if args.sparse else saves, testcfg=True)
    if not report["complete"] or report["events"][-1][2] != "corea":
        raise SystemExit("Rota incompleta. Confira os eventos da tentativa.")

