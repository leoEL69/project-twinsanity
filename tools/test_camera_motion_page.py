"""Confere a reprodução local e os controles de Câmera em movimento no Chrome sem janela."""
import argparse
import html
import json
from pathlib import Path
import re
import subprocess

from campaign_start import sha256


# The browser runs the whole player. The probe only changes a disposable copy.
PROBE = r"""
<script>
(() => {
 const assert = (ok, label) => { if (!ok) throw Error(label); };
 function run(){
  const stats = {width: innerWidth, height: innerHeight, routes: {}, assets: pictures.length};
  const buttons = Array.from(document.querySelectorAll("[data-route]"));
  const canvases = Array.from(document.querySelectorAll("canvas"));
  const control = document.getElementById("seek");
  const click = id => document.getElementById(id).click();
  const key = (code, key) => document.body.dispatchEvent(new KeyboardEvent("keydown",{bubbles:true,code,key}));
  const pressed = b => b.getAttribute("aria-pressed")==="true";
  const move = n => {
   control.value = n;
   control.dispatchEvent(new Event("input",{bubbles:true}));
  };
  assert(buttons.length===2 && canvases.length===2,"pair and navigation");
  assert(document.documentElement.scrollWidth<=innerWidth+1,"horizontal overflow");
  assert(canvases.every(c => c.width===768 && c.height===432 && c.getBoundingClientRect().width>200),"canvas size");
  if (innerWidth>610) {
   const [left,right] = canvases.map(c => c.getBoundingClientRect());
   assert(left.right<=right.left && left.top===right.top,"side by side");
  }
  assert(pictures.every(i => i.complete && i.naturalWidth===768 && i.naturalHeight===432),"WebP decoding");
  const ref = document.createElement("canvas");
  ref.width=768; ref.height=432;
  const ctx = ref.getContext("2d",{alpha:false,willReadFrequently:true});
  function verifyPixels(i, pair){
   for(let side=0;side<2;side++){
    ctx.drawImage(pictures[pair[side]],0,0);
    const source = new Uint32Array(ctx.getImageData(0,0,768,432).data.buffer);
    const target = new Uint32Array(canvases[side].getContext("2d").getImageData(0,0,768,432).data.buffer);
    for(let p=0;p<source.length;p++) {
     if (source[p]!==target[p]) throw Error("wrong pixels at "+i+" side "+side+" offset "+p);
    }
   }
  }
  for (const name of ["batente","corredor"]){
   const button = buttons.find(b=>b.dataset.route===name);
   button.click();
   const sequence = data.clips[name];
   assert(pressed(button) && buttons.filter(pressed).length===1,"active route");
   if(data.angles && data.angles[name]){
    const [old,now] = data.angles[name];
    assert(old>=90 && now<90, "corner turn");
    [old,now].forEach((x,i)=>{
     const output=document.getElementById(i?"later":"earlier").textContent;
     assert(output.includes("RC"+(10+i)) && output.includes(x.toFixed(1).replace(".",",")+"°"),"angle labels");
    });
   }
   assert(sequence.length===48 && control.max==="47" && control.value==="0","initial sample");
   assert(document.getElementById("marks").childElementCount===48,"difference bars");
   if (!running) click("play");
   click("play");
   assert(!running,"pause");
   click("prev"); assert(control.value==="47","previous wraps");
   click("next"); assert(control.value==="0","next wraps");
   key("ArrowRight","ArrowRight"); assert(control.value==="1","right arrow");
   key("ArrowLeft","ArrowLeft"); assert(control.value==="0","left arrow");
   key("Space"," "); assert(running,"space plays");
   control.dispatchEvent(new Event("pointerdown")); assert(!running,"pause dragging");
   for (const [i, sample] of sequence.entries()){
    move(i);
    assert(sample.key===3159+i*3 && Number(control.value)===i && !running,"seek "+i);
    assert(document.getElementById("clock").value.endsWith(String(i+1).padStart(2,"0")+" / 48"),"counter");
    verifyPixels(i,sample.pair);
   }
   const max = Math.max(...sequence.map(f=>f.mad));
   const step = sequence.findIndex(f=>f.mad===max);
   assert(document.getElementById("peak").disabled===(max===0),"peak available");
   if (max){
    click("peak");
    assert(Number(control.value)===step && !running,"jump to peak");
    verifyPixels(step, sequence[step].pair);
   }
   // Exercise the player's own animation callback with known time intervals.
   for (const speed of [1,0.5]){
    const option = document.querySelector('[data-speed="'+speed+'"]');
    option.click(); move(0); click("play");
    assert(pressed(option) && running,"play at "+speed);
    advance(1000); advance(1050);
    assert(Number(control.value)===(speed===1?1:0),"progress at 50 ms");
    advance(1100);
    assert(Number(control.value)===speed*2,"progress at 100 ms");
    verifyPixels(speed*2, sequence[speed*2].pair);
    click("play"); advance(1200); assert(!running && Number(control.value)===speed*2,"pause holds");
   }
   stats.routes[name] = {pairs: sequence.length, peak: max ? sequence[step].key : null};
  }
  return stats;
 }
 function done(value){document.body.textContent="CAMERA_RESULT "+JSON.stringify(value);}
 function inspect(){
  if (!ready){
   document.body.dataset.pending = String(pictures.filter(img=>img.complete && img.naturalWidth).length);
   setTimeout(inspect,50);
   return;
  }
  try {done({ok:true,...run()})}
  catch(err){done({ok:false,error:String(err)})}
 }
 // Force actual WebP decoding before the headless virtual clock advances.
 const warm = document.createElement("canvas").getContext("2d",{willReadFrequently:true});
 window.addEventListener("load",()=>{
   for(const img of pictures) if(img.complete && img.naturalWidth) warm.drawImage(img,0,0,32,18);
   inspect();
 },{once:true});
})();
</script>
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--page", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--browser", type=Path, default=Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"))
    args = parser.parse_args()
    src = args.page.resolve(strict=True)
    browser = args.browser.resolve(strict=True)
    out = args.out.resolve()
    original = sha256(src)
    page = src.read_text(encoding="utf8")
    if page.count("</body>") != 1 or "const data = " not in page:
        parser.error("Selecione o arquivo gerado por camera_motion.py")
    out.mkdir(parents=True)
    probe = out / "probe.html"
    probe.write_text(page.replace("</body>", PROBE + "</body>"), encoding="utf8")
    cmd = [str(browser), "--headless=new", "--no-first-run", "--no-default-browser-check", "--mute-audio",
           "--disable-background-networking", "--disable-extensions", "--disable-gpu", "--disable-sync",
           "--window-size=1360,908", f"--user-data-dir={out / 'profile'}", "--virtual-time-budget=6000",
           "--dump-dom", probe.as_uri()]
    startup = subprocess.STARTUPINFO()
    startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startup.wShowWindow = subprocess.SW_HIDE
    with (out / "browser.log").open("wb") as err:
        result = subprocess.run(cmd, cwd=out, stdout=subprocess.PIPE, stderr=err, creationflags=subprocess.CREATE_NO_WINDOW,
                                startupinfo=startup, timeout=80)
    dom = result.stdout.decode("utf8", errors="replace")
    hit = re.search(r"<body[^>]*>CAMERA_RESULT (\{.*?\})</body>", dom, re.S)
    if hit:
        report = json.loads(html.unescape(hit[1]))
    else:
        report = dict(ok=False, error="O navegador não concluiu o teste da página.")
        body = dom[dom.find("<body"):][:1200]
        (out / "dom-tail.log").write_text(body + "\n" + dom[-1500:], encoding="utf8")
    report.update(exit=result.returncode, page_sha256=original, unchanged=sha256(src) == original)
    report["ok"] = report["ok"] and not result.returncode and report["unchanged"]
    (out / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf8")
    print(report, flush=True)
    return int(not report["ok"])


if __name__ == "__main__":
    raise SystemExit(main())
