"""Confere o catálogo PT-BR contra a fonte e os relógios da edição americana."""
from pathlib import Path
import argparse
import hashlib
import json
import re
from ptbr_menu import ROOT, Disc, make_font, read_usa
from test_audio_banks import resources, streams

# Gritos, risadas, efeitos, vocalizações sem palavras e uma entrada vazia.
AMBIENT = {0, 31, 32, 41, 43, 48, 55, 64, 66, 67, 68}
AMBIENT_FX = {434, 882, 902, 1059, 1060, 1061, 1062}
SILENT = {"VIVENDI", "TTIDENT", "BONUS1", "BONUS2", "BONUS3", "BONUS4", "ATTRACT", "H02_N"}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def source_tracks(disc, inventory):
    # Os dois pares de recursos repetidos só compartilham tempos se forem idênticos.
    entries = sorted((offset, v) for (_, offset), v in streams(disc).items() if v["bank"] == "AMERICAN")
    require(len(entries) == 69 and entries[18][1] == entries[19][1], "Banco de falas inesperado")
    speech = {offset: ("A18" if i == 19 else f"A{i:02}", 1000*v["samples"]/v["rate"])
              for i, (offset, v) in enumerate(entries) if i not in AMBIENT}
    # O leitor dos bancos já desconta o bloco de preenchimento após o marcador de fim.
    effects = {i: (f"Fx{i}", v["samples"]*4096/(48*v["pitch"]))
               for (kind, i), v in resources(disc).items() if kind == 7 and i not in AMBIENT_FX}
    movies = json.loads(inventory.read_text(encoding="utf8"))["videos"]
    require(len(movies) == 22, "Inventário incompleto")
    hashes = {}
    films = {}
    for row in movies:
        key = Path(row["name"]).stem
        data = disc.disc_file("FMV/" + row["name"])
        require(data and hashlib.sha256(data).hexdigest() == row["sha256"], f"{key} difere da ISO")
        require(key not in hashes and row["video"]["r_frame_rate"] == "30/1", f"{key} inesperado")
        hashes[key] = row["sha256"]
        if key not in SILENT:
            frames = int(row["video"]["nb_read_frames"])
            films[key] = ("B04_A" if key == "H04_A" else key, 1000*frames/30)
    require(SILENT | {"B04_A", "H04_A"} <= hashes.keys(), "Filmes inesperados")
    require(hashes["B04_A"] == hashes["H04_A"], "Filmes B04_A e H04_A diferentes")
    return {"Speech": speech, "Effects": effects, "Films": films}


def verify_catalog(data, tracks, widths):
    cues = re.findall(r"constexpr Cue k(\w+)\[\] = \{(.*?)\};", data, re.S)
    blocks = dict(cues)
    require(len(blocks) == len(cues), "Bloco de legendas repetido")
    durations = {}
    for name, sources in tracks.items():
        table = re.search(rf"constexpr Track k{name}\[\] = \{{(.*?)\}};", data, re.S)
        require(table, f"Tabela {name} ausente")
        pattern = r'Film\("(\w+)", k(\w+)\),' if name == "Films" else r'Voice\((0x[\da-f]+|\d+), k(\w+)\),'
        seen = set()
        for line in table[1].strip().splitlines():
            if not line.strip():
                continue
            ref = re.fullmatch(pattern, line.strip())
            require(ref, f"{name} referência inválida {line!r}")
            resource = ref[1] if name == "Films" else int(ref[1], 0)
            require(resource in sources and resource not in seen, f"{name} recurso inválido ou repetido {resource}")
            key, duration = sources[resource]
            require(ref[2] == key, f"{name} {resource} aponta para {ref[2]} em vez de {key}")
            require(durations.setdefault(key, duration) == duration, f"{key} durações divergentes")
            seen.add(resource)
        require(seen == sources.keys(), f"{name} sem cobertura em {sources.keys()-seen}")
    require(durations.keys() == blocks.keys(), "Referência inválida ou bloco órfão")
    rows = {}
    min_time = 99999
    max_width = max_rate = 0
    for key, duration in durations.items():
        previous = 0
        count = 0
        for line in blocks[key].strip().splitlines():
            m = re.fullmatch(r'\s*\{(\d+), (\d+), "([^"\\]+)"\},', line)
            require(m, f"{key} linha inválida {line!r}")
            begin, end, text = int(m[1]), int(m[2]), m[3]
            tag = f"{key} {begin} ms"
            require(previous <= begin < end <= duration+2, f"{tag} fora de ordem ou do clipe")
            require(len(text) <= 63 and text.count("~") <= 1, f"{tag} texto muito longo")
            for part in text.split("~"):
                require(part.strip() and all(ord(c) <= 255 and c in widths for c in part), f"{tag} glifo ausente")
                width = sum(widths[c] for c in part)
                require(width <= 935, f"{tag} linha larga demais")
                max_width = max(max_width, width)
            speed = len(text)*1000/(end-begin)
            require(speed <= 18, f"{tag} leitura rápida demais")
            max_rate = max(max_rate, speed)
            min_time = min(min_time, end-begin)
            count += 1
            previous = end
        require(count > 0, f"{key} sem falas")
        rows[key] = count
    return dict(unique_cues=sum(rows.values()), voice_entries=len(tracks["Speech"]),
                short_voices=len(tracks["Effects"]), movies_with_speech=len(tracks["Films"]), shortest_ms=min_time,
                fastest_cps=round(max_rate, 2), widest_texels=max_width, tracks=rows)


def verify(iso, inventory):
    _, font = read_usa(iso)
    widths = {chr(font["first"] + i): g["w"]/16 for i, g in enumerate(font["glyphs"]) if g["page"] or i == 0}
    widths.update({chr(k): v for k, v in make_font(font)[1].items()})
    disc = Disc(iso)
    try:
        tracks = source_tracks(disc, inventory)
    finally:
        disc.close()
    data = (ROOT / "native/platform/nativeee/host/subtitles_pt.h").read_text(encoding="utf8")
    return verify_catalog(data, tracks, widths)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--iso", type=Path, required=True)
    ap.add_argument("--inventory", type=Path, default=ROOT / "analysis/fmv.json")
    args = ap.parse_args()
    print(json.dumps(verify(args.iso, args.inventory), indent=2))
