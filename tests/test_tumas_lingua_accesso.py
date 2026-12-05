import json
import os
from pathlib import Path
import re
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "system_files/usr/libexec/tumas-lingua-accesso"
PROGRAMMI = ("bash", "sed", "tail", "tr", "mkdir", "head")
FINTI = ("kwriteconfig6", "touch")
PERCORSI_VIETATI = (
    r"/(?:etc|var|usr|run|home|root|bin|sbin|lib|lib64|lib32|libx32|boot|efi|sys|proc|dev|"
    r"tmp|opt|srv|mnt|media|sysroot|ostree|afs|nix|snap)(?![\w.-])"
)
COSTRUTTI_VIETATI = r"~|\bHOME\b|\bcommand[ \t]+-p\b|\bPATH\+?=|\.\.|\b(?:cd|pushd|popd)\b|(?<!<)<<(?!<)"
ECHO_SEMPLICE = r'[ \t]*echo "(?:[^"$`\\]|\$[A-Za-z_]\w*|\$\{[A-Za-z_]\w*\})*"(?: >&2)?[ \t]*'
COSTRUZIONE = "[COSTRUZIONE]"
MESSAGGIO_SUCCESSO = "Lingua della schermata di accesso"
MESSAGGIO_RIFIUTO = (
    "Nessuna LANG valida in /etc/locale.conf: la schermata di accesso resta com'è"
)

COMANDO_FINTO = r"""
import sys

sys.dont_write_bytecode = True

import json
import os
from pathlib import Path

chiamata = {"comando": Path(sys.argv[0]).name, "argomenti": sys.argv[1:]}
with open(os.environ["PROVA_REGISTRO"], "a", encoding="utf-8") as registro:
    registro.write(json.dumps(chiamata) + "\n")
if chiamata["comando"] == "touch":
    Path(sys.argv[1]).touch()
    sys.exit(0)
sys.exit(int(os.environ.get("ESITO_KWRITECONFIG", "0")))
"""


def comunica(processo):
    try:
        return processo.communicate(timeout=60)
    except subprocess.TimeoutExpired as primo:
        try:
            os.killpg(processo.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        try:
            stdout, stderr = processo.communicate(timeout=10)
        except subprocess.TimeoutExpired as secondo:
            stdout = secondo.stdout or primo.stdout
            stderr = secondo.stderr or primo.stderr
            processo.stdout.close()
            processo.stderr.close()
            processo.poll()
        raise AssertionError(f"Timeout dopo 60 s\nstdout: {stdout!r}\nstderr: {stderr!r}")


class TestTumasLinguaAccesso(unittest.TestCase):
    def setUp(self):
        temporanea = tempfile.TemporaryDirectory(prefix="tumas-lingua-accesso-")
        self.addCleanup(temporanea.cleanup)
        self.radice = Path(temporanea.name).resolve()
        self.assertNotIn(os.pathsep, str(self.radice), f"{COSTRUZIONE} Separatore PATH nella cartella temporanea")
        self.assertTrue(
            sys.executable and not any(carattere.isspace() for carattere in sys.executable),
            f"{COSTRUZIONE} Il percorso dell'interprete Python deve essere senza spazi: {sys.executable!r}",
        )

    def prepara_cartella(self):
        self.cartella = Path(tempfile.mkdtemp(dir=self.radice))
        self.config = self.cartella / "greeter home" / ".config"
        self.locale_conf = self.cartella / "locale.conf"
        self.bin = self.cartella / "bin"
        self.registro = self.cartella / "registro.jsonl"
        self.copia = self.cartella / SCRIPT.name
        self.bin.mkdir()
        (self.cartella / "casa").mkdir()
        (self.cartella / "tmp").mkdir()
        self.riscrivi_script()

        for nome in PROGRAMMI:
            reale = shutil.which(nome)
            self.assertIsNotNone(reale, f"{COSTRUZIONE} Programma necessario assente dal PATH: {nome}")
            (self.bin / nome).symlink_to(Path(reale).absolute())
        for nome in FINTI:
            percorso = self.bin / nome
            percorso.unlink(missing_ok=True)
            fd = os.open(percorso, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o700)
            with os.fdopen(fd, "w", encoding="utf-8") as finto:
                os.fchmod(fd, 0o700)
                finto.write(f"#!{sys.executable} -I\n{COMANDO_FINTO}")

    @staticmethod
    def riga_di_codice(riga):
        return not (
            re.match(r"^[ \t]*#", riga)
            or re.fullmatch(ECHO_SEMPLICE, riga)
        )

    def leggi_script(self, percorso):
        try:
            testo = percorso.read_bytes().decode("utf-8")
        except (OSError, UnicodeDecodeError) as errore:
            self.fail(f"{COSTRUZIONE} Impossibile leggere {percorso}: {errore}")
        vietato = re.search(r"[^\S \t\n]|[\x00-\x08\x0b-\x1f\x7f-\x9f]", testo)
        if vietato:
            self.fail(f"{COSTRUZIONE} Carattere non standard U+{ord(vietato[0]):04X} in {percorso}")
        return testo

    def riscrivi_script(self):
        testo = self.leggi_script(SCRIPT)
        avviso = f"{COSTRUZIONE} tumas-lingua-accesso è cambiato: aggiornare il test"
        assegnazioni = list(re.finditer(r"(?m)^cartella=(.*)$", testo))
        self.assertEqual(len(assegnazioni), 1, f"{avviso} (cartella=)")
        assegnazione = assegnazioni[0]
        self.assertEqual(assegnazione[1], "/var/lib/plasmalogin/.config", f"{avviso} (cartella=)")
        inizio, fine = assegnazione.span(1)
        testo = testo[:inizio] + shlex.quote(str(self.config)) + testo[fine:]

        righe = testo.split("\n")
        codice = [indice for indice, riga in enumerate(righe) if self.riga_di_codice(riga)]
        originale = "/etc/locale.conf"
        occorrenze = sum(righe[indice].count(originale) for indice in codice)
        self.assertEqual(occorrenze, 1, f"{avviso} ({originale})")
        for indice in codice:
            righe[indice] = righe[indice].replace(originale, shlex.quote(str(self.locale_conf)))
        self.copia.write_text("\n".join(righe), encoding="utf-8")

    def leggi_registro(self):
        if not self.registro.exists():
            return []
        return [
            json.loads(riga)
            for riga in self.registro.read_text(encoding="utf-8").splitlines()
        ]

    def verifica_copia(self):
        for riga in self.leggi_script(self.copia).split("\n"):
            if self.riga_di_codice(riga):
                residuo = riga.replace(str(self.cartella), " ")
                residuo = re.sub(r"(?<![\w./-])/dev/null(?![\w./-])", " ", residuo).replace(" =~ ", " ")
                if re.search(PERCORSI_VIETATI, residuo) or re.search(COSTRUTTI_VIETATI, residuo):
                    self.fail(f"{COSTRUZIONE} Percorso esterno nella copia: {riga}")

    def avvia(self, contenuto=None, *, codice_atteso=0, **variabili):
        self.verifica_copia()
        if contenuto is not None:
            self.locale_conf.write_text(contenuto, encoding="utf-8")
        self.registro.unlink(missing_ok=True)
        ambiente = {
            "PATH": str(self.bin),
            "HOME": str(self.cartella / "casa"),
            "TMPDIR": str(self.cartella / "tmp"),
            "DBUS_SYSTEM_BUS_ADDRESS": f"unix:path={self.cartella}/nessun-bus",
            "DBUS_SESSION_BUS_ADDRESS": f"unix:path={self.cartella}/nessun-bus",
            "LC_ALL": "C",
            "PROVA_REGISTRO": str(self.registro),
            **variabili,
        }
        for nome in (*PROGRAMMI, *FINTI):
            percorso = self.bin / nome
            self.assertTrue(os.access(percorso, os.X_OK), f"{COSTRUZIONE} Comando non eseguibile: {percorso}")
            self.assertEqual(shutil.which(nome, path=ambiente["PATH"]), str(percorso),
                             f"{COSTRUZIONE} Comando fuori dal PATH di prova: {nome}")
        processo = subprocess.Popen(
            ["bash", str(self.copia)],
            cwd=self.cartella,
            env=ambiente,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            start_new_session=True,
            umask=0o077,
        )
        stdout, stderr = comunica(processo)
        esito = subprocess.CompletedProcess(processo.args, processo.returncode, stdout, stderr)
        self.diagnostica = f"stdout:\n{esito.stdout}\nstderr:\n{esito.stderr}"
        if codice_atteso is None:
            self.assertGreater(esito.returncode, 0, self.diagnostica)
        else:
            self.assertEqual(esito.returncode, codice_atteso, self.diagnostica)
        return esito

    def verifica_kwriteconfig(self, valore):
        chiamata = {
            "comando": "kwriteconfig6",
            "argomenti": [
                "--file", str(self.config / "plasma-localerc"),
                "--group", "Formats", "--key", "LANG", valore,
            ],
        }
        self.assertEqual(self.leggi_registro(), [chiamata], self.diagnostica)

    def verifica_uscite(self, esito, stdout=(), stderr=()):
        self.assertEqual(esito.stdout.splitlines(), list(stdout), self.diagnostica)
        self.assertEqual(esito.stderr.splitlines(), list(stderr), self.diagnostica)
        if stdout:
            self.assertTrue(esito.stdout.endswith("\n"), self.diagnostica)

    def verifica_lingua_accettata(self, contenuto, valore):
        esito = self.avvia(contenuto)
        self.verifica_uscite(esito, stdout=(f"{MESSAGGIO_SUCCESSO}: {valore}",))
        self.verifica_kwriteconfig(valore)
        self.assertTrue(self.config.is_dir(), self.diagnostica)

    def verifica_lingua_rifiutata(self, contenuto, **variabili):
        esito = self.avvia(contenuto, **variabili)
        self.verifica_uscite(esito, stdout=(MESSAGGIO_RIFIUTO,))
        self.assertEqual(self.leggi_registro(), [], self.diagnostica)

    def test_guardia_percorso_di_sistema(self):
        self.prepara_cartella()
        with self.copia.open("a", encoding="utf-8") as copia:
            copia.write("\n: /lib32/prova\n")
        with self.assertRaisesRegex(AssertionError, r"\[COSTRUZIONE\] Percorso esterno nella copia: : /lib32/prova"):
            self.verifica_copia()

    def test_guardia_spazio_non_standard(self):
        self.prepara_cartella()
        with self.copia.open("a", encoding="utf-8") as copia:
            copia.write("\n\u00a0# commento\n")
        with self.assertRaisesRegex(AssertionError, r"\[COSTRUZIONE\] Carattere non standard U\+00A0"):
            self.verifica_copia()

    def test_crea_config_e_genitore(self):
        self.prepara_cartella()
        self.assertFalse(self.config.parent.exists())
        self.verifica_lingua_accettata("LANG=it_IT.UTF-8\n", "it_IT.UTF-8")

    def test_toglie_virgolette(self):
        for contenuto in ('LANG="it_IT.UTF-8"\n', "LANG='it_IT.UTF-8'\n"):
            with self.subTest(contenuto=contenuto):
                self.prepara_cartella()
                self.verifica_lingua_accettata(contenuto, "it_IT.UTF-8")

    def test_accetta_altri_valori(self):
        for valore in ("ca_ES.UTF-8@valencia", "C.UTF-8"):
            with self.subTest(valore=valore):
                self.prepara_cartella()
                self.verifica_lingua_accettata(f"LANG={valore}\n", valore)

    def test_accetta_spazi_e_tab_in_testa(self):
        for riga, valore in (("   LANG=de_DE.UTF-8", "de_DE.UTF-8"), ("\tLANG=fr_FR.UTF-8", "fr_FR.UTF-8")):
            with self.subTest(riga=riga):
                self.prepara_cartella()
                self.verifica_lingua_accettata(riga + "\n", valore)

    def test_ultima_lang_anche_se_indentata(self):
        self.prepara_cartella()
        self.verifica_lingua_accettata("LANG=en_US.UTF-8\n  LANG=it_IT.UTF-8\n", "it_IT.UTF-8")

    def test_ignora_commenti_e_altre_variabili(self):
        self.prepara_cartella()
        self.verifica_lingua_accettata(
            "LANG=it_IT.UTF-8\n"
            "#LANG=fr_FR.UTF-8\n"
            "# LANG=es_ES.UTF-8\n"
            ";LANG=nl_NL.UTF-8\n"
            "LANGUAGE=en_US\n"
            "LC_ALL=es_ES.UTF-8\n"
            "XLANG=pt_PT.UTF-8\n"
            "LC_MESSAGES=C\n",
            "it_IT.UTF-8",
        )

    def test_ultima_riga_senza_a_capo(self):
        self.prepara_cartella()
        self.verifica_lingua_accettata("LANG=it_IT.UTF-8", "it_IT.UTF-8")

    def test_legge_locale_conf_senza_eseguirlo(self):
        self.prepara_cartella()
        eseguito1 = self.cartella / "eseguito1"
        eseguito2 = self.cartella / "eseguito2"
        self.verifica_lingua_accettata(
            f"$(touch {shlex.quote(str(eseguito1))})\n"
            f"`touch {shlex.quote(str(eseguito2))}`\n"
            "LANG=it_IT.UTF-8\n",
            "it_IT.UTF-8",
        )
        self.assertFalse(eseguito1.exists(), self.diagnostica)
        self.assertFalse(eseguito2.exists(), self.diagnostica)

    def test_rifiuta_valori_non_validi_o_assenti(self):
        casi = (
            ("LANG=it_IT UTF-8\n", "C"),
            ("LANG=it_IT.UTF-8;rm\n", "C"),
            ("LANG=../it_IT\n", "C"),
            ("LANG=it_IT.UTF-8*\n", "C"),
            ("LANG=it_IT.UTF-8é\n", "C"),
            ("LANG=it_IT.UTF-8é\n", "C.UTF-8"),
            ("LANG=\n", "C"),
            ('LANG=""\n', "C"),
            ("", "C"),
            ("LANG=it_IT.UTF-8\nLANG=\n", "C"),
        )
        for contenuto, locale in casi:
            with self.subTest(contenuto=contenuto, locale=locale):
                self.prepara_cartella()
                self.verifica_lingua_rifiutata(contenuto, LC_ALL=locale)

    def test_rifiuta_sostituzioni_di_comando_senza_eseguirle(self):
        for nome, sintassi in (("eseguito3", "$(touch {})"), ("eseguito4", "`touch {}`")):
            with self.subTest(sintassi=sintassi):
                self.prepara_cartella()
                eseguito = self.cartella / nome
                valore = sintassi.format(shlex.quote(str(eseguito)))
                self.verifica_lingua_rifiutata(f"LANG={valore}\n")
                self.assertFalse(eseguito.exists(), self.diagnostica)

    def test_locale_conf_mancante(self):
        self.prepara_cartella()
        esito = self.avvia(codice_atteso=None)
        righe = esito.stderr.splitlines()
        self.assertEqual(len(righe), 1, self.diagnostica)
        self.verifica_uscite(esito, stdout=(), stderr=(esito.stderr.removesuffix("\n"),))
        self.assertIn("locale.conf", righe[0], self.diagnostica)
        self.assertIn("No such file or directory", righe[0], self.diagnostica)
        self.assertEqual(self.leggi_registro(), [], self.diagnostica)

    def test_propagazione_errore_kwriteconfig(self):
        self.prepara_cartella()
        esito = self.avvia("LANG=it_IT.UTF-8\n", codice_atteso=3, ESITO_KWRITECONFIG="3")
        self.verifica_uscite(esito)
        self.verifica_kwriteconfig("it_IT.UTF-8")

    def test_config_pre_esistente(self):
        self.prepara_cartella()
        self.config.mkdir(parents=True)
        self.verifica_lingua_accettata("LANG=it_IT.UTF-8\n", "it_IT.UTF-8")

    def test_file_al_posto_di_config(self):
        self.prepara_cartella()
        self.config.parent.mkdir()
        contenuto = b"File preesistente\n"
        self.config.write_bytes(contenuto)
        esito = self.avvia("LANG=it_IT.UTF-8\n", codice_atteso=None)
        righe = esito.stderr.splitlines()
        self.assertEqual(len(righe), 1, self.diagnostica)
        self.verifica_uscite(esito, stdout=(), stderr=(esito.stderr.removesuffix("\n"),))
        self.assertIn("mkdir", righe[0], self.diagnostica)
        self.assertIn("File exists", righe[0], self.diagnostica)
        self.assertEqual(self.leggi_registro(), [], self.diagnostica)
        self.assertTrue(self.config.is_file(), self.diagnostica)
        self.assertEqual(self.config.read_bytes(), contenuto, self.diagnostica)


if __name__ == "__main__":
    unittest.main()
