"""Build the offline RC11 gallery from local camera, UI and movie test frames."""
import argparse
import base64
import io
import json
from pathlib import Path

from PIL import Image

from remaster_gallery import HTML, encode


def movie_image(path, box, baseline):
    """Match display size first so both crops use the same source coordinates."""
    with Image.open(path) as image:
        expected = (1024, 576) if baseline else (2048, 1152)
        if image.size != expected:
            raise ValueError(f"Dimensões inesperadas em {path}")
        image = image.convert("RGB")
        if baseline:
            image = image.resize((2048, 1152), Image.Resampling.BILINEAR)
        data = io.BytesIO()
        image.crop(box).save(data, "WEBP", lossless=True, method=4)
        return "data:image/webp;base64," + base64.b64encode(data.getvalue()).decode("ascii")


def rows(rc):
    entries = []

    def add(name, note, pair, labels, box, tick, movie=None):
        x, y, w = box
        h = w * 9 // 16
        full = (2048, 1152) if movie else (1920, 1080)
        if w % 16 or x < 0 or y < 0 or x+w > full[0] or y+h > full[1]:
            raise ValueError(f"Recorte inválido em {name}")
        rect = x, y, x+w, y+h
        if movie:
            sources = [rc / "video" / f"{movie}-{tick}-{side}.png" for side in ("before", "after")]
            left, right = (movie_image(path, rect, side == 0) for side, path in enumerate(sources))
            meta = f"{movie} · Quadro {tick}"
        else:
            sources = [rc / folder / "harness" / f"frame_{tick:06d}.ppm" for folder in pair]
            left, right = (encode(path, rect) for path in sources)
            meta = f"Ciclo {tick:,}".replace(",", ".")
        if left == right:
            raise ValueError(f"Imagens idênticas em {name}")
        kind = "Tela" if (w, h) == full else "Recorte"
        entries.append(dict(name=name, note=note, labels=labels, width=w, height=h, left=left, right=right,
                            meta=f"{meta} · {kind} de {w} × {h} px"))

    add("Tronco", "Na travessia sobre a água, a câmera se afasta de Crash. Agora dá para ver o tronco, a margem e o caminho à frente.",
        ("abelhas-lab/zoom", "abelhas"), ("RC10", "RC11"), (0, 0, 1920), 5347)
    add("Analógico", "Na mesma passagem, mova a divisória sobre a árvore. O analógico direito muda o enquadramento enquanto Crash se aproxima do tronco.",
        ("abelhas", "olhar"), ("Analógico em repouso", "Analógico em movimento"), (0, 0, 1920), 5280)

    pause = ("teste-ui/pausa-bees/antes", "teste-ui/pausa-bees/depois")
    labels = ("Filtro anterior · 2×", "Interface RC11 · 4×")
    add("Pausa", "Compare o menu de Totem Hokum por inteiro. A ilustração, os contadores e as opções mantêm o tamanho e a posição na tela.",
        pause, labels, (0, 0, 1920), 5400)
    add("Totem Hokum", "Siga o contorno das letras e das lanças ao redor de Cortex. A imagem original de 128 × 128 pixels é reconstruída em 512 × 512 para esta captura.",
        pause, labels, (436, 134, 880), 5400)
    add("Letras", "Observe o contorno branco, a sombra das letras e os acentos em OPÇÕES. A fonte mantém o desenho e o espaçamento do jogo.",
        pause, labels, (496, 554, 928), 5400)
    add("Ícones", "Compare as pontas das orelhas, o sorriso e o numeral ao lado de Crash. A borda clara fica mais contínua sobre o fundo azul.",
        pause, labels, (229, 330, 464), 5400)

    videos = ("Filtro anterior · 2×", "Vídeo RC11 · 4×")
    add("Ilha", "No vídeo da ilha, veja as bordas do telhado e os detalhes da vegetação. O quadro anterior foi ampliado com interpolação bilinear para alinhar as duas imagens.",
        None, videos, (352, 152, 1264), 49, movie="H01_A")
    add("Estátua", "No alto da estátua, compare os sulcos da pedra e a silhueta contra o céu. As duas versões mostram o mesmo quadro do vídeo na mesma proporção.",
        None, videos, (544, 0, 1056), 99, movie="B01_A")
    return entries


def make(rc):
    items = rows(rc)
    page = HTML.replace("Antes e depois", "Detalhes da RC11")
    page = page.replace("padding:10px 15px", "padding:10px 12px")
    page = page.replace("el('meta').textContent='Ciclo '+item.tick+'  ·  Recorte de '+item.width+' × '+item.height+' px';",
                        "el('meta').textContent=item.meta;")
    page = page.replace("Arraste a divisória ou use as setas do teclado para comparar.",
                        "Arraste a divisória ou use as setas. Segure a barra de espaço para ver a imagem da esquerda.")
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
    output = rc / "Detalhes RC11.html"
    output.write_text(page.replace("__ROWS__", json.dumps(items, ensure_ascii=False, separators=(",", ":"))),
                      encoding="utf8")
    print(output, len(items), output.stat().st_size)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rc", type=Path, nargs="?", default=Path("analysis/rc11"))
    make(parser.parse_args().rc)
