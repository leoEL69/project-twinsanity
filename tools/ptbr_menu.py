"""Cria um pacote local e opcional para a interface da edição americana de Twinsanity.

Use python tools/ptbr_menu.py --iso "caminho da ISO americana" --out "pasta de mods vazia".
Para experimentar, passe --mods-dir "pasta de mods vazia" --text-language portuguese
--speech-language english ao jogo. A pasta de saída contém dados derivados da sua mídia.
Não compartilhe o pacote nem o adicione ao controle de versão.

O arquivo .bank usa um byte por letra (Latin-1), CRLF e índices de base zero.
O jogo usa ~ para quebra de linha e vários caracteres como botões. O pacote preserva
a voz em inglês. Port e Menu são seções opcionais, consultadas somente pelo PC.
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
WAIT = "~~aguarde a conclusão.~não feche o jogo~nem desligue o~computador."
LOCK = "~~para evitar perda de~dados, não feche o~jogo nem desligue o~computador."
CHECK = "verificando os dados~das partidas salvas~no cartão virtual." + LOCK
SAVE = "salvando o jogo." + WAIT
LOAD = "carregando o jogo." + WAIT
CARD = "cartão virtual~indisponível.~~(xxx)~precisa de (x) kb~livres para salvar."
RETRY = "~~verifique o acesso~à pasta de dados~e tente de novo."
ENABLE = "para reativar o~autossalvamento,~pause e salve o jogo."
CODE = {
    0: "não", 1: "sim", 2: "não", 3: "sim", 4: "voltar", 5: "continuar",
    6: "mono", 7: "estéreo",
    9: "novo jogo", 10: "carregar", 11: "opções", 12: "idioma",
    13: "opções de vídeo", 14: "opções de som", 15: "opções de jogo",
    16: "tela ampla", 17: "centralizar tela", 18: "volume dos efeitos",
    19: "volume da música", 20: "tipo de som", 21: "vibração",
    22: "desligar salv. auto.", 23: "extras", 24: "jogo pausado", 25: "salvar jogo",
    26: "sair do jogo", 27: "retomar", 28: "escolher \\", 29: "^ voltar",
    32: "conecte um controle~compatível com o~windows@ para~continuar a jogar.",
    33: "erro de disco", 34: "reinsira o disco de~crash twinsanity~para continuar.",
    35: "salv. auto. ativado", 36: "salv. auto. desativado",
    37: "para voltar a salvar~automaticamente,~pause a partida e~salve o jogo.",
    38: "use as setas do~teclado, o direcional~ou o analógico~esquerdo do controle~para centralizar a~imagem na tela do~seu pc com windows@.",
    39: CHECK, 40: "formatando o cartão~virtual usado para~salvar suas partidas." + LOCK,
    41: CHECK, 42: SAVE, 43: SAVE, 44: LOAD, 45: CHECK, 46: SAVE, 47: LOAD,
    48: "este cartão virtual~ainda não contém~nenhum jogo salvo.~~criar um arquivo de~(xxx)~neste computador?",
    49: CARD,
    50: "o cartão virtual~ainda não está~formatado.~~quer formatá-lo~agora?",
    51: "nenhuma partida de~(xxx)~foi encontrada no~cartão virtual deste~computador.",
    52: "não há espaço livre~suficiente neste~cartão virtual.~~(xxx)~precisa de (x) kb~livres para salvar.",
    53: "quer substituir~este jogo salvo?", 54: "onde deseja salvar?", 55: "qual jogo carregar?",
    56: "erro ao formatar!" + RETRY, 57: "erro ao salvar!" + RETRY, 58: "erro ao carregar!" + RETRY,
    59: "arquivo", 60: "vazio", 61: "cancelar", 62: "formatar", 63: "seguir sem salvar",
    64: "substituir", 65: "tentar de novo",
    66: "o jogo salva a sua~partida sempre que~este ícone aparece.~espere o ícone sumir~antes de encerrar o~jogo ou desligar o~computador.",
    67: "salvando o jogo~automaticamente." + WAIT,
    68: "fim de jogo", 69: "sair do jogo?", 70: "aperte start", 87: "carregando",
    95: "deseja formatar o~cartão virtual?~~os dados salvos nele~serão apagados.",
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


# A aba de progresso, os roteiros dos extras e os arquivos salvos usam os mesmos
# 16 nomes. No cartão, o jogo transforma cada espaço em uma quebra de linha.
LEVELS = (
    "ilha n. sanity", "selva trapalha", "caverna do caos", "treta no totem",
    "laboratório glacial", "escalada no gelo", "escorrega no gelo", "folia em alto-mar",
    "academia do mal", "caldeira maldita", "caos na classe", "fúria nos telhados",
    "ilha twinsanity", "pedras rolantes", "caça ao bandicoot", "agonia de formiga",
)
for n, name in enumerate(LEVELS):
    CODE[71 + n] = name
    CODE[188 + n] = name if n else "ilha n.sanity"

# Repetições e índices são intencionais. São textos de ShowTextLine, lidos
# por número pelos scripts. As seis entradas "zzz" são reservadas.
AGENT = {
    4: "valeu por jogar!", 5: "fazenda maluca", 6: "bate-toupeira",
    7: "...snif... snif, snif...",
    8: "me ajuda, crash!!",
    9: "querem me pôr de vestido!",
    10: "e de maria-chiquinha!~maria-chiquinha, droga!",
    11: "o que fiz pra merecer isso?",
    12: "que inveja da vida simples~desse povo da tribo...",
    13: "uga-ba-du-dá!!~( ...plá... plá... plá... )",
    14: "em harmonia com a~mãe natureza...",
    15: "o nobre javali,",
    16: "a humilde abelhinha...",
    17: "aaaargh!!!!!",
    18: "aaai!!! as ferroadas...~que dor!!!!!",
    19: "isso... não é bom...",
    20: "bem-vindo ao meu covil secreto!",
    21: "crash bandicoot!!!!",
    22: "desta vez você não vai escapar!!!",
    23: "muahahaha... hehehe...~(ronco de porco)",
    26: "aperte [ para girar",
    27: "pulo duplo com dois toques em \\",
    28: "deslize com ] ao correr",
    29: "dê uma barrigada com ] no ar",
    30: "aperte ] para agachar~e rastejar sob obstáculos",
    31: "pule no botão vermelho~para disparar o canhão",
    32: "dê uma barrigada no botão~vermelho e dispare o canhão",
    33: "gire no cortex e forme a dupla",
    34: "crash empurra objetos.~experimente!",
    35: "resolva enigmas e ganhe~gemas. crash gostar!",
    36: "até onde você pula?",
    37: "abra caminho pro cortex!",
    38: "pule no botão vermelho~para acionar a armadilha!",
    39: "pegue máscaras de aku aku~para se proteger!",
    40: "pule na caixa detonadora~e mande tudo pelos ares!",
    41: "aperte \\ e depois ] para~lançar cortex no botão",
    42: "aperte \\ e depois ] e jogue~cortex na boca do monstro",
    43: "use o raio trator e deposite~10 bolas de energia no funil",
    44: "pilote o disco voador~com o analógico esquerdo",
    45: "sobre a esfera de energia, use ]~e o raio trator a pega ou solta.",
    46: "pilote com o analógico esquerdo.~segure r1 para subir e desacelerar",
    47: "aperte [ para atirar.~segure [ para carregar o tiro",
    48: "derrube todos os discos voadores~antes que a porta blindada se abra!",
    49: "pirulitos rebatem tiros comuns!~carregue o tiro e desarme os ursos.",
    50: "três anos atrás...",
    51: "rápido! agache no mato~antes que o nativo veja você.",
    52: "vença os macacos do boliche~na luta e ganhe um bônus.",
    53: "pule nas caixas de tnt~para acender o pavio.",
    54: "gire para rebater os~raios de plasma do cortex.",
    55: "dê barrigadas nos botões~para fechar as portas",
    56: "use cortex para girar as~manivelas vermelhas.",
    57: "gire no cortex para~roubar o cristal.",
    58: "acerte os cristais na ordem~certa e derrube as pedras.",
    59: "gire nas pedras para que~quiquem sobre a água.",
    60: "agache no barco~e se esconda.",
    61: "esmague a minhoca e siga-a~para salvar cortex.",
    62: "use \\ e ] para esmagar~as minhocas gulosas.",
    63: "dê algo pra ele mastigar.",
    64: "enquanto isso...",
    65: "guie a moto flutuante~com o analógico esquerdo.",
    66: "use cortex para abrir~caminho para crash.",
    67: "jogue cortex nos botões~para abrir caminho.",
    68: "use cortex para quebrar~tudo pelo caminho.",
    69: "use cortex para burlar os~terminais de segurança.",
    70: "aperte o botão para abrir~as saídas de fogo.",
    71: "corra até o navio de n. gin~antes que ele zarpe.",
    72: "use ] para agachar e acelerar.",
    73: "use \\ para dar um pulinho.",
    74: "faça n. gin destruir~o próprio posto de vigia.",
    75: "aperte [ para atirar rápido.",
    76: "segure [ para~carregar o disparo.",
    77: "use \\ e ] para pular com~uma explosão em volta.",
    78: "use os botões de ombro~para andar de lado.",
    79: "aperte ] ao correr para~usar a cabeça.",
    80: "quebre caixas de munição~para recarregar.",
    81: "entre de fininho na escola~e encontre nina.",
    82: "dê descarga e mande cortex~pelos canos do esgoto.",
    83: "aperte o botão vermelho~para dar a descarga.",
    84: "gire todas as válvulas azuis~para ligar os canos.",
    85: "atire nas costas de madame~amberly. sem dó!",
    86: "corra para salvar nina~das garras do crash malvado.",
    87: "ative as máquinas com~as esferas de energon.",
    88: "aperte [ para lançar mísseis.",
    89: "segure [ para~carregar o disparo.",
    90: "use os botões de ombro~para andar de lado.",
    91: "use ] para ligar a motosserra.",
    92: "alcance o dirigível do cortex!",
    93: "gire o cata-vento para~acordar as gárgulas.",
    94: "use ] para socar.",
    95: "use \\ e ] para pular,~agarrar e se puxar.",
    96: "aperte \\ para saltar~para longe da parede.",
    97: "suba no barco, peludão!~eu te levo pro outro lado.",
    98: "gire e use ] para um supersoco.",
    99: "rápido! agache no mato~antes que o nativo veja você.",
}

# Nomes e valores de interface do PC. As chaves são os rótulos já fornecidos
# pelo port, nunca os identificadores de preferências, arquivos ou scripts.
PORT = {"text language": "idioma do texto", "speech language": "idioma das vozes"}
HELP = {
    "vsync on: the display refresh caps the frame rate": "com vsync, o monitor limita os fps",
    "the game rate changes the next time the game starts": "reinicie o jogo para mudar a frequência",
}
VIDEO = {
    "aspect ratio": "proporção", "auto": "auto", "normal": "4:3", "wide": "16:9",
    "wide ten": "16:10", "ultra wide": "21:9", "super wide": "32:9",
    "resolution": "resolução", "texture filter": "filtro", "point": "sem filtro",
    "texture scale": "texturas", "bicubic": "bicúbico", "sharp": "nítido",
    "off": "não", "on": "sim", "off (uncapped)": "não (fps livre)",
    "frame rate": "limite de fps", "uncapped": "livre",
    "display mode": "tela", "windowed": "janela", "fullscreen": "tela cheia",
    "borderless": "sem bordas", "fps overlay": "mostrar fps", "game rate": "ritmo do jogo",
}
MODS = {
    "infinite lives": "vidas infinitas", "speedrun mode": "contra o tempo",
    "speedrun": "cronômetro", "reset to run start": "zerar cronômetro",
    "level select": "escolher fase", "title screen": "tela inicial",
    "boss: mecha-bandicoot": "chefe: mecha-bandicoot",
    "boss: tikimon": "chefe: tiki mon", "cortex's throne": "trono do cortex",
    "totem beach": "praia do totem", "island pier": "píer da ilha",
    "boss: henchmania": "chefe: henchmania", "airship": "dirigível",
    "classroom: cortex": "escola do cortex", "twinsanity lab": "laboratório dos gêmeos",
    "psychotron exit": "saída do psicotron",
    "boss: dingodile": "chefe: dingodile", "boss: uka uka": "chefe: uka uka",
    "boss: madame amberly": "chefe: madame amberly",
    "10th dimension": "décima dimensão", "gone a bit coco": "coco da cabeça",
    "boss: evil twins": "chefes: gêmeos do mal", "credits": "créditos",
}

def menu_labels(banks):
    # O seletor usa os nomes de Code exceto a grafia da primeira ilha.
    stages = {("n. sanity island" if not i else banks["Code"][71+i].decode("ascii")): text
              for i, text in enumerate(LEVELS)}
    return {**VIDEO, **HELP, **MODS, **stages}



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
    # Os glifos de PS2 ocupam lugares de sinais e letras. Alguns botões têm
    # o bit alto ligado (0xA6 e 0xAC). A ordem do comando também importa.
    tokens = rb"\(xxx\)|\(x\)|[\\^@<>{}\[\]\xa6\xac]|r1"
    problems = []

    def check(name, raw, cap, rows=1):
        need(raw and not set(b"\0\t\r\n").intersection(raw) and not raw.startswith(b"@@ "),
             f"Texto inválido em {name}.")
        lines = raw.split(b"~")
        need(len(lines) <= rows, f"Quebras demais em {name}.")
        for line in lines:
            need(all(b in widths for b in line), f"Glifo ausente em {name}.")
            width = sum(widths[b] for b in line)
            if width > cap:
                problems.append(f"{name} ({width:.0f}/{cap}) {line.decode('latin1')}")

    result = bytearray()

    def add(section, strings, key):
        nonlocal result
        result += f"@@ {section} {len(strings)} {key}\r\n".encode("ascii")
        result += b"\r\n".join(strings) + b"\r\n"

    for section, mapping, keep in (("Code", CODE, {8, 30, 31, 88, 97}),
                                   ("AgentLab", AGENT, {0, 1, 2, 3, 24, 25})):
        count, key = KEYS[section]
        need(set(mapping) == set(range(count)) - keep, f"Índices inesperados em {section}.")
        originals = banks[section]
        translated = list(originals)
        for i, original in enumerate(originals):
            name = f"{section} {i}"
            raw = mapping[i].encode("latin1") if i in mapping else original
            need(re.findall(tokens, raw) == re.findall(tokens, original),
                 f"Símbolo ou marcador perdido em {name}.")
            # CapacityFor em game/string.cpp arredonda com o terminador.
            # Mudar a classe pode alterar a ordem de colisões na fase seguinte.
            need(len(raw) // 32 == len(original) // 32,
                 f"{name} mudou a classe de alocação do texto original.")
            if section == "AgentLab":
                # Faixa inferior ao centro, normalmente em 0,5 da escala
                # original, até 0,75 no caminho direto de ShowTextLine.
                check(name, raw, 900, 2)
            elif 188 <= i <= 203:
                # SaveSlotWidget quebra a cada espaço, no máximo três palavras.
                check(name, raw.replace(b" ", b"~"), 304, 3)
            else:
                cap = 310 if i in (28, 29, 30, 31, 178, 187) else 554
                rows = 8 if 32 <= i <= 53 or i in (56, 57, 58, 66, 67, 95, 179, 183) else 1
                check(name, raw.replace(b"(xxx)", b"crash twinsanity").replace(b"(x)", b"999"), cap, rows)
            translated[i] = raw
        # GameController::LoadTexts mantém 8 KiB com o terminador por arquivo.
        need(len(translated) == count <= 256 and sum(len(t) + 2 for t in translated) < 8192,
             f"Tabela de {section} excedeu o armazenamento reservado.")
        add(section, translated, key)

    # As duas seções abaixo ficam no host. Nunca são lidas como textos do disco.
    for key, title in PORT.items():
        check(key, title.encode("latin1"), 554)
    add("Port", [v.encode("latin1") for v in PORT.values()], sha("\n".join(PORT).encode("ascii")))
    labels = menu_labels(banks)
    entries = []
    for key, text in labels.items():
        value = text.encode("latin1")
        need(len(value) < (64 if key in HELP else 32), f"Rótulo longo em {key}.")
        check(key, value, 1100 if key in HELP else 600)
        entries.append(key.encode("ascii") + b"\t" + value)
    add("Menu", entries, sha("\n".join(labels).encode("ascii")))

    # DrawMenuPage junta título, separador e escolha no mesmo String.
    # Confira também a alocação intermediária e o tamanho com o item pulsando.
    def choice(key, value):
        def pair(k):
            if isinstance(k, int):
                en = banks["Code"][k].decode("latin1")
                return en, CODE.get(k, en)
            return k, labels.get(k, PORT.get(k, k))
        left, right = pair(key), pair(value)
        en, pt = left[0] + " : ", left[1] + " : "
        need(len(en)//32 == len(pt)//32 and len(en + right[0])//32 == len(pt + right[1])//32,
             f"Classe de alocação incorreta na opção {key}/{value}.")
        check(f"{key}/{value}", (pt + right[1]).encode("latin1"), 800)

    for option, values in (
        (16, (0, 1)), (18, ("10",)), (19, ("10",)), (20, (6, 7, 8)), (21, (2, 3)),
        ("text language", ("en", "pt-br")), ("infinite lives", (0, 1)), ("speedrun mode", (0, 1)),
        ("aspect ratio", ("auto", "normal", "wide", "wide ten", "ultra wide", "super wide")),
        ("resolution", ("1x", "2x", "3x", "4x")), ("texture scale", ("auto", "1x", "2x", "4x", "8x", "16x")),
        ("texture filter", ("point", "original", "bilinear", "bicubic", "sharp")),
        ("vsync", ("off", "on", "off (uncapped)")), ("fps overlay", ("on", "off")),
        ("frame rate", ("auto", "uncapped", "240")), ("game rate", ("50 hz (pal)", "60 hz")),
        ("display mode", ("windowed", "fullscreen", "borderless")),
    ):
        for value in values:
            choice(option, value)
    need(not problems, "Linhas muito largas\n" + "\n".join(problems))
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
        "schema": 2, "id": "portuguese", "kind": "language", "version": "0.2.0",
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
    print(dest)
    for section, mapping in (("Code", CODE), ("AgentLab", AGENT)):
        changed = sum(text.encode("latin1") != banks[section][i] for i, text in mapping.items())
        print(f"{section} {changed}/{len(banks[section])} alteradas.")
    print(f"Port {len(PORT)} e Menu {len(menu_labels(banks))} entradas do PC.")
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
