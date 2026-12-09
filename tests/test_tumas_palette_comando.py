import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


RADICE = Path(__file__).resolve().parents[1]
SCRIPT = RADICE / "system_files/usr/bin/tumas-palette"
PALETTE = {
    "tumas-it": ("org.tumas.tumasitchiaro.desktop", "org.tumas.tumasit.desktop"),
    "solarized": ("org.tumas.solarizedchiaro.desktop", "org.tumas.solarized.desktop"),
    "tumas-net": ("org.tumas.tumasdevelopmentchiaro.desktop", "org.tumas.tumasdevelopment.desktop"),
    "tumas-org": ("org.tumas.tumasfoundation.desktop", "org.tumas.tumasfoundationscuro.desktop"),
}

COMANDO_FINTO = """\
import json
import os
from pathlib import Path
import sys

nome = Path(sys.argv[0]).name
with open(os.environ["PROVA_REGISTRO"], "a", encoding="utf-8") as registro:
    registro.write(json.dumps([nome, *sys.argv[1:]]) + "\\n")

if nome == "date":
    print(os.environ["PROVA_ORA"])
    sys.exit(int(os.environ["PROVA_ESITO_DATE"]))
"""


def scrittura(chiave, valore):
    return ["kwriteconfig6", "--file", "kdeglobals", "--group", "KDE", "--key", chiave, valore]


class TestTumasPaletteComando(unittest.TestCase):
    def setUp(self):
        temporanea = tempfile.TemporaryDirectory(prefix="tumas-palette-")
        self.addCleanup(temporanea.cleanup)
        self.cartella = Path(temporanea.name)
        self.bin = self.cartella / "bin"
        self.casa = self.cartella / "casa"
        self.config = self.cartella / "config"
        self.registro = self.cartella / "chiamate.jsonl"
        for cartella in (self.bin, self.casa, self.config):
            cartella.mkdir()

        self.bash = shutil.which("bash")
        self.assertIsNotNone(self.bash, "Bash assente dal PATH")
        self.assertTrue(
            sys.executable and not any(carattere.isspace() for carattere in sys.executable),
            f"Il percorso dell'interprete Python deve essere senza spazi: {sys.executable!r}",
        )
        for nome in ("plasma-apply-lookandfeel", "kwriteconfig6", "date"):
            comando = self.bin / nome
            comando.write_text(f"#!{sys.executable} -I\n{COMANDO_FINTO}", encoding="utf-8")
            comando.chmod(0o700)

    def avvia(self, *argomenti, ora="12", esito_date=0):
        self.registro.unlink(missing_ok=True)
        ambiente = {
            "PATH": str(self.bin),
            "HOME": str(self.casa),
            "XDG_CONFIG_HOME": str(self.config),
            "PROVA_REGISTRO": str(self.registro),
            "PROVA_ORA": ora,
            "PROVA_ESITO_DATE": str(esito_date),
        }
        return subprocess.run(
            [self.bash, str(SCRIPT), *argomenti], cwd=self.cartella, env=ambiente,
            stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8", timeout=10,
        )

    def verifica_chiamate(self, *attese):
        chiamate = []
        if self.registro.exists():
            righe = self.registro.read_text(encoding="utf-8").splitlines()
            chiamate = [json.loads(riga) for riga in righe]
        self.assertEqual(chiamate, list(attese))

    def test_elenco(self):
        for argomenti in ((), ("elenco",)):
            with self.subTest(argomenti=argomenti):
                esito = self.avvia(*argomenti)
                self.assertEqual(esito.returncode, 0, esito.stderr)
                self.assertEqual(
                    esito.stdout.splitlines(),
                    [f"{nome}: chiara e scura" for nome in PALETTE],
                )
                self.verifica_chiamate()

    def test_varianti_manuali(self):
        for nome, (chiara, scura) in PALETTE.items():
            for variante, tema in (("chiaro", chiara), ("scuro", scura)):
                with self.subTest(palette=nome, variante=variante):
                    esito = self.avvia(nome, variante)
                    self.assertEqual(esito.returncode, 0, esito.stderr)
                    self.verifica_chiamate(
                        ["plasma-apply-lookandfeel", "-a", tema],
                        scrittura("AutomaticLookAndFeel", "false"),
                    )

    def verifica_auto(self, nome, ora, esito_date, di_giorno):
        chiara, scura = PALETTE[nome]
        esito = self.avvia(nome, "auto", ora=ora, esito_date=esito_date)
        self.assertEqual(esito.returncode, 0, esito.stderr)
        self.verifica_chiamate(
            scrittura("DefaultLightLookAndFeel", chiara),
            scrittura("DefaultDarkLookAndFeel", scura),
            scrittura("AutomaticLookAndFeel", "true"),
            ["date", "+%H"],
            ["plasma-apply-lookandfeel", "-a", chiara if di_giorno else scura],
        )

    def test_auto_configura_ogni_palette(self):
        for nome in PALETTE:
            with self.subTest(palette=nome):
                self.verifica_auto(nome, "12", 0, di_giorno=True)

    def test_auto_orari_e_ora_non_disponibile(self):
        casi = (
            ("06", 0, False),
            ("07", 0, True),
            ("08", 0, True),
            ("18", 0, True),
            ("19", 0, False),
            ("", 0, False),
            ("non valida", 0, False),
            ("12", 1, False),
        )
        for ora, esito_date, di_giorno in casi:
            with self.subTest(ora=ora, esito_date=esito_date):
                self.verifica_auto("tumas-org", ora, esito_date, di_giorno)

    def test_argomenti_non_validi(self):
        casi = (
            (("sconosciuta", "auto"), "Palette sconosciuta"),
            (("tumas-it", "sconosciuta"), "Variante sconosciuta"),
            (("tumas-it",), "Uso"),
            (("tumas-it", "chiaro", "extra"), "Uso"),
        )
        for argomenti, messaggio in casi:
            with self.subTest(argomenti=argomenti):
                esito = self.avvia(*argomenti)
                self.assertNotEqual(esito.returncode, 0)
                self.assertIn(messaggio, esito.stderr)
                self.verifica_chiamate()
