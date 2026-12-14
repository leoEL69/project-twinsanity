"""Build the local RC08 viewer from paired, lossless game captures."""
import argparse
import json
from pathlib import Path

from remaster_gallery import HTML, encode


def pairs(rc):
    rows = []

    def row(scene, tick, name, note, x, y, width):
        if scene in ("chefe", "praia"):
            folder = rc / "arte-fixa" / scene
            paths = folder / "anterior", folder / "atual"
            labels = ("Arte anterior · 4×", "RC08 · 4×")
        elif scene in ("corredor", "batente"):
            folder = rc / "visao" / scene
            paths = folder / "anterior", folder / "normal"
            labels = ("Câmera anterior", "Câmera ajustada")
        else:
            paths = (rc.parent / "rc08/locais/referencia" / scene / "normal", rc / "locais/final" / scene / "normal")
            labels = ("RC07 · 4×", "RC08 · 4×")
        height = width * 9 // 16
        crop = x, y, x + width, y + height
        if width % 16 or not (0 <= x < x + width <= 1920 and 0 <= y < y + height <= 1080):
            raise ValueError(f"Invalid crop in {scene}")
        left, right = (encode(path / "harness" / f"frame_{tick:06d}.ppm", crop) for path in paths)
        if left == right:
            raise ValueError(f"Identical images at {scene} {tick}")
        rows.append(dict(name=name, note=note, tick=f"{tick:,}".replace(",", "."),
                         width=width, height=height, labels=labels, left=left, right=right))

    row("chefe", 18790, "Crash", "Passe a divisória pelos olhos e pelo focinho. A íris ganhou dois pontos de luz e a curva do nariz acompanha a expressão do rosto.", 494, 172, 896)
    row("chefe", 19190, "Cortex", "Observe o contorno da testa e das bochechas de Cortex. O refinamento mantém os vincos mais marcados e as pontas do cabelo.", 490, 182, 896)
    row("chefe", 20490, "Ripper Roo", "Compare o perfil do focinho contra o céu. O motor arredonda as superfícies da malha depois de calcular a pose.", 440, 171, 960)
    row("praia", 2668, "Praia", "Observe a areia entre as sombras e a textura da calça. Os detalhes acompanham o chão e o tecido durante o movimento.", 534, 530, 960)
    row("praia", 4290, "Vila", "A madeira das portas e as pedras baixas da vila recebem tratamentos diferentes. Confira os veios nas tábuas.", 0, 196, 1056)
    row("laboratorio", 2816, "Gelo", "Compare o piso claro com a parede azul. Procure a mudança na textura das duas superfícies perto do personagem.", 552, 412, 1120)
    row("sala", 2929, "Escola", "A moldura e as tábuas das caixas mostram a diferença de detalhe nas áreas de sombra.", 860, 242, 1024)
    row("nina", 2807, "Nina", "Acompanhe a silhueta de Nina nos telhados e os detalhes da fachada iluminada à esquerda.", 326, 184, 1104)
    row("batente", 3235, "Porta", "Com a mesma entrada no controle, a câmera deixa a quina da porta e volta a mostrar Cortex. Só o enquadramento muda entre as imagens.", 0, 0, 1920)
    row("corredor", 3240, "Corredor", "Quando falta espaço atrás de Cortex, a câmera busca uma vista mais alta. Aqui o corredor reaparece, mas o ângulo ainda fica quase vertical.", 0, 0, 1920)
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rc", type=Path)
    rc = parser.parse_args().rc
    rows = pairs(rc)
    html = HTML.replace("Crash Twinsanity · Remaster HD", "Crash Twinsanity · Remaster HD · RC08")
    html = html.replace("Antes e depois", "Antes e depois · RC08", 1)
    html = html.replace("Arraste a divisória ou use as setas do teclado para comparar.",
                        "Arraste a divisória ou use as setas do teclado. Os dois lados usam escala 4×.")
    html = html.replace("padding:10px 15px", "padding:10px 12px")
    html = html.replace("__ROWS__", json.dumps(rows, ensure_ascii=False, separators=(",", ":")))
    target = rc / "Comparar RC08.html"
    target.write_text(html, encoding="utf8")
    print(len(rows), target)


if __name__ == "__main__":
    main()
