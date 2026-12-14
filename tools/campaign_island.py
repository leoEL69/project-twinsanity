"""Cinco testes segmentados de TwinsanityRust.exe para a edição americana.

Os padlogs em analysis/campaign-final/routes foram gravados com o piloto do
port e ajustados em sessões de treino. Cada verificação parte de LOAD GAME
em cartão de teste independente, com o mapa e capítulo indicados em CASES.
Após a abertura, só há comandos de controle. Sem ações de teste, teleporte,
restauração de estado ou modificação dos cartões do jogador. O modo de teste
pula os filmes, ao contrário de campaign_final.py.

O laboratório e Ant Agony incluem uma morte seguida de retorno. A perseguição,
a descida e Ant Agony são trechos parciais. Este arquivo não atesta uma
campanha contínua nem cobertura de todas as fases.
"""
import argparse
import hashlib
import json
import math
import re
import time
from concurrent.futures import ThreadPoolExecutor

import campaign_drive as cd

OUT = cd.ROOT / "analysis/campaign-final"
PADS = OUT / "routes"
CASES = {
    "lab": (13, r"levels\ice\hub\labext", 12400, (5495, 6765),
            "Subida do laboratório, partida de dirigível, morte e retorno ao laboratório."),
    "rock": (20, r"levels\altearth\rockslid\l10start", 6990, (5975,),
             "Cena e trecho inicial da descida em Rockslide Rumble."),
    "house": (20, r"levels\altearth\hub\alta", 5900, (6643,),
              "Travessia da ilha e cena da casa de Evil Crash."),
    "doc": (21, r"levels\altearth\hub\altdoc", 5150, (1055, 5179, 5221, 4791, 5253, 5253, 77),
            "Começo de Bandicoot Pursuit, pistão, nitro, duas chaves de giro e caixa de ferro."),
    "core": (22, r"levels\altearth\core\corea", 5220, (5447, 1055),
             "Primeira esfera de Ant Agony, porta, plataformas, checkpoint, queda e retomada."),
}


def run_case(case):
    chapter, chunk, stop, _, _ = CASES[case]
    keys = cd.readpad(PADS / f"{case}.padlog")
    return cd.drive(case, stop, keys, chunk=chunk, story=dict(story=chapter, area=chapter, open=chapter))


def check_case(folder, case):
    def verify(ok, msg):
        if not ok:
            raise ValueError(f"{case} / {msg}")

    chapter, chunk, stop, graphs, description = CASES[case]
    d = folder / case
    text = (d / "err.log").read_text(encoding="utf8", errors="replace")
    status = json.loads((d / "result.json").read_text(encoding="utf8"))
    verify(status["complete"] and status["rc"] == 0 and chunk in status["visited"], "falha na execução")
    verify(f"--stop-at {stop} reached" in text and "[te.test]" not in text, "execução incompleta ou assistida")
    pad = (d / "route.padlog").read_bytes()
    verify(pad == (PADS / f"{case}.padlog").read_bytes(), "entradas diferentes do roteiro previsto")
    # O grupo de interesse inicia com Crash, com Cortex ou com uma interação entre atores.
    # Excluímos ativações de carregamento, indicadas pela origem '-'.
    hits = [(int(b), int(g)) for b, g, src in
            re.findall(r"^\[cs.starts\] b (\d+): .*? r0 runs (\d+) <- (\S+)", text, re.M)
            if src != "-" and int(b) > 3200]
    cursor = iter(hits)
    steps = []
    for graph in graphs:
        b = next((b for b, g in cursor if g == graph), None)
        verify(b is not None, f"evento ausente {graph}")
        steps.append((b, graph))
    states = [(int(b), state) for b, state in
              re.findall(r"game state @ boundary (\d+): (\w+) \(", text) if int(b) > 3200]
    p = {int(b): list(map(float, position.split())) for b, position, _, _, _ in cd.PROBE.findall(text)}
    lives = {int(b): int(count) for b, count in re.findall(r"^\[probe\] @(\d+) .* lives (\d+)$", text, re.M)}
    verify(status["end"][0] == stop and not status["end"][3], "sem controle ao terminar")
    result = dict(title=description, chapter=chapter, map=chunk, stop=stop, events=steps, states=states,
                  visited=status["visited"], xyz=p[stop], lives=lives[stop], exe_sha256=status["exe_sha256"],
                  pad_sha256=hashlib.sha256(pad).hexdigest())
    if case in ("lab", "core"):
        verify(lives[3200] == 5 and lives[stop] == 4, "esperava uma vida perdida")
        verify(sum(s == "Restarting" for _, s in states) == 1, "reinício inesperado")
        if case == "core":
            verify(p[3200][2] < 100 and p[5000][2] > 250 and p[5100][1] < -20, "trajeto incompleto")
            b = 5124
            verify(abs(p[b][2] - 217.38) < .15 and p[stop][2] > 226, "retomada fora do checkpoint")
        else:
            verify(p[3200][1] < -98 and p[7200][1] > -23 and p[9455][1] > -3, "subida incompleta")
            verify(r"levels\ice\hub\airship" in status["visited"] and status["end"][2] == "labext",
                   "não confirmou ida e volta no dirigível")
            b = 11440
            verify(abs(p[b][1] + 23) < .2 and math.dist(p[b], p[stop]) > 1., "sem movimento após reinício")
        result.update(respawn_sample=b, respawn_xyz=p[b], travel_after_respawn=math.dist(p[b], p[stop]))
    else:
        verify(lives[stop] == 5 and all(s != "Restarting" for _, s in states), "morte inesperada")
        if case == "doc":
            verify(p[stop][0] < -22 and "runs 57 <- DETONATOR_CRATE" in text, "barreira de nitro")
        elif case == "house":
            verify(p[stop][2] > 98 and any(s == "Watching" for _, s in states), "casa não alcançada")
        else:
            verify(p[stop][1] < -80 and p[stop][2] > 140, "descida interrompida")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", default=time.strftime("island-%Y%m%d-%H%M%S"))
    parser.add_argument("--report-only", action="store_true")
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9_-]+", args.run):
        parser.error("Nome de execução inválido")
    folder = OUT / args.run
    if not args.report_only:
        folder.mkdir(exist_ok=False)
        cd.QA = folder
        with ThreadPoolExecutor(max_workers=2) as pool:
            list(pool.map(run_case, CASES))
    report = dict(scope="Cinco entradas de capítulo com cartões sintéticos, sem filmes, áudio ou avaliação visual.",
                  cases={case: check_case(folder, case) for case in CASES})
    path = folder / "summary.json"
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    print("OK", path)


if __name__ == "__main__":
    main()
