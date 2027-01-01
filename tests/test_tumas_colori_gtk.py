import configparser
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


RADICE = Path(__file__).resolve().parents[1]
SCRIPT = RADICE / "system_files/usr/libexec/tumas-colori-gtk"
UNITA = RADICE / "system_files/usr/lib/systemd/user/tumas-colori-gtk.service"
OVERRIDE = RADICE / "system_files/usr/share/glib-2.0/schemas/zz-tumas-gtk.gschema.override"
CHIAMATA = ["--user", "--timeout=10", "call", "org.kde.kded6", "/kded", "org.kde.kded6"]
ELENCO = CHIAMATA + ["loadedModules"]
RICARICA = [ELENCO, CHIAMATA + ["unloadModule", "s", "gtkconfig"],
            CHIAMATA + ["loadModule", "s", "gtkconfig"]]
CSS = ("gtk-3.0/colors.css", "gtk-4.0/colors.css")

BUSCTL_FINTO = """
import json
import os
import sys

argomenti = sys.argv[1:]
with open(os.environ["REGISTRO"], "a", encoding="utf-8") as registro:
    print(json.dumps(argomenti), file=registro)
metodo = argomenti[6]
if metodo == os.environ.get("METODO_ERRORE"):
    sys.exit(2)
if metodo == "loadedModules":
    print(os.environ["MODULI"])
else:
    print(os.environ.get("RISPOSTA_CARICAMENTO", "b true") if metodo == "loadModule" else "b true")
"""


class TestTumasColoriGtk(unittest.TestCase):
    def setUp(self):
        temporanea = tempfile.TemporaryDirectory(prefix="tumas-colori-gtk-")
        self.addCleanup(temporanea.cleanup)
        self.cartella = Path(temporanea.name)
        self.casa = self.cartella / "casa"
        self.config = self.cartella / "config utente"
        comandi = self.cartella / "bin"
        for cartella in (self.casa, self.config, comandi):
            cartella.mkdir()
        self.registro = self.cartella / "chiamate.jsonl"
        busctl = comandi / "busctl"
        busctl.write_text(f"#!{sys.executable} -I\n{BUSCTL_FINTO}", encoding="utf-8")
        busctl.chmod(0o700)
        self.ambiente = {
            "PATH": str(comandi),
            "HOME": str(self.casa),
            "XDG_CONFIG_HOME": str(self.config),
            "REGISTRO": str(self.registro),
            "MODULI": 'as 3 "appmenu" "gtkconfig" "networkmanagement"',
        }

    def crea_css(self, config, *nomi):
        for nome in nomi:
            file_css = config / nome
            file_css.parent.mkdir(parents=True, exist_ok=True)
            file_css.write_text("/* Colori esistenti */\n", encoding="utf-8")

    def esegui(self, chiamate_attese, errore=None, **ambiente):
        self.registro.unlink(missing_ok=True)
        esito = subprocess.run(
            ["/bin/bash", str(SCRIPT)], cwd=self.cartella,
            env={**self.ambiente, **ambiente}, capture_output=True, text=True, timeout=5,
        )
        registro = self.registro.read_text(encoding="utf-8") if self.registro.exists() else ""
        self.assertEqual([json.loads(riga) for riga in registro.splitlines()], chiamate_attese)
        self.assertEqual(esito.stdout, "")
        if errore is None:
            self.assertEqual((esito.returncode, esito.stderr), (0, ""))
        else:
            self.assertEqual(esito.returncode, 1)
            self.assertIn(errore, esito.stderr)

    def test_entrambi_i_css_presenti(self):
        self.crea_css(self.config, *CSS)
        self.esegui([])

    def test_ricarica_se_manca_almeno_un_css(self):
        for presenti in ((), CSS[:1], CSS[1:]):
            with self.subTest(presenti=presenti):
                self.crea_css(self.config, *presenti)
                self.esegui(RICARICA)
                self.assertEqual(
                    {file.relative_to(self.config).as_posix(): file.read_text(encoding="utf-8")
                     for file in self.config.rglob("*") if file.is_file()},
                    dict.fromkeys(presenti, "/* Colori esistenti */\n"),
                )
                for nome in presenti:
                    (self.config / nome).unlink()

    def test_senza_xdg_config_home_usa_home(self):
        del self.ambiente["XDG_CONFIG_HOME"]
        self.crea_css(self.casa / ".config", *CSS)
        self.esegui([])

    def test_non_carica_un_modulo_disabilitato(self):
        for moduli in ('as 1 "appmenu"', 'as 1 "gtkconfig2"'):
            with self.subTest(moduli=moduli):
                self.esegui([ELENCO], MODULI=moduli)

    def test_elenco_moduli_fallito(self):
        self.esegui([ELENCO], "impossibile leggere", METODO_ERRORE="loadedModules")

    def test_carica_anche_se_lo_scaricamento_fallisce(self):
        self.esegui(RICARICA, METODO_ERRORE="unloadModule")

    def test_caricamento_fallito(self):
        for ambiente in ({"METODO_ERRORE": "loadModule"}, {"RISPOSTA_CARICAMENTO": "b false"}):
            with self.subTest(ambiente=ambiente):
                self.esegui(RICARICA, "impossibile caricare", **ambiente)


class TestIntegrazioneTumasColoriGtk(unittest.TestCase):
    def leggi_ini(self, percorso):
        config = configparser.ConfigParser(interpolation=None)
        config.optionxform = str
        with percorso.open(encoding="utf-8") as file_ini:
            config.read_file(file_ini)
        return config

    def test_unita(self):
        unita = self.leggi_ini(UNITA)
        self.assertTrue(unita["Unit"]["Description"].strip())
        self.assertEqual(unita["Unit"]["After"].split(), ["plasma-kded6.service", "plasma-plasmashell.service"])
        self.assertEqual(dict(unita["Service"]), {
            "Type": "oneshot", "ExecStart": "/usr/libexec/tumas-colori-gtk", "TimeoutStartSec": "30s",
        })
        self.assertEqual(unita["Install"]["WantedBy"], "plasma-workspace.target")

    def test_override_solo_in_kde(self):
        override = self.leggi_ini(OVERRIDE)
        self.assertEqual(override.sections(), ["org.gnome.desktop.interface:KDE"])
        self.assertEqual(override["org.gnome.desktop.interface:KDE"]["gtk-theme"], "'Breeze'")

    def test_build(self):
        build = (RADICE / "build_files/build.sh").read_text(encoding="utf-8")
        servizi, resto = build.split("\n### 9. Servizi", 1)[1].split("\n### 10.", 1)
        righe = servizi.splitlines()
        abilitazione = righe.index("systemctl --global enable tumas-colori-gtk.service")
        self.assertEqual(righe[abilitazione - 1:abilitazione + 2], [
            "chmod 0755 /usr/libexec/tumas-colori-gtk",
            "systemctl --global enable tumas-colori-gtk.service",
            "glib-compile-schemas --strict /usr/share/glib-2.0/schemas",
        ])
        controlli = resto.split("\n### 11.", 1)[0].replace("\\\n", "")
        self.assertRegex(
            controlli,
            r"XDG_CURRENT_DESKTOP=KDE GSETTINGS_BACKEND=memory\s+"
            r"gsettings get org\.gnome\.desktop\.interface gtk-theme",
        )


if __name__ == "__main__":
    unittest.main()
