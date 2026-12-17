import configparser
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest


RADICE = Path(__file__).resolve().parents[1]
SCRIPT = RADICE / "system_files/usr/libexec/tumas-konsole-colori"
UNITA = RADICE / "system_files/usr/lib/systemd/user"
PREDEFINITO = "TumasITScuro"
PALETTE = "TumasFoundationChiaro"
PROFILO_SISTEMA = "[Appearance]\nColorScheme=TumasITScuro\n\n[General]\nName=Tumas\nParent=FALLBACK/\n"
PROFILO_UTENTE = "[Appearance]\nColorScheme=Breeze\nFont=JetBrains Mono,12\n\n[General]\nName=Tumas\n"

COMANDO_FINTO = r"""
import sys

sys.dont_write_bytecode = True

import argparse
import configparser
import json
import os
from pathlib import Path

scrittura = Path(sys.argv[0]).name == "kwriteconfig6"
if scrittura:
    with open(os.environ["PROVA_REGISTRO"], "a", encoding="utf-8") as registro:
        registro.write(json.dumps(sys.argv[1:]) + "\n")

analizzatore = argparse.ArgumentParser()
analizzatore.add_argument("--file", type=Path, required=True)
analizzatore.add_argument("--group", required=True)
analizzatore.add_argument("--key", required=True)
if scrittura:
    analizzatore.add_argument("valore")
opzioni = analizzatore.parse_args()
percorso = opzioni.file.resolve()
if not percorso.is_relative_to(Path(os.environ["PROVA_CARTELLA"])):
    analizzatore.error(f"Percorso fuori dalla cartella temporanea: {percorso}")

config = configparser.ConfigParser(interpolation=None)
config.optionxform = str
with percorso.open(encoding="utf-8") as file_ini:
    config.read_file(file_ini)

if scrittura:
    esito = int(os.environ["ESITO_KWRITECONFIG"])
    if esito:
        sys.exit(esito)
    config.set(opzioni.group, opzioni.key, opzioni.valore)
    with percorso.open("w", encoding="utf-8") as file_ini:
        config.write(file_ini, space_around_delimiters=False)
else:
    with open(os.environ["PROVA_REGISTRO_LETTURE"], "a", encoding="utf-8") as registro:
        registro.write(json.dumps({
            "file": str(opzioni.file),
            "XDG_CONFIG_DIRS": os.environ.get("XDG_CONFIG_DIRS"),
        }) + "\n")
    valore = config.get(opzioni.group, opzioni.key, fallback=None)
    if valore is None and opzioni.file.name == "kdeglobals":
        for cartella in os.environ.get("XDG_CONFIG_DIRS", "").split(":"):
            if not cartella:
                continue
            percorso_altro = (Path(cartella) / "kdeglobals").resolve()
            if not percorso_altro.is_relative_to(Path(os.environ["PROVA_CARTELLA"])):
                continue
            if not percorso_altro.is_file():
                continue
            altro = configparser.ConfigParser(interpolation=None)
            altro.optionxform = str
            with percorso_altro.open(encoding="utf-8") as file_ini:
                altro.read_file(file_ini)
            valore = altro.get(opzioni.group, opzioni.key, fallback=None)
            if valore is not None:
                break
    print(valore if valore is not None else "")
"""


def leggi_ini(percorso):
    config = configparser.ConfigParser(interpolation=None)
    config.optionxform = str
    with percorso.open(encoding="utf-8") as file_ini:
        config.read_file(file_ini)
    return config


class TestTumasKonsoleColori(unittest.TestCase):
    def setUp(self):
        temporanea = tempfile.TemporaryDirectory(prefix="tumas-konsole-colori-")
        self.addCleanup(temporanea.cleanup)
        self.cartella = Path(temporanea.name).resolve()
        self.casa = self.cartella / "casa"
        self.config = self.cartella / "config utente"
        self.dati = self.cartella / "dati utente"
        self.sistema = self.cartella / "sistema" / "konsole"
        self.bin = self.cartella / "bin"
        self.registro = self.cartella / "scritture.jsonl"
        self.copia = self.cartella / SCRIPT.name
        self.globali = self.config / "kdeglobals"
        self.profilo = self.dati / "konsole" / "Tumas.profile"
        self.profilo_sistema = self.sistema / "Tumas.profile"
        for cartella in (self.casa, self.config, self.dati, self.sistema, self.bin):
            cartella.mkdir(parents=True)

        self.profilo_sistema.write_text(PROFILO_SISTEMA, encoding="utf-8")
        for schema in (PREDEFINITO, PALETTE):
            (self.sistema / f"{schema}.colorscheme").touch()
        self.riscrivi_script()

        for nome in ("bash", "cp", "mkdir"):
            programma = shutil.which(nome)
            self.assertIsNotNone(programma, f"Programma necessario assente dal PATH: {nome}")
            (self.bin / nome).symlink_to(Path(programma).absolute())
        self.assertTrue(
            sys.executable and not any(carattere.isspace() for carattere in sys.executable),
            f"Il percorso dell'interprete Python deve essere senza spazi: {sys.executable!r}",
        )
        for nome in ("kreadconfig6", "kwriteconfig6"):
            comando = self.bin / nome
            comando.write_text(f"#!{sys.executable} -I\n{COMANDO_FINTO}", encoding="utf-8")
            comando.chmod(0o700)

    def riscrivi_script(self):
        testo = SCRIPT.read_text(encoding="utf-8")
        codice = (riga for riga in testo.splitlines() if not riga.lstrip().startswith("#"))
        self.assertEqual(sum(riga.count("/usr/share/konsole/") for riga in codice), 2)
        sostituzioni = (
            ("di_sistema=/usr/share/konsole/Tumas.profile", f"di_sistema={shlex.quote(str(self.profilo_sistema))}"),
            ('"/usr/share/konsole/$1.colorscheme"', f'{shlex.quote(str(self.sistema))}/"$1.colorscheme"'),
        )
        for originale, sostituto in sostituzioni:
            self.assertEqual(testo.count(originale), 1, f"Percorso di sistema inatteso: {originale}")
            testo = testo.replace(originale, sostituto)
        self.copia.write_text(testo, encoding="utf-8")

    def scrivi_globali(self, schema, fondo=None):
        contenuto = f"[General]\nColorScheme={schema}\n"
        if fondo is not None:
            contenuto += f"\n[Colors:Window]\nBackgroundNormal={fondo}\n"
        self.globali.write_text(contenuto, encoding="utf-8")

    def crea_profilo_utente(self, contenuto=PROFILO_UTENTE):
        self.profilo.parent.mkdir(parents=True, exist_ok=True)
        self.profilo.write_text(contenuto, encoding="utf-8")

    def avvia(self, *, errore_scrittura=0, traccia=False, xdg_config_dirs=None):
        self.registro_letture = self.cartella / "letture.jsonl"
        self.registro.unlink(missing_ok=True)
        self.registro_letture.unlink(missing_ok=True)
        ambiente = {
            "PATH": str(self.bin),
            "HOME": str(self.casa),
            "XDG_CONFIG_HOME": str(self.config),
            "XDG_DATA_HOME": str(self.dati),
            "TMPDIR": str(self.cartella),
            "LC_ALL": "C",
            "PROVA_CARTELLA": str(self.cartella),
            "PROVA_REGISTRO": str(self.registro),
            "PROVA_REGISTRO_LETTURE": str(self.registro_letture),
            "ESITO_KWRITECONFIG": str(errore_scrittura),
        }
        if xdg_config_dirs is not None:
            ambiente["XDG_CONFIG_DIRS"] = xdg_config_dirs
        argomenti = [str(self.bin / "bash")]
        if traccia:
            argomenti.append("-x")
        esito = subprocess.run(
            [*argomenti, str(self.copia)], cwd=self.cartella, env=ambiente,
            stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8", timeout=10,
        )
        self.diagnostica = f"stdout:\n{esito.stdout}\nstderr:\n{esito.stderr}"
        if errore_scrittura:
            self.assertNotEqual(esito.returncode, 0, self.diagnostica)
        else:
            self.assertEqual(esito.returncode, 0, self.diagnostica)
        return esito

    def verifica_scrittura(self, schema):
        self.assertTrue(self.registro.is_file(), self.diagnostica)
        chiamate = [json.loads(riga) for riga in self.registro.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(chiamate, [[
            "--file", str(self.profilo), "--group", "Appearance", "--key", "ColorScheme", schema,
        ]], self.diagnostica)

    def verifica_profilo(self, schema, modello):
        profilo = leggi_ini(self.profilo)
        atteso = configparser.ConfigParser(interpolation=None)
        atteso.optionxform = str
        atteso.read_string(modello)
        atteso.set("Appearance", "ColorScheme", schema)

        self.assertEqual(
            {gruppo: dict(profilo[gruppo]) for gruppo in profilo},
            {gruppo: dict(atteso[gruppo]) for gruppo in atteso},
            self.diagnostica,
        )

    def verifica_nessuna_copia(self):
        self.assertEqual(list(self.dati.iterdir()), [], self.diagnostica)
        self.assertFalse(self.registro.exists(), self.diagnostica)

    def test_palette_di_sistema_crea_la_copia_del_profilo(self):
        self.scrivi_globali(PALETTE)
        self.avvia()
        self.verifica_profilo(PALETTE, PROFILO_SISTEMA)
        self.verifica_scrittura(PALETTE)
        self.assertEqual(self.profilo_sistema.read_text(encoding="utf-8"), PROFILO_SISTEMA)

    def test_schema_predefinito_senza_copia_non_scrive(self):
        self.scrivi_globali(PREDEFINITO)
        self.avvia()
        self.verifica_nessuna_copia()

    def test_globali_o_schema_mancanti_usano_il_predefinito(self):
        for contenuto in (None, "[General]\nName=Tumas\n\n[Colors:Window]\nBackgroundNormal=239,240,241\n"):
            with self.subTest(contenuto=contenuto):
                if contenuto is not None:
                    self.globali.write_text(contenuto, encoding="utf-8")
                self.avvia()
                self.verifica_nessuna_copia()

    def scrivi_kdedefaults(self, schema):
        cartella = self.config / "kdedefaults"
        cartella.mkdir()
        (cartella / "kdeglobals").write_text(f"[General]\nColorScheme={schema}\n", encoding="utf-8")
        return cartella

    def verifica_xdg_config_dirs(self, atteso):
        self.assertTrue(self.registro_letture.is_file(), self.diagnostica)
        letture = [json.loads(riga) for riga in self.registro_letture.read_text(encoding="utf-8").splitlines()]
        globali = [lettura["XDG_CONFIG_DIRS"] for lettura in letture if lettura["file"] == str(self.globali)]
        self.assertEqual(globali, [atteso], self.diagnostica)

    def test_schema_in_kdedefaults_con_xdg_config_dirs_assente_o_vuota(self):
        self.globali.write_text("[General]\nName=Tumas\n", encoding="utf-8")
        kdedefaults = self.scrivi_kdedefaults(PALETTE)
        for argomenti in ({}, {"xdg_config_dirs": ""}):
            with self.subTest(**argomenti):
                self.profilo.unlink(missing_ok=True)
                self.avvia(**argomenti)
                self.verifica_xdg_config_dirs(f"{kdedefaults}:/etc/xdg")
                self.verifica_profilo(PALETTE, PROFILO_SISTEMA)
                self.verifica_scrittura(PALETTE)

    def test_schema_nei_globali_utente_precede_kdedefaults(self):
        self.scrivi_globali(PALETTE)
        self.scrivi_kdedefaults(PREDEFINITO)
        self.avvia()
        self.verifica_profilo(PALETTE, PROFILO_SISTEMA)
        self.verifica_scrittura(PALETTE)

    def test_kdedefaults_in_testa_o_gia_presente_in_xdg_config_dirs(self):
        self.globali.write_text("[General]\nName=Tumas\n", encoding="utf-8")
        kdedefaults = self.scrivi_kdedefaults(PALETTE)
        altro = self.cartella / "altro"
        altro.mkdir()
        (altro / "kdeglobals").write_text(f"[General]\nColorScheme={PREDEFINITO}\n", encoding="utf-8")
        casi = (
            (f"{kdedefaults}:/etc/xdg", f"{kdedefaults}:/etc/xdg"),
            (f"/etc/xdg:{kdedefaults}:{altro}", f"/etc/xdg:{kdedefaults}:{altro}"),
            (str(altro), f"{kdedefaults}:{altro}"),
        )
        for valore, atteso in casi:
            with self.subTest(xdg_config_dirs=valore):
                self.profilo.unlink(missing_ok=True)
                self.avvia(xdg_config_dirs=valore)
                self.verifica_xdg_config_dirs(atteso)
                self.verifica_profilo(PALETTE, PROFILO_SISTEMA)
                self.verifica_scrittura(PALETTE)

    def test_kdedefaults_assente_usa_il_predefinito(self):
        self.globali.write_text("[General]\nName=Tumas\n", encoding="utf-8")
        esito = self.avvia(xdg_config_dirs=f"{self.config / 'kdedefaults'}:/etc/xdg")
        self.assertEqual(esito.stdout, f"Konsole: schema {PREDEFINITO} (profilo di sistema)\n")
        self.verifica_nessuna_copia()

    def test_profilo_utente_cambia_solo_lo_schema(self):
        self.crea_profilo_utente()
        self.scrivi_globali(PALETTE)
        self.avvia()
        self.verifica_profilo(PALETTE, PROFILO_UTENTE)
        self.verifica_scrittura(PALETTE)

    def test_schema_gia_impostato_non_scrive(self):
        contenuto = PROFILO_UTENTE.replace("ColorScheme=Breeze", f"ColorScheme={PALETTE}")
        self.crea_profilo_utente(contenuto)
        self.scrivi_globali(PALETTE)
        self.avvia()
        self.assertFalse(self.registro.exists(), self.diagnostica)
        self.assertEqual(self.profilo.read_text(encoding="utf-8"), contenuto)

    def test_schema_sconosciuto_usa_la_luminosita_dello_sfondo(self):
        profilo = PROFILO_UTENTE.replace("ColorScheme=Breeze", f"ColorScheme={PREDEFINITO}")
        casi = (
            ("35,38,41", "Breeze"), ("239,240,241", "BlackOnWhite"),
            ("128,128,128", "Breeze"), ("128,128,129", "BlackOnWhite"),
            (None, "Breeze"), ("abc", "Breeze"), ("1,2", "Breeze"),
        )
        for fondo, schema in casi:
            with self.subTest(fondo=fondo):
                self.scrivi_globali("BreezeDark", fondo)
                self.crea_profilo_utente(profilo)
                self.avvia()
                self.verifica_profilo(schema, PROFILO_UTENTE)
                self.verifica_scrittura(schema)

    def test_nomi_vietati_non_controllano_i_file_omonimi(self):
        for nome in ("../x", "a/b", "a b"):
            with self.subTest(nome=nome):
                self.crea_profilo_utente()
                percorsi = [cartella / f"{nome}.colorscheme" for cartella in (self.profilo.parent, self.sistema)]
                # I file esistono anche per il percorso che risale fuori da konsole.
                for percorso in percorsi:
                    percorso.parent.mkdir(parents=True, exist_ok=True)
                    percorso.touch()
                self.scrivi_globali(nome, "239,240,241")
                esito = self.avvia(traccia=True)
                self.verifica_profilo("BlackOnWhite", PROFILO_UTENTE)
                self.verifica_scrittura("BlackOnWhite")
                for percorso in percorsi:
                    self.assertNotIn(str(percorso), esito.stderr)
                    self.assertNotIn(str(percorso.resolve()), esito.stderr)

    def test_schema_presente_solo_nei_dati_utente(self):
        self.profilo.parent.mkdir()
        (self.profilo.parent / "Mio.colorscheme").touch()
        self.scrivi_globali("Mio", "239,240,241")
        self.avvia()
        self.verifica_profilo("Mio", PROFILO_SISTEMA)
        self.verifica_scrittura("Mio")

    def test_errore_di_scrittura_propagato(self):
        self.crea_profilo_utente()
        self.scrivi_globali(PALETTE)
        self.avvia(errore_scrittura=7)
        self.verifica_scrittura(PALETTE)
        self.assertEqual(self.profilo.read_text(encoding="utf-8"), PROFILO_UTENTE)

    def test_sfondo_con_componente_fuori_intervallo_usa_breeze(self):
        # Un componente oltre 255 non è un colore valido: si resta sullo scuro.
        for fondo in ("999,255,255", "256,255,255", "0255,255,255"):
            with self.subTest(fondo=fondo):
                self.profilo.unlink(missing_ok=True)
                self.scrivi_globali("BreezeDark", fondo)
                self.avvia()
                self.verifica_profilo("Breeze", PROFILO_SISTEMA)

    def test_sfondo_con_alfa_ignora_la_quarta_componente(self):
        # KDE scrive i colori anche come "R,G,B,A": conta solo R,G,B.
        self.scrivi_globali("BreezeDark", "239,240,241,0")
        self.avvia()
        self.verifica_profilo("BlackOnWhite", PROFILO_SISTEMA)

    def test_sfondo_con_zero_iniziale_usa_componenti_decimali(self):
        # 08 e 09 non sono numeri in base otto: vanno letti in base dieci.
        self.scrivi_globali("BreezeDark", "08,240,240")
        esito = self.avvia()
        self.assertEqual(esito.stderr, "", self.diagnostica)
        self.verifica_profilo("BlackOnWhite", PROFILO_SISTEMA)


class TestIntegrazioneTumasKonsoleColori(unittest.TestCase):
    def test_unita_path(self):
        unita = leggi_ini(UNITA / "tumas-konsole-colori.path")
        self.assertEqual(unita["Path"]["PathChanged"], "%h/.config/kdeglobals")
        self.assertEqual(unita["Path"]["Unit"], "tumas-konsole-colori.service")
        self.assertEqual(unita["Install"]["WantedBy"], "default.target")

    def test_unita_service(self):
        unita = leggi_ini(UNITA / "tumas-konsole-colori.service")
        self.assertEqual(unita["Unit"]["StartLimitIntervalSec"], "0")
        self.assertEqual(unita["Service"]["Type"], "oneshot")
        self.assertEqual(unita["Service"]["ExecStart"], "/usr/libexec/tumas-konsole-colori")
        self.assertEqual(unita["Install"]["WantedBy"], "default.target")

    def test_build_abilita_le_unita_e_rende_eseguibile_lo_script(self):
        testo = (RADICE / "build_files/build.sh").read_text(encoding="utf-8")
        comandi = {riga.strip() for riga in testo.splitlines()}
        self.assertIn("systemctl --global enable tumas-konsole-colori.service tumas-konsole-colori.path", comandi)
        self.assertIn("chmod 0755 /usr/libexec/tumas-konsole-colori", comandi)


if __name__ == "__main__":
    unittest.main()
