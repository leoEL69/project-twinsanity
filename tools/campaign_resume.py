"""Transporta controles de QA para outra entrada na mesma sala, sem trocar o cartão.

Exemplo no ponto em que se cruzam os dois testes da Academia (PowerShell)
    python tools/campaign_resume.py --state analysis/campaign-drive/bis/58828.ps2st --start 16491 --end 21740 --save 21700 --mode steer --prefix analysis/campaign-drive/boiler-classroom/route.padlog --verify

Os números --start, --end e --save usam o relógio da referência, inclusive.
O primeiro comando é aplicado no ciclo seguinte ao estado. --prefix aponta
para o padlog da partida que produziu o estado e é mantido até esse ciclo.
O padrão de --reference é home (Dingodile até Rockslide). boiler seleciona
a passagem anterior. Também se aceita uma pasta com err.log e route.padlog.

O arquivo candidate.padlog contém o controle para a próxima tentativa. Sem
--prefix, só é utilizável com o estado de origem. report.json registra a
primeira divergência sustentada e os intervalos em que a diferença de câmera
ultrapassa 6 graus sob movimento. Código de saída 0 indica ausência de desvio
persistente, 1 sinaliza desvio ou morte, 2 indica erro ou replay diferente.
O teste não confirma por si só a conclusão de objetivos ou a coleta de itens.
"""
import argparse
import json
import math
import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

if __package__:
    from . import campaign_start as qa
else:
    import campaign_start as qa


DRIVE = qa.ROOT / "analysis/campaign-drive"
ROUTES = {
    "home": qa.ROOT / "analysis/campaign-final/homecoming-controller/dingodile-rockslide",
    "boiler": DRIVE / "boiler-classroom",
    "rock": DRIVE / "rock-slide",
}
NEUTRAL = "0000 128 128 128 128"
PROBE = re.compile(
    r"^\[probe\] @(\d+) pos \((\S+) (\S+) ([^)]+)\).*? dead (\d+)"
    r" cam \([^)]+\) look \((\S+) ([^)]+)\) gstate (\d+) chunk (\S+).*? lives (\d+)"
)


@dataclass(frozen=True, slots=True)
class Sample:
    x: float
    y: float
    z: float
    dead: int
    fx: float
    fz: float
    state: int
    chunk: str
    lives: int

    def pos(self):
        return [self.x, self.y, self.z]

    def camera(self):
        return math.degrees(math.atan2(self.fx, self.fz))


def trace(path, start, end):
    out = {}
    with path.open(errors="replace") as log:
        for line in log:
            if not line.startswith("[probe] @") or " pos (" not in line:
                continue
            t = int(line[9:line.index(" ", 9)])
            if t > end:
                break
            if t < start:
                continue
            m = PROBE.match(line)
            if m:
                out[t] = Sample(float(m[2]), float(m[3]), float(m[4]), int(m[5]),
                                float(m[6]), float(m[7]), int(m[8]), m[9], int(m[10]))
    return out


def read_pad(path):
    """Ao contrário do padlog completo, --record-pad pode começar após um estado."""
    keys = {}
    for line in path.read_text(encoding="ascii").splitlines():
        words = line.partition("#")[0].split()
        if not words:
            continue
        t = int(words[0])
        if (t < 1 or len(words) != 6 or not 0 <= int(words[1], 16) <= 65535
                or any(not 0 <= int(w) <= 255 for w in words[2:])):
            raise ValueError(f"Comando inválido em {path} no ciclo {t}")
        keys[t] = " ".join(words[1:])
    if not keys:
        raise ValueError(f"Controle vazio em {path}")
    return keys


def dense(keys, start, end):
    key = max((t for t in keys if t <= start), default=None)
    if key is None:
        raise ValueError("O padlog não abrange o primeiro ciclo escolhido")
    out = {}
    current = keys[key]
    for t in range(start, end + 1):
        current = keys.get(t, current)
        out[t] = current
    return out


def orient(sample, command, radius):
    """Mundo = frente * (fx,fz) + direita * (fz,-fx), como te_autopilot.cpp."""
    mask, lx, ly, rx, ry = command.split()
    dx, dy = int(lx) - 128, 128 - int(ly)
    # Deflexões parciais podem ser caminhada. A câmera manual deve ser preservada.
    if sample.state != 12 or max(abs(dx), abs(dy)) < 126 or (rx, ry) != ("128", "128"):
        return None
    x = dy * sample.fx + dx * sample.fz
    z = dy * sample.fz - dx * sample.fx
    size = math.hypot(x, z)
    if size < 1:
        return None
    # Um dash de um ciclo usa a câmera da execução. J1=R=J2=D=0 inibe
    # os saltos automáticos. PRE mantém todos os botões da gravação.
    tx = sample.x + radius * x / size
    tz = sample.z + radius * z / size
    return f"dash {tx:.5f} {tz:.5f} 1 0 0 0 0 {mask}"


def steering(ref, commands, radius, offset=0, raw=(), waypoints=()):
    steps = []
    targets = {a: (b, x, z) for a, b, x, z in waypoints}
    resume = min(commands)
    for t, command in commands.items():
        if t < resume:
            continue
        s = ref[t]
        if t in targets:
            b, x, z = targets[t]
            resume = b + 1
            steps.extend([f"goto {x} {z} 0.14 {resume - t} # {t}", f"at {resume + offset}"])
            continue
        # Um dash pausa o seu relógio automaticamente durante cenas. Usar
        # "at" absoluto evita contar outra vez a mesma espera ao retomar.
        # A gravação pode manter o analógico inclinado durante um vídeo.
        # "hold" não avança enquanto o modo Playing estiver suspenso.
        if s.state != 12 and command.startswith("0000 "):
            if t + 1 not in ref or ref[t + 1].state == 12 or not commands[t + 1].startswith("0000 "):
                steps.append(f"at {t + offset + 1} # {t}")
            continue
        step = None if any(a <= t <= b for a, b in raw) else orient(s, command, radius)
        if step is None:
            mask, axes = command.split(" ", 1)
            step = f"hold {mask} 1 {axes}"
        steps.append(f"{step} # {t}")
    return "\n".join(steps) + "\n"


def shift_line(line, offset):
    words = line.split("#", 1)[0].split()
    ops = {"goto", "gotoj", "dash", "hold", "wait", "look", "spin", "jump", "at", "idle",
           "until-flag", "until-graph", "until-chunk", "until-gstate", "until-air", "until-inst",
           "instances", "watch", "hulls", "tables", "stop"}
    if not words:
        return ""
    if words[0] not in ops:
        raise ValueError(f"Etapa fora da lista de controles de QA: {line}")
    if words[0] == "at":
        words[1] = str(max(1, int(words[1]) + offset))
    return " ".join(words)


def parts(folder, ref, commands, offset, radius):
    """Recorta os planos pelos ciclos realmente executados de replay.json."""
    manifest = json.loads((folder / "replay.json").read_text(encoding="utf8"))
    start, last = min(commands), max(commands)
    rows, generated = [], []
    pos = start
    for name, a, b in manifest["parts"]:
        low, high = max(a, start), min(b, last)
        if high < low:
            continue
        if low != pos or not re.fullmatch(r"[\w-]+", name):
            raise ValueError(f"Parte inválida em {pos}")
        src = folder.parent / name
        path = src / "route.plan"
        rows.append(f"# {name} {low}-{high}")
        # Cada passo é separado por uma âncora absoluta. Um goto interrompido
        # no fim de uma tentativa precisa terminar antes do próximo plano.
        t = low
        if path.is_file():
            plan = path.read_text(encoding="ascii").splitlines()
            log = (src / "err.log").read_text(errors="replace")
            stamps = re.findall(r"^\[autopilot\] @(\d+) step \d+ \(line (\d+)\)", log, re.M)
            moments = [(int(k), int(v)) for k, v in stamps] + [(high + 1, 0)]
            for (k, line), (next_step, _) in zip(moments, moments[1:]):
                if not low <= k <= high or next_step <= k:
                    continue
                words = shift_line(plan[line - 1], offset).split()
                if not words or words[0] not in ("goto", "gotoj", "dash"):
                    continue
                stop = min(next_step, high + 1)
                # O intervalo de uma cena inclui relógio de movimento parado.
                if any(ref[n].state != 12 for n in range(k, stop)):
                    continue
                if words[0] == "dash":
                    stop = min(stop, k + int(words[3]))
                    words[3] = str(stop - k)
                else:
                    if len(words) == 3:
                        words.append("1.5")
                    words = words[:4] + [str(stop - k)]
                if t < k:
                    generated.append([t, k - 1])
                    clip = {n: commands[n] for n in range(t, k)}
                    rows.extend(steering({n: ref[n] for n in clip}, clip, radius, offset).splitlines())
                rows.extend((f"at {k + offset}", " ".join(words), f"at {stop + offset}"))
                t = stop
        if t <= high:
            generated.append([t, high])
            clip = {k: commands[k] for k in range(t, high + 1)}
            rows.extend(steering({k: ref[k] for k in clip}, clip, radius, offset).splitlines())
        pos = high + 1
    if pos != last + 1:
        raise ValueError(f"O manifesto termina antes de {last}")
    return "\n".join(rows) + "\n", generated


def details(t, offset, ref, actual, command):
    s, a = ref[t], actual[t + offset]
    angle = (a.camera() - s.camera() + 180) % 360 - 180
    dist = math.dist(s.pos(), a.pos()) if a.chunk == s.chunk else None
    return dict(ref=t, local=t + offset, expected=s.pos(), actual=a.pos(),
                distance=None if dist is None else round(dist, 3),
                angle_delta=round(angle, 2), state=[s.state, a.state],
                expected_map=s.chunk, actual_map=a.chunk, input=command)


def compare(ref, actual, keys, offset, tolerance=1.5, duration=10):
    """Só compara distâncias dentro do mesmo sistema de coordenadas."""
    first, streak, worst, maxangle = None, 0, 0., 0.
    cameras, transitions, deaths = [], [], []
    current, previous = None, None
    comparable = missing = 0
    for t, s in ref.items():
        a = actual.get(t + offset)
        if a is None:
            missing += 1
            current, streak = None, 0
            continue
        if a.chunk != previous:
            transitions.append([t, t + offset, a.chunk])
            previous = a.chunk
        if a.dead and not deaths:
            deaths.append(t + offset)
        same = a.chunk == s.chunk
        dist = math.dist(s.pos(), a.pos()) if same else None
        angle = abs((a.camera() - s.camera() + 180) % 360 - 180)
        if same and a.state == s.state == 12:
            comparable += 1
            worst = max(worst, dist)
            maxangle = max(maxangle, angle)
        if same and a.state == s.state == 12 and angle >= 6 and orient(s, keys[t], 1):
            if current is None or current["until"] + 1 != t:
                current = details(t, offset, ref, actual, keys[t])
                current.update(until=t, max_degrees=round(angle, 2))
                cameras.append(current)
            current["until"] = t
            current["max_degrees"] = max(current["max_degrees"], round(angle, 2))
        else:
            current = None
        bad = not same or s.state != a.state or (a.state == 12 and dist > tolerance)
        streak = streak + 1 if bad else 0
        if first is None and (streak >= duration or a.dead):
            begin = t if a.dead else t - duration + 1
            first = details(begin, offset, ref, actual, keys[begin])
            first["retry_from"] = max(min(ref), begin - 90)
    return dict(compared=len(ref) - missing, missing=missing, playing_same_room=comparable,
                max_distance=round(worst, 3), max_angle=round(maxangle, 2),
                first_drift=first, death=deaths[0] if deaths else None,
                camera_intervals=cameras, transitions=transitions)


def sample_lines(path):
    with path.open(errors="replace") as log:
        for line in log:
            if line.startswith("[probe] @") and " pos (" in line:
                yield line


def write_pad(path, pad):
    header = "# twinsanityevolved padlog v1\n# language-bank=0\n"
    path.write_text(header + "".join(f"{t} {pad[t]}\n" for t in sorted(pad)), encoding="ascii")


def concise(data, start, stop):
    result, last = {}, None
    for t in sorted(data):
        if start <= t <= stop and data[t] != last:
            last = result[t] = data[t]
    return result


def range_pair(value):
    a, b = map(int, value.split("-"))
    if b < a:
        raise ValueError(value)
    return a, b


def hold(value):
    span, sample = value.split(":")
    mask, lx, ly, rx, ry = sample.split(",")
    if not 0 <= int(mask, 16) <= 65535 or any(not 0 <= int(k) <= 255 for k in (lx, ly, rx, ry)):
        raise ValueError(value)
    return *range_pair(span), " ".join([mask, lx, ly, rx, ry])


def waypoint(value):
    span, target = value.split(":")
    x, z = map(float, target.split(","))
    if not math.isfinite(x) or not math.isfinite(z):
        raise ValueError(value)
    return *range_pair(span), x, z


def extra_button(value):
    span, bits = value.split(":")
    a, b = range_pair(span)
    buttons = int(bits, 16)
    if not 0 <= buttons <= 65535:
        raise ValueError(value)
    return a, b, buttons


def failures(log):
    """Os capturadores, inimigos e ações que iniciaram perdas ajudam a revisar o plano."""
    pattern = re.compile(
        r"^\[cs\.starts\] b (\d+): \S+ (\S+) r0 runs (1185|1621|4895|4975|6945|6947|6949) <- (\S+)")
    out = []
    with log.open(errors="replace") as rows:
        for line in rows:
            match = pattern.match(line)
            if match:
                out.append(dict(local=int(match[1]), actor=match[2].split("|")[-1],
                                graph=int(match[3]), source=match[4].split("|")[-1]))
    return out


def frame_number(path):
    matched = re.fullmatch(r"(?:at)?(\d+)", path.stem)
    if not matched:
        raise ValueError("O nome do estado deve ser atN.ps2st ou N.ps2st")
    return int(matched[1])


def execute(args):
    directory = ROUTES.get(args.reference, Path(args.reference))
    source_log = directory / "err.log"
    source_pad = directory / "route.padlog"
    if not source_log.exists():
        source_log = directory / "stderr.log"
    if not source_pad.exists():
        source_pad = directory / "campaign.padlog"
    start, end = args.start, args.end
    frame = frame_number(args.state)
    offset = frame + 1 - start
    if (not args.state.is_file() or args.state.suffix.lower() != ".ps2st" or
            start < 1 or end < start or args.radius <= 0 or args.duration < 1 or args.tolerance <= 0):
        raise ValueError("Confira o estado de QA, os limites e a tolerância")
    ref = trace(source_log, start, end)
    if len(ref) != end - start + 1:
        raise ValueError("O intervalo não está totalmente coberto por --trace-player 1")
    keys = dense(read_pad(source_pad), start, end)
    for first, last, sample in args.hold:
        if not start <= first <= last <= end:
            raise ValueError("--hold está fora do trecho selecionado")
        keys.update({t: sample for t in range(first, last + 1)})
    for first, last, bits in args.buttons:
        if not start <= first <= last <= end:
            raise ValueError("--buttons está fora do trecho selecionado")
        for t in range(first, last + 1):
            keys[t] = f"{bits:04x} {keys[t].split(' ', 1)[1]}"
    for first, last, bits in args.press:
        if not start <= first <= last <= end:
            raise ValueError("--press está fora do trecho selecionado")
        for t in range(first, last + 1):
            mask, axes = keys[t].split(" ", 1)
            keys[t] = f"{int(mask, 16) | bits:04x} {axes}"
    out = args.out or qa.OUT / "resume" / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    prefix = {}
    if args.prefix:
        prefix = {k: v for k, v in read_pad(args.prefix).items() if k <= frame}
        if 1 not in prefix:
            raise ValueError("O prefixo precisa começar no ciclo 1")
    else:
        prefix[1] = NEUTRAL
    moves = {t + offset: key for t, key in concise(keys, start, end).items()}
    plan = None
    fallback = []
    if args.mode == "steer":
        next_t = start
        for first, last, *_ in sorted(args.goto):
            if not next_t <= first <= last <= end:
                raise ValueError("--goto deve estar no trecho e não pode sobrepor outro alvo")
            if any(keys[t] != NEUTRAL or ref[t].state != 12 for t in range(first, last + 1)):
                raise ValueError("--goto exige intervalo neutro durante Playing")
            next_t = last + 1
        plan = steering(ref, keys, args.radius, offset, args.raw + [(a, b) for a, b, _ in args.hold], args.goto)
    elif args.mode == "parts":
        plan, fallback = parts(directory, ref, keys, offset, args.radius)
    elif args.mode == "plan":
        if not args.plan:
            raise ValueError("Informe --plan para reutilizar um roteiro existente")
        plan = "\n".join(shift_line(s, offset) for s in
                         args.plan.read_text(encoding="ascii").splitlines()).strip() + "\n"
        if not plan.strip():
            raise ValueError("Plano vazio")
    if any(k < start or k > end for k in args.save):
        raise ValueError("--save deve estar no intervalo da referência")
    seed_hash = qa.sha256(args.state)
    out.mkdir(parents=True, exist_ok=False)
    saves = [n + offset for n in args.save]
    stop = end + offset
    case = out / "attempt"
    code = qa.run(case, prefix if plan else prefix | moves, stop, saves=saves,
                  state=args.state, plan=plan)
    log = case / "stderr.log"
    actual = trace(log, frame + 1, stop)
    report = dict(reference=str(directory), mode=args.mode, state=str(args.state.resolve()),
                  state_sha256=seed_hash, exe_sha256=qa.sha256(qa.EXE),
                  reference_sha256=qa.sha256(source_pad), prefix=str(args.prefix) if args.prefix else None,
                  source_interval=[start, end], local_interval=[frame + 1, stop], offset=offset,
                  radius=args.radius, saves=saves, generated_intervals=fallback,
                  return_code=code, tolerance=args.tolerance, duration=args.duration,
                  raw=args.raw, press=args.press, hold=args.hold, buttons=args.buttons, goto=args.goto, failures=failures(log),
                  scope="QA a partir do estado indicado. Não valida o prefixo anterior.")
    report.update(compare(ref, actual, keys, offset, args.tolerance, args.duration))
    report["complete"] = code == 0 and not report["missing"] and all(
        (case / f"at{k}.ps2st").is_file() for k in saves)
    report["restart"] = any(": Restarting (" in line for line in log.read_text(errors="replace").splitlines())
    if actual:
        report["last"] = details(max(actual) - offset, offset, ref, actual, keys[max(actual) - offset])
    if report["complete"]:
        if plan:
            moves = concise(read_pad(case / "driven.padlog"), frame + 1, stop)
            if frame + 1 not in moves:
                raise ValueError("O registro de entrada começou depois do primeiro ciclo esperado")
        candidate = out / "candidate.padlog"
        write_pad(candidate, prefix | moves)
        report["candidate_sha256"] = qa.sha256(candidate)
        if args.verify:
            from itertools import zip_longest
            replay = out / "replay"
            rc = qa.run(replay, qa.read_pad(candidate), stop, state=args.state)
            pairs = zip_longest(sample_lines(log), sample_lines(replay / "stderr.log"))
            delta = next((i for i, (x, y) in enumerate(pairs, frame + 1) if x != y), None)
            report["replay"] = dict(return_code=rc, first_mismatch=delta,
                                    same_samples=rc == 0 and delta is None)
    if report["first_drift"]:
        error = report["first_drift"]
        i = error["ref"]
        print("Desvio", i, "local", i + offset, error["expected"], error["actual"],
              "câmera", error["angle_delta"], "graus. Rever desde", error["retry_from"])
    print("Salas", [(n, room.split("\\")[-1]) for n, _, room in report["transitions"]])
    print("Câmera", [(k["ref"], k["until"], k["max_degrees"]) for k in report["camera_intervals"][:6]])
    if report["failures"]:
        print("Eventos a conferir", report["failures"][:3])
    print("Morte", report["death"], "reinício", report["restart"], "reprodução", report.get("replay"))
    dest = out / "report.json"
    dest.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf8")
    print(dest)
    if not report["complete"] or (args.verify and not report["replay"]["same_samples"]):
        return 2
    if report["death"] or report["restart"] or report["first_drift"]:
        return 1
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--state", type=Path, required=True, help="Estado de QA atN.ps2st ou N.ps2st")
    p.add_argument("--start", type=int, required=True)
    p.add_argument("--end", type=int, required=True)
    p.add_argument("--reference", default="home", help="home, boiler, rock ou pasta da gravação")
    p.add_argument("--mode", choices=("pad", "steer", "plan", "parts"), default="pad",
                   help="Padlog, projeção pela câmera, plano avulso ou partes do replay.json")
    p.add_argument("--radius", type=float, default=1., help="Distância do alvo de controle em steer e parts")
    p.add_argument("--raw", type=range_pair, action="append", default=[], metavar="A-B",
                   help="Preserva a direção original num intervalo de steer, repetível")
    p.add_argument("--goto", type=waypoint, action="append", default=[], metavar="A-B:X,Z",
                   help="Ajusta a posição em uma espera neutra de steer. Exemplo 25175-25183:-2.9,-2.3")
    p.add_argument("--hold", type=hold, action="append", default=[], metavar="A-B:HEX,LX,LY,RX,RY",
                   help="Substitui o controle inteiro no intervalo, mantendo os eixos fixos")
    p.add_argument("--buttons", type=extra_button, action="append", default=[], metavar="A-B:HEX",
                   help="Substitui só os botões de pad ou steer antes de aplicar --press")
    p.add_argument("--press", type=extra_button, action="append", default=[], metavar="A-B:HEX",
                   help="Acrescenta botões a um intervalo de pad ou steer. Exemplo 24679-24688:8000")
    p.add_argument("--prefix", type=Path, help="Padlog da partida até o estado. Sem ele o início será neutro")
    p.add_argument("--plan", type=Path, help="Roteiro do intervalo selecionado. Os comandos at serão deslocados")
    p.add_argument("--out", type=Path, help="Diretório novo. Padrão em analysis/campaign-start/resume")
    p.add_argument("--save", type=int, action="append", default=[], help="Ciclo da referência para salvar, repetível")
    p.add_argument("--verify", action="store_true", help="Repete candidate.padlog sem piloto e compara todas as amostras")
    p.add_argument("--tolerance", type=float, default=1.5, help="Distância máxima em uma sala")
    p.add_argument("--duration", type=int, default=10, help="Ciclos seguidos para registrar desvio")
    args = p.parse_args(argv)
    if (args.hold or args.buttons or args.press) and args.mode not in ("pad", "steer"):
        p.error("--hold, --press e --buttons requerem --mode pad ou steer")
    if (args.raw or args.goto) and args.mode != "steer":
        p.error("--raw e --goto requerem --mode steer")
    if args.plan and args.mode != "plan":
        p.error("--plan requer --mode plan")
    try:
        return execute(args)
    except (ValueError, OSError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    import sys
    if not sys.stdout.isatty():
        sys.stdout.reconfigure(encoding="utf8")
    raise SystemExit(main())

