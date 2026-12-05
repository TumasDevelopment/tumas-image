import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

if __package__:
    from .comune_tumas import COSTRUZIONE, COSTRUTTI_VIETATI, PERCORSI_VIETATI, avvia_processo, leggi_script
else:
    from comune_tumas import COSTRUZIONE, COSTRUTTI_VIETATI, PERCORSI_VIETATI, avvia_processo, leggi_script


SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "system_files/etc/xdg/plasma-workspace/env/tumas-plasma-setup.sh"
)
PROGRAMMI = ("sh", "bash", "env")
VARIABILI_FINTI = {"ESITO_ID"}
SHELL = (("sh",), ("bash",), ("bash", "--posix"))
COMANDO = '. "$1" || exit 99; exec env -0'
DATI_PERSONALIZZATI = "/opt/a/share:/usr/share"
DATI_SETUP = "/usr/share/tumas/plasma-setup"
DATI_SETUP_PREDEFINITI = f"{DATI_SETUP}:/usr/local/share:/usr/share"
# Il "-" che precede un valore predefinito appartiene all'espansione della variabile.
PERCORSI_AMMESSI = (
    r"(?:(?<![\w./-])|(?<=\$\{XDG_DATA_DIRS-)|(?<=\$\{XDG_DATA_DIRS:-))"
    rf"(?:{re.escape(DATI_SETUP)}|/usr/local/share|/usr/share|/dev/null)(?![\w./-])"
)

COMANDO_FINTO = r"""
import sys

sys.dont_write_bytecode = True

import json
import os
from pathlib import Path

argomenti = sys.argv[1:]
chiamata = {"comando": Path(sys.argv[0]).name, "argomenti": argomenti}
with open(os.environ["PROVA_REGISTRO"], "a", encoding="utf-8") as registro:
    registro.write(json.dumps(chiamata) + "\n")
if argomenti != ["-un"]:
    print(f"Argomenti inattesi per id: {argomenti!r}", file=sys.stderr)
    sys.exit(2)
esito = int(os.environ.get("ESITO_ID", "0"))
if esito:
    print("Errore simulato di id", file=sys.stderr)
    sys.exit(esito)
print(os.environ["ID_UTENTE"])
"""


class TestTumasPlasmaSetup(unittest.TestCase):
    def setUp(self):
        self.assertTrue(
            sys.executable and not any(carattere.isspace() for carattere in sys.executable),
            f"{COSTRUZIONE} Il percorso dell'interprete Python deve essere senza spazi: {sys.executable!r}",
        )

        temporanea = tempfile.TemporaryDirectory(prefix="tumas-plasma-setup-")
        self.addCleanup(temporanea.cleanup)
        self.cartella = Path(temporanea.name).resolve()
        self.assertNotIn(os.pathsep, str(self.cartella), f"{COSTRUZIONE} Separatore PATH nella cartella temporanea")
        self.bin = self.cartella / "bin"
        self.registro = self.cartella / "registro.jsonl"
        self.copia = self.cartella / SCRIPT.name
        self.bin.mkdir()
        (self.cartella / "casa").mkdir()
        (self.cartella / "tmp").mkdir()
        shutil.copyfile(SCRIPT, self.copia)

        for nome in PROGRAMMI:
            reale = shutil.which(nome)
            self.assertIsNotNone(reale, f"{COSTRUZIONE} Programma necessario assente dal PATH: {nome}")
            (self.bin / nome).symlink_to(Path(reale).absolute())
        percorso = self.bin / "id"
        percorso.unlink(missing_ok=True)
        fd = os.open(percorso, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o700)
        with os.fdopen(fd, "w", encoding="utf-8") as finto:
            os.fchmod(fd, 0o700)
            finto.write(f"#!{sys.executable} -I\n{COMANDO_FINTO}")

    def leggi_registro(self):
        if not self.registro.exists():
            return []
        return [
            json.loads(riga)
            for riga in self.registro.read_text(encoding="utf-8").splitlines()
        ]

    def verifica_copia(self):
        for riga in leggi_script(self.copia).split("\n"):
            if not riga.lstrip(" \t").startswith("#"):
                residuo = re.sub(PERCORSI_AMMESSI, " ", riga)
                if re.search(PERCORSI_VIETATI, residuo) or re.search(COSTRUTTI_VIETATI, residuo):
                    self.fail(f"{COSTRUZIONE} Percorso esterno nella copia: {riga}")

    def avvia(self, shell, comando, utente, dati, **variabili):
        self.verifica_copia()
        inattese = variabili.keys() - VARIABILI_FINTI
        self.assertFalse(inattese, f"{COSTRUZIONE} Variabili dei finti non ammesse: {sorted(inattese)}")
        ambiente = {
            "PATH": str(self.bin),
            "HOME": str(self.cartella / "casa"),
            "TMPDIR": str(self.cartella / "tmp"),
            "DBUS_SYSTEM_BUS_ADDRESS": f"unix:path={self.cartella}/nessun-bus",
            "DBUS_SESSION_BUS_ADDRESS": f"unix:path={self.cartella}/nessun-bus",
            "LC_ALL": "C",
            "PROVA_REGISTRO": str(self.registro),
            "ID_UTENTE": utente,
            **variabili,
        }
        if dati is not None:
            ambiente["XDG_DATA_DIRS"] = dati
        self.assertEqual(ambiente["PATH"], str(self.bin), f"{COSTRUZIONE} PATH deve contenere solo la cartella dei finti")
        for nome in (*PROGRAMMI, "id"):
            percorso = self.bin / nome
            self.assertTrue(os.access(percorso, os.X_OK), f"{COSTRUZIONE} Comando non eseguibile: {percorso}")
            self.assertEqual(shutil.which(nome, path=ambiente["PATH"]), str(percorso),
                             f"{COSTRUZIONE} Comando fuori dal PATH di prova: {nome}")
        self.registro.unlink(missing_ok=True)
        esito = avvia_processo([*shell, "-c", comando, "_", str(self.copia)], self.cartella, ambiente)
        self.diagnostica = f"Comando: {comando}\nstdout: {esito.stdout!r}\nstderr: {esito.stderr!r}"
        self.assertEqual(esito.returncode, 0, self.diagnostica)
        self.assertEqual(esito.stderr, "", self.diagnostica)
        self.assertTrue(esito.stdout.endswith("\0"), self.diagnostica)
        try:
            return dict(riga.split("=", 1) for riga in esito.stdout[:-1].split("\0"))
        except ValueError:
            self.fail(f"Output di env -0 non valido\n{self.diagnostica}")

    def verifica_ambiente(self, utente, dati, attesi, *, rigoroso=False, **variabili):
        comando = "set -eu; " + COMANDO if rigoroso else COMANDO

        for shell in SHELL:
            with self.subTest(shell=" ".join(shell)):
                riferimento = self.avvia(shell, "exec env -0", utente, dati, **variabili)
                self.assertEqual(self.leggi_registro(), [], self.diagnostica)
                diagnostica_riferimento = self.diagnostica
                dopo = self.avvia(shell, comando, utente, dati, **variabili)
                self.assertEqual(
                    self.leggi_registro(),
                    [{"comando": "id", "argomenti": ["-un"]}],
                    self.diagnostica,
                )
                if attesi is None:
                    riferimento.pop("XDG_DATA_DIRS", None)
                else:
                    riferimento["XDG_DATA_DIRS"] = attesi
                self.assertEqual(
                    dopo, riferimento, f"{self.diagnostica}\nRiferimento\n{diagnostica_riferimento}"
                )

    def test_guardia_blocca_copia_non_sicura(self):
        originale = self.copia.read_bytes()
        for riga, messaggio in (
            (": /etc/x", r"Percorso esterno nella copia: : /etc/x"),
            ("cd ..", r"Percorso esterno nella copia: cd \.\."),
            ("# \ufeff", r"Carattere non standard U\+FEFF"),
        ):
            with self.subTest(riga=riga), patch.object(subprocess, "Popen") as popen:
                popen.side_effect = RuntimeError("Popen chiamato")
                self.copia.write_bytes(originale + f"\n{riga}\n".encode("utf-8"))
                with self.assertRaisesRegex(AssertionError, rf"\[COSTRUZIONE\] {messaggio}"):
                    self.avvia(("bash",), COMANDO, "plasma-setup", None)
                popen.assert_not_called()

    def test_setup_con_dati_non_impostati(self):
        self.verifica_ambiente("plasma-setup", None, DATI_SETUP_PREDEFINITI)

    def test_setup_con_dati_vuoti(self):
        self.verifica_ambiente("plasma-setup", "", DATI_SETUP_PREDEFINITI)

    def test_setup_con_dati_personalizzati(self):
        self.verifica_ambiente("plasma-setup", DATI_PERSONALIZZATI, f"{DATI_SETUP}:{DATI_PERSONALIZZATI}")

    def test_altro_utente(self):
        for dati in (None, DATI_PERSONALIZZATI, ""):
            with self.subTest(dati=dati):
                self.verifica_ambiente("prova", dati, dati)

    def test_utenti_con_nome_simile(self):
        for utente in ("plasma-setup2", "xplasma-setup", "Plasma-Setup", "plasma"):
            with self.subTest(utente=utente):
                self.verifica_ambiente(utente, DATI_PERSONALIZZATI, DATI_PERSONALIZZATI)

    def test_errore_di_id(self):
        self.verifica_ambiente("plasma-setup", DATI_PERSONALIZZATI, DATI_PERSONALIZZATI, ESITO_ID="1")

    def test_setup_con_set_eu(self):
        self.verifica_ambiente("plasma-setup", None, DATI_SETUP_PREDEFINITI, rigoroso=True)

    def test_errore_di_id_con_set_eu(self):
        self.verifica_ambiente(
            "plasma-setup", DATI_PERSONALIZZATI, DATI_PERSONALIZZATI, rigoroso=True, ESITO_ID="1"
        )


if __name__ == "__main__":
    unittest.main()
