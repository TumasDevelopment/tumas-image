import ast
from datetime import date
import getpass
from html.parser import HTMLParser
from pathlib import Path
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import unittest
from urllib.parse import unquote
from zipfile import ZIP_DEFLATED, ZipFile


RADICE = Path(__file__).resolve().parents[1]
SCRIPT = Path("scripts/pacchetto-tester.py")
VERSIONE = "0.5.6"
NOME = f"tumas-os-{VERSIONE}-tester"
ZIP = NOME + ".zip"
GUIDE = ("GUIDA-TESTER", "PROBLEMI-NOTI", "INSTALLARE-ACCANTO-A-WINDOWS", "MACCHINA-VIRTUALE")
COPIE = {
    "LICENSE": "LICENSE",
    "strumenti/controlla-pc.ps1": "scripts/windows/controlla-pc.ps1",
    "strumenti/inventario-codec.sh": "scripts/inventario-codec.sh",
}


class Pagina(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.elementi, self.link, self.testo, self.titolo = [], [], [], []
        self.in_link = self.in_titolo = self.in_main = False
        self.feed(html)

    def handle_starttag(self, tag, attributi):
        dati = dict(attributi)
        self.elementi.append((tag, dati))
        if tag == "a":
            self.in_link = True
            self.link.append((dati["href"], []))
        if tag == "title":
            self.in_titolo = True
        if tag == "main":
            self.in_main = True
        if self.in_main and tag not in {"a", "code", "strong", "label", "input"}:
            self.testo.append(" ")

    def handle_endtag(self, tag):
        if tag == "a":
            self.in_link = False
        if tag == "title":
            self.in_titolo = False
        if tag == "main":
            self.in_main = False
        if self.in_main and tag not in {"a", "code", "strong", "label", "input"}:
            self.testo.append(" ")

    def handle_data(self, dati):
        if self.in_link:
            self.link[-1][1].append(dati)
        if self.in_titolo:
            self.titolo.append(dati)
        if self.in_main:
            self.testo.append(dati)

    def attributi(self, tag):
        return [dati for nome, dati in self.elementi if nome == tag]


def esegui(radice, uscita, versione=VERSIONE, extra=()):
    return subprocess.run(
        [sys.executable, "-B", str(radice / SCRIPT), "--versione", versione, "--uscita", str(uscita), *extra],
        cwd=radice.parent, capture_output=True, text=True,
    )


def byte_cartella(cartella):
    return {p.relative_to(cartella).as_posix(): p.read_bytes() for p in cartella.rglob("*") if p.is_file()}


def parole_markdown(testo):
    parti = re.split(r"(?m)^[ ]*```\w*[ ]*$", testo)
    for i in range(0, len(parti), 2):
        prosa = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", parti[i])
        prosa = re.sub(r"(?m)^[ ]*(?:#{1,6} |[-*] (?:\[[ xX]\] )?|\d+\. )", "", prosa)
        prosa = re.sub(r"(?m)^\|(?:\s*---\s*\|)+[ \t]*$", "", prosa)
        prosa = re.sub(r"(?m)^\|.*\|$", lambda r: re.sub(r"`[^`]+`|\|", lambda m: " " if m[0] == "|" else m[0], r[0]), prosa)
        parti[i] = prosa.replace("`", "").replace("**", "")
    return " ".join(parti).split()


class PacchettoTester(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temporanea = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temporanea.cleanup)
        cls.temporanea = Path(temporanea.name)
        cls.uscita = cls.temporanea / "vero" / "tester"
        esito = esegui(RADICE, cls.uscita)
        if esito.returncode:
            raise AssertionError(esito.stderr)
        cls.file = byte_cartella(cls.uscita / NOME)
        cls.html = {nome: dati.decode("utf-8") for nome, dati in cls.file.items() if nome.endswith(".html")}
        cls.pagine = {nome: Pagina(html) for nome, html in cls.html.items()}
        cls.fonti = sorted((RADICE / "docs").glob("*.md"))

    def finto(self):
        temporanea = tempfile.TemporaryDirectory()
        self.addCleanup(temporanea.cleanup)
        radice = Path(temporanea.name) / "repository"
        for fonte in (*COPIE.values(), SCRIPT):
            percorso = radice / fonte
            percorso.parent.mkdir(parents=True, exist_ok=True)
            if fonte == SCRIPT:
                shutil.copyfile(RADICE / SCRIPT, percorso)
            else:
                percorso.write_bytes(b"\xef\xbb\xbfprova\r\n" if percorso.suffix == ".ps1" else b"prova\n")
        docs = radice / "docs"
        docs.mkdir()
        (docs / "GUIDA-TESTER.md").write_text(
            "# Guida per i tester\n\n[Macchina virtuale](MACCHINA-VIRTUALE.md#prova)\n", encoding="utf-8")
        (docs / "PROBLEMI-NOTI.md").write_text(
            f"# Problemi noti\n\nQuesta pagina vale per la versione {VERSIONE}.\n", encoding="utf-8")
        (docs / "INSTALLARE-ACCANTO-A-WINDOWS.md").write_text("# Windows\n", encoding="utf-8")
        return radice, docs, radice.parent / "tester"

    def errore(self, esito, *messaggi):
        self.assertEqual(esito.returncode, 1, esito.stderr)
        self.assertTrue(esito.stderr.startswith("pacchetto-tester.py: "), esito.stderr)
        self.assertNotIn("Traceback", esito.stderr)
        for messaggio in messaggi:
            self.assertIn(messaggio, esito.stderr)

    def vuota(self, uscita):
        self.assertEqual(list(uscita.iterdir()) if uscita.exists() else [], [])

    def test_archivio_e_copie(self):
        attesi = {f"{p.stem}.html" for p in self.fonti} | set(COPIE) | {"LEGGIMI.html"}
        if any(f.name == "MODULO-SEGNALAZIONE.md" for f in self.fonti):
            attesi.add("MODULO-SEGNALAZIONE.txt")
        self.assertEqual(set(self.file), attesi)
        self.assertTrue(self.file["strumenti/controlla-pc.ps1"].startswith(b"\xef\xbb\xbf"))
        for nome, fonte in COPIE.items():
            self.assertEqual(self.file[nome], (RADICE / fonte).read_bytes())
        with ZipFile(self.uscita / ZIP) as archivio:
            self.assertEqual(archivio.comment, b"")
            self.assertEqual(archivio.namelist(), [f"{NOME}/{nome}" for nome in sorted(attesi)])
            for voce in archivio.infolist():
                self.assertEqual(voce.date_time, (1980, 1, 1, 0, 0, 0))
                self.assertEqual(voce.external_attr, 0o644 << 16)
                self.assertEqual(voce.compress_type, ZIP_DEFLATED)
                self.assertEqual(voce.comment, b"")
                self.assertEqual(archivio.read(voce), self.file[voce.filename.split("/", 1)[1]])

    def test_link_e_ancore_reali(self):
        ancore = {nome: {dati["id"] for _, dati in pagina.elementi if "id" in dati}
                  for nome, pagina in self.pagine.items()}
        for nome, pagina in self.pagine.items():
            for href, _ in pagina.link:
                with self.subTest(pagina=nome, collegamento=href):
                    if href.startswith("https://"):
                        continue
                    file, separatore, ancora = href.partition("#")
                    destinazione = unquote(file) or nome
                    self.assertIn(destinazione, ancore)
                    if separatore:
                        self.assertIn(ancora, ancore[destinazione])
        self.assertLessEqual({"dual-boot-con-windows", "copiare-i-file-da-windows-tumas-migra"},
                             ancore["GUIDA-SISTEMA-INSTALLATO.html"])
        self.assertIn("h264-il-codec-di-cisco", ancore["CODEC.html"])
        self.assertIn("#controllare-il-pc", dict(self.pagine[f"{GUIDE[2]}.html"].link))
        virtuale = self.pagine[f"{GUIDE[3]}.html"]
        self.assertIn("APPUNTI-MAC.md", "".join(virtuale.testo))
        self.assertNotIn("APPUNTI-MAC.md", ["".join(testo) for _, testo in virtuale.link])
        self.assertIn("https://www.openh264.org/BINARY_LICENSE.txt", dict(self.pagine["CODEC.html"].link))

    def test_nessuna_perdita_di_testo(self):
        for fonte in self.fonti:
            with self.subTest(fonte=fonte.name):
                pagina = self.pagine[f"{fonte.stem}.html"]
                self.assertEqual("".join(pagina.testo).split(), parole_markdown(fonte.read_text(encoding="utf-8")))
        guida = self.pagine[f"{GUIDE[0]}.html"]
        for nome in ("user", "host", "ip", "mac", "email", "network"):
            self.assertIn(f"<{nome}>", "".join(guida.testo))
            self.assertFalse(guida.attributi(nome))

    def test_pagine_e_riservatezza(self):
        fonti = "\n".join(f.read_text(encoding="utf-8") for f in self.fonti)
        for nome, html in self.html.items():
            with self.subTest(pagina=nome):
                pagina = self.pagine[nome]
                self.assertTrue(html.startswith("<!DOCTYPE html>\n"))
                self.assertEqual(pagina.attributi("html"), [{"lang": "it"}])
                self.assertIn({"charset": "utf-8"}, pagina.attributi("meta"))
                self.assertIn({"name": "viewport", "content": "width=device-width, initial-scale=1"},
                              pagina.attributi("meta"))
                self.assertEqual(len(pagina.attributi("style")), 1)
                for richiesto in ("prefers-color-scheme", "max-width", "overflow-x: auto", ":focus"):
                    self.assertIn(richiesto, html)
                for vietato in ("<script", "<img", "<link", "src=", "@import", "url(", "http://",
                                str(RADICE), str(self.temporanea), date.today().isoformat()):
                    self.assertNotIn(vietato, html)
                html_senza_css = re.sub(r"(?s)(<style\b[^>]*>).*?(</style>)", r"\1\2", html)
                for dato in (getpass.getuser(), socket.gethostname()):
                    modello = rf"(?<![\w-]){re.escape(dato)}(?![\w-])"
                    if not re.search(modello, fonti):
                        self.assertNotRegex(html_senza_css, modello)
                if nome != "LEGGIMI.html":
                    self.assertEqual(pagina.link[0][0], "LEGGIMI.html")
        with ZipFile(self.uscita / ZIP) as archivio:
            for nome in archivio.namelist():
                self.assertTrue(nome.startswith(f"{NOME}/"))
                self.assertNotIn(str(self.temporanea), nome)

    def test_indice(self):
        indice = self.pagine["LEGGIMI.html"]
        self.assertIn(f"Tumas OS {VERSIONE}", "".join(indice.titolo))
        self.assertIn(VERSIONE, "".join(indice.testo))
        self.assertIn("Tumas Link", "".join(indice.testo))
        pagine = {f"{p.stem}.html" for p in self.fonti}
        prime = [f"{guida}.html" for guida in GUIDE if f"{guida}.html" in pagine]
        altre = sorted(pagine - set(prime), key=lambda nome: ("".join(self.pagine[nome].titolo).casefold(), nome))
        self.assertEqual([(unquote(href), "".join(testo)) for href, testo in indice.link],
                         [(nome, "".join(self.pagine[nome].titolo)) for nome in prime + altre])

    def test_html_strutturato(self):
        guida = self.html[f"{GUIDE[0]}.html"]
        caselle = self.pagine[f"{GUIDE[0]}.html"].attributi("input")
        self.assertTrue(caselle)
        self.assertTrue(all(c["type"] == "checkbox" and "disabled" not in c for c in caselle))
        self.assertEqual(len(caselle), len(re.findall(r"<label><input\b[^>]*>.+?</label>", guida)))
        self.assertIn("caratteri giusti.</label>", guida)
        installare = self.html[f"{GUIDE[2]}.html"]
        self.assertRegex(installare, r"<li><p>Calcola lo SHA256[^\n]+</p>\n"
                         r"<pre[^>]*><code>Get-FileHash[^<]*</code></pre></li>\n<li><p>Confronta")
        self.assertIn("<strong>Se l&#x27;installatore dice che lo spazio non basta e propone di recuperare spazio, fermati", installare)
        sistema = self.html["GUIDA-SISTEMA-INSTALLATO.html"]
        self.assertIn("<thead><tr><th>Gruppo</th>", sistema)
        self.assertIn("<tbody><tr><td><code>compat</code></td>", sistema)
        self.assertIn("<td></td>", sistema)

    def test_determinismo(self):
        altra = self.temporanea / "altro"
        esito = esegui(RADICE, altra)
        self.assertEqual(esito.returncode, 0, esito.stderr)
        self.assertEqual(byte_cartella(altra / NOME), self.file)
        self.assertEqual((altra / ZIP).read_bytes(), (self.uscita / ZIP).read_bytes())

    def test_destinazioni_precedenti(self):
        radice, _, uscita = self.finto()
        for i, tipi in enumerate((("dir",), ("nessuno", "zip"), ("dir", "zip"), ("file",),
                                   ("link",), ("nessuno", "link"), ("nessuno", "dir"))):
            with self.subTest(tipi=tipi):
                cartella = uscita / str(i)
                cartella.mkdir(parents=True)
                for nome, tipo in zip((NOME, ZIP), tipi):
                    voce = cartella / nome
                    if tipo == "dir":
                        voce.mkdir()
                        (voce / "originale").write_bytes(b"cartella")
                    elif tipo == "link":
                        voce.symlink_to("assente")
                    elif tipo in {"file", "zip"}:
                        voce.write_bytes(b"originale")
                prima = byte_cartella(cartella)
                voci = sorted((p.name, p.is_dir(), p.is_symlink()) for p in cartella.iterdir())
                self.errore(esegui(radice, cartella), "esiste già")
                self.assertEqual(prima, byte_cartella(cartella))
                self.assertEqual(voci, sorted((p.name, p.is_dir(), p.is_symlink()) for p in cartella.iterdir()))
        file = uscita / "file"
        file.write_bytes(b"originale")
        self.errore(esegui(radice, file))
        self.assertEqual(file.read_bytes(), b"originale")

    def test_argomenti_e_versione(self):
        radice, docs, uscita = self.finto()
        aiuto = esegui(radice, uscita, extra=("--help",))
        self.assertEqual(aiuto.returncode, 0, aiuto.stderr)
        for testo in ("--versione", "--uscita", "versione di Tumas OS", "cartella in cui"):
            self.assertIn(testo, aiuto.stdout)
        for valore in ("0.5", "v0.5.6", "../0.5.6", "0.5.6\n"):
            self.assertEqual(esegui(radice, uscita, valore).returncode, 2)
        for argomenti in ([], ["--versione", VERSIONE], ["--uscita", str(uscita)]):
            esito = subprocess.run([sys.executable, "-B", str(radice / SCRIPT), *argomenti], capture_output=True)
            self.assertEqual(esito.returncode, 2)
        self.errore(esegui(radice, uscita, "0.5.7"), "PROBLEMI-NOTI.md", "0.5.7", VERSIONE)
        (docs / "PROBLEMI-NOTI.md").write_text("# Problemi noti\n", encoding="utf-8")
        self.errore(esegui(radice, uscita), "PROBLEMI-NOTI.md", "manca la frase")
        self.vuota(uscita)

    def test_manca_un_documento_obbligatorio(self):
        radice, docs, uscita = self.finto()
        for guida in GUIDE[:3]:
            fonte = docs / f"{guida}.md"
            originale = fonte.read_bytes()
            fonte.unlink()
            self.errore(esegui(radice, uscita), fonte.name)
            self.vuota(uscita)
            fonte.write_bytes(originale)

    def test_sintassi_e_link_non_gestiti(self):
        radice, docs, uscita = self.finto()
        for testo in (
            "![figura](a.png)", "<DiV>HTML</DiV>", "<!-- commento -->", "<!doctype html>", "<?xml ?>",
            "> Citazione", "```sh\ncomando", "Titolo\n===", "---", "- uno\n  - due", "    indentato", "*corsivo*",
            *[f"[testo]({url})" for url in ("http://esempio.invalid", "mailto:a@b", "ftp://esempio.invalid",
                                          "file:///test", "javascript:alert(1)", "immagine.png")],
            "[qui](#assente)", "[là](GUIDA-TESTER.md#assente)", "prima\n**ancora\n![x](a.png)**",
        ):
            with self.subTest(testo=testo):
                (docs / "A.md").write_text(f"# Titolo\n\n{testo}\n", encoding="utf-8")
                numero = 3 + (testo.startswith("Titolo\n") or testo.startswith("- uno\n")) + 2 * testo.startswith("prima\n")
                self.errore(esegui(radice, uscita), "A.md", f"riga {numero}")
                self.vuota(uscita)

    def test_modulo_facoltativo_e_varianti_markdown(self):
        radice, docs, uscita = self.finto()
        esito = esegui(radice, uscita.relative_to(radice.parent))
        self.assertEqual(esito.returncode, 0, esito.stderr)
        prima = byte_cartella(uscita / NOME)
        self.assertNotIn("MODULO-SEGNALAZIONE.txt", prima)
        self.assertNotIn("MACCHINA-VIRTUALE.html", prima)
        guida = Pagina(prima["GUIDA-TESTER.html"].decode())
        self.assertIn("Macchina virtuale", "".join(guida.testo))
        self.assertNotIn("MACCHINA-VIRTUALE.html#prova", dict(guida.link))
        (docs / "MODULO-SEGNALAZIONE.md").write_bytes(
            ("# Modulo **da compilare**\n\n## È utile!\n### È utile!\n\n"
             "* Primo\n\n  Altro paragrafo & <ip>.\n* Secondo\n\n"
             "- [x] Fatto\n  oggi\n- [ ] Da fare\n\n"
             "[**Aiuto**](./GUIDA-TESTER.md#guida-per-i-tester) e `** <script>`.\n\n"
             "```\n  # resta & <div>  \n```\n").replace("\n", "\r\n").encode())
        altra = uscita / "modulo"
        esito = esegui(radice, altra)
        self.assertEqual(esito.returncode, 0, esito.stderr)
        file = byte_cartella(altra / NOME)
        self.assertEqual(file["MODULO-SEGNALAZIONE.txt"].decode(),
                         "Modulo da compilare\n\nÈ utile!\n\nÈ utile!\n\n- Primo\n\nAltro paragrafo & <ip>."
                         "\n- Secondo\n[x] Fatto oggi\n[ ] Da fare\n\nAiuto e ** <script>.\n\n  # resta & <div>  \n")
        html = file["MODULO-SEGNALAZIONE.html"].decode()
        for frammento in ('id="è-utile"', 'id="è-utile-1"', '<input type="checkbox" checked>',
                          "<p>Altro paragrafo &amp; &lt;ip&gt;.</p>", "<code>** &lt;script&gt;</code>"):
            self.assertIn(frammento, html)

    def test_indirizzi_dei_collegamenti_esterni_nel_modulo(self):
        testo = self.file["MODULO-SEGNALAZIONE.txt"].decode("utf-8")
        self.assertIn("Tumas Link (https://link.tumas.net)", testo)

        radice, docs, uscita = self.finto()
        (docs / "MODULO-SEGNALAZIONE.md").write_text(
            "# Modulo\n\n[Sito](https://esempio.invalid/pagina)\n\n"
            "[https://esempio.invalid](https://esempio.invalid)\n", encoding="utf-8")
        esito = esegui(radice, uscita)
        self.assertEqual(esito.returncode, 0, esito.stderr)
        testo = (uscita / NOME / "MODULO-SEGNALAZIONE.txt").read_text(encoding="utf-8")
        self.assertEqual(testo,
                         "Modulo\n\nSito (https://esempio.invalid/pagina)\n\n"
                         "https://esempio.invalid\n")

    def test_ripristino_dopo_rinomina_fallita(self):
        radice, _, uscita = self.finto()
        guasto = """
from pathlib import Path
import runpy
import sys
originale = Path.rename
def rinomina(fonte, destinazione):
    if fonte.suffix == ".zip":
        assert destinazione.with_suffix("").is_dir()
        raise OSError("guasto simulato")
    return originale(fonte, destinazione)
Path.rename = rinomina
sys.argv = sys.argv[1:]
runpy.run_path(sys.argv[0], run_name="__main__")
"""
        esito = subprocess.run([sys.executable, "-B", "-c", guasto, str(radice / SCRIPT),
                                "--versione", VERSIONE, "--uscita", str(uscita)], capture_output=True, text=True)
        self.errore(esito, "guasto simulato")
        self.vuota(uscita)

    def test_readme_e_import(self):
        readme = (RADICE / "README.md").read_text(encoding="utf-8")
        self.assertIn(f"python3 {SCRIPT} --versione VERSIONE --uscita output/tester", readme)
        albero = ast.parse((RADICE / SCRIPT).read_text(encoding="utf-8"))
        vietati = {"urllib", "http", "socket", "requests", "subprocess"}
        for nodo in ast.walk(albero):
            moduli = []
            if isinstance(nodo, ast.Import):
                moduli = [nome.name for nome in nodo.names]
            elif isinstance(nodo, ast.ImportFrom):
                moduli = [nodo.module]
                if nodo.module == "os":
                    self.assertNotIn("system", {nome.name for nome in nodo.names})
            elif isinstance(nodo, ast.Attribute) and isinstance(nodo.value, ast.Name):
                self.assertNotEqual((nodo.value.id, nodo.attr), ("os", "system"))
            for modulo in moduli:
                base = modulo.split(".")[0]
                self.assertIn(base, sys.stdlib_module_names)
                self.assertNotIn(base, vietati)
