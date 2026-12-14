"""Offline remaster comparison with original-resolution crops from the game's renderer."""
import argparse
import json
from pathlib import Path
from remaster_gallery import HTML, encode
from test_rc09_scenes import GROUPS

SHOTS = [
    ("chefe", 18790, "Crash", "Passe a divisória pelo focinho e pelos olhos. Observe a curva do nariz, o verde das íris e a luz nas bochechas.", 505, 159, 864),
    ("chefe", 19190, "Cortex", "Siga o contorno da testa e da boca. Os novos pontos acompanham a expressão e mantêm os vincos do rosto.", 548, 231, 800),
    ("chefe", 20490, "Ripper Roo", "Olhe a curva do nariz e a passagem entre as cores no focinho. A malha recebe mais pontos nas curvas acentuadas.", 428, 194, 960),
    ("praia", 2668, "Praia", "A luz quente destaca as ondulações da areia. Compare a área sob a palmeira e a sombra que nasce na base do totem.", 160, 135, 1600),
    ("escola", 2930, "Pátio", "A luz fria chega às pedras do piso e à grama. As áreas iluminadas pelas lanternas conservam o tom alaranjado.", 0, 0, 1920),
    ("sala", 2929, "Escola", "Compare a madeira sob o quadro, os cantos e o papel de parede. O preenchimento revela mais textura nas sombras.", 96, 120, 1632),
    ("laboratorio", 2816, "Gelo", "Veja o tom da parede de gelo e a neve junto à borda. A mudança está na iluminação de base. O reflexo do piso continua separado.", 0, 0, 1920),
    ("nina", 2807, "Nina", "Compare as paredes junto às janelas e o telhado sob os pés de Nina. A iluminação acompanha a superfície durante o salto.", 288, 150, 1280),
    ("batente", 3210, "Porta", "No batente, a câmera procura espaço para o lado. Veja como o enquadramento mostra o corpo de Cortex e deixa o piso à vista.", 0, 0, 1920),
    ("corredor", 3300, "Corredor", "No canto fechado, compare a visão superior com a posição lateral. O personagem continua no mesmo lugar nas duas imagens.", 0, 0, 1920),
]


RC10_SHOTS = [
    ("chefe",18790,"Crash","Compare as íris e o contorno entre o focinho e as bochechas. O desenho da expressão acompanha os olhos.",592,222,704),
    ("chefe",19190,"Cortex","Siga o preto ao redor dos olhos, em especial os cantos da pálpebra. A parte branca agora acompanha a curva.",640,290,592),
    ("chefe",18690,"Sorriso","Observe a curva do olho de Cortex junto à sobrancelha e o contorno da bochecha enquanto ele sorri.",666,296,480),
    ("chefe",19490,"Expressão","Confira os olhos de Crash com a cabeça inclinada. A cor dos olhos e as sombras acompanham o rosto.",530,180,864),
    ("chefe",18890,"Perfil","Veja a pálpebra fechada de lado. A pequena fresta verde no canto do olho desapareceu nesta pose.",1060,164,400),
    ("praia",2668,"Praia","Observe o tecido da calça e o acabamento dos tênis de Crash durante o movimento.",638,536,640),
    ("escola",2930,"Escola","A iluminação da escola é a mesma nas duas versões. Compare a roupa e a silhueta do personagem.",486,392,912),
    ("chefe",20490,"Tiny","Acompanhe a textura no braço de Tiny junto à ombreira e as faixas de cor no peito.",0,170,672),
    ("batente",3210,"Porta","A câmera procura espaço livre antes que o batente alcance a lente. Observe os pés de Cortex e a direção da passagem.",0,0,1920),
    ("corredor",3240,"Corredor","O enquadramento abre para o lado do personagem. Compare a distância até a parede e a região visível do piso.",0,0,1920),
]


RC11_SHOTS = [
    ("chefe",18790,"Crash","Compare o perfil do nariz e o desenho das íris. As novas curvas acompanham os pontos da animação original.",616,282,672),
    ("chefe",18590,"Cortex","Aproxime a divisória da boca e do jaleco. Os vincos e a cor do rosto continuam seguindo a expressão.",406,289,1040),
    ("chefe",18890,"Perfil","Compare o contorno dos dedos junto ao focinho enquanto Crash vira a cabeça.",880,224,656),
    ("chefe",19490,"Olhar","Siga o arco do nariz de Crash enquanto ele inclina a cabeça. A luz continua vindo do mesmo lado.",530,330,832),
    ("nina",2763,"Uniforme","Observe a costura nas costas e a bainha da saia. A luz azul da escola aparece nas dobras do tecido.",652,602,624),
    ("nina",2792,"Nina","No salto, compare o brilho pintado no cabelo e os anéis das mãos mecânicas de Nina.",636,264,640),
    ("nina",2807,"Mãos","Com os braços abertos, acompanhe as juntas e os aros das luvas de Nina.",704,332,512),
    ("praia",2668,"Praia","Compare as bordas da roupa, o tecido da calça e o contorno dos tênis de Crash ao ar livre.",642,536,640),
    ("batente",3210,"Porta","A passagem de Cortex pelo batente é a mesma nas duas imagens. Compare a direção da porta e a faixa visível do chão.",0,0,1920),
    ("corredor",3240,"Corredor","Veja como o enquadramento muda no fim da curva. O comparador em movimento mostra as duas aproximações em sincronia.",0,0,1920),
]


def make(rc):
    release, previous, shots = {
        "rc09": ("RC09", "RC08", SHOTS),
        "rc10": ("RC10", "RC09", RC10_SHOTS),
        "rc11": ("RC11", "RC10", RC11_SHOTS),
    }[rc.name]
    index = {}
    for group in GROUPS:
        report = json.loads((rc / "cenas" / group / "report.json").read_text(encoding="utf8"))
        if not report["ok"] or not report["embedded"]:
            raise ValueError(group)
        index.update(report["cases"])
    rows = []
    for scene, tick, name, note, x, y, w in shots:
        h = w * 9 // 16
        pair = index[scene]
        if not (pair["ok"] and pair["frames"][str(tick)]["pixels"] and w % 16 == 0
                and 0 <= x < x+w <= 1920 and 0 <= y < y+h <= 1080):
            raise ValueError((scene, tick))
        left, right = (encode(Path(pair[key]) / "harness" / f"frame_{tick:06d}.ppm", (x,y,x+w,y+h))
                       for key in ("source","captures"))
        if left == right:
            raise ValueError(f"No changes inside crop for {scene} {tick}")
        rows.append(dict(name=name, note=note, width=w, height=h, tick=f"{tick:,}".replace(",", "."),
                         labels=[previous+" · 4×", release+" · 4×"], left=left, right=right))
    page = HTML.replace("Crash Twinsanity · Remaster HD", "Crash Twinsanity · Remaster HD · "+release)
    page = page.replace("Antes e depois", "Remaster "+release+" · Antes e depois", 1)
    page = page.replace("padding:10px 15px", "padding:10px 12px")
    page = page.replace("</style>", """
a{color:#ffce7d;text-underline-offset:4px}a:hover{color:white}
aside{text-align:right}aside a{display:inline-block;margin-top:7px}
@media(max-width:650px){aside{text-align:left}aside a{margin:0 0 0 16px}}
</style>""")
    page = page.replace('<aside id="count"></aside>',
        '<aside><span id="count"></span><br><a href="movimento/C%C3%A2mera%20em%20movimento.html">Ver a câmera em movimento →</a></aside>')
    page = page.replace("Arraste a divisória ou use as setas do teclado para comparar.",
                        f"Arraste a divisória ou use as setas. Segure a barra de espaço para ver a {previous}.")
    page = page.replace("</script>", """
let previous = null;
function restore(){if(previous!==null){el('split').value=previous;previous=null;split()}}
document.addEventListener('keydown',e=>{
 if(e.code!=='Space'||e.target.closest('button,a'))return;
 e.preventDefault();
 if(!e.repeat){previous=el('split').value;el('split').value=100;split()}
});
window.addEventListener('keyup',e=>{if(e.code==='Space')restore()});
window.addEventListener('blur',restore);
</script>""")
    target = rc / f"Comparar {release}.html"
    target.write_text(page.replace("__ROWS__",json.dumps(rows,ensure_ascii=False,separators=(",",":"))),encoding="utf8")
    print(len(rows), target)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rc", type=Path)
    make(parser.parse_args().rc)
