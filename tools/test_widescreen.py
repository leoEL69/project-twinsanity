"""Verifica projeção, HUD e vídeos com o controle do jogo e cartões de teste vazios."""
import argparse
from datetime import datetime
import json
from pathlib import Path
import re
import struct

import numpy as np
from PIL import Image

import campaign_start as cs

BASE = cs.OUT / "widescreen"
BEACH = cs.ROOT / "PC/userdata/treino/Praia.ps2st"
COVERAGE = {"narrow": ("4:3", False), "wide_off": ("16:9", False), "wide_on": ("16:9", True)}


def pad(events):
    events = [(t, key) for t,key in events if key]
    idle = "0000 128 128 128 128"
    controls = {1: idle}
    for t, key in events:
        controls[t] = f"{key} 128 128 128 128"
        controls[t+4] = idle
    return controls


def pause(toggle):
    return pad([(2700,"0008"), (2850,"0040"), (2900,"4000"), (3000,"4000"), (3100,"0040"),
                (3150,"0020" if toggle else None), (3250,"1000"), (3350,"1000"), (3450,"1000")])


def title(toggle):
    # O início dos vídeos da edição americana soma 1128 ciclos antes do título.
    events = [(1291,"0008"), (1400,"0040"), (1416,"0040"), (1432,"4000"), (1540,"4000"),
              (1640,"0040"), (1690,"0020" if toggle else None), (1790,"1000"), (1890,"1000"),
              (1990,"0010"), (2030,"0010"), (2140,"4000"), (2440,"0010"), (2540,"4000"),
              (2790,"0040"), (2860,"4000")]
    return pad([(k+1128,key) for k,key in events])


def wide_flag(path):
    with path.open("rb") as f:
        magic,version,count = struct.unpack("<8sII16x",f.read(32))
        if magic != b"PS2SAVE1" or version != 2:
            raise ValueError(f"Estado incompatível em {path}")
        for _ in range(count):
            tag,size = struct.unpack("<4s12xQ",f.read(24))
            if tag == b"RAM0":
                f.seek(0x30AAC4,1)
                return f.read(1)[0]
            f.seek(size,1)
    raise ValueError(f"Estado sem RAM0 em {path}")


def play(out, game, tag, movie, correct, beach=BEACH):
    aspect,toggle = COVERAGE[tag]
    out.mkdir(parents=True,exist_ok=False)
    # Na versão corrigida, wide_off omite aspecto e tela cheia para testar os
    # padrões de PC. wide_on começa em 4:3 e usa o botão do menu para mudar o INI.
    initial_aspect = "4:3" if correct and toggle else aspect
    screen = "" if correct and tag == "wide_off" else (
        f"video.aspect = {initial_aspect}\nvideo.fullscreen = borderless\n")
    ini = (screen + "video.fit_mode = fit\nvideo.scale = 1\nvideo.frame_rate = 60\n"
           "video.texture_filter = title\nvideo.interp = off\n"
           "game.text_language = english\ngame.speech_language = english\ngame.slide_steering = retail\n")
    (out/"test.ini").write_text(ini,encoding="ascii")
    launch = cs.LAUNCH

    def run(sub, controls, stop, **kwargs):
        dest = out / sub
        if cs.run(dest, controls, stop, **game, **kwargs):
            raise RuntimeError(f"Falha em {dest}")
        print(dest.name, flush=True)
        for p in sorted((dest/"frames").glob("*.ppm")):
            with Image.open(p) as img:
                img.save(p.with_suffix(".png"))

    try:
        cs.LAUNCH = '$env:TE_MOVIE_TRACE="1"\n' + launch.replace("--config none", "--config ../test.ini")
        run("setup",pause(toggle),3525,saves=(3525,),state=beach)
        run("beach",pad([(3650,"0008")]),3800,state=out/"setup/at3525.ps2st",capture=100)
        if movie:
            cs.LAUNCH = cs.LAUNCH.replace("--skip-movies ", "")
            # Emula uma segunda partida independente com os mesmos ajustes iniciais.
            if correct and toggle:
                (out/"test.ini").write_text(ini,encoding="ascii")
            run("title",title(toggle),4242,saves=(490,4242))
            run("logo",pad([]),820,state=out/"title/at490.ps2st",capture=60)
            run("intro",pad([]),4640,state=out/"title/at4242.ps2st",capture=60)
    finally:
        cs.LAUNCH = launch


def runs(dest, exe=cs.EXE, iso=cs.ISO, movie=True, correct=True, beach=BEACH):
    game = dict(exe=exe.resolve(),iso=iso.resolve())
    dest.mkdir(parents=True,exist_ok=False)
    meta = dict(exe=str(exe.resolve()), exe_sha256=cs.sha256(exe), iso=str(iso.resolve()),
                save=str(beach.resolve()), save_sha256=cs.sha256(beach), movie=movie)
    (dest/"meta.json").write_text(json.dumps(meta,indent=2)+"\n",encoding="utf8")
    for name in COVERAGE:
        print(name,flush=True)
        play(dest/name,game,name,movie,correct,beach.resolve())


def frame(path, number):
    with Image.open(path/"frames"/f"frame_{number:06}.ppm") as img:
        if img.size != (512,448):
            raise ValueError(f"Esperava captura NTSC em 512x448, obtive {img.size}")
        return np.array(img, dtype=np.float32)


def bounds(mask, minimum=2):
    x = np.flatnonzero(mask.sum(axis=0)>=minimum)
    y = np.flatnonzero(mask.sum(axis=1)>=minimum)
    if not len(x) or not len(y):
        raise ValueError("Sem área ativa na captura")
    return [int(x[0]),int(y[0]),int(x[-1]-x[0]+1),int(y[-1]-y[0]+1)]


def active(pixels):
    return bounds(pixels.mean(axis=2)>10,30)


def content(frame_data, height):
    return frame_data[224-height//2:224+height//2]


def ui_boxes(beach, pause_frame):
    # Contorno claro do contador de frutas e azul do painel central de pausa.
    r,g,b = beach[:len(beach)//5,:125].transpose(2,0,1)
    hud = bounds((r>160)&(g>150)&(b>140))
    r,g,b = pause_frame.transpose(2,0,1)
    menu = bounds((b>130)&(g>70)&(r<70)&(b>g))
    return dict(hud=hud,pause=menu)


def scene_error(narrow, wide, width):
    # Reamostragem apenas para comparação de pixels, fora do HUD.
    ref = Image.fromarray(narrow.astype("uint8")).resize((width,288),Image.Resampling.BILINEAR)
    region = wide[64:265,256-width//2:256+width//2]
    return round(float(np.mean(np.abs(region-np.array(ref)[64:265]))),4)


def close_box(box, expected):
    return all(abs(a-b)<=2 for a,b in zip(box,expected))


def readlog(path):
    return (path/"stderr.log").read_text(encoding="utf8",errors="replace")


def report(out, expectation):
    meta = json.loads((out/"meta.json").read_text(encoding="utf8"))
    matches = {}
    native = {}
    runs = {}
    checks = {}
    for tag,(aspect,toggle) in COVERAGE.items():
        path = out/tag
        test = runs[tag] = {}
        height = 384 if tag=="narrow" else 288
        setup = path/"setup/at3525.ps2st"
        test["wide_byte"] = wide_flag(setup)
        captures = {"setup":3525,"beach":3800}
        if meta["movie"]:
            captures.update(title=4242,logo=820,intro=4640)
            test["title_wide_byte"] = wide_flag(path/"title/at4242.ps2st")
        for section,stop in captures.items():
            sub = path/section
            log = readlog(sub)
            checks[f"{tag}_{section}"] = all((
                (sub/"exit.txt").read_text().strip()=="0", "--stop-at: exit 0" in log,
                "region: NTSC-U SLUS-20909" in log, "site; 0 traps)" in log,
                f"clock: {stop} boundaries, {stop} fields" in log, "mods=0:0:0" in log,
                "settings ../test.ini," in log))
        log = readlog(path/"beach")
        checks[tag+"_display"] = (f"display: aspect {aspect}, fit 1, scale 1x, texture filter title," in log
                                  and "frame rate 60, borderless," in log
                                  and "state @ boundary 3652: Paused" in log)
        test["log"] = next((s for s in log.splitlines() if "display: aspect" in s),None)
        test["player"] = next((s for s in log.splitlines() if s.startswith("[probe] @3600 pos ")),None)
        beach = frame(path/"beach",3400)
        menu = frame(path/"beach",3600)
        test["viewport"] = active(beach)
        checks[tag+"_viewport"] = close_box(test["viewport"],[0,224-height//2,512,height])
        view = content(beach,height)
        test.update(ui_boxes(view,content(menu,height)))
        if tag=="narrow":
            ref = view
        else:
            correct = scene_error(ref,view,384)
            stretch = scene_error(ref,view,512)
            test["world"] = dict(correct_mae=correct,stretch_mae=stretch)
            checks[tag+"_same_player"] = bool(test["player"] and test["player"]==runs["narrow"]["player"])
            proper = (tag=="wide_on" or expectation=="correct")
            accurate = correct<5 and stretch>correct*3
            distorted = stretch<5 and correct>stretch*3
            native[tag+"_world"] = accurate
            matches[tag+"_world"] = accurate if proper else distorted
            for key in ("hud","pause"):
                w,h = test[key][2:]
                w0,h0 = runs["narrow"][key][2:]
                ratio = (w*h0)/(h*w0)
                test[key+"_aspect_factor"] = round(ratio,4)
                native[tag+"_"+key] = abs(ratio-1)<0.07
                matches[tag+"_"+key] = abs(ratio-(1 if proper else 4/3))<0.07
        if meta["movie"]:
            for kind,n,prefix,source in (("logo",480,"VIVENDI.PSS","640x480"),
                                         ("intro",3600,"H01_A.PSS","512x288")):
                key = f"{tag}_{kind}"
                log = readlog(path/kind)
                checks[key+"_decode"] = prefix in log and source in log and "failed=0 skipped=0" in log
                active_box = active(frame(path/kind,n))
                test[kind] = {"box": active_box, "frame": n, "source": source}
                correct_box = ([0,32,512,384] if tag=="narrow" else [64,80,384,288]) if kind=="logo" else [0,80,512,288]
                legacy_box = [0,224-height//2,512,height] if kind=="logo" else {
                    "narrow":[0,100,512,248],"wide_off":[0,131,512,186],"wide_on":[0,80,512,288]}[tag]
                native[key] = close_box(active_box,correct_box)
                matches[key] = close_box(active_box,correct_box if expectation=="correct" else legacy_box)
                match = re.search(r"\[movie\] draw \d+: area \{([^}]+)\} \d+x\d+ skipped (\d+)",log)
                if match:
                    test[kind].update(area=list(map(int,match[1].split())),skipped_top=int(match[2]))
                    native[key+"_uncropped"] = not int(match[2])
                    expected_skip = 16 if kind=="logo" and expectation=="baseline" else 0
                    matches[key+"_crop"] = int(match[2])==expected_skip
        expected_flag = int(toggle and expectation=="baseline")
        matches[tag+"_menu"] = (test["wide_byte"]==expected_flag and
                                test.get("title_wide_byte",expected_flag)==expected_flag)
        if expectation=="correct" and toggle:
            settings = (path/"test.ini").read_text(encoding="utf8")
            matches[tag+"_ini"] = bool(re.search(r"(?m)^video\.aspect\s*=\s*16:9\s*$",settings))
    return dict(profile=expectation, matches_expectation=all(checks.values()) and all(matches.values()),
                captures_ok=all(checks.values()), geometry_checks=native, native_geometry_ok=all(native.values()),
                run_checks=checks, expected_checks=matches, runs=runs, meta=meta)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,default=BASE/datetime.now().strftime("test-%Y%m%d-%H%M%S"))
    p.add_argument("--inspect",action="store_true",help="Recalcular em uma pasta existente")
    p.add_argument("--expect",choices=["correct","baseline"],default="correct",
                   help="correct exige proporções corretas. baseline reproduz as distorções conhecidas")
    p.add_argument("--no-movies",action="store_true",help="Medir apenas praia, HUD e menu")
    p.add_argument("--exe",type=Path,default=cs.EXE)
    p.add_argument("--iso",type=Path,default=cs.ISO)
    p.add_argument("--save",type=Path,default=BEACH,help="Estado da praia no ciclo 2668 desta compilação")
    args = p.parse_args()
    out = args.out.resolve()
    print(out,flush=True)
    if not args.inspect:
        runs(out,args.exe,args.iso,not args.no_movies,args.expect=="correct",args.save)
    result = report(out,args.expect)
    (out/f"report-{args.expect}.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf8")
    for key in ("run_checks","expected_checks","geometry_checks"):
        print(key,"falhas",[k for k,v in result[key].items() if not v])
    return int(not result["matches_expectation"])


if __name__=="__main__":
    raise SystemExit(main())
