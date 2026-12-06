import json
from pathlib import Path
import sys
import tempfile
import unittest

if __package__:
    from .comune_tumas import avvia_processo, leggi_script
else:
    from comune_tumas import avvia_processo, leggi_script


RADICE = Path(__file__).resolve().parents[1]
SCRIPT = RADICE / "build_files/tumas-sfondo-setup.py"
DIMENSIONI = ("5120x2880", "1440x2960")
LOGO = '<image href="logo.svg" />\n'

# I convertitori conservano nel risultato le dimensioni e l'SVG ricevuti.
RSVG = """
import json
from pathlib import Path
import sys

_, larghezza, w, altezza, h, uscita, png, svg = sys.argv
assert (larghezza, altezza, uscita) == ("--width", "--height", "--output")
Path(png).write_text(json.dumps([w, h, Path(svg).read_text(encoding="utf-8")]))
"""
CJXL = """
from pathlib import Path
import sys

_, png, jxl, *opzioni = sys.argv
assert opzioni == ["-d", "1", "--quiet"]
Path(jxl).write_bytes(Path(png).read_bytes())
"""


class TestTumasSfondoSetup(unittest.TestCase):
    def setUp(self):
        temporanea = tempfile.TemporaryDirectory()
        self.addCleanup(temporanea.cleanup)
        self.cartella = Path(temporanea.name)
        self.bin = self.cartella / "bin"
        self.bin.mkdir()
        for nome, codice in (("rsvg-convert", RSVG), ("cjxl", CJXL)):
            comando = self.bin / nome
            comando.write_text(f"#!{sys.executable} -I\n{codice}", encoding="utf-8")
            comando.chmod(0o700)

        self.out = self.cartella / "out"
        self.setup = self.out / "plasma-setup"
        self.sfondo = self.out / "wallpapers" / "SfondoDiProva"
        self.palette = {"sfondo": self.sfondo.name, "variante_predefinita": "scuro", "predefinita": True}
        for variante in ("images", "images_dark"):
            (self.sfondo / "contents" / variante).mkdir(parents=True)
            for dimensione in DIMENSIONI:
                self.originale(variante, dimensione).write_text(
                    self.svg(variante, dimensione), encoding="utf-8"
                )
        (self.sfondo / "metadata.json").write_text('{"nome":"prova"}\n', encoding="utf-8")
        self.scrivi_palette([{"predefinita": False}, self.palette])

    def svg(self, variante, dimensione):
        return f'<svg>\n<rect id="sfondo-{variante}-{dimensione}"/>\n{LOGO}</svg>\n'

    def originale(self, variante, dimensione):
        return self.sfondo / "contents" / variante / f"{dimensione}.jxl.svg"

    def scrivi_palette(self, dati):
        (self.out / "palettes.json").write_text(json.dumps(dati), encoding="utf-8")

    def avvia(self):
        return avvia_processo([sys.executable, "-I", str(SCRIPT), str(self.out)],
                              self.cartella, {"PATH": str(self.bin)})

    def verifica_errore(self, messaggio):
        esito = self.avvia()
        self.assertNotEqual(esito.returncode, 0)
        self.assertIn(messaggio, esito.stderr)
        self.assertFalse((self.setup / "senza-logo").exists())

    def verifica_sfondi(self, variante):
        esito = self.avvia()
        self.assertEqual(esito.returncode, 0, esito.stderr)
        pacchetto = self.setup / "wallpapers" / "Default"
        self.assertEqual((self.setup / "senza-logo").read_bytes(), b"")
        self.assertEqual((pacchetto / "metadata.json").read_bytes(), (self.sfondo / "metadata.json").read_bytes())
        for dimensione in DIMENSIONI:
            svg = self.svg(variante, dimensione)
            self.assertEqual(self.originale(variante, dimensione).read_text(encoding="utf-8"), svg)
            for cartella in ("images", "images_dark"):
                jxl = pacchetto / "contents" / cartella / f"{dimensione}.jxl"
                self.assertEqual(json.loads(jxl.read_bytes()), [*dimensione.split("x"), svg.replace(LOGO, "")])

    def test_scuro_e_rigenerazione_con_variante_chiara(self):
        self.verifica_sfondi("images_dark")
        residuo = self.setup / "vecchio.jxl"
        residuo.touch()
        self.palette["variante_predefinita"] = "chiaro"
        self.scrivi_palette({"palettes": [self.palette]})
        self.verifica_sfondi("images")
        self.assertFalse(residuo.exists())

    def test_palettes_json_mancante(self):
        (self.out / "palettes.json").unlink()
        self.verifica_errore("palettes.json")

    def test_serve_una_sola_palette_predefinita(self):
        for voci, numero in (([{"predefinita": False}], 0), ([self.palette, self.palette], 2)):
            with self.subTest(numero=numero):
                self.scrivi_palette(voci)
                self.verifica_errore(f"trovate {numero}")

    def test_svg_mancante(self):
        originale = self.originale("images_dark", "1440x2960")
        originale.unlink()
        self.verifica_errore(originale.name)

    def test_svg_con_immagini_inattese(self):
        originale = self.originale("images_dark", "5120x2880")
        svg = originale.read_text(encoding="utf-8")
        for immagini, messaggio in (("", "trovate 0"), (LOGO * 2, "trovate 2"),
                                    ('<image href="altro.svg" />\n', "non contiene il logo")):
            with self.subTest(immagini=immagini):
                originale.write_text(svg.replace(LOGO, immagini), encoding="utf-8")
                self.verifica_errore(messaggio)


class TestIntegrazioneSfondoSetup(unittest.TestCase):
    def test_containerfile_genera_prima_di_convertire_gli_originali(self):
        testo = leggi_script(RADICE / "Containerfile")
        grafica = testo.split(" AS grafica\n", 1)[1].split("\nFROM ", 1)[0]
        comandi = (
            "COPY build_files/tumas-sfondo-setup.py /tumas-sfondo-setup.py",
            "&& python3 -I /artwork/scripts/genera.py /artwork /out",
            "&& python3 -I /tumas-sfondo-setup.py /out",
            "&& bash /artwork/scripts/genera-png.sh /out",
        )
        posizioni = [grafica.index(comando) for comando in comandi]
        self.assertEqual(posizioni, sorted(posizioni))

    def test_build_usa_lo_sfondo_generato_solo_per_setup(self):
        testo = leggi_script(RADICE / "build_files/build.sh")
        comandi = {riga.strip() for riga in testo.splitlines()}
        self.assertIn('SETUP_GENERATO="$ARTWORK/generata/plasma-setup"', comandi)
        self.assertIn('test -f "$SETUP_GENERATO/senza-logo"', comandi)
        self.assertIn("SETUP_SFONDO=/usr/share/tumas/plasma-setup/wallpapers/Default", comandi)
        self.assertIn('install -Dm644 "$SETUP_GENERATO/wallpapers/Default/$f" "$SETUP_SFONDO/$f"', comandi)
        self.assertIn('test -s "$SETUP_SFONDO/$f"', comandi)
        self.assertNotIn("ln -sfn /usr/share/wallpapers/TumasIT/contents/images_dark", testo)
        self.assertIn("ln -s TumasIT /usr/share/wallpapers/Default", comandi)


if __name__ == "__main__":
    unittest.main()
