"""Gera comparacao.html com capturas locais e o vídeo, quando disponível.

python -B tools/rc13_presentation.py
python -B tools/rc13_presentation.py --final
"""
import argparse
import base64
import hashlib
from io import BytesIO
import json
from pathlib import Path
import re

from PIL import Image, features


ROOT = Path(__file__).resolve().parents[1] / "analysis/rc13"
FULL = (0, 0, 1920)


def data_uri(kind, raw):
    return "data:" + kind + ";base64," + base64.b64encode(raw).decode("ascii")


def encode(image):
    buffer = BytesIO()
    if features.check("webp"):
        image.save(buffer, "WEBP", lossless=True, method=1)
        return data_uri("image/webp", buffer.getvalue())
    image.save(buffer, "PNG")
    return data_uri("image/png", buffer.getvalue())


def report(folder):
    result = json.loads((folder / "report.json").read_text(encoding="utf8"))
    if result.get("ok") is False:
        raise ValueError(f"Ensaio reprovado em {folder}")
    return result


def capture(folder, tick, expected=None):
    path = folder / "harness" / f"frame_{tick:06d}.ppm"
    raw = path.read_bytes()
    if expected and hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError(f"Captura diferente da registrada em {path}")
    with Image.open(BytesIO(raw)) as image:
        if image.size != (1920, 1080) or image.mode != "RGB":
            raise ValueError(f"Formato inesperado em {path}")
        return image.copy()


def item(title, tick, note, originals, box=FULL):
    x, y, w = box
    h = w * 9 // 16
    if w % 16 or not (0 <= x < x + w <= 1920 and 0 <= y < y + h <= 1080):
        raise ValueError(f"Recorte inválido em {title}")
    pictures = [encode(im.crop((x, y, x+w, y+h))) for im in originals]
    if len(set(pictures)) != len(originals):
        raise ValueError(f"Capturas idênticas em {title}")
    thumb = originals[1].crop((x, y, x+w, y+h)).resize((160, 90), Image.Resampling.LANCZOS)
    return dict(title=title, tick=tick, note=note, width=w, height=h, pictures=pictures, thumb=encode(thumb))


def collect(root, final):
    preview = []

    def choose(folder, fallback, title):
        delivery = root / "entrega" / folder
        if (delivery / "report.json").is_file():
            return delivery
        if final:
            raise FileNotFoundError(delivery / "report.json")
        preview.append(title)
        if (root / folder / "report.json").is_file():
            return root / folder
        return root / fallback

    title = choose("ui/titulo", "ui/p2titulo", "título")
    pause = choose("ui/pausa", "ui/p2pausa", "pausa")
    before = root / "totem/rc12"
    after = choose("totem/final", "totem/p2", "câmera")
    filters = root / "projecao/game-auto"
    tests = {p: report(p) for p in (title, pause, after)}
    if not preview:
        digests = {r.get("exe_sha256", "") for r in tests.values()}
        if len(digests) != 1 or not re.fullmatch("[a-f0-9]{64}", next(iter(digests))):
            raise ValueError("Os três relatórios de entrega precisam identificar o mesmo executável por SHA-256")
        if not all(r.get("ok") is True for r in tests.values()):
            raise ValueError("Os três ensaios de entrega precisam estar aprovados")
    camera = [report(before), tests[after]]
    path = after / "totem.mp4"
    if final and (not path.is_file() or "video" not in camera[1]):
        raise FileNotFoundError(f"Vídeo ou relatório de vídeo ausente em {after}")
    comparison = camera[1]["comparison"]
    if not comparison["same_pad"] or comparison["max_player_delta"] != 0:
        raise ValueError("A comparação de câmera exige comandos e posições idênticos")
    rows = []
    for tick, title_text, note in (
        (3260, "Sob as folhas", "Acompanhe a passagem por baixo da copa. Compare a vista do chão e a posição do personagem na tela."),
        (3360, "Atrás do tronco", "Observe o centro da imagem quando o tronco fica entre a câmera e o personagem."),
        (3540, "Giro sob o galho", "Durante o giro, compare quanto do cenário e do personagem permanece à vista abaixo do galho."),
        (3640, "Junto à parede", "Na quina, observe a distância entre a câmera, a parede e os pés do personagem."),
        (3800, "Limite do cenário", "Observe a abertura roxa no canto inferior esquerdo da RC12. A posição registrada do personagem é a mesma nas duas versões."),
    ):
        pictures = [capture(p, tick, r["frames"][str(tick)]) for p, r in zip((before, after), camera)]
        rows.append(item(title_text, tick, note, pictures))

    interface = []
    for folder, sub, tick, crops in (
        (title, "titulo", 1530, (
            ("Tela de título", (384, 23, 1152), "Compare a curva das letras amarelas e as espirais em cinza no fundo do logotipo."),
            ("Letras do logotipo", (656, 220, 688), "Siga o contorno amarelo do nome em vermelho e a sombra sob as letras."),
        )),
        (pause, "pausa-bees", 5400, (
            ("Totem Hokum", (425, 118, 960), "Compare os traços do rosto e os contornos da ilustração no menu de pausa."),
            ("Fruta Wumpa", (380, 124, 320), "Observe o encontro das folhas com a fruta e o anel à direita da casca."),
            ("Cristal", (344, 548, 496), "Observe as linhas diagonais e as zonas claras nas laterais do cristal."),
        )),
    ):
        test = tests[folder]
        if test.get("comparison") != "RC12/RC13":
            raise ValueError(f"Falta a comparação de contornos em {folder}")
        hashes = test["frames"][str(tick)]["images"]
        originals = [capture(folder / sub / name, tick, hashes[name]) for name in ("antes", "depois")]
        for label, box, note in crops:
            interface.append(item(label, tick, note, originals, box))

    textures = []
    test = report(filters)
    if not test["same_positions"] or not test["same_camera"] or test["texture_scale"] != "auto":
        raise ValueError("Os três filtros precisam usar a mesma trajetória, câmera e escala automática")
    for tick, label, box, note in (
        (3380, "Folhas inclinadas", (110, 28, 320), "Compare as diagonais verdes da folhagem. O filtro bicúbico suaviza as transições e o nítido acentua as bordas."),
        (3300, "Borda da folha", (90, 582, 320), "Observe a borda da folha contra o tronco e as faixas de verde sobre a superfície."),
        (3480, "Textura da grama", (1600, 900, 320), "Na grama, o efeito é discreto. Os filtros atuam quando o jogo amplia as texturas."),
    ):
        images = [capture(filters / key, tick) for key in ("bilinear", "bicubic", "sharp")]
        textures.append(item(label, tick, note, images, box))

    video = None
    if path.is_file() and "video" in camera[1]:
        info = camera[1]["video"]
        raw = path.read_bytes()
        if raw[4:8] != b"ftyp" or len(raw) < 1024 or path.name != info["file"]:
            raise ValueError(f"Vídeo inválido em {path}")
        video = dict(src=data_uri("video/mp4", raw), fps=info["fps"], frames=info["frames"])
    return dict(camera=rows, interface=interface, filters=textures, video=video,
                common=comparison["common"], preview=preview)


HTML = r"""<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="dark">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; media-src data:; style-src 'unsafe-inline'; script-src 'unsafe-inline'">
<title>Crash Twinsanity · Comparação visual da RC13</title>
<style>
:root{color-scheme:dark;--ink:#f5f2e9;--muted:#b8c4c6;--slate:#182327;--edge:#344448;--gold:#ffd26c;--mint:#82e0cc;--pos:36%}
*{box-sizing:border-box}
body{margin:0;color:var(--ink);background:#0e171b;font:16px/1.5 "Segoe UI",system-ui,sans-serif}
button,select,input{font:inherit}
button,select{cursor:pointer;color:inherit;border:1px solid transparent;background:none;border-radius:.55rem;padding:.6rem .95rem;font-weight:600}
button:hover,select:hover{background:#253337}
button:focus-visible,select:focus-visible,video:focus-visible{outline:3px solid var(--mint);outline-offset:3px}
[hidden]{display:none!important}
main{max-width:1296px;margin:auto;padding:0 clamp(16px,4vw,52px) 24px}
header,.flex,.tools,.nav,#heading{display:flex;align-items:center;gap:12px;flex-wrap:wrap}
header{padding:22px 0;border-bottom:1px solid var(--edge);gap:10px}
.brand{font-size:.95rem;font-weight:750;letter-spacing:.085em;text-transform:uppercase}
.mark{width:26px;height:26px;border-radius:50%;background:linear-gradient(90deg,var(--gold) 44%,transparent 44% 56%,var(--mint) 56%);transform:rotate(18deg)}
.release{font:600 .79rem Consolas,monospace;color:var(--muted);letter-spacing:.08em;margin-left:auto}
#heading{justify-content:space-between;margin:28px 0 22px}
h1,h2,p{margin:0}h1{font-size:clamp(2rem,4vw,3.4rem);letter-spacing:-.05em;line-height:1.1}
.nav{background:#121d21;border:1px solid var(--edge);border-radius:.8rem;padding:4px;gap:2px}
.nav button[aria-pressed=true]{color:#1b211f;background:var(--gold)}
#preview{color:var(--gold);margin-bottom:18px}
.grid{display:grid;grid-template-columns:minmax(0,1fr) 265px;gap:24px;align-items:start}
.stage{position:relative;width:100%;aspect-ratio:16/9;isolation:isolate;border-radius:12px;overflow:hidden;background:#050909;user-select:none}
.stage:focus-within{outline:3px solid var(--mint);outline-offset:4px}
.stage img{position:absolute;inset:0;width:100%;height:100%;pointer-events:none}
#a{clip-path:inset(0 calc(100% - var(--pos)) 0 0)}
#slider{appearance:none;-webkit-appearance:none;position:absolute;inset:0;width:100%;height:100%;opacity:0;margin:0;cursor:ew-resize;touch-action:pan-y}
#slider::-webkit-slider-thumb{appearance:none;width:1px;height:1px}
#slider::-moz-range-thumb{width:1px;height:1px;border:0}
.rail{position:absolute;inset:0 auto 0 var(--pos);width:2px;transform:translateX(-50%);background:#fff;box-shadow:0 0 4px #000;pointer-events:none}
.rail svg{position:absolute;top:50%;left:50%;transform:translate(-50%,-50%);width:42px;filter:drop-shadow(0 2px 6px #0008)}
.edge .rail{display:none}
.tools{justify-content:space-between;margin:13px 0 20px;gap:6px}
.tools button,.tools select{display:flex;align-items:center;justify-content:center;gap:7px;border-color:var(--edge);font-size:.88rem;padding:9px 14px;min-height:44px}
.tools button[aria-pressed=true]{background:#243337;border-color:var(--mint)}
.tag{font-weight:780;color:var(--gold)}.tag.right{color:var(--mint)}
#divide{color:var(--muted);font-variant-numeric:tabular-nums}
#scene{font-size:clamp(1.4rem,2.6vw,2rem);letter-spacing:-.035em;line-height:1.25}
.meta{font:500 .83rem/1.5 Consolas,monospace;color:var(--mint)}
#caption{margin-top:8px;color:#d6dfe0;max-width:72ch}
#railTitle{font-size:.78rem;font-weight:750;color:var(--muted);letter-spacing:.13em;text-transform:uppercase;margin-bottom:10px}
#choices{display:grid;gap:7px}
#choices button{text-align:left;display:flex;align-items:center;gap:12px;min-width:0;padding:7px}
#choices button[aria-pressed=true]{background:#203136;border-color:var(--mint)}
#choices img{width:78px;aspect-ratio:16/9;border-radius:4px}
#choices strong{display:block;font-size:.94rem;line-height:1.25}
#choices small{display:block;font-size:.78rem;font-weight:400;color:var(--muted);margin-top:3px}
.help{color:var(--muted);font-size:.9rem;margin:18px 0 10px}
select{background:var(--slate);max-width:100%}
label{font-size:.86rem;color:var(--muted)}
.picker{display:flex;flex-direction:column;gap:5px;margin-bottom:18px}
footer{border-top:1px solid var(--edge);margin-top:25px;padding-top:16px;color:var(--muted);font-size:.88rem}
video{display:block;width:100%;max-height:70vh;background:#000;border-radius:12px;margin-bottom:14px}
@media(max-width:900px){
 .grid{display:flex;flex-direction:column;gap:16px}
 article,aside{width:100%}
 #choices{display:flex;gap:8px;overflow-x:auto;padding:5px 4px 12px}
 #choices button{flex-direction:column;text-align:left;align-items:start;width:145px;flex-shrink:0;gap:7px}
 #choices img{width:100%}
 #railTitle{margin:0}.picker{margin-top:0;max-width:300px}.help{margin:10px 0}
 #heading{margin:22px 0 16px}
}
@media(max-width:520px){
 header{padding:15px 0}.brand{font-size:.78rem}.release{font-size:.7rem}
 .nav{width:100%;display:flex;flex-wrap:wrap;justify-content:space-between}
 .nav button{font-size:.87rem;padding:.62rem .34rem;flex:1}
 .tools button{font-size:.8rem;padding:7px 8px}
 #choices button{width:120px}#choices strong{font-size:.85rem}
 .tools{margin:10px 0 14px} #heading{gap:16px}.rail svg{width:34px}
}
@media(forced-colors:active){button[aria-pressed=true],.rail{outline:2px solid Highlight}.mark{display:none}}
</style>
</head>
<body>
<main>
<header><span class="mark" aria-hidden="true"></span><span class="brand">Crash Twinsanity</span><span class="release">PC &nbsp; / &nbsp; RC13</span></header>
<div id="heading">
<h1>Antes e depois</h1>
<nav class="nav" aria-label="Comparações">
<button data-group="camera">Câmera</button>
<button data-group="interface">Interface</button>
<button data-group="filters">Filtros</button>
<button data-group="video" hidden>Vídeo</button>
</nav>
</div>
<noscript>Ative o JavaScript local para comparar as capturas.</noscript>
<p id="preview" hidden></p>
<div id="compare" class="grid">
<article>
<div class="stage" id="stage">
<img id="b" alt="" draggable="false"><img id="a" alt="" draggable="false">
<div class="rail" aria-hidden="true"><svg viewBox="0 0 40 40"><circle cx="20" cy="20" r="19" fill="#ffd26c"/><path d="M15 14l-6 6 6 6M25 14l6 6-6 6" fill="none" stroke="#172124" stroke-linecap="round" stroke-linejoin="round" stroke-width="2.6"/></svg></div>
<input type="range" id="slider" min="0" max="100" step="1" value="36" aria-label="Posição da divisória" aria-describedby="help caption">
</div>
<div class="tools" role="group" aria-label="Exibição das capturas">
<button data-value="100"><span class="tag">A</span><span id="left"></span></button>
<button id="divide" data-value="50">50 / 50</button>
<button data-value="0"><span class="tag right">B</span><span id="right"></span></button>
</div>
<div aria-live="polite" aria-atomic="true">
<div class="flex"><h2 id="scene"></h2><span id="frame" class="meta"></span></div>
<p id="caption"></p>
</div>
</article>
<aside>
<div class="picker" id="picker" hidden>
<label for="pair">Filtros em comparação</label>
<select id="pair">
<option value="01">Bilinear e bicúbico</option>
<option value="02">Bilinear e nítido</option>
<option value="12">Bicúbico e nítido</option>
</select>
</div>
<h2 id="railTitle"></h2>
<div id="choices" role="group" aria-labelledby="railTitle"></div>
<p id="help" class="help">Arraste a divisória ou use as setas do teclado. Escolha A ou B para ver uma captura inteira.</p>
</aside>
</div>
<section id="movie" hidden>
<video controls playsinline preload="none" aria-label="Percurso de validação em Doc Amok, sem áudio"></video>
<h2>Doc Amok em movimento</h2>
<p id="movieInfo" class="help"></p>
</section>
<footer id="context"></footer>
</main>
<script>
const data = __DATA__
const node = id => document.getElementById(id)
const groups = document.querySelectorAll('[data-group]')
const modes = document.querySelectorAll('[data-value]')
const slider = node('slider')
const names = ['Bilinear','Bicúbico','Nítido']
const description = {
 camera:['Doc Amok', 'RC12 e RC13 receberam os mesmos comandos. A posição registrada do personagem coincidiu nas '+data.common+' amostras do percurso.'],
 interface:['Menus do jogo','Os dois lados usam o mesmo executável e a mesma resolução. Apenas o tratamento de contornos da interface muda.'],
 filters:['Doc Amok','Teste dos filtros durante o desenvolvimento da RC13, com renderização em 4×, texturas no modo automático e a mesma trajetória. Os recortes foram ampliados para facilitar a leitura.'],
 video:['','Vídeo local de validação da RC13. O registro contém apenas o trecho testado.']
}
let current='camera'
const selected={camera:0,interface:0,filters:0}
function split(value){
 slider.value=value
 const n=+slider.value
 node('stage').style.setProperty('--pos',n+'%')
 node('stage').classList.toggle('edge',n===0||n===100)
 slider.setAttribute('aria-valuetext',n+'% '+node('left').textContent+' e '+(100-n)+'% '+node('right').textContent)
 modes.forEach(b=>b.setAttribute('aria-pressed',+b.dataset.value===n))
}
function show(i){
 selected[current]=i
 const row=data[current][i]
 const [a,b]=current==='filters'?Array.from(node('pair').value,Number):[0,1]
 const labels=current==='camera'?['RC12','RC13']:current==='interface'?['Sem ajuste','Com ajuste']:[names[a],names[b]]
 node('a').src=row.pictures[a]
 node('b').src=row.pictures[b]
 node('left').textContent=labels[0]
 node('right').textContent=labels[1]
 node('scene').textContent=row.title
 node('frame').textContent='Quadro '+row.tick+' · '+(row.width===1920?'Tela':'Recorte')+' de '+row.width+' × '+row.height+' px'
 node('caption').textContent=row.note
 slider.setAttribute('aria-label','Divisória em '+row.title+'. À esquerda, '+labels[0]+'. À direita, '+labels[1]+'.')
 Array.from(node('choices').children).forEach((el,j)=>el.setAttribute('aria-pressed',j===i))
 split(slider.value)
}
function choose(group){
 current=group
 const movie=group==='video'
 groups.forEach(b=>b.setAttribute('aria-pressed',b.dataset.group===group))
 node('compare').hidden=movie
 node('movie').hidden=!movie
 node('context').textContent=description[group][1]
 const video=document.querySelector('video')
 if(movie){
   if(!video.hasAttribute('src'))video.src=data.video.src
   node('movieInfo').textContent=data.video.frames+' quadros capturados a '+data.video.fps+' quadros por segundo, sem áudio.'
   return
 }
 video.pause()
 node('picker').hidden=group!=='filters'
 node('railTitle').textContent=description[group][0]
 node('choices').replaceChildren()
 data[group].forEach((row,i)=>{
    const button=document.createElement('button')
    const thumb=new Image()
    thumb.alt=''
    thumb.src=row.thumb
    const text=document.createElement('span')
    const title=document.createElement('strong')
    const meta=document.createElement('small')
    title.textContent=row.title
    meta.textContent='Quadro '+row.tick
    text.append(title,meta)
    button.append(thumb,text)
    button.addEventListener('click',()=>show(i))
    node('choices').append(button)
 })
 show(selected[group])
}
slider.addEventListener('input',()=>split(slider.value))
modes.forEach(b=>b.addEventListener('click',()=>split(b.dataset.value)))
groups.forEach(b=>b.addEventListener('click',()=>choose(b.dataset.group)))
node('pair').addEventListener('change',()=>show(selected.filters))
if(data.preview.length){
 node('preview').hidden=false
 node('preview').textContent='Capturas preliminares de '+new Intl.ListFormat('pt-BR').format(data.preview)+'.'
}
if(data.video)document.querySelector('[data-group=video]').hidden=false
choose('camera')
</script></body></html>
"""


def make(root, final=False):
    payload = collect(root, final)
    output = root / "comparacao.html"
    body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    output.write_text(HTML.replace("__DATA__", body), encoding="utf8")
    print(output, output.stat().st_size, "bytes", "vídeo" if payload["video"] else "sem vídeo",
          "prévia" if payload["preview"] else "capturas finais")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rc", type=Path, nargs="?", default=ROOT)
    parser.add_argument("--final", action="store_true", help="Exige as capturas finais e o vídeo do percurso.")
    args = parser.parse_args()
    make(args.rc, args.final)
