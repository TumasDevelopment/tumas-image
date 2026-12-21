from datetime import date
import getpass
from html.parser import HTMLParser
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest


RADICE = Path(__file__).resolve().parents[1]
SCRIPT = RADICE / "scripts/pagina-download.py"
NOME = "tumas-os-0.5.6-20261220-7a2d4d0-x86_64.iso"
IMPRONTA = "0123456789abcdef" * 4
DATA = "20/12/2026 08:46 UTC"
CAMPI = dict(ISO=NOME, SHA256=IMPRONTA, Dimensione="5352259584 byte", Costruita=DATA)
VIETATI = ("<script", "<link", "<img", "src=", "@import", "url(", "http://")


class Pagina(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.elementi = []
        self.testi = {"a": [], "title": []}
        self.tag_testo = None
        self.feed(html)
        self.close()

    def handle_starttag(self, tag, attributi):
        self.elementi.append((tag, dict(attributi)))
        if tag in self.testi:
            self.tag_testo = tag
            self.testi[tag].append("")

    def handle_data(self, dati):
        if self.tag_testo:
            self.testi[self.tag_testo][-1] += dati

    def handle_endtag(self, tag):
        if tag == self.tag_testo:
            self.tag_testo = None

    def attributi(self, tag):
        return [dati for nome, dati in self.elementi if nome == tag]


class PaginaDownload(unittest.TestCase):
    def setUp(self):
        temporanea = tempfile.TemporaryDirectory()
        self.addCleanup(temporanea.cleanup)
        self.cartella = Path(temporanea.name)
        self.metadati = self.cartella / (NOME + ".txt")
        self.somma = self.cartella / (NOME + ".sha256")
        self.uscita = self.cartella / "sito" / "download"
        self.scrivi_metadati()
        self.scrivi_somma()

    def scrivi_metadati(self, **modifiche):
        righe = [f"{chiave}: {valore}\n" for chiave, valore in (CAMPI | modifiche).items() if valore is not None]
        self.metadati.write_text("\nRiga senza separatore\nAltro: ignorato\n" + "".join(righe), encoding="utf-8")

    def scrivi_somma(self, impronta=IMPRONTA, nome=NOME):
        self.somma.write_text(f"{impronta}  {nome}\n", encoding="utf-8")

    def esegui(self, *extra, uscita=None):
        argomenti = ["--metadati", str(self.metadati), "--somma", str(self.somma),
                     "--uscita", str(uscita or self.uscita), *extra]
        return subprocess.run([sys.executable, "-B", str(SCRIPT), *argomenti], capture_output=True, text=True)

    def genera(self, *extra, uscita=None):
        esito = self.esegui(*extra, uscita=uscita)
        self.assertEqual(esito.returncode, 0, esito.stderr)
        cartella = uscita or self.uscita
        self.assertEqual([file.name for file in cartella.iterdir()], ["index.html"])
        return (cartella / "index.html").read_bytes()

    def verifica_errore(self, messaggio, *extra):
        file_prima = set(self.cartella.rglob("*"))
        esito = self.esegui(*extra)
        self.assertEqual(esito.returncode, 1, esito.stderr)
        self.assertTrue(esito.stderr.startswith("pagina-download.py: "), esito.stderr)
        self.assertIn(messaggio, esito.stderr)
        self.assertFalse(self.uscita.exists())
        self.assertEqual(set(self.cartella.rglob("*")), file_prima)

    def test_pagina_completa_e_accessibile(self):
        html = self.genera().decode("utf-8")
        pagina = Pagina(html)
        for testo in ("0.5.6", DATA, "5,35 GB (5352259584 byte)", IMPRONTA,
                      f"sha256sum -c {NOME}.sha256", f"Get-FileHash {NOME} -Algorithm SHA256",
                      "Confronta a occhio", "PC x86_64", "versione di prova per i tester",
                      "prima di installare salva i dati", "https://link.tumas.net", ":focus-visible", "color-scheme"):
            self.assertIn(testo, html)
        self.assertEqual(pagina.attributi("html"), [{"lang": "it"}])
        self.assertIn("Tumas OS 0.5.6", pagina.testi["title"][0])
        self.assertEqual(len(pagina.attributi("main")), 1)
        self.assertEqual(len(pagina.attributi("style")), 1)
        livelli = [int(tag[1]) for tag, _ in pagina.elementi if re.fullmatch(r"h[1-6]", tag)]
        self.assertEqual(livelli[:2], [1, 2])
        self.assertEqual(livelli.count(1), 1)
        self.assertTrue(all(b <= a + 1 for a, b in zip(livelli, livelli[1:])))
        csp = [dati["content"] for dati in pagina.attributi("meta")
               if dati.get("http-equiv") == "Content-Security-Policy"]
        self.assertEqual(len(csp), 1)
        self.assertIn("default-src 'none'", csp[0])
        for vietato in VIETATI:
            self.assertNotIn(vietato, html.lower())
        senza_stile = re.sub(r"<style>.*?</style>", "", html, flags=re.DOTALL)
        self.assertNotRegex(senza_stile, rf"(?<![\w-]){re.escape(getpass.getuser())}(?![\w-])")
        self.assertNotRegex(html.lower(), r"\blicen[cz][a-z]*\b")

    def test_collegamenti(self):
        indirizzo = "https://esempio.invalid/scarica/"
        for prefisso in ("", indirizzo):
            with self.subTest(prefisso=prefisso):
                extra = ("--indirizzo", prefisso) if prefisso else ()
                pagina = Pagina(self.genera(*extra).decode("utf-8"))
                nomi = [NOME, NOME + ".sha256"]
                self.assertEqual(pagina.testi["a"], [*nomi, "https://link.tumas.net"])
                self.assertEqual([link["href"] for link in pagina.attributi("a")],
                                 [prefisso + nome for nome in nomi] + ["https://link.tumas.net"])

    def test_ripetibile_con_impronta_maiuscola_nella_somma(self):
        self.scrivi_somma(IMPRONTA.upper())
        prima = self.genera()
        seconda = self.genera(uscita=self.cartella / "altra")
        self.assertEqual(prima, seconda)
        self.assertNotIn(date.today().isoformat().encode(), prima)
        self.assertNotIn(str(self.cartella).encode(), prima)

    def test_campi_mancanti_o_doppi(self):
        for campo, valore in CAMPI.items():
            with self.subTest(campo=campo):
                self.scrivi_metadati(**{campo: None})
                self.verifica_errore(f"campo mancante: {campo}")
                self.scrivi_metadati()
                with self.metadati.open("a", encoding="utf-8") as file:
                    file.write(f"{campo}: {valore}\n")
                self.verifica_errore(f"campo doppio: {campo}")

    def test_metadati_non_validi(self):
        casi = (("ISO", "altra.iso", "nome della ISO non conforme"),
                ("SHA256", IMPRONTA[:-1], "impronta SHA256 non valida"),
                ("SHA256", IMPRONTA[:-1] + "g", "impronta SHA256 non valida"),
                ("Dimensione", "0 byte", "Dimensione non valida"),
                ("Dimensione", "-5 byte", "Dimensione non valida"),
                ("Dimensione", "abc byte", "Dimensione non valida"))
        for campo, valore, messaggio in casi:
            with self.subTest(campo=campo, valore=valore):
                self.scrivi_metadati(**{campo: valore})
                self.verifica_errore(messaggio)

    def test_somma_non_valida(self):
        for impronta, nome, messaggio in ((IMPRONTA[:-1], NOME, "impronta SHA256 non valida"),
                                          (IMPRONTA[:-1] + "g", NOME, "impronta SHA256 non valida"),
                                          ("f" * 64, NOME, "impronta SHA256 diversa"),
                                          (IMPRONTA, "altra.iso", "nome della ISO diverso")):
            with self.subTest(impronta=impronta, nome=nome):
                self.scrivi_somma(impronta, nome)
                self.verifica_errore(messaggio)
        self.somma.write_text(f"{IMPRONTA} {NOME}\n", encoding="utf-8")
        self.verifica_errore("due spazi e nome della ISO")

    def test_indirizzi_non_validi(self):
        for indirizzo, messaggio in (("http://esempio.invalid/", "deve iniziare con https://"),
                                     ("https://utente:parola@esempio.invalid/", "non può contenere credenziali"),
                                     ("https://utente@esempio.invalid/", "non può contenere credenziali")):
            with self.subTest(indirizzo=indirizzo):
                self.verifica_errore(messaggio, "--indirizzo", indirizzo)

    def test_file_illeggibili(self):
        self.somma.unlink()
        self.verifica_errore("operazione sui file non riuscita (")
        self.scrivi_somma()
        self.metadati.write_bytes(b"\xff")
        self.verifica_errore("operazione sui file non riuscita (")

    def test_testo_e_indirizzo_ostili(self):
        self.scrivi_metadati(Costruita='<script>alert(1)</script> & "x"')
        indirizzo = 'https://esempio.invalid/"><script>/src=/@import/url(/http://'
        html = self.genera("--indirizzo", indirizzo).decode("utf-8")
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt; &amp; &quot;x&quot;", html)
        self.assertIn("&quot;&gt;&lt;script&gt;", html)
        for vietato in VIETATI:
            self.assertNotIn(vietato, html.lower())
        self.assertEqual(Pagina(html).attributi("a")[0], {"href": indirizzo + NOME})

    def test_scrittura_fallita_rimuove_il_temporaneo(self):
        (self.uscita / "index.html").mkdir(parents=True)
        altro = self.uscita / "altro.txt"
        altro.write_text("da conservare", encoding="utf-8")
        esito = self.esegui()
        self.assertEqual(esito.returncode, 1, esito.stderr)
        self.assertTrue(esito.stderr.startswith("pagina-download.py: operazione sui file non riuscita ("), esito.stderr)
        self.assertEqual({file.name for file in self.uscita.iterdir()}, {"index.html", altro.name})
        self.assertTrue((self.uscita / "index.html").is_dir())
        self.assertEqual(altro.read_text(encoding="utf-8"), "da conservare")
