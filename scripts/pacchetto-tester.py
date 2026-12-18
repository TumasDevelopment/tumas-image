import argparse
from html import escape
from pathlib import Path
import os
import posixpath
import re
import shutil
import sys
import tempfile
import unicodedata
import zipfile


PRIORITA = (
    "GUIDA-TESTER.md", "PROBLEMI-NOTI.md", "INSTALLARE-ACCANTO-A-WINDOWS.md",
    "MACCHINA-VIRTUALE.md",
)
COPIE = {
    "scripts/windows/controlla-pc.ps1": "strumenti/controlla-pc.ps1",
    "scripts/inventario-codec.sh": "strumenti/inventario-codec.sh",
    "LICENSE": "LICENSE",
}
MODULO = "MODULO-SEGNALAZIONE.md"
VERSIONE = r"[0-9]+\.[0-9]+\.[0-9]+"
TITOLO = re.compile(r"(#{1,6})[ \t]+(.+)")
LISTA = re.compile(r"([-*]|[0-9]+\.)([ \t]+)(.*)")
RECINTO = re.compile(r"```[ \t]*(?:[\w+-]+)?")
CODICE = r"(?<!`)`[^`]+`(?!`)"
TOKEN = re.compile(
    rf"(?P<codice>{CODICE})|!\[|<[!?]|</?(?P<tag>[a-zA-Z][\w:-]*)(?=[\s/>]|$)"
    rf"|\[(?P<etichetta>(?:{CODICE}|[^\[\]`])+)\]"
    r"\((?P<destinazione>(?:[^\s()]|\([^\s()]*\))*)\)"
    r"|(?P<url>(?i:https?://)[^\s<>`*]+)|\*{3,}|\*\*|`+"
    r"|(?P<enfasi>(?<![\w*_])(?P<segno>\*|_|~~)(?=\S)[^`*\n]+?(?<=\S)(?P=segno)(?![\w*_]))"
)
TAG_HTML = set("""
    a abbr acronym address applet area article aside audio b base basefont bdi bdo
    bgsound big blink blockquote body br button canvas caption center cite code col
    colgroup command data datalist dd del details dfn dialog dir div dl dt em embed
    fencedframe fieldset figcaption figure font footer form frame frameset h1 h2 h3
    h4 h5 h6 head header hgroup hr html i iframe image img input ins kbd keygen label
    legend li link listing main map mark marquee math menu menuitem meta meter nav
    nobr noembed noframes noscript object ol optgroup option output p param picture
    plaintext portal pre progress q rb rp rt rtc ruby s samp script search section
    select selectedcontent slot small source span strike strong style sub summary sup svg table
    tbody td template textarea tfoot th thead time title tr track tt u ul var video
    wbr xmp
""".split())
BARRE = re.compile(rf"{CODICE}|\|")

STILE = """\
:root { color-scheme: light dark; background: #fff; color: #242424; }
body { font: 1rem/1.65 system-ui, sans-serif; max-width: 72ch; margin: 2rem auto; padding: 0 1rem; }
a { color: #174b9a; overflow-wrap: anywhere; }
pre, .tabella { overflow-x: auto; }
pre, th { background: #eee; }
pre { padding: .8rem; }
table { border-collapse: collapse; }
th, td { border: 1px solid #888; padding: .3rem .6rem; text-align: left; }
:focus-visible { outline: 2px solid currentColor; outline-offset: 3px; }
@media (prefers-color-scheme: dark) {
  :root { background: #191919; color: #f2f2f2; }
  a { color: #a9ccff; }
  pre, th { background: #303030; }
}
"""


def nome_html(nome):
    return nome[:-3] + ".html"


def indirizzo(nome):
    return re.sub(r"[^a-zA-Z0-9_.~-]", lambda m: "".join(
        f"%{byte:02X}" for byte in m[0].encode("utf-8")
    ), nome_html(nome))


def celle(testo):
    testo = testo.strip().removeprefix("|").removesuffix("|")
    parti = []
    inizio = 0
    for occorrenza in BARRE.finditer(testo):
        if occorrenza[0] == "|":
            parti.append(testo[inizio:occorrenza.start()].strip())
            inizio = occorrenza.end()
    return parti + [testo[inizio:].strip()]


class Markdown:
    def __init__(self, nome, documenti):
        self.nome = nome
        self.documenti = documenti
        self.titolo = None
        self.ancore = set()
        self.riferimenti = []

    def errore(self, riga, messaggio):
        raise ValueError(f"{self.nome}, riga {riga}: {messaggio}")

    def collegamento(self, destinazione, riga):
        if re.match(r"https://[^/?#\\]+", destinazione, re.IGNORECASE):
            return destinazione
        if destinazione.startswith(("/", "\\")) or re.match(r"[a-zA-Z][a-zA-Z0-9+.-]*:", destinazione):
            self.errore(riga, f"collegamento non ammesso: {destinazione}")
        file, separatore, ancora = destinazione.partition("#")
        if file:
            if not file.endswith(".md"):
                self.errore(riga, f"collegamento non ammesso: {destinazione}")
            nome = posixpath.normpath(file)
            if nome not in self.documenti:
                return None
        else:
            if not separatore:
                self.errore(riga, "collegamento senza destinazione.")
            nome = self.nome
        if separatore:
            self.riferimenti.append((riga, nome, ancora))
        return (indirizzo(nome) if file else "") + separatore + ancora

    def in_linea(self, testo, riga, link=True):
        html, piano = [], []
        inizio = 0
        grassetto = None
        for token in TOKEN.finditer(testo):
            prima = testo[inizio:token.start()].replace("\n", " ")
            html.append(escape(prima))
            piano.append(prima)
            numero = riga + testo.count("\n", 0, token.start())
            simbolo = token[0]
            if token["codice"]:
                valore = simbolo[1:-1].replace("\n", " ")
                html.append(f"<code>{escape(valore)}</code>")
                piano.append(valore)
            elif simbolo == "**":
                html.append("<strong>" if grassetto is None else "</strong>")
                grassetto = numero if grassetto is None else None
            elif token["etichetta"]:
                etichetta, valore = self.in_linea(token["etichetta"], numero, link=False)
                destinazione = token["destinazione"]
                href = self.collegamento(destinazione, numero)
                html.append(f'<a href="{escape(href)}">{etichetta}</a>' if href and link else etichetta)
                if valore != destinazione and re.match(r"https://[^/?#\\]+", destinazione, re.IGNORECASE):
                    valore += f" ({destinazione})"
                piano.append(valore)
            elif token["url"] and link:
                href = simbolo.rstrip(".,;:!?")
                while href.endswith(")") and href.count(")") > href.count("("):
                    href = href[:-1]
                self.collegamento(href, numero)
                html.append(f'<a href="{escape(href)}">{escape(href)}</a>')
                html.append(escape(simbolo[len(href):]))
                piano.append(simbolo)
            elif simbolo.startswith(("![", "<!", "<?", "`", "***")) or token["enfasi"] or (token["tag"] or "").lower() in TAG_HTML:
                self.errore(numero, f"sintassi in linea non gestita: {simbolo}")
            else:
                valore = simbolo.replace("\n", " ")
                html.append(escape(valore))
                piano.append(valore)
            inizio = token.end()
        if grassetto is not None:
            self.errore(grassetto, "grassetto non chiuso.")
        resto = testo[inizio:].replace("\n", " ")
        return "".join(html) + escape(resto), "".join(piano) + resto

    def intestazione(self, titolo, numero):
        segni, testo = titolo.groups()
        html, piano = self.in_linea(re.sub(r"[ \t]+#+$", "", testo), numero)
        base = "".join(
            "-" if c.isspace() else c for c in piano.lower()
            if c.isspace() or c in "-_" or c.isalnum() or unicodedata.category(c).startswith("M")
        )
        ancora = base
        suffisso = 1
        while ancora in self.ancore:
            ancora = f"{base}-{suffisso}"
            suffisso += 1
        self.ancore.add(ancora)
        livello = len(segni)
        if livello == 1 and self.titolo is None:
            self.titolo = piano
        return f'<h{livello} id="{escape(ancora)}">{html}</h{livello}>', piano

    def recinto(self, righe, indice):
        numero, apertura = righe[indice]
        if not RECINTO.fullmatch(apertura.strip()):
            self.errore(numero, "recinto di codice non valido.")
        rientro = len(apertura) - len(apertura.lstrip(" "))
        contenuto = []
        for fine in range(indice + 1, len(righe)):
            riga = righe[fine][1]
            if riga.strip() == "```":
                testo = "".join(contenuto)
                return f'<pre tabindex="0"><code>{escape(testo)}</code></pre>', testo.removesuffix("\n"), fine + 1
            da_togliere = min(rientro, len(riga) - len(riga.lstrip(" ")))
            contenuto.append(riga[da_togliere:] + "\n")
        self.errore(numero, "recinto di codice non chiuso.")

    def tabella(self, righe, indice):
        righe_html, righe_testo = [], []
        larghezza = len(celle(righe[indice][1]))
        fine = indice + 2
        while fine < len(righe) and "|" in righe[fine][1] and tipo_blocco(righe, fine, True) == "paragrafo":
            fine += 1
        for numero, testo in righe[indice:fine]:
            valori = celle(testo)
            if len(valori) != larghezza:
                self.errore(numero, "numero di celle diverso dall'intestazione.")
            if numero != righe[indice + 1][0]:
                tag = "th" if numero == righe[indice][0] else "td"
                rese = [self.in_linea(valore, numero) for valore in valori]
                righe_html.append("<tr>" + "".join(f"<{tag}>{h}</{tag}>" for h, _ in rese) + "</tr>")
                righe_testo.append("  ".join(p for _, p in rese))
        testa, *corpo = righe_html
        html = (f'<div class="tabella" tabindex="0"><table><thead>{testa}</thead>'
                f'<tbody>{"".join(corpo)}</tbody></table></div>')
        return html, "\n".join(righe_testo), fine

    def elenco(self, righe, indice):
        primo = LISTA.fullmatch(righe[indice][1].lstrip())[1]
        tag = "ol" if primo.endswith(".") else "ul"
        inizio = f' start="{primo[:-1]}"' if tag == "ol" and primo != "1." else ""
        voci, testo = [], []
        while indice < len(righe):
            numero, riga = righe[indice]
            voce = LISTA.fullmatch(riga.lstrip())
            if not voce or voce[1].endswith(".") != (tag == "ol"):
                break
            spazi = len(riga) - len(riga.lstrip(" "))
            margine = spazi + len(voce[1]) + len(voce[2])
            corpo = [(numero, voce[3])]
            indice += 1
            while indice < len(righe):
                numero, riga = righe[indice]
                rientro = len(riga) - len(riga.lstrip(" "))
                if riga.strip() and rientro < spazi + 2:
                    break
                corpo.append((numero, riga[min(rientro, margine):]))
                indice += 1
            casella = re.match(r"\[([ xX])\][ \t]+", voce[3]) if voce[1] == "-" else None
            if casella:
                corpo[0] = (corpo[0][0], voce[3][casella.end():])
            html, piano = self.blocchi(corpo, in_elenco=True, casella=casella)
            voci.append(f"<li>{html}</li>")
            prefisso = f"[{casella[1].lower()}] " if casella else "- "
            testo.append(prefisso + piano)
        return f"<{tag}{inizio}>\n" + "\n".join(voci) + f"\n</{tag}>", "\n".join(testo), indice

    def blocchi(self, righe, in_elenco=False, casella=None):
        html, testo = [], []
        indice = 0
        while indice < len(righe):
            numero, riga = righe[indice]
            tipo = tipo_blocco(righe, indice, in_elenco)
            if tipo == "vuoto" and (indice != 0 or casella is None):
                indice += 1
                continue
            if tipo == "errore" or (tipo == "elenco" and in_elenco):
                self.errore(numero, "sintassi di blocco non gestita.")
            if tipo == "titolo":
                h, p = self.intestazione(TITOLO.fullmatch(riga.strip()), numero)
                indice += 1
            elif tipo == "recinto":
                h, p, indice = self.recinto(righe, indice)
            elif tipo == "tabella":
                h, p, indice = self.tabella(righe, indice)
            elif tipo == "elenco":
                h, p, indice = self.elenco(righe, indice)
            else:
                fine = indice + 1
                while fine < len(righe) and tipo_blocco(righe, fine, in_elenco) == "paragrafo":
                    fine += 1
                h, p = self.in_linea("\n".join(r.strip() for _, r in righe[indice:fine]), numero)
                if casella is not None and indice == 0:
                    checked = " checked" if casella[1] != " " else ""
                    h = f'<label><input type="checkbox"{checked}> {h}</label>'
                h = f"<p>{h}</p>"
                indice = fine
            html.append(h)
            testo.append(p)
        return "\n".join(html), "\n\n".join(testo)


def tipo_blocco(righe, indice, in_elenco):
    riga = righe[indice][1]
    testo = riga.strip()
    if not testo:
        return "vuoto"
    if (not in_elenco and re.match(r"(?: {4}| {0,3}\t)", riga)
            or testo.startswith((">", "~~~"))
            or re.fullmatch(r"(?:-{3,}|=+|(?:\*\s*){3,}|(?:_\s*){3,})", testo)
            or re.match(r"\[[^\]]+\]:", testo)):
        return "errore"
    if TITOLO.fullmatch(testo):
        return "titolo"
    if testo.startswith("```"):
        return "recinto"
    if LISTA.fullmatch(riga.lstrip()):
        return "elenco"
    if "|" in testo and indice + 1 < len(righe):
        separatore = righe[indice + 1][1]
        if "|" in separatore and all(re.fullmatch(r":?-{3,}:?", c) for c in celle(separatore)):
            return "tabella"
    return "paragrafo"


def pagina(titolo, corpo, indice=False):
    ritorno = "" if indice else '<nav><a href="LEGGIMI.html">Indice</a></nav>\n'
    return (
        '<!DOCTYPE html>\n<html lang="it">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f'<title>{escape(titolo)}</title>\n<style>\n{STILE}</style>\n</head>\n'
        f'<body>\n{ritorno}<main>\n{corpo}\n</main>\n</body>\n</html>\n'
    )


def documenti_html(radice, versione):
    fonti = {f.name: f for f in sorted((radice / "docs").glob("*.md"))}
    for nome in PRIORITA[:3]:
        if nome not in fonti:
            raise ValueError(f"manca docs/{nome}.")
    if "LEGGIMI.md" in fonti:
        raise ValueError("docs/LEGGIMI.md ha lo stesso nome dell’indice del pacchetto.")
    documenti, file = {}, {}
    for nome, fonte in fonti.items():
        markdown = fonte.read_text(encoding="utf-8")
        if nome == "PROBLEMI-NOTI.md":
            frase = re.search(rf"^Questa pagina vale per la versione ({VERSIONE})\.[ \t]*$", markdown, re.M)
            if not frase:
                raise ValueError(f"{nome}: manca la frase «Questa pagina vale per la versione X.»")
            if frase[1] != versione:
                raise ValueError(f"{nome}: versione richiesta {versione}, trovata {frase[1]}.")
        documento = Markdown(nome, fonti)
        html, testo = documento.blocchi(list(enumerate(markdown.split("\n"), 1)))
        if not documento.titolo:
            documento.errore(1, "manca il titolo di primo livello.")
        documenti[nome] = documento
        file[nome_html(nome)] = pagina(documento.titolo, html).encode("utf-8")
        if nome == MODULO:
            file["MODULO-SEGNALAZIONE.txt"] = (testo + "\n").encode("utf-8")

    for documento in documenti.values():
        for riga, nome, ancora in documento.riferimenti:
            if ancora not in documenti[nome].ancore:
                documento.errore(riga, f"ancora inesistente: {nome}#{ancora}")
    ordine = [nome for nome in PRIORITA if nome in documenti]
    altri = [nome for nome in documenti if nome not in ordine]
    ordine += sorted(altri, key=lambda nome: documenti[nome].titolo.casefold())
    link = "\n".join(f'<li><a href="{indirizzo(nome)}">{escape(documenti[nome].titolo)}</a></li>' for nome in ordine)
    titolo = f"Tumas OS {versione} – Pacchetto per i tester"
    file["LEGGIMI.html"] = pagina(
        titolo, f"<h1>{escape(titolo)}</h1>\n<p>Qui trovi guide, strumenti e licenza.</p>\n"
        f"<p>Comincia dalla guida per i tester.</p>\n"
        f"<p>I problemi si segnalano su Tumas Link, come spiega la guida "
        f"per i tester.</p>\n<ul>\n{link}\n</ul>", indice=True
    ).encode("utf-8")
    return file


def verifica_destinazioni(*percorsi):
    for percorso in percorsi:
        if os.path.lexists(percorso):
            raise ValueError(f"esiste già {percorso.name}.")


def crea_pacchetto(radice, uscita, versione):
    nome = f"tumas-os-{versione}-tester"
    cartella, archivio = uscita / nome, uscita / f"{nome}.zip"
    verifica_destinazioni(cartella, archivio)
    file = documenti_html(radice, versione)
    file.update({destinazione: (radice / fonte).read_bytes() for fonte, destinazione in COPIE.items()})
    uscita.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".pacchetto-tester-", dir=uscita) as temporanea:
        preparata = Path(temporanea) / nome
        (preparata / "strumenti").mkdir(parents=True)
        zip_preparato = Path(temporanea) / archivio.name
        with zipfile.ZipFile(zip_preparato, "w") as zip_file:
            for relativo, dati in sorted(file.items()):
                (preparata / relativo).write_bytes(dati)
                voce = zipfile.ZipInfo(f"{nome}/{relativo}", (1980, 1, 1, 0, 0, 0))
                voce.create_system = 3
                voce.external_attr = 0o644 << 16
                zip_file.writestr(voce, dati, compress_type=zipfile.ZIP_DEFLATED)
        verifica_destinazioni(cartella, archivio)
        preparata.rename(cartella)
        try:
            verifica_destinazioni(archivio)
            zip_preparato.rename(archivio)
        except BaseException:
            shutil.rmtree(cartella)
            raise


def versione_valida(testo):
    if not re.fullmatch(VERSIONE, testo):
        raise argparse.ArgumentTypeError("usa tre gruppi di cifre separati da punti (N.N.N).")
    return testo


def main():
    parser = argparse.ArgumentParser(description="Crea il pacchetto di documenti e strumenti per i tester.")
    parser.add_argument("--versione", required=True, type=versione_valida, metavar="N.N.N",
                        help="versione di Tumas OS da distribuire")
    parser.add_argument("--uscita", required=True, type=Path, metavar="CARTELLA",
                        help="cartella in cui creare il pacchetto e lo ZIP")
    argomenti = parser.parse_args()
    try:
        crea_pacchetto(Path(__file__).resolve().parents[1], argomenti.uscita, argomenti.versione)
    except (OSError, UnicodeError) as errore:
        print(f"pacchetto-tester.py: operazione sui file non riuscita ({errore}).", file=sys.stderr)
        return 1
    except ValueError as errore:
        print(f"pacchetto-tester.py: {errore}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
