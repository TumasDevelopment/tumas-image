import argparse
import gzip
from pathlib import Path
import re
import sys
import zlib


def leggi_gzip(percorso):
    compresso = percorso.read_bytes()
    if not compresso.startswith(b"\x1f\x8b"):
        raise ValueError("il file non è gzip.")
    try:
        return gzip.decompress(compresso)
    except (gzip.BadGzipFile, EOFError, zlib.error):
        raise ValueError("file gzip non valido o troncato.") from None


def leggi_buildstamp(dati):
    inizio = 0
    buildstamp = None
    while True:
        intestazione = dati[inizio:inizio + 110]
        if not re.fullmatch(rb"070701[0-9a-fA-F]{104}", intestazione):
            raise ValueError("archivio cpio newc non valido o troncato.")

        dimensione_file = int(intestazione[54:62], 16)
        dimensione_nome = int(intestazione[94:102], 16)
        inizio_nome = inizio + len(intestazione)
        fine_nome = inizio_nome + dimensione_nome
        nome = dati[inizio_nome:fine_nome]
        # Nome e dati sono allineati al multiplo di quattro successivo.
        inizio_file = fine_nome + (-fine_nome % 4)
        fine_file = inizio_file + dimensione_file
        inizio = fine_file + (-fine_file % 4)
        if not nome.endswith(b"\0") or inizio > len(dati):
            raise ValueError("archivio cpio newc non valido o troncato.")

        if nome == b"TRAILER!!!\0":
            break
        if nome in (b".buildstamp\0", b"./.buildstamp\0"):
            buildstamp = dati[inizio_file:fine_file]

    if buildstamp is None:
        raise ValueError("manca .buildstamp alla radice dell'archivio.")
    return buildstamp


def leggi_versione(buildstamp):
    for riga in buildstamp.splitlines():
        chiave, separatore, valore = riga.partition(b"=")
        if separatore and chiave.strip() == b"version":
            return valore.strip().decode("utf-8")
    raise ValueError("in .buildstamp manca la riga version.")


def main():
    parser = argparse.ArgumentParser(description="Controlla la versione in .buildstamp.")
    parser.add_argument("immagine", metavar="product.img", type=Path)
    parser.add_argument("versione")
    argomenti = parser.parse_args()

    try:
        trovata = leggi_versione(leggi_buildstamp(leggi_gzip(argomenti.immagine)))
        if trovata != argomenti.versione:
            raise ValueError(f'versione attesa "{argomenti.versione}", trovata "{trovata}".')
    except (OSError, ValueError) as errore:
        print(f"controlla-buildstamp.py: {errore}", file=sys.stderr)
        return 1

    print(f"  ok  .buildstamp in images/product.img, versione {trovata}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
