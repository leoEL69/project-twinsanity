"""Reproduz um controle NTSC-U do zero em um processo e verifica a campanha."""
import argparse
from datetime import datetime
import json
from pathlib import Path
import re
import time

from campaign_loss import loss_report
import campaign_start as cs


def commands(pad, stop):
    """Ignora comentários e gravações redundantes de um mesmo estado do controle."""
    samples = []
    for t, line in pad.items():
        if t > stop:
            break
        values = line.split("#", 1)[0].split()
        value = (int(values[0], 16), *map(int, values[1:]))
        if not samples or value != samples[-1][1]:
            samples.append((t, value))
    return samples


def final_events(log):
    events = {}
    for tick, graph in re.findall(r"\[cs\.starts\] b (\d+): [^\n]*?\\throne [^\n]*? runs (\d+) ", log):
        if graph in ("5721", "6511", "6011", "6055", "6503", "5561", "6507", "6937"):
            events.setdefault(graph, []).append(int(tick))
    return {key: dict(first=times[0], last=times[-1], count=len(times)) for key, times in events.items()}


def verify(out, stop, finish, expected_input=None, saves=()):
    result = cs.inspect_run(out, stop)
    log = (out / "stderr.log").read_text(encoding="utf-8", errors="replace")
    result["survival"] = loss_report(log)
    result["heartbeats"] = [s for s in log.splitlines() if s.startswith((
        "[twinsanityevolved] clock:", "[twinsanityevolved] rules:", "[twinsanityevolved] audio: banks"))]
    result["mode"] = finish
    result["state_loads"] = log.count("savestate: loaded ")
    result["final_events"] = graphs = final_events(log)
    result["distinct_chunks"] = len({name for _, name in result["chunks"] if name.startswith("levels\\")})
    result["inputs"] = len(cs.read_pad(out / "campaign.padlog"))
    states = result["states"]
    first = lambda name: next((k for k, v in states if v == name), None)
    new_game = first("NewGame")
    credits = first("Credits")
    home = next((k for k, area in result["chunks"] if credits and k > credits
                 and area == r"levels\ice\hub\labext"), None)
    result["milestones"] = dict(new_game=new_game, credits=credits, lab_after_credits=home)
    checks = result["checks"]
    checks["no_state_loads"] = result["state_loads"] == 0
    checks["no_loss"] = result["survival"]["no_loss"]
    checks["saves"] = all((out / f"at{k}.ps2st").is_file() for k in saves)
    checks["title_to_new_game"] = bool(first("Title") and first("MainMenu") and new_game
                                       and first("Title") < first("MainMenu") < new_game)
    if expected_input is not None:
        checks["same_input"] = (commands(cs.read_pad(out / "campaign.padlog"), stop)
                                == commands(cs.read_pad(expected_input), stop))
    chunks = result["chunks"]
    result["maps"] = maps = {}
    for k, path in chunks:
        if path.startswith("levels\\"):
            maps.setdefault(path.split("\\")[-1], k)
    if finish != "prefix":
        from campaign_order import itinerary, ordered
        path = ordered(chunks, itinerary())
        result["missing"] = path["missing"]
        checks["campaign_order"] = not path["missing"]
        phase_graphs = ("6511", "6055", "5561", "6507")
        checks["final_phases"] = all(k in graphs for k in phase_graphs) and all(
            graphs[a]["first"] < graphs[b]["first"] for a, b in zip(phase_graphs, phase_graphs[1:]))
        checks["credits_after_boss"] = bool(credits and graphs.get("6507")
                                              and credits > graphs["6507"]["first"])
        if finish == "return":
            checks["return_to_lab"] = bool(home and result["last"]
                                            and r"gstate 12 chunk levels\ice\hub\labext" in result["last"])
    reference = cs.OUT / "journey22/report.json"
    if reference.is_file():
        known = json.loads(reference.read_text(encoding="utf-8"))
        blocks = {k: v for k, v in known["player_blocks_sha256"].items() if int(k) <= stop
                  and (int(k) % 1000 == 0 or int(k) == stop)}
        result["prefix"] = dict(source="journey22", through=max(map(int, blocks), default=0),
                                divergent_blocks_ending_at=[
                                    int(k) for k, v in blocks.items()
                                    if result["player_blocks_sha256"].get(k) != v])
        if stop >= known["boundaries"]:
            cut = known["boundaries"]
            result["prefix"]["same_inputs"] = (
                commands(cs.read_pad(out / "campaign.padlog"), cut)
                == commands(cs.read_pad(reference.parent / "campaign.padlog"), cut))
            at = next((s for s in log.splitlines() if s.startswith(f"[probe] @{cut} pos ")), None)
            result["prefix"]["same_handoff"] = at == known["last"]
    result["ok"] = all(checks.values())
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--padlog", type=Path, help="Arquivo de entradas começando no ciclo 1")
    p.add_argument("--text-language", choices=("english", "portuguese"), help="Repetir as mesmas entradas na interface escolhida")
    p.add_argument("--stop-at", type=int, required=True)
    p.add_argument("--save-state", action="append", type=int, default=[])
    p.add_argument("--exe", type=Path, default=cs.EXE)
    p.add_argument("--iso", type=Path, default=cs.ISO)
    p.add_argument("--embedded", action="store_true", help="Executa o pacote com a imagem embutida e sem ISO externa")
    p.add_argument("--finish", choices=["prefix", "credits", "return"], default="return",
                   help="prefix verifica só um trecho, credits exige os créditos, return exige também o retorno ao laboratório")
    dest = p.add_mutually_exclusive_group()
    dest.add_argument("--out", type=Path, help="Pasta nova para o processo e o relatório")
    dest.add_argument("--inspect", type=Path, help="Conferir logs existentes sem abrir o jogo ou gravar arquivos")
    a = p.parse_args()
    if a.stop_at < 2397 or any(n <= 0 or n > a.stop_at for n in a.save_state):
        p.error("Ciclo final ou de gravação inválido")
    if a.inspect:
        out = a.inspect.resolve()
        report = verify(out, a.stop_at, a.finish, a.padlog, a.save_state)
    else:
        if not a.padlog or not a.padlog.is_file() or not a.exe.is_file() or (not a.embedded and not a.iso.is_file()):
            p.error("Forneça um padlog, uma ISO e um executável existentes")
        out = (a.out or cs.OUT / datetime.now().strftime("proof-%Y%m%d-%H%M%S-%f")).resolve()
        if out.exists():
            p.error("Escolha uma pasta nova")
        pad = cs.read_pad(a.padlog)
        start = time.monotonic()
        print(out, flush=True)
        exe_sha256, source_sha256 = cs.sha256(a.exe), cs.sha256(a.padlog)
        cs.run(out, pad, a.stop_at, sorted(set(a.save_state)), exe=a.exe.resolve(), iso=None if a.embedded else a.iso.resolve(), text_language=a.text_language)
        elapsed = time.monotonic() - start
        report = verify(out, a.stop_at, a.finish, a.padlog, a.save_state)
        report.update(embedded=a.embedded, exe_sha256=exe_sha256, exe=str(a.exe.resolve()), source=str(a.padlog.resolve()),
                      source_sha256=source_sha256, duration_s=round(elapsed, 3),
                      mode_detail="--config none --deterministic --skip-movies --no-audio --no-kbm --no-sdl-input")
        if a.text_language:
            with (out / "stderr.log").open("rb") as f:
                initial = f.read(100000).decode("utf8", errors="replace")
            report["text_language"] = a.text_language
            report["checks"]["language"] = f"-> text {a.text_language} by name:" in initial
            report["ok"] &= report["checks"]["language"]
            report["mode_detail"] += f" --text-language {a.text_language} --speech-language english"
        (out / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: report.get(key) for key in
                      ("ok", "milestones", "final_events", "prefix", "checks", "missing", "last")}, indent=2))
    return int(not report["ok"])


if __name__ == "__main__":
    raise SystemExit(main())

