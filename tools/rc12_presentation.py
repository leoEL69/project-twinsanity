"""Generate an offline comparison from the RC12 pause and movie tests."""
import argparse
import json
from pathlib import Path

from remaster_gallery import HTML, encode


def rows(rc):
    entries = []
    pause = ("teste-ui/pausa-bees/antes", "teste-ui/pausa-bees/depois")
    movies = ("origem/movies", "filmes/movies")

    def add(name, alt, note, tick, box=(0, 0, 1920)):
        x, y, width = box
        height = width * 9 // 16
        if width % 16 or not (0 <= x < x+width <= 1920 and 0 <= y < y+height <= 1080):
            raise ValueError(f"Recorte inválido em {name}")
        crop = x, y, x+width, y+height
        folders = pause if tick == 5400 else movies
        left, right = (encode(rc / p / "harness" / f"frame_{tick:06d}.ppm", crop) for p in folders)
        if left == right:
            raise ValueError(f"Par idêntico em {name}")
        labels = ("RC11 · 4×", "RC12 · até 16×") if folders == pause else ("Abertura RC11", "Abertura RC12")
        kind = "Tela" if width == 1920 else "Recorte"
        meta = f"Ciclo {tick:,} · {kind} de {width} × {height} px".replace(",", ".")
        entries.append(dict(name=name, note=note, alt=alt, labels=labels, width=width, height=height,
                            left=left, right=right, meta=meta))

    add("Pausa", "Menu de pausa de Totem Hokum com contadores e opções em português",
        "Compare a ilustração de fase, os ícones e as letras. Nas duas capturas, a pausa ocupa o mesmo espaço na tela.", 5400)
    add("Totem Hokum", "Ilustração de Totem Hokum com Cortex entre as letras do título",
        "A página original tem 128 × 128 pixels. O jogo amplia esse mesmo desenho para 512 × 512 na RC11 e 2048 × 2048 na RC12. Veja a torre e as curvas das letras.",
        5400, (436, 134, 880))
    add("Ícones", "Rosto de Crash e contador de vidas",
        "Observe as pontas das orelhas, o sorriso de Crash e o contorno claro que separa o rosto do fundo azul.",
        5400, (229, 330, 464))
    add("Letras", "Opções em português no menu de pausa",
        "Passe a divisória pelos acentos de OPÇÕES e pelos contornos claros das letras. A ampliação mantém o espaçamento do texto.",
        5400, (496, 554, 928))
    add("Ilha", "Clareira com uma casa de telhado vermelho em meio às palmeiras",
        "O plano aberto mostra a vegetação, a casa e os raios de sol. Compare a grama no primeiro plano e a copa das árvores no alto da imagem.", 3938)
    add("Cabana", "Telhado vermelho, porta redonda e muro de pedra",
        "Siga as linhas do telhado e o muro de pedra. O vídeo original já tem áreas desfocadas ao fundo.",
        3938, (470, 225, 800))
    add("Emblema", "Emblema circular iluminado sobre uma superfície vermelha com raios amarelos",
        "Compare a transição de luz no vermelho e o traço preto ao redor das formas amarelas.", 4290)
    add("Corações", "Rosto sorridente com dois corações rosados no centro do emblema",
        "Observe os dois corações e o arco do sorriso. Os recortes preservam os pixels capturados em cada versão.",
        4290, (616, 298, 880))
    add("Árvore", "Tronco em primeiro plano e braço com luva escura na clareira",
        "O fundo permanece fora de foco. Deslize a divisória pela madeira à direita e pela manga clara para comparar as bordas.",
        4630)
    add("Luva", "Luva escura e punho da manga diante da vegetação",
        "Veja a borda do punho, o brilho da luva e a transição entre a manga e a grama.",
        4630, (728, 473, 752))
    return entries


def make(rc):
    items = rows(rc)
    page = HTML.replace("Antes e depois", "RC11 e RC12 em comparação")
    page = page.replace("padding:10px 15px", "padding:10px 11px").replace(
        "nav{justify-content:flex-start;", "nav{flex-wrap:wrap;justify-content:flex-start;")
    page = page.replace("el(key).alt=item.name+", "el(key).alt=item.alt+")
    page = page.replace("el('meta').textContent='Ciclo '+item.tick+'  ·  Recorte de '+item.width+' × '+item.height+' px';",
                        "el('meta').textContent=item.meta;")
    page = page.replace("Arraste a divisória ou use as setas do teclado para comparar.",
                        "Arraste a divisória ou use as setas. Segure a barra de espaço para ver a RC11.")
    page = page.replace("</script>", """
let prior=null;
function restore(){if(prior!==null){el('split').value=prior;prior=null;split()}}
document.addEventListener('keydown',e=>{
 if(e.code!=='Space'||e.target.closest('button,a'))return;
 e.preventDefault();
 if(!e.repeat){prior=el('split').value;el('split').value=100;split()}
});
window.addEventListener('keyup',e=>{if(e.code==='Space')restore()});
window.addEventListener('blur',restore);
</script>""")
    output = rc / "Comparar RC12.html"
    output.write_text(page.replace("__ROWS__", json.dumps(items, ensure_ascii=False, separators=(",", ":"))),
                      encoding="utf8")
    print(output, len(items), output.stat().st_size)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rc", type=Path, nargs="?", default=Path("analysis/rc12"))
    make(parser.parse_args().rc)
