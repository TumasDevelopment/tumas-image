import argparse
from decimal import Decimal
from html import escape
import os
from pathlib import Path
import re
import sys
import tempfile
from urllib.parse import urlsplit


CAMPI = ("ISO", "SHA256", "Dimensione", "Costruita")
NOME_ISO = re.compile(r"tumas-os-(\d+\.\d+\.\d+)-(\d{8})-([0-9a-fA-F]{7,40})-x86_64\.iso")
SHA256 = re.compile(r"[0-9a-fA-F]{64}")
STILE = """\
:root { color-scheme: light dark; background: #fff; color: #242424; }
body { font: 1rem/1.65 system-ui, sans-serif; max-width: 72ch; margin: 2rem auto; padding: 0 1rem; }
a { color: #174b9a; }
a, code, dd { overflow-wrap: anywhere; }
dd { margin-inline-start: 0; }
:focus-visible { outline: 2px solid currentColor; outline-offset: 3px; }
@media (prefers-color-scheme: dark) {
  :root { background: #191919; color: #f2f2f2; }
  a { color: #a9ccff; }
}
"""


def leggi_metadati(percorso):
    campi = {}
    for riga in percorso.read_text(encoding="utf-8").splitlines():
        chiave, separatore, valore = riga.partition(":")
        chiave = chiave.strip()
        if not separatore or chiave not in CAMPI:
            continue
        if chiave in campi:
            raise ValueError(f"campo doppio: {chiave}.")
        campi[chiave] = valore.removeprefix(" ")
    for chiave in CAMPI:
        if not campi.get(chiave, "").strip():
            raise ValueError(f"campo mancante: {chiave}.")
    return campi


def verifica_somma(percorso, nome, impronta):
    righe = percorso.read_text(encoding="utf-8").splitlines()
    if len(righe) != 1 or "  " not in righe[0]:
        raise ValueError("il file .sha256 deve avere una riga con impronta SHA256, due spazi e nome della ISO.")
    somma, _, nome_somma = righe[0].partition("  ")
    if not SHA256.fullmatch(somma):
        raise ValueError("impronta SHA256 non valida nel file .sha256.")
    if somma.lower() != impronta.lower():
        raise ValueError("impronta SHA256 diversa fra i due file.")
    if nome_somma != nome:
        raise ValueError("nome della ISO diverso fra i due file.")


def prefisso_download(indirizzo):
    if indirizzo is None:
        return ""
    if not indirizzo.startswith("https://"):
        raise ValueError("l’indirizzo deve iniziare con https://.")
    try:
        parti = urlsplit(indirizzo)
    except ValueError:
        raise ValueError("indirizzo HTTPS non valido.") from None
    if parti.username is not None or parti.password is not None:
        raise ValueError("l’indirizzo non può contenere credenziali.")
    if not parti.hostname:
        raise ValueError("l’indirizzo HTTPS deve contenere un nome di dominio o un indirizzo IP.")
    return indirizzo.removesuffix("/") + "/"


def testo_html(valore):
    # I riferimenti numerici preservano il testo anche per le sequenze vietate nel sorgente.
    return re.sub(r"src=|@import|url\(|http://", lambda m: f"&#{ord(m[0][0])};{m[0][1:]}",
                  escape(valore), flags=re.IGNORECASE)


def pagina(campi, versione, gigabyte, prefisso):
    nome = testo_html(campi["ISO"])
    collegamento = testo_html(prefisso + campi["ISO"])
    versione = testo_html(versione)
    return f"""\
<!DOCTYPE html>
<html lang="it">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>Tumas OS {versione} – Scarica la ISO</title>
<style>
{STILE}</style>
</head>
<body>
<main>
<h1>Scarica Tumas OS {versione}</h1>
<p>Questa è una versione di prova per i tester. Per sicurezza, prima di installare salva i dati.</p>
<p>Serve un PC x86_64.</p>
<dl>
  <dt>Data di costruzione</dt>
  <dd>{testo_html(campi["Costruita"])}</dd>
  <dt>Dimensione</dt>
  <dd>{gigabyte} GB ({testo_html(campi["Dimensione"])})</dd>
  <dt>Impronta SHA256</dt>
  <dd><code>{testo_html(campi["SHA256"])}</code></dd>
</dl>
<h2>File da scaricare</h2>
<ul>
  <li><a href="{collegamento}">{nome}</a></li>
  <li><a href="{collegamento}.sha256">{nome}.sha256</a></li>
</ul>
<h2>Come verificare la ISO</h2>
<h3>Linux</h3>
<p>Apri il terminale nella cartella che contiene la ISO e il file .sha256 ed esegui:</p>
<p><code>sha256sum -c {nome}.sha256</code></p>
<h3>Windows</h3>
<p>Apri PowerShell nella cartella che contiene la ISO ed esegui:</p>
<p><code>Get-FileHash {nome} -Algorithm SHA256</code></p>
<p>Confronta a occhio l’impronta ottenuta con quella riportata in questa pagina.</p>
<h2>Segnalazioni</h2>
<p>Segnala eventuali problemi su <a href="https://link.tumas.net">https://link.tumas.net</a>.</p>
</main>
</body>
</html>
"""


def scrivi_pagina(uscita, html):
    uscita.mkdir(parents=True, exist_ok=True)
    temporaneo = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n", dir=uscita, delete=False) as file:
            temporaneo = Path(file.name)
            file.write(html)
        os.replace(temporaneo, uscita / "index.html")
        temporaneo = None
    finally:
        if temporaneo is not None:
            temporaneo.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description="Genera una pagina statica per scaricare la ISO di Tumas OS.")
    parser.add_argument("--metadati", type=Path, required=True, metavar="FILE.iso.txt",
                        help="file con righe Chiave: valore per ISO, SHA256, Dimensione e Costruita")
    parser.add_argument("--somma", type=Path, required=True, metavar="FILE.iso.sha256",
                        help="file con una riga: impronta SHA256, due spazi e nome della ISO")
    parser.add_argument("--uscita", type=Path, required=True, metavar="CARTELLA",
                        help="cartella in cui scrivere index.html")
    parser.add_argument("--indirizzo", metavar="https://...", help="indirizzo HTTPS di base per i download")
    argomenti = parser.parse_args()
    try:
        campi = leggi_metadati(argomenti.metadati)
        nome = NOME_ISO.fullmatch(campi["ISO"])
        if not nome:
            raise ValueError("nome della ISO non conforme al formato tumas-os-X.Y.Z-AAAAMMGG-commit-x86_64.iso.")
        if not SHA256.fullmatch(campi["SHA256"]):
            raise ValueError("impronta SHA256 non valida nei metadati.")
        verifica_somma(argomenti.somma, campi["ISO"], campi["SHA256"])
        dimensione = re.fullmatch(r"(\d+) byte", campi["Dimensione"])
        gigabyte = Decimal(dimensione[1] + "e-9") if dimensione else Decimal(0)
        if gigabyte <= 0:
            raise ValueError("Dimensione non valida: indicare un numero positivo seguito da ' byte'.")
        prefisso = prefisso_download(argomenti.indirizzo)
        html = pagina(campi, nome[1], f"{gigabyte:.2f}".replace(".", ","), prefisso)
        scrivi_pagina(argomenti.uscita, html)
    except (OSError, UnicodeError) as errore:
        print(f"pagina-download.py: operazione sui file non riuscita ({errore}).", file=sys.stderr)
        return 1
    except ValueError as errore:
        print(f"pagina-download.py: {errore}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
