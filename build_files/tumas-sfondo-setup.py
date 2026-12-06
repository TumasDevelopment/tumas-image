"""Genera lo sfondo senza logo per la sola sessione di Plasma Setup."""

import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def palette_predefinita(percorso):
    voci = json.loads(percorso.read_text(encoding="utf-8"))
    if isinstance(voci, dict):
        voci = voci["palettes"]
    predefinite = [voce for voce in voci if voce.get("predefinita") is True]
    if len(predefinite) != 1:
        raise ValueError(f"{percorso}: attesa una sola palette predefinita, trovate {len(predefinite)}")
    return predefinite[0]


def svg_senza_logo(percorso):
    righe = percorso.read_text(encoding="utf-8").splitlines(keepends=True)
    immagini = [indice for indice, riga in enumerate(righe) if "<image " in riga]
    if len(immagini) != 1:
        raise ValueError(f"{percorso}: attesa una sola riga <image per il logo, trovate {len(immagini)}")
    if 'href="logo' not in righe[immagini[0]]:
        raise ValueError(f"{percorso}: la riga <image non contiene il logo")
    del righe[immagini[0]]
    return "".join(righe)


def genera(uscita):
    setup = uscita / "plasma-setup"
    if setup.exists():
        shutil.rmtree(setup)
    palette = palette_predefinita(uscita / "palettes.json")
    sfondo = uscita / "wallpapers" / palette["sfondo"]
    variante = "images_dark" if palette["variante_predefinita"] == "scuro" else "images"

    with tempfile.TemporaryDirectory(dir=uscita) as temporanea:
        lavoro = Path(temporanea)
        pacchetto = lavoro / "plasma-setup" / "wallpapers" / "Default"
        immagini = pacchetto / "contents" / "images"
        scure = pacchetto / "contents" / "images_dark"
        immagini.mkdir(parents=True)
        scure.mkdir()
        shutil.copyfile(sfondo / "metadata.json", pacchetto / "metadata.json")
        for larghezza, altezza in (("5120", "2880"), ("1440", "2960")):
            nome = f"{larghezza}x{altezza}.jxl"
            originale = sfondo / "contents" / variante / f"{nome}.svg"
            svg = lavoro / f"{nome}.svg"
            png = svg.with_suffix(".png")
            svg.write_text(svg_senza_logo(originale), encoding="utf-8")
            subprocess.run(["rsvg-convert", "--width", larghezza, "--height", altezza,
                            "--output", png, svg], check=True)
            subprocess.run(["cjxl", png, immagini / nome, "-d", "1", "--quiet"], check=True)
            shutil.copyfile(immagini / nome, scure / nome)
        (lavoro / "plasma-setup" / "senza-logo").touch()
        (lavoro / "plasma-setup").rename(setup)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Uso: tumas-sfondo-setup.py <cartella di uscita>")
    try:
        genera(Path(sys.argv[1]))
    except FileNotFoundError as errore:
        sys.exit(f"File o comando mancante: {errore.filename}")
    except (ValueError, KeyError, OSError, subprocess.CalledProcessError) as errore:
        sys.exit(f"Generazione dello sfondo di Plasma Setup fallita: {errore}")
