"""Build an offline A/B viewer from actual render captures. No game art in the source tree."""
import argparse
import base64
import io
import json
from pathlib import Path

from PIL import Image


def encode(path, crop):
    data = io.BytesIO()
    with Image.open(path) as frame:
        if frame.size != (1920, 1080) or frame.mode != "RGB":
            raise ValueError(f"Capture format changed at {path}")
        frame.crop(crop).save(data, "WEBP", lossless=True, method=4)
    return "data:image/webp;base64," + base64.b64encode(data.getvalue()).decode("ascii")


def pairs(rc, reference, preview):
    rows = []

    def row(scene, tick, title, text, box, before="before", after="hd", labels=("Anterior · 2×", "Remaster HD · 4×")):
        def source(label):
            if label == "reference":
                folder = reference
            elif label.startswith("sombra/"):
                folder = rc / label
            else:
                folder = rc / "detalhes" / scene / label
            return folder / "harness" / f"frame_{tick:06d}.ppm"
        left, right = source(before), source(after)
        if preview and not (left.exists() and right.exists()):
            return
        if left.read_bytes() == right.read_bytes():
            raise ValueError(f"Identical images in {scene} at {tick}")
        x, y, width = box
        height = width * 9 // 16
        crop = (x, y, x + width, y + height)
        if not (0 <= x < crop[2] <= 1920 and 0 <= y < crop[3] <= 1080):
            raise ValueError(f"Invalid crop in {scene}")
        rows.append(dict(name=title, note=text, tick=f"{tick:,}".replace(",", "."), labels=labels,
                         left=encode(left, crop), right=encode(right, crop), width=width, height=height))

    row("praia", 2668, "Praia", "Observe as pontas do cabelo, os dedos e as solas dos tênis. O jogo desenha a cena em 4× e combina os pixels ao reduzir a imagem para a tela.", (560, 574, 800))
    row("praia", 2668, "Totem", "A diagonal de pedra, a vegetação ao fundo e a silhueta da gaivota mostram o efeito da resolução maior nas bordas finas.", (960, 0, 960))
    row("gruta", 36465, "Gruta", "A luz de preenchimento é sutil. Procure a diferença na cabeça de Cortex e nas patas de Crash junto à porta. A fumaça e a madeira mantêm a iluminação da cena.", (520, 455, 880),
        after="normal", labels=("Sem preenchimento", "Com preenchimento"))
    row("trilha", 9364, "Trilha", "A legenda agora fica acima da dica de deslizar. A fonte, os símbolos dos botões e a fala continuam na mesma cena.", (240, 270, 1440),
        before="reference", after="normal", labels=("Antes", "Legenda reposicionada"))
    row("fazenda", 101590, "Fazenda", "Na corrida contra o relógio, a fala de Cortex deixa o placar e o tempo livres.", (240, 270, 1440),
        before="reference", after="normal", labels=("Antes", "Legenda reposicionada"))
    row("portal", 165408, "Laboratório", "Compare o personagem contra as placas escuras do piso. A luz respeita a orientação das superfícies e o tom de cada material.", (440, 364, 1040),
        after="normal", labels=("Sem preenchimento", "Com preenchimento"))
    row("navio", 193953, "Navio", "A sombra do salto fica no chão. A correção poupa as faces verticais do cenário que antes recebiam a mesma projeção.", (560, 630, 800),
        before="sombra/0", after="sombra/1", labels=("Projeção anterior", "Projeção corrigida"))
    row("dirigivel", 238635, "Dirigível", "A instrução usa duas linhas curtas para preservar a leitura do contador na lateral direita.", (240, 270, 1440),
        before="reference", after="normal", labels=("Antes", "Dica encurtada"))
    return rows


HTML = """<!doctype html>
<html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Crash Twinsanity · Antes e depois</title>
<style>
*{box-sizing:border-box}body{margin:0;color:#faf8f1;background:#10141a;font-family:'Segoe UI',system-ui,sans-serif}
main{width:min(1320px,94vw);margin:0 auto;padding:clamp(16px,4vh,60px) 0 28px}
header,footer,.row,nav{display:flex;align-items:center;justify-content:space-between;gap:12px}
header{border-bottom:1px solid #394049;padding-bottom:16px}
small,aside,footer,button{font:600 13px 'Segoe UI',system-ui,sans-serif}
small{color:#ffbe53;letter-spacing:2px;text-transform:uppercase}h1{font-size:clamp(22px,3.5vw,40px);letter-spacing:-1px;margin:.16em 0 0}
aside,footer{color:#b0beca}nav{justify-content:flex-start;overflow-x:auto;margin:14px 0;gap:8px;padding:4px}
button{background:#232b34;color:#e2e7ec;border:none;white-space:nowrap;cursor:pointer;padding:10px 15px;border-radius:7px}
button:hover{background:#384450}button[aria-current=true]{color:#211c11;background:#ffc259}
button:focus-visible,#compare:focus-within{outline:3px solid #8cdcff;outline-offset:2px}
#compare{position:relative;overflow:hidden;aspect-ratio:16/9;width:100%;border-radius:9px;isolation:isolate;background:#07090c;--pos:50%}
img,#handle,input{position:absolute;inset:0;width:100%;height:100%;object-fit:contain;pointer-events:none;user-select:none}
#left{clip-path:inset(0 calc(100% - var(--pos)) 0 0)}#handle{width:2px;background:white;left:var(--pos);transform:translateX(-50%);box-shadow:0 1px 5px #000b}
#handle:after{position:absolute;top:50%;left:50%;transform:translate(-50%,-50%);border-radius:50%;background:#faf8f1;color:#10141a;content:'↔';font:700 22px/42px system-ui;text-align:center;width:42px;box-shadow:0 1px 5px #0006}
#compare input{opacity:0;cursor:ew-resize;pointer-events:auto;touch-action:pan-y;margin:0}
label{position:absolute;top:12px;padding:6px 10px;background:#0a101ae6;font-size:13px;font-weight:600;border-radius:5px;pointer-events:none}
#l{left:12px}#r{right:12px;color:#ffce7d}.row{margin:14px 0 12px;align-items:flex-start}
p{font-size:clamp(15px,1.35vw,19px);margin:0;line-height:1.5;max-width:74ch}footer{border-top:1px solid #394049;padding-top:13px}
@media(min-width:851px){main{width:min(1320px,94vw,max(800px,calc(177.77vh - 536px)));padding:20px 0 12px}header{padding-bottom:10px}nav{margin:9px 0}h1{font-size:32px}}
@media(max-width:850px){nav{flex-wrap:wrap;overflow:visible;gap:6px;padding:0}button{padding:10px}}
@media(max-width:650px){header,footer,.row{align-items:flex-start;flex-direction:column}label{font-size:10px;padding:5px 6px;top:8px}
#l{left:8px}#r{right:8px}#handle:after{width:30px;line-height:30px;font-size:17px}nav button{flex:1 0 auto}}
</style>
<main>
<header><div><small>Crash Twinsanity · Remaster HD</small><h1>Antes e depois</h1></div><aside id="count"></aside></header>
<nav aria-label="Trechos do jogo"></nav>
<section id="compare" aria-label="Imagens sobrepostas"><img id="right" alt=""><img id="left" alt="">
<div id="handle"></div><label id="l" for="split"></label><label id="r" for="split"></label>
<input id="split" type="range" min="0" max="100" value="50" aria-label="Porcentagem da imagem anterior"></section>
<div class="row"><p id="note" aria-live="polite"></p><button id="next">Próxima imagem →</button></div>
<footer><span>Arraste a divisória ou use as setas do teclado para comparar.</span><span id="meta"></span></footer></main>
<script>
const all=__ROWS__, el=id=>document.getElementById(id), nav=document.querySelector('nav');
let current=0;
function split(){el('compare').style.setProperty('--pos',el('split').value+'%')}
function show(i){
 current=i; const item=all[i];
 for (const key of ['left','right']) {el(key).src=item[key];el(key).alt=item.name+' · '+item.labels[key==='left'?0:1]}
 el('l').textContent=item.labels[0];el('r').textContent=item.labels[1];el('note').textContent=item.note;
 el('count').textContent=(i+1)+' / '+all.length+'  ·  '+item.name;
 el('meta').textContent='Ciclo '+item.tick+'  ·  Recorte de '+item.width+' × '+item.height+' px';
 [...nav.children].forEach((b,j)=>b.setAttribute('aria-current',String(i===j)));
 if(nav.scrollWidth>nav.clientWidth) nav.children[i].scrollIntoView({block:'nearest',inline:'nearest'});
 el('split').value=50;split();
}
all.forEach((o,i)=>{const b=document.createElement('button');b.textContent=o.name;b.onclick=()=>show(i);nav.append(b)});
el('split').oninput=split;el('next').onclick=()=>show((current+1)%all.length);show(0)
</script></html>"""


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("rc", type=Path)
    p.add_argument("--reference", type=Path, default=Path("analysis/rc07/arte43"))
    p.add_argument("--preview", action="store_true")
    args = p.parse_args()
    entries = pairs(args.rc, args.reference, args.preview)
    if not entries:
        p.error("Nenhum par pronto")
    target = args.rc / ("preview.html" if args.preview else "Comparar remaster.html")
    target.write_text(HTML.replace("__ROWS__", json.dumps(entries, ensure_ascii=False, separators=(",", ":"))),
                      encoding="utf8")
    print(target, len(entries), target.stat().st_size)


if __name__ == "__main__":
    main()
