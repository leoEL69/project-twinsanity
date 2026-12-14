"""Compara a câmera nas quinas em dois trechos gravados, com reprodução local sincronizada."""
import argparse
import base64
from io import BytesIO
import json
from pathlib import Path

import numpy as np
from PIL import Image

from campaign_start import sha256
from test_camera_remaster import measure_axes
from test_camera_exit import excursion
import test_rc09_scenes as scenes
import test_remaster_stages as stages


KEYS = tuple(range(3159, 3301, 3))
ROUTES = ("batente", "corredor")
PAGE_NAME = "Câmera em movimento.html"
SIZE = (768, 432)


def capture(exe, out, iso, reference="rc08"):
    out.mkdir(parents=True)
    report = dict(ok=False, exe_sha256=sha256(exe), embedded=not iso, routes={})
    file = out / "report.json"
    for name in ROUTES:
        original = stages.CASES[name]
        results = {}
        route = report["routes"][name] = dict(runs=results)
        try:
            stages.CASES[name] = (*original[:-1], KEYS)
            report["reference"] = reference
            for mode, corners in (("antes", {"rc08": "0", "rc09": "9", "rc10": "10"}[reference]), ("depois", "1")):
                print("Capturando", name, mode, flush=True)
                folder = out / name / mode
                options = dict(TE_CAMERA_REMASTER="1", TE_CAMERA_CORNERS=corners, TE_CAMERA_TRACE="1")
                run = stages.play(exe, folder, name, options, iso=iso)
                checks, _, hashes = scenes.inspect(folder, KEYS[-1]+2, "stage.padlog")
                flags = {"10":65576, "9":168, "0":104, "1":40}[corners]
                checks["checks"]["camera"] = checks["camera_host"] == [
                    f"mode=1 deterministic=1 speedrun=0 flags={flags}"]
                checks["checks"]["keys"] = [int(k) for k, v in hashes.items() if int(v, 16)] == list(KEYS)
                checks["checks"]["probes"] = run["trace"] == checks["trace"]
                results[mode] = dict(options=options, capture=run["frames"], stats=checks)
                if reference == "rc10":
                    lines = (folder / "game.log").read_bytes().splitlines()
                    results[mode]["axes"] = measure_axes(lines)
                    results[mode]["turn"] = excursion(lines)
                file.write_text(json.dumps(report, indent=2), encoding="utf8")
        finally:
            stages.CASES[name] = original
        old, new = (results[k]["stats"] for k in ("antes", "depois"))
        same = {k: old[k] == new[k] for k in ("trace", "player_direction", "camera_position",
                                             "camera_direction", "pad", "profile", "state", "audio", "frames")}
        same.update(antes=all(old["checks"].values()), depois=all(new["checks"].values()))
        route.update(checks=same, ok=all(same.values()))
        file.write_text(json.dumps(report, indent=2), encoding="utf8")
        print(name, same, flush=True)
    report["unchanged"] = sha256(exe) == report["exe_sha256"]
    report["ok"] = report["unchanged"] and all(r["ok"] for r in report["routes"].values())
    file.write_text(json.dumps(report, indent=2), encoding="utf8")
    stages.require(report["ok"], f"Divergência de reprodução em {file}")
    return report


def build(out, report):
    stages.require(report["ok"], "Capturas incompletas ou trajetórias diferentes")
    images, index, clips = [], {}, {}
    for name in ROUTES:
        route = report["routes"][name]
        frames = []
        for key in KEYS:
            pair, pixels = [], []
            for mode in ("antes", "depois"):
                record = route["runs"][mode]["capture"][str(key)]
                file = out / name / mode / "harness" / record["file"]
                digest = sha256(file)
                stages.require(digest == record["sha256"], f"Quadro alterado em {file}")
                with Image.open(file) as source:
                    pixels.append(np.asarray(source))
                    if digest not in index:
                        small = source.resize(SIZE, Image.Resampling.LANCZOS)
                        data = BytesIO()
                        small.save(data, format="WEBP", quality=89, method=4)
                        index[digest] = len(images)
                        images.append(base64.b64encode(data.getvalue()).decode("ascii"))
                pair.append(index[digest])
            delta = np.abs(pixels[0].astype(np.int16) - pixels[1])
            frames.append(dict(key=key, pair=pair, mad=float(delta.mean()),
                               pixels=int(np.count_nonzero(np.any(delta, axis=2)))))
        changed = [f["key"] for f in frames if f["pixels"]]
        route.update(changed=changed, samples=len(frames),
                     peak=max(frames, key=lambda f: f["mad"])["key"] if changed else None)
        clips[name] = frames
        print(name, len(changed), "pares diferentes em", len(frames), "pico", route["peak"], flush=True)
    page = out / PAGE_NAME
    # The peak includes every follow camera draw. The WebP preview itself
    # samples one in three frames and can miss a brief reversal.
    angles = {}
    if report.get("reference") == "rc10":
        for name, route in report["routes"].items():
            angles[name] = [route["runs"][side]["turn"]["half_second_deg"] for side in ("antes", "depois")]
    payload = json.dumps(dict(images=images, clips=clips, angles=angles), separators=(",", ":"))
    page.write_text(HTML.replace("__FRAMES__", payload), encoding="utf8")
    report["page"] = dict(file=page.name, width=SIZE[0], height=SIZE[1], encoded=len(images),
                          fps=60 // (KEYS[1] - KEYS[0]), sha256=sha256(page))
    (out / "report.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    print(page, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, required=True)
    parser.add_argument("--iso", type=Path)
    parser.add_argument("--reference", choices=("rc08","rc09","rc10"), default="rc08")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    out = args.out.resolve()
    build(out, capture(args.exe.resolve(strict=True), out, args.iso, args.reference))


HTML = r"""<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="dark">
<title>Crash Twinsanity · Câmera em movimento</title>
<style>
*{box-sizing:border-box}
:root{--bg:#10141a;--fg:#faf8f1;--sub:#b7c3ce;--line:#36404a;--amber:#ffbe53;--mint:#89e4cb}
body{margin:0;background:var(--bg);color:var(--fg);font:15px "Segoe UI",system-ui,sans-serif}
main{width:min(1552px,94vw);margin:auto;padding:clamp(18px,4vh,55px) 0 24px}
header,figcaption,nav,.controls,.row,.transport,.speed,button,footer{display:flex;align-items:center}
header,.row,figcaption,footer{justify-content:space-between;gap:12px}
header{flex-wrap:wrap;padding-bottom:18px;border-bottom:1px solid var(--line)}
.eyebrow{font-size:12px;font-weight:700;color:var(--amber);letter-spacing:2.1px;text-transform:uppercase}
h1{font-size:clamp(25px,3.1vw,44px);letter-spacing:-.04em;line-height:1.1;margin:6px 0 0}
button{font:600 14px "Segoe UI",system-ui,sans-serif;gap:8px;justify-content:center;
 color:var(--fg);cursor:pointer;border:1px solid var(--line);background:#1a212a;border-radius:8px;
 padding:0 15px;height:40px;white-space:nowrap}
button:disabled{opacity:.45;cursor:default}
button:not(:disabled):hover{background:#303c49}
button:focus-visible,input:focus-visible{outline:3px solid var(--mint);outline-offset:4px}
button[aria-pressed=true],#play{background:var(--amber);border-color:var(--amber);color:#19170f}
button[aria-pressed=true]:hover,#play:hover{background:#ffcc73}
nav,.speed,.transport{gap:6px}nav button{min-width:105px}
.views{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px;margin:18px 0 22px}
figure{margin:0}figcaption{margin-bottom:9px;color:var(--sub);font-size:14px}
strong{color:var(--fg);font-size:18px;letter-spacing:-.03em}
figure:last-child strong{color:var(--mint)}
canvas{display:block;width:100%;aspect-ratio:16/9;background:#07090c;border-radius:8px;outline:1px solid #ffffff15}
.controls{gap:20px;flex-wrap:wrap}
.transport .icon{width:40px;padding:0}
#play{min-width:124px}
svg{width:17px;height:17px;fill:currentColor;flex:none}
.timeline{flex:1;min-width:220px;position:relative;padding:0 9px}
#marks{display:flex;gap:2px;height:14px;align-items:flex-end;pointer-events:none}
#marks i{background:var(--amber);flex:1;border-radius:2px 2px 0 0}
input{display:block;accent-color:var(--amber);cursor:pointer;width:calc(100% + 18px);margin:0 -9px;height:22px}
output,.speed button{font-variant-numeric:tabular-nums}
output{min-width:128px;text-align:center;color:var(--fg);font-size:14px}
.speed button{min-width:58px;padding:0 9px}
.row{margin:18px 0 20px;flex-wrap:wrap}.row button{background:transparent;color:var(--amber)}
#status{color:var(--sub);font-size:14px}
footer{border-top:1px solid var(--line);padding-top:15px;color:var(--sub);font-size:13px;flex-wrap:wrap}
kbd{font:inherit;color:var(--fg)}
@media(max-width:970px){
 .timeline{order:-1;flex-basis:100%}.controls{justify-content:space-between;gap:12px}
 .views{gap:10px}.row{margin-top:15px}figcaption{font-size:12px}
}
@media(max-width:610px){
 main{padding-top:14px}header{padding-bottom:12px}nav,nav button{flex:1}nav{min-width:100%}
 .views{grid-template-columns:1fr;margin:10px 0}figcaption{margin-bottom:5px}strong{font-size:15px}
 .speed button{min-width:47px}#play{min-width:108px;padding:0 8px}
 output{order:2;flex-basis:100%}footer span:last-child{display:none}
}
@media(max-height:750px) and (min-width:971px){
 main{width:min(94vw,calc((100vh - 314px)*3.55 + 16px));min-width:900px;padding:14px 0}
 h1{font-size:30px}.views{margin:10px 0 15px}.row{margin:10px 0}header{padding-bottom:12px}
}
</style>
</head>
<body>
<main>
 <header>
  <div><div class="eyebrow">Crash Twinsanity</div><h1>Câmera em movimento</h1></div>
  <nav aria-label="Escolha o percurso">
   <button data-route="batente" aria-pressed="true">Batente</button>
   <button data-route="corredor" aria-pressed="false">Corredor</button>
  </nav>
 </header>
 <div class="views">
  <figure><figcaption><strong>Antes</strong><span id="earlier">Ajuste anterior</span></figcaption>
   <canvas width="768" height="432" aria-label="Visão anterior da câmera"></canvas></figure>
  <figure><figcaption><strong>Depois</strong><span id="later">Novo ajuste</span></figcaption>
   <canvas width="768" height="432" aria-label="Visão com o novo ajuste"></canvas></figure>
 </div>
 <div class="controls">
  <div class="transport">
   <button id="play"><svg viewBox="0 0 20 20" aria-hidden="true"><path id="playIcon"/></svg><span>Reproduzir</span></button>
   <button id="prev" class="icon" title="Quadro anterior" aria-label="Quadro anterior">
    <svg viewBox="0 0 20 20" aria-hidden="true"><path d="M3 3h2v14H3zM16 3v14L6 10z"/></svg></button>
   <button id="next" class="icon" title="Próximo quadro" aria-label="Próximo quadro">
    <svg viewBox="0 0 20 20" aria-hidden="true"><path d="M15 3h2v14h-2zM4 3v14l10-7z"/></svg></button>
  </div>
  <div class="timeline">
   <div id="marks" aria-hidden="true"></div>
   <input id="seek" type="range" min="0" value="0" step="1" aria-label="Quadro das duas câmeras">
  </div>
  <output id="clock" for="seek"></output>
  <div class="speed" role="group" aria-label="Velocidade">
   <button data-speed="0.5" aria-pressed="true">0,5×</button>
   <button data-speed="1" aria-pressed="false">1×</button>
  </div>
 </div>
 <div class="row"><span id="status" role="status">Preparando as duas sequências…</span>
  <button id="peak">Ver maior diferença</button>
 </div>
 <footer><span>Mesmos comandos e trajetória · 20 amostras por segundo · Sem áudio</span>
 <span><kbd>Espaço</kbd> para pausar ou reproduzir · <kbd>←</kbd> e <kbd>→</kbd> para avançar ou voltar</span></footer>
 <noscript>Ative o JavaScript no navegador para ver as sequências.</noscript>
</main>
<script>
const data = __FRAMES__;
const el = id => document.getElementById(id);
const views = Array.from(document.querySelectorAll("canvas"), c => c.getContext("2d",{alpha:false}));
const seek = el("seek"), play = el("play"), peak = el("peak");
const routes = document.querySelectorAll("[data-route]"), speeds = document.querySelectorAll("[data-speed]");
let clip, topFrame, frame = 0, fraction = 0, rate = 0.5, last = 0, ready = false;
let running = !matchMedia("(prefers-reduced-motion: reduce)").matches;
const pictures = data.images.map(src => {
 const img = new Image();
 img.src = "data:image/webp;base64," + src;
 return img;
});
function paint(i){
 frame = (i + clip.length) % clip.length;
 const pair = clip[frame].pair;
 views.forEach((ctx,j) => ctx.drawImage(pictures[pair[j]],0,0));
 seek.value = frame;
 const seconds = ((clip[frame].key - clip[0].key) / 60).toFixed(2).replace(".",",");
 el("clock").value = seconds + " s  ·  " + String(frame+1).padStart(2,"0") + " / " + clip.length;
 seek.setAttribute("aria-valuetext","Quadro " + (frame+1) + " de " + clip.length);
}
function choose(name){
 clip = data.clips[name];
 if(data.angles[name]){
  const labels=["earlier","later"];
  data.angles[name].forEach((value,i)=>{
   const node=el(labels[i]);
   const shown=value.toLocaleString("pt-BR",{minimumFractionDigits:1,maximumFractionDigits:1});
   node.textContent="RC"+(10+i)+" · "+shown+"° em 0,5 s";
   node.title="Maior giro horizontal visto em até meio segundo durante a correção, medido nos 60 quadros por segundo do jogo.";
  });
 }
 routes.forEach(b => b.setAttribute("aria-pressed",String(b.dataset.route===name)));
 seek.max = clip.length - 1;
 topFrame = clip.reduce((p,f,i) => f.mad > clip[p].mad ? i : p,0);
 const max = clip[topFrame].mad;
 el("marks").replaceChildren(...clip.map(f => {
  const bar = document.createElement("i");
  bar.style.height = (max && f.mad ? 3 + 11*f.mad/max : 0) + "px";
  return bar;
 }));
 peak.disabled = !max;
 el("status").textContent = max
  ? "As barras amarelas indicam quanto a imagem muda entre as duas câmeras."
  : "As duas imagens coincidem em todas as amostras deste trecho.";
 fraction = last = 0;
 paint(0);
}
function toggle(on){
 running = on;
 last = 0;
 play.querySelector("span").textContent = running ? "Pausar" : "Reproduzir";
 el("playIcon").setAttribute("d",running ? "M4 3h4v14H4zM12 3h4v14h-4z" : "M4 2v16l13-8z");
}
function go(i){toggle(false); fraction = 0; paint(i);}
function advance(now){
 if (running && last){
  fraction += (now-last)*rate/50;
  if (fraction >= 1){
   const steps = Math.floor(fraction);
   fraction -= steps;
   paint(frame+steps);
  }
 }
 last = now;
 requestAnimationFrame(advance);
}
const controls = document.querySelectorAll("button,input");
controls.forEach(b => b.disabled = true);
Promise.all(pictures.map(img => img.decode())).then(() => {
 controls.forEach(b => b.disabled = false);
 choose("batente");
 toggle(running);
 ready = true;
 requestAnimationFrame(advance);
}).catch(() => {el("status").textContent="Não foi possível abrir as imagens. Confira se o arquivo está completo."});
routes.forEach(b => b.onclick = () => choose(b.dataset.route));
speeds.forEach(b => b.onclick = () => {
 rate = Number(b.dataset.speed);
 speeds.forEach(s => s.setAttribute("aria-pressed",String(s===b)));
});
play.onclick = () => toggle(!running);
el("prev").onclick = () => go(frame-1);
el("next").onclick = () => go(frame+1);
peak.onclick = () => go(topFrame);
seek.oninput = () => go(Number(seek.value));
seek.onpointerdown = () => toggle(false);
document.addEventListener("visibilitychange",() => {last = 0;});
document.addEventListener("keydown",e => {
 if (!ready || e.altKey || e.ctrlKey || e.metaKey) return;
 if (e.code==="Space" && e.target.tagName!=="BUTTON"){e.preventDefault();toggle(!running);}
 if (e.key==="ArrowLeft" || e.key==="ArrowRight"){e.preventDefault();go(frame+(e.key==="ArrowRight"?1:-1));}
});
</script>
</body></html>"""


if __name__ == "__main__":
    main()
