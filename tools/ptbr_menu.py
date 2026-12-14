"""Cria um pacote local e opcional para a interface da edição americana de Twinsanity.

Use python tools/ptbr_menu.py --iso "caminho da ISO americana" --out "pasta de mods vazia".
Para experimentar, passe --mods-dir "pasta de mods vazia" --text-language portuguese
--speech-language english ao jogo. A pasta de saída contém dados derivados da sua mídia.
Não compartilhe o pacote nem o adicione ao controle de versão.

O arquivo .bank usa um byte por letra (Latin-1), CRLF e índices de base zero.
O jogo usa ~ para quebra de linha e vários caracteres como botões. A seção AgentLab
e as entradas não indicadas em CODE são mantidas integralmente, linha por linha.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import sys
import unicodedata

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path[:0] = [str(ROOT / "native/tools/font"), str(ROOT / "native/tools/text")]
import gs
import psf
from twin_disc import Disc

KEYS = {
    "Code": (205, "7e3af8a6770fa77ed57000d21e519a9f9f2b408ee1d1ac3a196148a19c560644"),
    "AgentLab": (100, "9d050f4222a6072b3b6e7c67c76d36e5e82cb48912ba39c0ae226a379e775c71"),
}
FONT_KEY = "5abb48f5ad0139fe237be5b834935bb87bfd8f9ad363c75755bfd877ee4aa244"
LOWER = "áàâãçéêíóôõúü"
TEX_ID, MAT_ID = 0x7E42A100, 0x7E42B100
W, H, ASCENT = 128, 256, 8

# Mensagens compartilhadas mantêm os avisos de gravação e os nomes substituídos pelo jogo.
WAIT = "~~não remova o cartão~nem o controle.~não reinicie nem~desligue o console."
LOCK = "~~não remova o cartão~de memória nem o~controle. não reinicie~nem desligue o ps2."
CHECK = "verificando o cartão~de memória inserido~na entrada 1." + WAIT
SAVE = "salvando o jogo." + WAIT
LOAD = "carregando o jogo." + WAIT
CARD = "insira um cartão de~memória na entrada 1.~~(xxx)~exige (x) kb livres~para salvar."
RETRY = "~~verifique o cartão~na entrada 1 e tente~outra vez."
ENABLE = "para reativar o~autossalvamento,~pause e salve o jogo."
CODE = {
    0: "desligado", 1: "ligado", 2: "não", 3: "sim", 4: "voltar", 5: "continuar",
    6: "mono", 7: "estéreo",
    9: "novo jogo", 10: "carregar", 11: "opções", 12: "idioma",
    13: "opções de vídeo", 14: "opções de som", 15: "opções de jogo",
    16: "tela ampla", 17: "centralizar tela", 18: "volume dos efeitos",
    19: "volume da música", 20: "saída de áudio", 21: "vibração",
    22: "desligar salv. auto.", 23: "extras", 24: "jogo pausado", 25: "salvar jogo",
    26: "sair do jogo", 27: "retomar", 28: "escolher \\", 29: "^ voltar",
    32: "conecte o controle~analógico~dualshock@2~à entrada 1~para continuar.",
    33: "erro de disco", 34: "reinsira o disco de~crash twinsanity~para continuar.",
    35: "salv. auto. ativado", 36: "salv. auto. desativado",
    37: "para voltar a salvar~automaticamente,~pause a partida e~salve o jogo.",
    38: "use o direcional ou~o analógico esquerdo~do dualshock@2~na entrada 1 para~ajustar a posição~da imagem no centro~da sua televisão.",
    39: CHECK, 40: "formatando o cartão~de memória do ps2~na entrada 1." + LOCK,
    41: CHECK, 42: SAVE, 43: SAVE, 44: LOAD, 45: CHECK, 46: SAVE, 47: LOAD,
    48: "nenhum jogo salvo no~cartão de memória~da entrada 1.~~criar um arquivo de~(xxx)~para salvar o jogo?",
    49: CARD,
    50: "o cartão de memória~da entrada 1 não está~formatado.~~quer formatar agora?",
    51: "não há dados de~(xxx)~salvos no cartão de~memória que está~na entrada 1.",
    52: "espaço insuficiente~no cartão de memória~da entrada 1.~~(xxx)~precisa de (x) kb~livres para salvar.",
    53: "quer substituir~este jogo salvo?", 54: "onde deseja salvar?", 55: "qual jogo carregar?",
    56: "erro ao formatar!" + RETRY, 57: "erro ao salvar!" + RETRY, 58: "erro ao carregar!" + RETRY,
    59: "arquivo", 60: "vazio", 61: "cancelar", 62: "formatar", 63: "seguir sem salvar",
    64: "substituir", 65: "tentar de novo",
    66: "enquanto este ícone~estiver na tela,~não remova o cartão~de memória da entrada~1 nem o controle.~não reinicie nem~desligue o console.",
    67: "salvando o jogo~automaticamente." + WAIT,
    68: "fim de jogo", 69: "sair do jogo?", 70: "aperte start", 87: "carregando",
    95: "tem certeza de que~deseja formatar o~cartão de memória~da entrada 1?",
    96: "desligar salv. auto.?",
    178: "avançar \\",
    179: "erro no salv. auto.~~" + ENABLE,
    180: "cartão formatado", 181: "jogo salvo", 182: "jogo carregado", 183: CARD,
    184: "cancelar gravação?", 185: "gravação cancelada",
    186: "aceitar alterações", 187: "^ cancelar", 204: "criar arquivo",
}
for n, color in enumerate(("azul", "branca", "verde", "roxa", "vermelha", "amarela")):
    CODE[89 + n] = "gema " + color
for first, label in ((98, "chefes"), (114, "arte conceitual"), (130, "inimigos"),
                     (146, "vídeo"), (162, "arte inédita")):
    for n in range(16):
        CODE[first + n] = f"{label} {n + 1}"


def need(test, why):
    if not test:
        raise ValueError(why)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read_usa(iso):
    disc = Disc(iso)
    try:
        banks = {}
        for bank, (count, key) in KEYS.items():
            raw = disc.archive_file(f"Language/{bank}/American.txt")
            lines = list(filter(None, re.split(rb"[\r\n]+", raw or b"")))
            need(len(lines) == count and sha(b"\n".join(lines)) == key, f"Banco incompatível ({bank}).")
            banks[bank] = lines
        raw_font = disc.archive_file("Startup/Fonts/Crash.psf")
        need(sha(raw_font or b"") == FONT_KEY, "Fonte incompatível. Use a edição americana SLUS-20909.")
        return banks, psf.read_psf(raw_font)
    finally:
        disc.close()


def accent_cell(cell, letter):
    """Mesma célula original, com um sinal desenhado na paleta do jogo e espaço adicional acima."""
    base, mark = unicodedata.normalize("NFD", letter)
    width = len(cell[0])
    # Centro ótico, altura do sinal e espessura em texels. A origem fica 8 texels acima da célula.
    cx, cy = {"a": (12, 4), "e": (11, 4), "i": (8, 4), "o": (14, 9),
              "u": (14, 5), "c": (13, 42)}[base]
    if mark == "\N{COMBINING TILDE}":
        path = [(-6, 1.2), (-4, -1.2), (-2, -1.4), (2, 1.2), (4, 1), (6, -1.5)]
    elif mark == "\N{COMBINING CIRCUMFLEX ACCENT}":
        path = [(-5, 1.6), (-0.4, -1.7), (5, 1.4)]
    elif mark == "\N{COMBINING CEDILLA}":
        path = [(0, -1.5), (-1.2, 1.1), (1.6, 2.4), (1.4, 4.5), (-2.3, 6.5), (-3.9, 6.2)]
    elif mark == "\N{COMBINING DIAERESIS}":
        path = None
    else:
        side = 1 if mark == "\N{COMBINING ACUTE ACCENT}" else -1
        path = [(-2.1 * side, 1.7), (3.1 * side, -1.7)]

    def sdf(x, y):
        if not path:
            return math.hypot(abs(x) - 4.1, y) - 1.75
        best = 99
        for (x0, y0), (x1, y1) in zip(path, path[1:]):
            dx, dy = x1 - x0, y1 - y0
            t = ((x - x0)*dx + (y - y0)*dy) / (dx*dx + dy*dy)
            t = min(1, max(0, t))
            best = min(best, math.hypot(x - x0 - dx*t, y - y0 - dy*t))
        return best - (1.55 if len(path) == 2 else 1.28)

    def coverage(distance):
        return min(1, max(0, 0.5 - distance))

    def over(bg, rgb, alpha):
        if alpha <= 0:
            return bg
        under = (1 - alpha)*bg[3]/127
        a = alpha + under
        return tuple(round((fg*alpha + b*under)/a) for fg, b in zip(rgb, bg)) + (round(127*a),)

    rows = [[(0, 0, 0, 0)]*width for _ in range(ASCENT)] + cell
    for j in range(max(0, cy - 4), min(len(rows), cy + 13)):
        for i in range(max(0, cx - 9), min(width, cx + 12)):
            x, y = i + 0.5 - cx, j + 0.5 - cy
            d = sdf(x, y)
            pixel = rows[j][i]
            # Sombra suave atrás da letra. O contorno claro separa o acento da sombra da letra.
            shadow = coverage((sdf(x - 2, y - 3) - 1)/3) * 0.8
            if shadow and pixel[3] < 127:
                pixel = over((0, 0, 0, round(127*shadow)), pixel[:3], pixel[3]/127) if pixel[3] else (0, 0, 0, round(127*shadow))
            pixel = over(pixel, (126, 127, 127), coverage(d - 1))
            fill = (127, 19, 1) if base == "c" else (127, round(84 - 3*y), 0)
            rows[j][i] = over(pixel, fill, coverage(d))
    return rows


def make_font(font):
    # Os seis glifos de base ficam na primeira página da fonte americana.
    source = font["pages"][0]
    sw, sh, src = gs.decode_page(source["header"], source["image"])
    need((sw, sh) == (128, 256), "Página da fonte inesperada.")
    palette = sorted({tuple(src[i:i+4]) for i in range(0, len(src), 4)})
    need(palette[0] == (0, 0, 0, 0) and len(palette) <= 256, "Paleta inesperada.")
    indices = {p: i for i, p in enumerate(palette)}

    def nearest(pixel):
        if pixel not in indices:
            def distance(k):
                p = palette[k]
                return sum((a-b)**2 for a, b in zip(pixel, p)) + 2*(p[3] - pixel[3])**2
            indices[pixel] = min(range(len(palette)), key=distance)
        return indices[pixel]

    dst = bytearray(W * H)
    glyphs, x, y = [], 1, 1
    for letter in LOWER:
        base = unicodedata.normalize("NFD", letter)[0]
        g = font["glyphs"][ord(base) - font["first"]]
        need(g["page"] == 1 and g["h"] == 45*16, f"Letra inesperada ({base}).")
        left, top, width = int(g["u"]/16), int(g["v"]/16), int(g["w"]/16)
        cell = []
        for r in range(45):
            pos = ((top - r)*sw + left)*4
            cell.append([tuple(src[p:p+4]) for p in range(pos, pos + 4*width, 4)])
        rows = accent_cell(cell, letter)
        if x + width >= W:
            x, y = 1, y + len(rows) + 2
        need(y + len(rows) < H, "O atlas de acentos ficou sem espaço.")
        for r, row in enumerate(rows):
            pos = (H - 1 - y - r)*W + x
            dst[pos:pos+width] = bytes(map(nearest, row))
        glyphs.append(dict(page=1, u=(x + 0.5)*16, v=(H - y - 0.5)*16, w=g["w"], h=len(rows)*16))
        x += width + 2

    # Reutiliza os parâmetros de desenho da própria mídia com IDs exclusivos, sem sobrescrever a fonte do jogo.
    material = source["material"]
    shader = dict(material["shaders"][0], texture=TEX_ID, leftover=bytes(16))
    material = dict(material, shaders=[shader], name=b"MenuPTBR.tga\0")
    palette += [(0, 0, 0, 0)] * (256-len(palette))
    page = dict(texture_id=TEX_ID, material_id=MAT_ID, header=gs.make_header(W, H),
                image=gs.encode_page(W, H, dst, palette), leftover=bytes(gs.LEFTOVER_SIZE), material=material)
    codepoints = list(map(ord, LOWER + LOWER.upper()))
    encoded = psf.write_psf([page], 0, glyphs * 2, codepoints)
    check = psf.read_psf(encoded)
    restored = check["pages"][0]
    need(check["codepoints"] == codepoints, "Tabela TEGM incorreta.")
    need(gs.decode_page(restored["header"], restored["image"]) ==
         (W, H, b"".join(bytes(palette[i]) for i in dst)), "O atlas não sobreviveu à conversão GS.")
    for g, orig in zip(check["glyphs"], glyphs * 2, strict=True):
        need(g["page"] == 1 and g["w"] == orig["w"] and g["h"] == orig["h"], "Métricas do atlas incorretas.")
    return encoded, {cp: g["w"]/16 for cp, g in zip(codepoints, check["glyphs"])}


def make_bank(banks, font, extended):
    widths = {font["first"] + i: g["w"]/16 for i, g in enumerate(font["glyphs"])
              if g["page"] or font["first"] + i == 32}
    widths.update(extended)
    english = banks["Code"]
    translated = list(english)
    problems = []
    for i, value in sorted(CODE.items()):
        raw = value.encode("latin1")
        need(raw and not set(b"\0\r\n").intersection(raw) and not raw.startswith(b"@@ "), f"Texto inválido em Code {i}.")
        tokens = rb"\(xxx\)|\(x\)|[\\^@<>{}\[\]\xa6\xac]"
        need(sorted(re.findall(tokens, raw)) == sorted(re.findall(tokens, english[i])),
             f"Símbolo ou marcador perdido em Code {i}.")
        need(len(raw) <= 2048 and raw.count(b"~") < 64, f"Texto muito longo em Code {i}.")
        # Estimativa conservadora em texels, adaptada dos contextos de native/tools/text/fit.py.
        cap = 310 if i in (28, 29, 178, 187) else 554
        for line in raw.replace(b"(xxx)", b"crash twinsanity").replace(b"(x)", b"999").split(b"~"):
            need(all(b in widths for b in line), f"Glifo ausente em Code {i}.")
            width = sum(widths[b] for b in line)
            if width > cap:
                problems.append(f"Code {i} ({width:.0f}/{cap}) {line.decode('latin1')}")
        # The game's String buffers grow by 32 bytes. A translated card message
        # crossing a bucket can change the subsequent allocation order of bodies.
        need(len(raw) // 32 == len(banks["Code"][i]) // 32,
             f"Code {i} mudou a classe de alocação do texto original.")
        translated[i] = raw
    need(not problems, "Linhas muito largas\n" + "\n".join(problems))
    result = bytearray()
    for section, strings in (("Code", translated), ("AgentLab", banks["AgentLab"])):
        count, key = KEYS[section]
        need(len(strings) == count, f"Contagem incorreta em {section}.")
        result += f"@@ {section} {count} {key}\r\n".encode("ascii")
        result += b"\r\n".join(strings) + b"\r\n"
    return bytes(result)


def generate(iso, out, refresh_build=False):
    dest = out.resolve() / "portuguese"
    # Dentro do projeto, use apenas analysis ou a pasta de recursos do CMake, ambas fora do Git.
    allowed = (ROOT / "analysis", ROOT / "native/build-pc/language")
    need(not dest.is_relative_to(ROOT) or any(dest.is_relative_to(folder) for folder in allowed),
         "Escolha uma saída fora do projeto, em analysis ou em native/build-pc/language.")
    if refresh_build:
        need(dest == ROOT / "native/build-pc/language/portuguese",
             "Atualização permitida somente na pasta de recursos do CMake.")
        for part in ("data", "data/ptbr.font", "data/ptbr.bank", "mod.json"):
            need((dest / part).resolve() == dest / part, "Caminho redirecionado na pasta de compilação.")
    else:
        need(not dest.exists() and not dest.is_symlink(), f"A pasta {dest} já existe. Escolha outra saída.")
    banks, font = read_usa(iso)
    atlas, extended = make_font(font)
    bank = make_bank(banks, font, extended)
    manifest = {
        "schema": 2, "id": "portuguese", "kind": "language", "version": "0.1.0",
        "name": "Português (Brasil)", "description": "Menus e mensagens de sistema em português brasileiro.",
        "files": [],
        "language": {"id": "portuguese", "label": "pt-br", "text_bank": "data/ptbr.bank",
                     "font": "data/ptbr.font", "direction": "ltr"},
    }
    dest.mkdir(parents=True, exist_ok=refresh_build)
    data = dest / "data"
    data.mkdir(exist_ok=refresh_build)
    payload = {"data/ptbr.font": atlas, "data/ptbr.bank": bank,
               "mod.json": (json.dumps(manifest, indent=2) + "\n").encode("utf-8")}
    for part, body in payload.items():
        target = dest / part
        if not target.is_file() or target.read_bytes() != body:
            tmp = target.with_suffix(target.suffix + ".next")
            with tmp.open("xb") as handle:
                handle.write(body)
            tmp.replace(target)
    changed = sum(CODE[i].encode("latin1") != banks["Code"][i] for i in CODE)
    print(f"{dest}\nCode {changed}/205 alteradas. AgentLab 100/100 preservadas.")
    print(f"Banco {len(bank)} bytes. Fonte {len(atlas)} bytes, {len(extended)} caracteres, {len(LOWER)} desenhos.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Gera o pacote local de menus PT-BR para a ISO americana.")
    parser.add_argument("--iso", required=True, type=Path, help="ISO original SLUS-20909 para leitura")
    parser.add_argument("--out", required=True, type=Path, help="pasta de mods que receberá a subpasta portuguese")
    parser.add_argument("--refresh-build", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    try:
        generate(args.iso, args.out, args.refresh_build)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
