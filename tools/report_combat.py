"""Compara duas versões do PC usando as doze capturas de combate."""
import argparse
import csv
from dataclasses import dataclass
import json
import math
from pathlib import Path
import statistics

if __package__:
    from .combat_timing import SCENES, analyze
else:
    from combat_timing import SCENES, analyze


ROOT = Path(__file__).resolve().parents[1] / "analysis"
LABELS = {
    "ants": ("Formigas", "Caverna do Caos", "soldados em três ondas durante a câmera dirigida"),
    "chase": ("Perseguição", "Totem Hokum", "perseguidores em cinco grupos"),
    "nina": ("Nina", "Gêmeos do Mal", "impactos nos geradores"),
    "nina-repeticao": ("Nina · segunda rodada", "Gêmeos do Mal", "impactos nos geradores"),
    "cortex": ("Cortex", "Gêmeos do Mal", "impactos no alvo do chefe"),
    "mecha": ("Mecha-Bandicoot", "Gêmeos do Mal", "ativações do comportamento do Mecha-Bandicoot"),
    "dingodile": ("Dingodile", "Sala das caldeiras", "golpes de Crash contra o chão"),
}
SOURCES = {
    "rc18": {"RC17": "rc18/prev", "RC18": "rc18/combat"},
    "rc19": {"RC18": "rc18/combat", "RC19": "rc19/combat"},
    "rc20": {"RC19": "rc19/combat", "RC20": "rc20/combat"},
    "rc21": {"RC20": "rc20/combat", "RC21": "rc21/combat"},
    "rc22": {"RC21": "rc21/combat", "RC22": "rc22/combat"},
    "rc23": {"RC21": "rc21/combat", "RC23": "rc23/combat"},
    "rc24": {"RC23": "rc23/combat", "RC24": "rc24/combat"},
}


def fmt(n, digits=2):
    return f"{n:,.{digits}f}".translate(str.maketrans(".,", ",."))


@dataclass
class Run:
    version: str
    report: dict
    audit: dict
    times: list  # seconds relative to first swap, including warm-up
    gaps: list   # milliseconds ending at times[i], with no interval at i=0


def load(folder, scene, version):
    path = folder / scene
    audit = analyze(path, scene)
    if not audit["ok"]:
        raise ValueError(f"{path} — {audit['error']}")
    report = json.loads((path / "report.json").read_text(encoding="utf-8"))
    log = (path / "game.log").read_text(encoding="latin1")
    if not all(s in log for s in ("AMD Radeon RX 9060 XT", "display: aspect 4:3", "vsync off", "headless")):
        raise ValueError(f"{path} — ambiente diferente do descrito no relatório")
    with (path / "frames.csv").open(newline="", encoding="utf-8-sig") as stream:
        stamps = [int(row["swap_begin_ns"]) for row in csv.DictReader(stream)]
    enc = report["encoder"]
    expected = dict(source="game_ppm", codec="libx264", output="1280x720", input="512x448",
                    rate=60, threads=4, preset="veryfast", frames=len(stamps))
    if (report["cpus"] != [0, 2] or report["rate"] != 60 or report["stop"] != audit["stop"]
            or any(enc[k] != v for k, v in expected.items())):
        raise ValueError(f"{path} — configuração divergente")
    times = [(s - stamps[0]) / 1e9 for s in stamps]
    gaps = [None] + [(b - a) / 1e6 for a, b in zip(stamps, stamps[1:])]
    # Both endpoints of every measured interval must be inside rows[120:-10].
    measured = gaps[121:-10]
    stats = report["swap_interval_ms"]
    if (len(measured) + 1 != report["frames"] or sum(x > 25 for x in measured) != report["swap_over_25_ms"]
            or max(measured) != stats["peak"] or statistics.quantiles(measured, n=100)[98] != stats["p99"]
            or not math.isclose(1000 / statistics.mean(measured), report["swap_fps"])
            or not math.isclose(min(60e9 / (b - a) for a, b in zip(stamps[120:-70], stamps[180:-10])),
                                report["swap_min_second_fps"])):
        raise ValueError(f"{path} — report.json e frames.csv discordam")
    return Run(version, report, audit, times, gaps)


def windows(run):
    """Merge touching event bands in sample space before drawing them."""
    groups = []
    for event in run.audit["events"]:
        i = event["boundary"] - run.audit["start"] - 1
        if groups and i - 3 <= groups[-1][1] + 1:
            groups[-1][1] = i + 3
            groups[-1][2] += event["count"]
        else:
            groups.append([i - 3, i + 3, event["count"]])
    return groups


def chart(scene, run, seconds, ceiling):
    # The two panels share the same scales. Draw actual elapsed seconds, not
    # picture / 60, so a stall occupies the time it consumed in the replay.
    left, right, top, bottom = 65, 1065, 12, 148
    times = run.times
    x = lambda t: left + (right - left) * t / seconds
    y = lambda ms: bottom - ms * (bottom - top) / ceiling
    limit = y(1000 / 60)
    data = [f'<svg viewBox="0 0 1090 176" xmlns="http://www.w3.org/2000/svg" role="img" '
            f'aria-label="{LABELS[scene][0]} {run.version}, duração de cada intervalo em milissegundos">'
            f'<text x="6" y="16">{ceiling} ms</text>']
    for a, b in ((0, times[120]), (times[-11], times[-1])):
        data.append(f'<rect x="{x(a):.2f}" y="{top}" width="{x(b)-x(a):.2f}" height="{bottom-top}" fill="#e4e9ee"/>')
    for a, b, count in windows(run):
        t0 = (times[a - 1] + times[a]) / 2
        t1 = (times[b] + times[min(b + 1, len(times) - 1)]) / 2
        data.append(f'<rect x="{x(t0):.2f}" y="{top}" width="{x(t1)-x(t0):.2f}" height="{bottom-top}" '
                    f'fill="#8b5cdb" opacity=".24"><title>{fmt(times[a], 3)} a {fmt(times[b], 3)} s · '
                    f'ativações no grupo {count}</title></rect>')
    step = next(s for s in (1, 2, 5, 10, 15, 30) if seconds / s <= 10)
    for t in range(0, int(seconds) + 1, step):
        data.append(f'<path d="M{x(t):.2f} {top} V{bottom}" stroke="#d5dfe6"/>'
                    f'<text x="{x(t):.2f}" y="168" text-anchor="middle">{t} s</text>')
    for ms in (0, 25, ceiling):
        data.append(f'<path d="M{left} {y(ms):.2f} H{right}" stroke="#ccd7df"/>')
        if ms != ceiling:
            data.append(f'<text x="50" y="{y(ms)+4:.2f}" text-anchor="end">{ms}</text>')
    points = " ".join(f"{x(t):.2f},{y(ms):.2f}" for t, ms in zip(times[1:], run.gaps[1:]))
    data.append(f'<polyline points="{points}" stroke="currentColor" stroke-width="1.35" stroke-linejoin="round" fill="none"/>'
                f'<path d="M{left} {limit:.2f} H{right}" stroke="#e99000" stroke-width="1.7" stroke-dasharray="6 6"/>'
                f'<text x="50" y="{limit+4:.2f}" text-anchor="end" style="fill:#8c5100">16,67</text>')
    for i, ms in enumerate(run.gaps[1:], 1):
        if ms <= 25:
            continue
        tick = run.audit["start"] + 1 + i
        zone = "medição" if 121 <= i < len(times) - 10 else "fora do recorte"
        data.append(f'<circle cx="{x(times[i]):.2f}" cy="{y(ms):.2f}" r="3.6" fill="#c72b42" stroke="white">'
                    f'<title>{run.version} · {fmt(times[i], 3)} s · {fmt(ms, 3)} ms · ciclo {tick} · {zone}</title></circle>')
    data.append("</svg>")
    return "".join(data)


def row(run):
    r = run.report
    near = run.audit["trimmed"]
    stats = r["swap_interval_ms"]
    return f"""<tr><th scope="row" class="{run.version}">{run.version}</th>
        <td>{fmt(r['swap_fps'])}</td><td>{fmt(r['swap_min_second_fps'])}</td>
        <td>{fmt(stats['p99'])}</td><td>{fmt(stats['peak'])}</td>
        <td><b>{r['swap_over_25_ms']}</b></td><td>{near['samples']}</td>
        <td>{fmt(near['p99_ms'])}</td><td>{fmt(near['peak_ms'])}</td><td>{near['over_25_ms']}</td></tr>"""


LEGEND = """<div class="legend">
<span><i class="dash"></i>Meta de 16,67 ms</span>
<span><i class="dot"></i>Acima de 25 ms</span>
<span><i class="band"></i>Eventos ±3 quadros</span>
<span><i class="edge"></i>Fora do recorte</span></div>"""


def section(i, scene, runs):
    name, place, description = LABELS[scene]
    ceiling = max(30, 5 * math.ceil((max(max(r.gaps[1:]) for r in runs) + 1) / 5))
    seconds = max(r.times[-1] for r in runs)
    events = f"{runs[0].audit['activations']} {description}"
    if runs[0].audit["activations"] != runs[1].audit["activations"]:
        events = " · ".join(f"{r.version} {r.audit['activations']} {description}" for r in runs)
    panels = "".join(f'<div class="panel {r.version}"><b>{r.version}</b>{chart(scene, r, seconds, ceiling)}</div>'
                     for r in runs)
    return f"""<article id="{scene}">
    <div class="meta">{i:02d} &nbsp; / &nbsp; {place}</div><h2>{name}</h2>
    <p>{events} · {fmt(runs[0].report['frames']-1,0)} intervalos medidos por versão</p>
    <div class="scroll"><table aria-label="Resultados de {name}">
    <thead><tr><th></th><th colspan="5">Trecho medido</th><th colspan="4">Eventos ±3 quadros</th></tr>
    <tr><th>Versão</th><th>FPS médio</th><th>Mínimo em 60 quadros (FPS)</th><th>P99 (ms)</th><th>Pico (ms)</th><th>&gt;25 ms</th>
    <th>Intervalos</th><th>P99 (ms)</th><th>Pico (ms)</th><th>&gt;25 ms</th></tr></thead>
    <tbody>{''.join(row(r) for r in runs)}</tbody></table></div>
    {LEGEND}<div class="scroll"><div class="plots">{panels}</div></div></article>"""


STYLE = """
*{box-sizing:border-box}
body{margin:0;background:#edf2f6;color:#152940;font:16px/1.5 "Segoe UI",Arial,sans-serif;font-variant-numeric:tabular-nums}
main{max-width:1240px;margin:auto;padding:32px 24px}
header,article,footer{padding:32px 38px;border-radius:18px;margin-bottom:20px;background:white;border:1px solid #dae4eb}
header{background:#112a43;color:white;border:0}
h1,h2,p{margin:0}
h1{font-size:clamp(32px,5vw,54px);letter-spacing:-.04em;line-height:1.15;margin:14px 0}
h2{font-size:30px;letter-spacing:-.025em;line-height:1.25;margin:4px 0}
p{color:#485e73}
header p{color:#d4e2ef}
.meta{font-size:13px;font-weight:700;letter-spacing:.1em;text-transform:uppercase;color:#426080}
header .meta{color:#91e3d4}
.summary{display:grid;grid-template-columns:repeat(3,1fr);gap:20px;border-top:1px solid #45617d;margin:24px 0 14px;padding-top:17px}
.summary b{display:block;font-size:clamp(26px,3vw,37px);line-height:1.32}
.summary span{color:#a9c9f8}.summary em{font-style:normal;color:#76efcb}
nav,.legend{display:flex;flex-wrap:wrap;align-items:center;gap:10px 24px}
nav{margin:22px 0 0}
a{color:inherit;text-underline-offset:4px;text-decoration-color:#91b0ce}
a:hover,a:focus{color:#9ffbe8}
article{scroll-margin-top:14px}
table{border-collapse:collapse;width:100%;min-width:760px;font-size:15px;margin:20px 0 8px}
th,td{padding:8px 10px;text-align:right;border-bottom:1px solid #dbe4ed}
thead th{font-size:13px;color:#435a70;background:#f2f6fa}
thead tr:first-child th{text-align:center}thead tr:first-child th:last-child{color:#60439c;background:#ede7fb}
th:first-child{text-align:left}
td:nth-child(7),th:nth-child(7){border-left:1px solid #dee4eb}
.plots .panel:first-child,tbody tr:first-child th{color:#355ea9}
.plots .panel:last-child,tbody tr:last-child th{color:#047467}
.legend{font-size:14px;margin:16px 0;color:#3d5267}
i{display:inline-block;vertical-align:middle;margin-right:7px;width:15px;height:12px}
.dash{width:23px;height:0;border-top:2px dashed #d88300}.dot{border-radius:50%;background:#c72b42;width:9px;height:9px}
.band{background:#dac8f8}.edge{background:#e4e9ee}
.scroll{overflow-x:auto}.plots{min-width:720px}.panel{display:flex;align-items:center;gap:10px}
.panel b{font-size:14px}.panel svg{display:block;width:100%;min-width:0}
svg text{font-size:13px;fill:#415870}svg circle:hover{stroke:#841629;stroke-width:3}
summary{cursor:pointer;color:#274b75;font-weight:650;padding:16px 0}td.miss{color:#a32c41;font-weight:650}
footer p{margin-top:14px}code{overflow-wrap:anywhere;font-size:14px}
@media(max-width:720px){main{padding:10px}header,article,footer{padding:20px 16px}.summary{grid-template-columns:1fr;gap:14px}}
@media print{body{background:white;font-size:13px}main{padding:0}article,header,footer{break-inside:avoid;padding:16px}
header{background:white;color:#152940}header p,header .meta,.summary span,.summary em{color:#152940}
table,.plots{min-width:0}td,th,thead th{padding:4px;font-size:11px}nav{display:none}.scroll{overflow:visible}}
"""


def supplemental(folder, groups):
    # Main replays stay paired. Additional loads have their own provenance
    # and must not be silently mixed into the headline comparison.
    from verify_combat_pc import intervals, encode_speed, worker_trials
    def entry(label, group, scene):
        path = folder / group / scene
        data = json.loads((path / "report.json").read_text())
        ref = groups[0 if group == "older19" else 1][list(SCENES).index(scene)].report
        full = intervals(path, data)
        if (not full["valid"] or any(data[k] != ref[k] for k in ("exe_sha256", "pad_sha256", "stop", "frames"))
                or not analyze(path, scene)["ok"]):
            raise ValueError(f"Dados de combate inconsistentes em {path}")
        timing = data["swap_interval_ms"]
        if group in ("lite20", "smt20", "fast20"):
            label += f" · x264 {fmt(encode_speed(path, data), 3)}×"
        return f"""<tr><th scope="row">{label}</th><td>{fmt(data['swap_fps'])}</td>
        <td>{fmt(data['swap_min_second_fps'])}</td><td>{fmt(timing['p99'])}</td>
        <td>{fmt(timing['peak'])}</td><td>{data['swap_over_25_ms']}</td>
        <td>{fmt(full['first_ms'])}</td><td>{fmt(full['peak_ms'])}</td><td>{full['over_25_ms']}</td></tr>"""

    def table(title, description, rows):
        return f"""<h3>{title}</h3><p>{description}</p><div class="scroll">
        <table aria-label="{title}"><thead><tr><th></th><th colspan="5">Trecho medido</th>
        <th colspan="3">Execução inteira</th></tr><tr><th>Teste</th><th>FPS</th><th>Mínimo em 60 (FPS)</th>
        <th>P99 (ms)</th><th>Pico (ms)</th><th>&gt;25 ms</th><th>1º intervalo (ms)</th>
        <th>Pico (ms)</th><th>&gt;25 ms</th></tr></thead><tbody>{''.join(rows)}</tbody></table></div>"""

    hd = table("Perfil leve em 1080p", "A janela oculta tem uma saída verificada de 1920 × 1080 em 16:9. "
               "O jogo usa escala interna 1× e filtro bilinear. Um vídeo local é recodificado em paralelo pelo x264. "
               "O número ao lado da cena indica a velocidade do vídeo. A 1×, a codificação acompanha o tempo real.",
               (entry(LABELS[s][0], "lite20", s) for s in SCENES))
    smt = table("Perfil Original em 1080p com um núcleo físico",
                "O teste usa as duas threads do mesmo núcleo, SSE2 e buffers dinâmicos. A saída é 1920 × 1080 em 4:3 "
                "com barras laterais. O x264 recodifica um clipe de 720p60 à parte. Abaixo de 1×, o vídeo fica atrasado "
                "mesmo quando a média do jogo chega a 60 FPS.",
                (entry(LABELS[s][0], "smt20", s) for s in SCENES))
    enc = table("Captura do jogo em 720p60", "O jogo usa o perfil Original com duas CPUs lógicas em núcleos distintos. "
                "O x264 usa a CPU e o AMF usa o codificador da Radeon. A leitura e o redimensionamento seguem na CPU.",
                (entry(LABELS[s][0] + " · " + encoder, group, s) for s in ("chase", "nina", "dingodile")
                 for encoder, group in (("x264", "combat"), ("AMF", "amf"))))
    single = table("Perseguição em um núcleo físico", "As duas threads do mesmo núcleo atendem o jogo, o medidor e o "
                   "codificador. O teste força SSE2 e buffers dinâmicos. A simulação de carga preserva a velocidade "
                   "por núcleo do Ryzen 7 5700X3D e a largura de banda da Radeon.",
                   (entry(name, group, "chase") for name, group in (
                       ("RC19 · x264", "older19"), ("RC20 · x264", "older20"), ("RC20 · AMF", "oldergpu"))))
    presets = table("Carga do codificador nas duas áreas com grupos",
                    "Os testes usam um núcleo físico e a mesma reprodução em 1080p do perfil Original. Só o ajuste do "
                    "x264 muda na conversão do vídeo externo. A qualidade e a taxa de bits de saída podem variar.",
                    (entry(LABELS[scene][0] + " · " + preset, group, scene) for scene in ("ants", "chase")
                     for group, preset in (("smt20", "veryfast"), ("fast20", "ultrafast"))))
    trials = []
    for key, data, full, delta in worker_trials(folder, groups[1][0].report["exe_sha256"]):
        stats = data["swap_interval_ms"]
        label = f"{key[0]} · {key[1].upper()} · {delta:+d} campos"
        trials.append(f"""<tr><th scope="row">{label}</th><td>{fmt(data['swap_fps'])}</td>
                    <td>{fmt(data['swap_min_second_fps'])}</td><td>{fmt(stats['p99'])}</td><td>{fmt(stats['peak'])}</td>
                    <td>{data['swap_over_25_ms']}</td><td>{fmt(full['first_ms'])}</td><td>{fmt(full['peak_ms'])}</td>
                    <td>{full['over_25_ms']}</td></tr>""")
    workers = table("Tarefas de geometria em Totem Hokum",
                    "Em cada rodada o jogo e a captura direta em 720p60 com x264 dividiram um núcleo físico. "
                    "A primeira coluna indica a quantidade de tarefas auxiliares, a série e o avanço extra do relógio. "
                    "A série B inverte a ordem da série A. O padrão usa duas tarefas nessa configuração.", trials)
    runs = []
    for number, group in enumerate(("final/capture", "repeatCapture/same1", "repeatCapture/temp", "repeatCapture/same2"), 1):
        path = folder / group
        r = json.loads((path / "report.json").read_text())
        timings = intervals(path, r)
        if not timings["valid"] or r["encoder"]["frames"] != r["frames"] + 130:
            raise ValueError(f"Falha na sequência da captura em {path}")
        disk = "sistema" if group == "repeatCapture/temp" else "projeto"
        stats = r["swap_interval_ms"]
        runs.append(f"""<tr><th scope="row">{number} · SSD do {disk}</th><td>{fmt(r['swap_fps'])}</td>
                    <td>{fmt(r['swap_min_second_fps'])}</td><td>{fmt(stats['p99'])}</td><td>{fmt(stats['peak'])}</td>
                    <td>{r['swap_over_25_ms']}</td><td>{fmt(timings['first_ms'])}</td><td>{fmt(timings['peak_ms'])}</td>
                    <td>{timings['over_25_ms']}</td></tr>""")
    notes = table("Troncos · repetição do teste de captura", "A primeira captura de 720p60 com x264 e duas CPUs lógicas "
                  "ficou abaixo da meta e o relógio do jogo avançou 439 campos extras. A trajetória divergiu em 162 de 164 "
                  "amostras. As três repetições coincidiram em todas as amostras de movimento e câmera com o controle "
                  "sem gravação. Somente a terceira rodada usou o SSD do sistema para os arquivos temporários.", runs)
    return f"""<article id="cargas"><div class="meta">Medições complementares</div>
    <h2>Perfil leve e codificação de vídeo</h2>{hd}{enc}{single}{smt}{presets}{workers}{notes}</article>"""


def details_rc21(folder, groups, release):
    version = release.upper()
    suffix = release[2:]
    from verify_combat_pc import intervals, clock_ok, encode_speed

    def sample(label, directory, scene=None):
        path = folder / directory
        r = json.loads((path / "report.json").read_text())
        full = intervals(path, r)
        if (not full["valid"] or not clock_ok(path, r)
                or r["exe_sha256"] != groups[1][0].report["exe_sha256"]
                or (scene is not None and not analyze(path, scene)["ok"])):
            raise ValueError(f"Inconsistência nas medidas de {path}")
        if directory.startswith(f"lite{suffix}/") or directory in ("trial/x264", "trial/fast"):
            label += f" · vídeo {fmt(encode_speed(path, r), 3)}×"
        stats = r["swap_interval_ms"]
        delta = r["clock"]["extra_fields"]
        signal = ' class="miss"' if delta else ''
        return f"""<tr><th scope="row">{label}</th>
        <td>{fmt(r['swap_fps'])}</td><td>{fmt(r['swap_min_second_fps'])}</td>
        <td>{fmt(stats['p99'])}</td><td>{fmt(stats['peak'])}</td><td>{r['swap_over_25_ms']}</td>
        <td>{fmt(full['first_ms'])}</td><td>{fmt(full['peak_ms'])}</td><td>{full['over_25_ms']}</td>
        <td{signal}>{delta:+d}</td></tr>"""

    def panel(title, about, data):
        return f"""<h3>{title}</h3><p>{about}</p><div class="scroll">
        <table aria-label="{title}"><thead><tr><th></th><th colspan="5">Após aquecimento</th>
        <th colspan="4">Execução inteira</th></tr>
        <tr><th>Trecho</th><th>FPS</th><th>Mínimo em 60</th><th>P99 (ms)</th><th>Pico (ms)</th><th>&gt;25 ms</th>
        <th>1º (ms)</th><th>Pico (ms)</th><th>&gt;25 ms</th><th>Campos extras</th></tr>
        </thead><tbody>{''.join(data)}</tbody></table></div>"""

    def by_scene(directory):
        for s in SCENES:
            label = LABELS[s][0]
            if (folder / directory / (s + "-sobrecarga")).is_dir():
                label += " · repetição individual"
            yield sample(label, f"{directory}/{s}", s)

    regular = panel("Captura direta em 720p60 com x264",
                    "Esta é a série dos gráficos acima. A contagem à direita inclui o carregamento. "
                    "Um campo extra indica que o jogo precisou recuperar tempo de simulação em um dos ciclos.",
                    by_scene("combat"))
    small = panel("Totem Hokum em um núcleo físico",
                  "O jogo e a captura em 720p60 dividiram as duas threads de um núcleo. A preparação dos modelos "
                  "usou SSE2 e o envio de vértices usou buffers dinâmicos. O teste com AMF usa a GPU para codificar.",
                  (sample(label, sub + "/chase", "chase") for label, sub in (
                      ("x264 · CPU", f"older{suffix}"), ("AMF · GPU", "oldergpu"))))
    beach = panel("Troncos e posição do personagem",
                  "As quatro capturas em 720p usam os mesmos comandos. Na terceira, os arquivos temporários ficaram "
                  "no disco do sistema. A captura em 1080p usa quatro CPUs lógicas. O controle sem gravação usa duas e "
                  "foi executado junto dos testes de carga."
                  + (" Outra instância do jogo abriu durante a terceira captura de 720p e ficou aberta na quarta."
                     if release == "rc23" else ""),
                  (sample(label, sub) for label, sub in (
                      ("Sem gravação", "low/two"), ("Vídeo externo", "final/bench"),
                      ("720p · 1", "final/capture"), ("720p · 2", "repeatCapture/same1"),
                      ("720p · 3", "repeatCapture/temp"), ("720p · 4", "repeatCapture/same2"),
                      ("1080p", "final/stress"))))
    light = panel("Modo leve com saída de 1920 × 1080",
                  "O jogo desenhou em 16:9 com escala interna 1× e filtro bilinear. O x264 recodificou um vídeo separado "
                  "em 720p60. A 1× o vídeo acompanha o tempo real. As CPUs lógicas usadas foram 4 e 6.",
                  by_scene(f"lite{suffix}"))
    amf = panel("Captura do jogo pela Radeon",
                "O AMF codificou o jogo em 720p60 a 6 Mbit/s. A leitura do quadro, o redimensionamento e a conversão "
                "de cores continuam na CPU. As CPUs lógicas usadas foram 8 e 10.", by_scene("amf"))
    launch = ("AMF · nova", "AMF · antiga", "Direta · nova", "Direta · antiga")
    single = panel("Primeiros seis segundos da perseguição",
                   "As oito execuções curtas usam o mesmo início, em ordem direta e inversa. O jogo usa SSE2 em um "
                   "núcleo físico. AMF grava em 720p60. Direta usa uma janela oculta de 1920 × 1080 sem gravação. "
                   "Compare a prioridade do desenho dentro de cada grupo. As resoluções de saída são diferentes."
                   + (" Outra instância do jogo estava aberta durante esses oito testes." if release == "rc23" else ""),
                   (sample(f"{launch[min(i,7-i)]} · {'A' if i < 4 else 'B'}", f"startcore/test{i}") for i in range(8)))
    variants = ("Novo", "Prioridade antiga", "Troca a frio", "Ambos antigos")
    startup = panel("Mecha · primeira apresentação e prioridade",
                    "O teste alterna a primeira troca com a janela em preto durante a inicialização e a troca a frio. "
                    "A prioridade antiga mantém o desenho e as tarefas de geometria no mesmo nível. "
                    f"A série B inverte a ordem. Os demais ajustes da {version} permanecem iguais nas oito rodadas.",
                    (sample(f"{variants[min(i, 7-i)]} · {'A' if i < 4 else 'B'}", f"start{i}/mecha", "mecha")
                     for i in range(8)))
    priority = panel("Totem Hokum · prioridade do desenho",
                     "Os quatro ensaios usam as CPUs lógicas 12 e 13 e a mesma captura com x264. O relógio tem "
                     "prioridade sobre o desenho nas duas opções. O ajuste só afeta processos com até duas CPUs lógicas.",
                     (sample(("Nova" if i in (0, 3) else "Antiga") + f" · {i+1}", f"priority{i}/chase", "chase")
                      for i in range(4)))
    more = ""
    if release in ("rc23", "rc24"):
        tests = (("Uma CPU lógica · SSE2", "solo"), ("Duas CPUs lógicas", "standard"),
                 ("Duas CPUs lógicas · vídeo veryfast", "x264"), ("Duas CPUs lógicas · vídeo ultrafast", "fast"))
        trial = folder / "trial"
        incomplete = ""
        if release == "rc24" and not (trial / "x264/report.json").is_file() and (trial / "x264/encoder.log").is_file():
            tests = tuple(item for item in tests if item[1] != "x264")
            incomplete = (" A rodada com o preset veryfast não atingiu a cobertura mínima de vídeo. "
                          "O registro dessa tentativa incompleta está em trial/x264/encoder.log.")
        if all((trial / sub / "report.json").is_file() for _, sub in tests):
            more = panel("Perseguição em 1080p com um núcleo físico",
                         "A saída oculta de 1920 × 1080 usa escala interna 1× e proporção 4:3. "
                         "A primeira execução usa só a CPU lógica 0, com SSE2 e buffers dinâmicos. "
                         "As outras usam as CPUs 0 e 1. As linhas com vídeo também recodificam um arquivo separado pelo x264."
                         + (" Outra instância do jogo estava aberta durante parte dos testes." if release == "rc23" else incomplete),
                         (sample(label, "trial/" + sub, "chase") for label, sub in tests))
    return f"""<article id="cargas"><div class="meta">{version} · Execuções individuais</div>
    <h2>Jogo, captura e relógio</h2>{regular}{small}{beach}{single}{more}</article>
    <article id="pressao"><div class="meta">{version} · Teste de carga</div>
    <h2>Outras tarefas rodando ao mesmo tempo</h2>
    <p>Os testes deste grupo começaram em paralelo em conjuntos de CPU distintos, com a mesma memória, GPU e disco.
    A carga muda à medida que cada tarefa termina. Compare as séries isoladas acima para avaliar as versões.</p>
    {light}{amf}
    <details><summary>Ver testes de inicialização e prioridade</summary>{startup}{priority}</details></article>"""


def generate(folder, release="rc24"):
    sources = SOURCES[release]
    first, last = sources
    dirs = {v: folder / "combat" if v == last else
            (folder / "prev" if release == "rc18" else folder.parent / path)
            for v, path in sources.items()}
    pairs = {scene: [load(dirs[version], scene, version) for version in sources] for scene in SCENES}
    for scene, (before, after) in pairs.items():
        for key in ("config_sha256", "pad_sha256", "frames"):
            if before.report[key] != after.report[key]:
                raise ValueError(f"{scene} — {key} difere entre versões")
    groups = list(zip(*pairs.values()))
    for group in groups:
        if len({r.report["exe_sha256"] for r in group}) != 1:
            raise ValueError(f"{group[0].version} — executáveis diferentes")
    if groups[0][0].report["exe_sha256"] == groups[1][0].report["exe_sha256"]:
        raise ValueError("Os dois grupos usaram o mesmo executável")
    counts = sum(r.report["frames"] - 1 for r in groups[0])
    activations = [sum(r.audit["activations"] for r in group) for group in groups]
    event_summary = (f"{activations[0]} ativações por versão" if activations[0] == activations[1] else
                     f"{activations[0]} ativações na {first} e {activations[1]} na {last}")
    full = [sum(ms > 25 for r in group for ms in r.gaps[1:]) for group in groups]
    metrics = [
        ("Intervalos acima de 25 ms", lambda g: sum(r.report["swap_over_25_ms"] for r in g)),
        ("Pior intervalo medido", lambda g: fmt(max(r.report["swap_interval_ms"]["peak"] for r in g)) + " ms"),
        ("Mínimo em 60 quadros", lambda g: fmt(min(r.report["swap_min_second_fps"] for r in g)) + " FPS"),
    ]
    cards = "".join(f"<div>{label}<b><span>{fn(groups[0])}</span> → <em>{fn(groups[1])}</em></b></div>"
                    for label, fn in metrics)
    links = "".join(f'<a href="#{s}">{LABELS[s][0]}</a>' for s in pairs)
    sections = "".join(section(i, s, runs) for i, (s, runs) in enumerate(pairs.items(), 1))
    note = ""
    if release in ("rc21", "rc22", "rc23", "rc24"):
        links += '<a href="#cargas">Execuções individuais</a><a href="#pressao">Teste de carga</a>'
        sections += details_rc21(folder, groups, release)
        if release == "rc24":
            note = ("<p>Os testes da v1.0.0 usam o identificador RC24. A referência é a RC23. "
                    "Os ensaios de sobrecarga coincidiram em parte com outro jogo. "
                    "Quando o codificador externo não acompanhou a execução, o trecho foi repetido "
                    "sem as outras instâncias de teste. Essas repetições estão identificadas na tabela "
                    "do modo leve. Os registros iniciais estão nas pastas com o sufixo -sobrecarga.</p>")
        elif release == "rc23":
            note = ("<p>A referência é a RC21 instalada. A candidata intermediária RC22 foi reprovada. A luta da Nina "
                    "ficou incompleta e a perseguição registrou uma pausa de 189 ms. Na RC23 a gravação usa uma fila "
                    "de até 16 quadros e 64 MiB. A retomada do relógio também mudou. A comparação mede o conjunto "
                    "com captura ativa. Picos de gravação podem ter causas diferentes das quedas sem captura.</p>")
        elif release == "rc22":
            note = ("<p>A RC22 foi uma versão de teste. Algumas medições suplementares coincidiram com a compilação "
                    "e testes de outra versão. A série principal de seis trechos foi realizada separadamente.</p>")
    if release == "rc20":
        links += '<a href="#cargas">1080p e codificadores</a>'
        sections += supplemental(folder, groups)
    if release == "rc19" and all((folder / f"second{v[2:]}/nina/report.json").exists() for v in sources):
        extra = [load(folder / ("second" + v[2:]), "nina", v) for v in sources]
        for ref, test in zip(pairs["nina"], extra):
            if any(ref.report[k] != test.report[k] for k in ("exe_sha256", "config_sha256", "pad_sha256", "frames", "env")):
                raise ValueError(f"Nina — repetição diferente da primeira medição em {ref.version}")
        links += '<a href="#nina-repeticao">Nina · repetição</a>'
        sections += section(len(pairs) + 1, "nina-repeticao", extra)
        note = ("<p>Os totais acima usam a primeira rodada. O gráfico final mostra uma segunda medição "
                "da luta da Nina, com os mesmos comandos e captura. Os dados adicionais ficam em "
                "<code>second18/nina</code> e <code>second19/nina</code>.</p>")
    return f"""<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Crash Twinsanity · Combates em 60 FPS · {first} e {last}</title><style>{STYLE}</style></head>
<body><main><header>
<div class="meta">Crash Twinsanity &nbsp; / &nbsp; Desempenho no PC &nbsp; / &nbsp; {first} → {last}</div>
<h1>Combates com meta de 60 FPS</h1>
<p>Seis trechos com captura interna em 720p. Cada versão teve {fmt(counts,0)} intervalos medidos.
Os registros completos confirmam {event_summary}.</p>
<div class="summary">{cards}</div>
<p>Os destaques comparam {first} → {last} após o aquecimento e antes dos 10 quadros finais.
Incluindo também esses períodos em cinza, os gráficos registram {full[0]} intervalos acima de 25 ms na {first}
e {full[1]} na {last}.</p>{note}
<nav>{links}<a href="#metodo">Método</a></nav></header>
{sections}
<footer id="metodo"><h2>Como ler as medições</h2>
<p><b>Condições locais.</b> A série principal usa uma execução por trecho e versão, com a mesma configuração e os mesmos comandos gravados.
O jogo, o medidor e o codificador compartilharam dois núcleos locais (CPUs lógicas 0 e 2).
O jogo rodou em segundo plano, em 4:3, escala 1×, 512 × 448, com VSync desligado.
A captura interna enviou quadros PPM ao x264 em 1280 × 720 a 60 FPS, com quatro threads e ajuste <code>veryfast</code>.</p>
<p><b>Limites.</b> O teste usou uma Radeon RX 9060 XT, sem captura da área de trabalho nem transmissão pela rede.
Os resultados descrevem estas execuções. O desempenho em uma RTX 3050 ou em outro PC pode variar.</p>
<p><b>Tempo.</b> O eixo horizontal mede segundos desde o primeiro quadro. O vertical mostra milissegundos entre
dois inícios de apresentação consecutivos (<code>swap_begin_ns</code>), antes da chamada de troca de buffers.
O monitor e o vídeo recebido por outra pessoa podem ter tempos diferentes. As duas versões usam a mesma escala em cada trecho.
Passe o ponteiro sobre um ponto vermelho para ver seu tempo exato.</p>
<p><b>Recorte.</b> Os gráficos mostram a execução inteira. As colunas do trecho medido e os destaques excluem os 120 primeiros quadros de
aquecimento e os 10 finais, em cinza. Os dois extremos de cada intervalo precisam estar dentro do recorte.
O mínimo em 60 quadros é a menor taxa observada em uma janela móvel de 60 intervalos consecutivos.
O P99 indica o tempo abaixo do qual ficam cerca de 99% dos intervalos. O cálculo usa interpolação no trecho
e posição inteira superior nas janelas de eventos, que podem ter poucas amostras.</p>
<p><b>Eventos.</b> As faixas lilás cobrem o quadro de uma ativação registrada no jogo e os três anteriores e posteriores.
Cada intervalo entra uma vez, mesmo quando as faixas se sobrepõem. Uma ativação indica que um comportamento começou.
Ela não mede quantos inimigos apareceram ao mesmo tempo. A proximidade de um pico com uma ativação não comprova sua causa.</p>
<p><b>Fontes locais.</b> <code>analysis/{sources[first]}</code> ({first}) e <code>analysis/{sources[last]}</code> ({last}).
O relatório confere <code>frames.csv</code> e <code>report.json</code> de cada trecho e alinha os eventos de
<code>game.log</code> pelo contador de ciclos da simulação.</p></footer></main></body></html>"""


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--folder", type=Path)
    parser.add_argument("--release", choices=tuple(SOURCES))
    args = parser.parse_args()
    release = args.release or (args.folder.name if args.folder and args.folder.name in SOURCES else "rc24")
    folder = args.folder or ROOT / release
    output = folder / "combates.html"
    html = generate(folder, release)
    output.write_text(html, encoding="utf-8")
    print(output)
