import configparser
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


RADICE = Path(__file__).resolve().parents[1]
SCRIPT = RADICE / "system_files/usr/libexec/tumas-sfondo-tema"
UNITA = RADICE / "system_files/usr/lib/systemd/user"
TEMA_VECCHIO = "org.tumas.vecchio"
NOMI_NON_VALIDI = ("cartella/nome", "../nome", ".", "..", "nome$", "nome;", "nome*", "nome\naltro")

COMANDO_FINTO = r"""
import sys

sys.dont_write_bytecode = True

import argparse
import configparser
import json
import os
from pathlib import Path

nome = Path(sys.argv[0]).name
cartella = Path(os.environ["PROVA_CARTELLA"])
with Path(os.environ["PROVA_REGISTRO"]).open("a", encoding="utf-8") as registro:
    registro.write(json.dumps([nome, *sys.argv[1:]]) + "\n")

analizzatore = argparse.ArgumentParser()
if nome == "plasma-apply-wallpaperimage":
    analizzatore.add_argument("sfondo", type=Path)
    sfondo = analizzatore.parse_args().sfondo
    if not sfondo.is_absolute() or not sfondo.resolve().is_relative_to(cartella):
        analizzatore.error(f"Sfondo fuori dalla cartella temporanea: {sfondo}")
    sys.exit(int(os.environ["ESITO_PLASMA"]))

analizzatore.add_argument("--file", type=Path, required=True)
analizzatore.add_argument("--group", required=True)
analizzatore.add_argument("--key", required=True)
opzioni = analizzatore.parse_args()
percorso = opzioni.file.resolve()
if not percorso.is_relative_to(cartella):
    analizzatore.error(f"Percorso fuori dalla cartella temporanea: {percorso}")

config = configparser.ConfigParser(interpolation=None)
config.optionxform = str
with percorso.open(encoding="utf-8") as file_ini:
    config.read_file(file_ini)

# Nei valori di prova KConfig rappresenta gli a capo con \n.
valore = config.get(opzioni.group, opzioni.key, fallback="")
print(valore.replace(r"\n", "\n"))
"""


def leggi_ini(percorso):
    config = configparser.ConfigParser(interpolation=None)
    config.optionxform = str
    with percorso.open(encoding="utf-8") as file_ini:
        config.read_file(file_ini)
    return config


class TestTumasSfondoTema(unittest.TestCase):
    def setUp(self):
        temporanea = tempfile.TemporaryDirectory(prefix="tumas-sfondo-tema-")
        self.addCleanup(temporanea.cleanup)
        self.cartella = Path(temporanea.name).resolve()
        self.casa = self.cartella / "casa"
        self.config = self.cartella / "config utente"
        self.dati = self.cartella / "dati utente"
        self.stati = self.cartella / "stato utente"
        self.bin = self.cartella / "bin"
        self.globali = self.config / "kdeglobals"
        self.stato = self.stati / "tumas/sfondo-tema"
        self.temi = self.dati / "plasma/look-and-feel"
        self.sfondi = self.dati / "wallpapers"
        self.registro = self.cartella / "chiamate.jsonl"
        # Un nome unico anche quando lo script cerca nei percorsi di sistema.
        self.tema = self.cartella.name
        for cartella in (self.casa, self.config, self.temi, self.sfondi, self.bin):
            cartella.mkdir(parents=True)

        for nome in ("bash", "cat", "mkdir", "mv"):
            programma = shutil.which(nome)
            self.assertIsNotNone(programma, f"Programma necessario assente dal PATH: {nome}")
            (self.bin / nome).symlink_to(Path(programma).absolute())
        self.assertTrue(
            sys.executable and not any(carattere.isspace() for carattere in sys.executable),
            f"Il percorso dell'interprete Python deve essere senza spazi: {sys.executable!r}",
        )
        for nome in ("kreadconfig6", "plasma-apply-wallpaperimage"):
            comando = self.bin / nome
            comando.write_text(f"#!{sys.executable} -I\n{COMANDO_FINTO}", encoding="utf-8")
            comando.chmod(0o700)

    def scrivi_globali(self, tema=None):
        contenuto = "[KDE]\n"
        if tema is not None:
            valore = tema.replace("\n", r"\n")
            contenuto += f"LookAndFeelPackage={valore}\n"
        self.globali.write_text(contenuto, encoding="utf-8")

    def scrivi_stato(self, tema=TEMA_VECCHIO):
        self.stato.parent.mkdir(parents=True, exist_ok=True)
        self.stato.write_text(f"{tema}\n", encoding="utf-8")

    def crea_predefiniti(self, tema, immagine=None):
        percorso = self.temi / tema / "contents/defaults"
        percorso.parent.mkdir(parents=True, exist_ok=True)
        contenuto = "[General]\nName=Tema di prova\n"
        if immagine is not None:
            valore = str(immagine).replace("\n", r"\n")
            contenuto += f"\n[Wallpaper]\nImage={valore}\n"
        percorso.write_text(contenuto, encoding="utf-8")
        return percorso

    def crea_sfondo(self, nome):
        percorso = self.sfondi / nome
        percorso.mkdir(parents=True, exist_ok=True)
        return percorso

    def avvia(self, *, errore_plasma=0, traccia=False):
        self.registro.unlink(missing_ok=True)
        ambiente = {
            "PATH": str(self.bin),
            "HOME": str(self.casa),
            "XDG_CONFIG_HOME": str(self.config),
            "XDG_DATA_HOME": str(self.dati),
            "XDG_STATE_HOME": str(self.stati),
            "TMPDIR": str(self.cartella),
            "LC_ALL": "C",
            "PROVA_CARTELLA": str(self.cartella),
            "PROVA_REGISTRO": str(self.registro),
            "ESITO_PLASMA": str(errore_plasma),
        }
        argomenti = [str(self.bin / "bash")]
        if traccia:
            argomenti.append("-x")
        esito = subprocess.run(
            [*argomenti, str(SCRIPT)], cwd=self.cartella, env=ambiente,
            stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8", timeout=10,
        )
        self.diagnostica = f"stdout:\n{esito.stdout}\nstderr:\n{esito.stderr}"
        self.assertEqual(esito.returncode, errore_plasma, self.diagnostica)
        return esito

    def verifica_chiamate(self, *, globali=True, predefiniti=None, sfondo=None):
        attese = []
        if globali:
            attese.append([
                "kreadconfig6", "--file", str(self.globali), "--group", "KDE", "--key", "LookAndFeelPackage",
            ])
        if predefiniti is not None:
            attese.append([
                "kreadconfig6", "--file", str(predefiniti), "--group", "Wallpaper", "--key", "Image",
            ])
        if sfondo is not None:
            attese.append(["plasma-apply-wallpaperimage", str(sfondo)])
        chiamate = []
        if self.registro.exists():
            chiamate = [json.loads(riga) for riga in self.registro.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(chiamate, attese, self.diagnostica)

    def verifica_stato(self, tema):
        self.assertTrue(self.stato.is_file(), self.diagnostica)
        self.assertEqual(self.stato.read_bytes(), f"{tema}\n".encode(), self.diagnostica)

    def test_primo_avvio_annota_il_tema_senza_applicarlo(self):
        self.scrivi_globali(self.tema)
        self.crea_predefiniti(self.tema, "Sfondo")
        self.crea_sfondo("Sfondo")

        self.avvia()

        self.verifica_chiamate()
        self.verifica_stato(self.tema)

    def test_primo_avvio_annota_il_tema_vuoto(self):
        self.scrivi_globali("")

        self.avvia()

        self.verifica_chiamate()
        self.verifica_stato("")

    def test_tema_invariato_non_riscrive_lo_stato(self):
        self.scrivi_stato(self.tema)
        self.scrivi_globali(self.tema)
        self.crea_predefiniti(self.tema, "Sfondo")
        self.crea_sfondo("Sfondo")
        data = 1_000_000_000
        os.utime(self.stato, ns=(data, data))
        prima = self.stato.stat()

        self.avvia()

        self.verifica_chiamate()
        self.verifica_stato(self.tema)
        dopo = self.stato.stat()
        self.assertEqual((dopo.st_ino, dopo.st_mtime_ns), (prima.st_ino, prima.st_mtime_ns))

    def test_cambio_tema_applica_lo_sfondo_nei_dati_utente(self):
        self.scrivi_stato()
        self.scrivi_globali(self.tema)
        predefiniti = self.crea_predefiniti(self.tema, "Sfondo")
        sfondo = self.crea_sfondo("Sfondo")

        self.avvia()

        self.verifica_chiamate(predefiniti=predefiniti, sfondo=sfondo)
        self.verifica_stato(self.tema)

    def test_tema_e_sfondo_con_spazi(self):
        tema = "Il mio tema"
        self.scrivi_stato()
        self.scrivi_globali(tema)
        predefiniti = self.crea_predefiniti(tema, "Il mio sfondo")
        sfondo = self.crea_sfondo("Il mio sfondo")

        self.avvia()

        self.verifica_chiamate(predefiniti=predefiniti, sfondo=sfondo)
        self.verifica_stato(tema)

    def test_percorso_assoluto_esistente(self):
        immagine = self.cartella / "Immagine personale.png"
        immagine.touch()
        self.scrivi_stato()
        self.scrivi_globali(self.tema)
        predefiniti = self.crea_predefiniti(self.tema, immagine)

        self.avvia()

        self.verifica_chiamate(predefiniti=predefiniti, sfondo=immagine)
        self.verifica_stato(self.tema)

    def test_percorso_assoluto_inesistente(self):
        self.scrivi_stato()
        self.scrivi_globali(self.tema)
        predefiniti = self.crea_predefiniti(self.tema, self.cartella / "assente.png")

        self.avvia()

        self.verifica_chiamate(predefiniti=predefiniti)
        self.verifica_stato(self.tema)

    def test_sfondo_non_installato(self):
        self.scrivi_stato()
        self.scrivi_globali(self.tema)
        immagine = f"{self.tema}-assente"
        predefiniti = self.crea_predefiniti(self.tema, immagine)

        esito = self.avvia(traccia=True)

        self.assertIn(f"/usr/share/wallpapers/{immagine}", esito.stderr)
        self.verifica_chiamate(predefiniti=predefiniti)
        self.verifica_stato(self.tema)

    def test_tema_senza_defaults(self):
        self.scrivi_stato()
        self.scrivi_globali(self.tema)
        (self.temi / self.tema / "contents").mkdir(parents=True)

        self.avvia()

        self.verifica_chiamate()
        self.verifica_stato(self.tema)

    def test_defaults_senza_gruppo_wallpaper(self):
        self.scrivi_stato()
        self.scrivi_globali(self.tema)
        predefiniti = self.crea_predefiniti(self.tema)

        self.avvia()

        self.verifica_chiamate(predefiniti=predefiniti)
        self.verifica_stato(self.tema)

    def test_tema_inesistente(self):
        self.scrivi_stato()
        self.scrivi_globali(self.tema)

        esito = self.avvia(traccia=True)

        self.assertIn(f"/usr/share/plasma/look-and-feel/{self.tema}/contents/defaults", esito.stderr)
        self.verifica_chiamate()
        self.verifica_stato(self.tema)

    def test_nomi_di_tema_non_validi_non_cercano_defaults(self):
        self.crea_sfondo("Sfondo")
        for tema in NOMI_NON_VALIDI:
            with self.subTest(tema=tema):
                self.scrivi_stato()
                self.scrivi_globali(tema)
                self.crea_predefiniti(tema, "Sfondo")

                esito = self.avvia(traccia=True)

                self.verifica_chiamate()
                self.assertNotIn(str(self.temi), esito.stderr)
                self.assertNotIn("/usr/share/", esito.stderr)
                self.verifica_stato(tema)

    def test_nomi_di_sfondo_non_validi_non_cercano_file(self):
        self.scrivi_globali(self.tema)
        for immagine in NOMI_NON_VALIDI:
            with self.subTest(immagine=immagine):
                self.scrivi_stato()
                predefiniti = self.crea_predefiniti(self.tema, immagine)
                self.crea_sfondo(immagine)

                esito = self.avvia(traccia=True)

                self.verifica_chiamate(predefiniti=predefiniti)
                self.assertNotIn(str(self.sfondi), esito.stderr)
                self.assertNotIn("/usr/share/wallpapers/", esito.stderr)
                self.verifica_stato(self.tema)

    def test_a_capo_finale_nel_nome_del_tema(self):
        # Lo script toglie solo l'a capo aggiunto da kreadconfig6, non quelli
        # del valore: "tema<a capo>" non deve passare il controllo come "tema".
        tema = f"{self.tema}\n"
        self.scrivi_stato()
        self.scrivi_globali(tema)
        self.crea_predefiniti(self.tema, "Sfondo")
        self.crea_sfondo("Sfondo")

        self.avvia()

        self.verifica_chiamate()
        self.verifica_stato(tema)

    def test_a_capo_finale_nel_nome_dello_sfondo(self):
        # Come sopra, per il valore di Image.
        self.scrivi_stato()
        self.scrivi_globali(self.tema)
        predefiniti = self.crea_predefiniti(self.tema, "Sfondo\n")
        self.crea_sfondo("Sfondo")

        self.avvia()

        self.verifica_chiamate(predefiniti=predefiniti)
        self.verifica_stato(self.tema)

    def test_rimozione_della_chiave_annota_il_tema_vuoto(self):
        self.scrivi_stato()
        self.scrivi_globali(TEMA_VECCHIO)
        self.avvia()

        self.scrivi_globali()
        self.avvia()

        self.verifica_chiamate()
        self.verifica_stato("")

    def test_kdeglobals_assente_equivale_a_tema_vuoto(self):
        self.scrivi_stato()

        self.avvia()

        self.verifica_chiamate(globali=False)
        self.verifica_stato("")

    def test_errore_di_plasma_lascia_lo_stato_e_permette_di_riprovare(self):
        self.scrivi_stato()
        self.scrivi_globali(self.tema)
        predefiniti = self.crea_predefiniti(self.tema, "Sfondo")
        sfondo = self.crea_sfondo("Sfondo")

        self.avvia(errore_plasma=7)

        self.verifica_chiamate(predefiniti=predefiniti, sfondo=sfondo)
        self.verifica_stato(TEMA_VECCHIO)

        self.avvia()

        self.verifica_chiamate(predefiniti=predefiniti, sfondo=sfondo)
        self.verifica_stato(self.tema)


class TestIntegrazioneTumasSfondoTema(unittest.TestCase):
    def test_unita_path(self):
        unita = leggi_ini(UNITA / "tumas-sfondo-tema.path")
        self.assertEqual(unita["Path"]["PathChanged"], "%h/.config/kdeglobals")
        self.assertEqual(unita["Path"]["Unit"], "tumas-sfondo-tema.service")
        self.assertEqual(unita["Install"]["WantedBy"], "default.target")

    def test_unita_service(self):
        unita = leggi_ini(UNITA / "tumas-sfondo-tema.service")
        self.assertEqual(unita["Unit"]["StartLimitIntervalSec"], "0")
        self.assertEqual(unita["Service"]["Type"], "oneshot")
        self.assertEqual(unita["Service"]["ExecStart"], "/usr/libexec/tumas-sfondo-tema")
        self.assertEqual(unita["Install"]["WantedBy"], "default.target")

    def test_build_abilita_le_unita_e_rende_eseguibile_lo_script(self):
        testo = (RADICE / "build_files/build.sh").read_text(encoding="utf-8")
        comandi = {riga.strip() for riga in testo.splitlines()}
        self.assertIn("chmod 0755 /usr/libexec/tumas-sfondo-tema", comandi)
        self.assertIn(
            "systemctl --global enable tumas-sfondo-tema.service tumas-sfondo-tema.path", comandi,
        )


if __name__ == "__main__":
    unittest.main()
