import json
import os
from pathlib import Path
import re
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
    "tumas-contrasto": ("org.tumas.tumasaltocontrastochiaro.desktop", "org.tumas.tumasaltocontrastoscuro.desktop"),
}
CARTELLE_SFONDI = {
    "tumas-it": "TumasIT",
    "solarized": "Solarized",
    "tumas-net": "TumasDevelopment",
    "tumas-org": "TumasFoundation",
    "tumas-contrasto": "TumasAltoContrasto",
}
ID_PLYMOUTH = {
    "tumas-it": ("tumas-it-chiaro", "tumas-it"),
    "solarized": ("solarized-chiaro", "solarized"),
    "tumas-net": ("tumas-net-chiaro", "tumas-net"),
    "tumas-org": ("tumas-org", "tumas-org-scuro"),
}
ELIMINAZIONI_PLYMOUTH = (
    "tumas-it", "tumas-it-chiaro", "solarized", "solarized-chiaro",
    "tumas-net", "tumas-net-chiaro", "tumas-org", "tumas-org-scuro",
)
PALETTE_AVVIO = "tumas-it, solarized, tumas-net, tumas-org"
SINTASSI = "tumas-palette [list | PALETTE {light,dark,auto} | boot PALETTE {light,dark}]"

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

if nome == "rpm-ostree":
    print("Staging deployment... done", file=sys.stderr)
    print('Changes queued for next boot. Run "systemctl reboot" to start a reboot')
    sys.exit(int(os.environ["PROVA_ESITO_RPM_OSTREE"]))

chiave = "AutomaticLookAndFeel"
applica_tema = nome == "plasma-apply-lookandfeel"
scrive_chiave = nome == "kwriteconfig6" and sys.argv[-2] == chiave
if applica_tema or scrive_chiave:
    configurazione = Path(os.environ["XDG_CONFIG_HOME"]) / "kdeglobals.json"
    valori = {}
    if configurazione.exists():
        valori = json.loads(configurazione.read_text(encoding="utf-8"))
    if applica_tema:
        valori.pop(chiave, None)
    else:
        valori[chiave] = sys.argv[-1]
    configurazione.write_text(json.dumps(valori), encoding="utf-8")
"""


def scrittura(chiave, valore):
    return ["kwriteconfig6", "--file", "kdeglobals", "--group", "KDE", "--key", chiave, valore]


def uri_sfondo(nome, variante):
    immagini = {"light": "accesso", "dark": "accesso_dark"}[variante]
    return f"file:///usr/share/wallpapers/{CARTELLE_SFONDI[nome]}/contents/{immagini}/3840x2160.png"


def scritture_blocco_schermo(nome, variante):
    return [
        [
            "kwriteconfig6", "--file", "kscreenlockerrc", "--group", "Greeter",
            "--group", "Wallpaper", "--group", "org.kde.image", "--group", "General",
            "--key", chiave, uri_sfondo(nome, variante),
        ]
        for chiave in ("Image", "PreviewImage")
    ]


class TestTumasPaletteComando(unittest.TestCase):
    def setUp(self):
        temporanea = tempfile.TemporaryDirectory(prefix="tumas-palette-")
        self.addCleanup(temporanea.cleanup)
        self.cartella = Path(temporanea.name)
        self.bin = self.cartella / "bin"
        self.casa = self.cartella / "casa"
        self.config = self.cartella / "config"
        self.plasmalogin = self.cartella / "plasmalogin.conf.d"
        self.registro = self.cartella / "chiamate.jsonl"
        for cartella in (self.bin, self.casa, self.config, self.plasmalogin):
            cartella.mkdir()

        self.bash = shutil.which("bash")
        self.assertIsNotNone(self.bash, "Bash assente dal PATH")
        self.assertTrue(
            sys.executable and not any(carattere.isspace() for carattere in sys.executable),
            f"Il percorso dell'interprete Python deve essere senza spazi: {sys.executable!r}",
        )
        for nome in ("plasma-apply-lookandfeel", "kwriteconfig6", "date", "rpm-ostree"):
            comando = self.bin / nome
            comando.write_text(f"#!{sys.executable} -I\n{COMANDO_FINTO}", encoding="utf-8")
            comando.chmod(0o700)

    def avvia(self, *argomenti, ora="12", esito_date=0, esito_rpm_ostree=0, euid=None, lingua=None):
        self.registro.unlink(missing_ok=True)
        path = os.environ.get("PATH", "/usr/bin:/bin")
        ambiente = {
            "PATH": f"{self.bin}{os.pathsep}{path}",
            "HOME": str(self.casa),
            "XDG_CONFIG_HOME": str(self.config),
            "PROVA_REGISTRO": str(self.registro),
            "PROVA_ORA": ora,
            "PROVA_ESITO_DATE": str(esito_date),
            "PROVA_ESITO_RPM_OSTREE": str(esito_rpm_ostree),
            "TUMAS_PALETTE_CONF_PLASMALOGIN": str(self.plasmalogin),
        }
        ambiente.update({"LANG": "it_IT.UTF-8"} if lingua is None else lingua)
        if euid is not None:
            ambiente["TUMAS_PALETTE_EUID_PROVA"] = str(euid)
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
        for argomenti in ((), ("list",)):
            with self.subTest(argomenti=argomenti):
                esito = self.avvia(*argomenti)
                self.assertEqual(esito.returncode, 0, esito.stderr)
                self.assertEqual(
                    esito.stdout.splitlines(),
                    [f"{nome}: chiara e scura" for nome in PALETTE]
                    + [f"Per avvio e accesso: sudo tumas-palette boot PALETTE {{light,dark}} ({PALETTE_AVVIO})"],
                )
                self.verifica_chiamate()

    def test_precedenza_della_lingua(self):
        casi = (
            ({}, False),
            ({"LANG": "it_IT.UTF-8"}, True),
            ({"LANG": "fr_FR.UTF-8"}, False),
            ({"LANG": "C"}, False),
            ({"LC_ALL": "C", "LANG": "it_IT.UTF-8"}, True),
            ({"LC_MESSAGES": "it_IT.UTF-8"}, True),
            ({"LC_MESSAGES": "eN", "LANG": "it_IT.UTF-8"}, False),
            ({"LC_ALL": "en_US.UTF-8", "LC_MESSAGES": "it_IT.UTF-8"}, False),
            ({"TUMAS_LINGUA": "en_US.UTF-8", "LANG": "it_IT.UTF-8"}, False),
            ({"TUMAS_LINGUA": "en_US.UTF-8", "LC_ALL": "it_IT.UTF-8"}, False),
            ({"TUMAS_LINGUA": "fr_FR.UTF-8", "LC_ALL": "it_IT.UTF-8"}, True),
            ({"TUMAS_LINGUA": "IT"}, True),
        )
        for lingua, italiano in casi:
            with self.subTest(lingua=lingua):
                esito = self.avvia("list", lingua=lingua)
                self.assertEqual(esito.returncode, 0, esito.stderr)
                descrizione = "chiara e scura" if italiano else "light and dark"
                avvio = "Per avvio e accesso" if italiano else "For boot and login"
                self.assertEqual(
                    esito.stdout.splitlines(),
                    [f"{nome}: {descrizione}" for nome in PALETTE]
                    + [f"{avvio}: sudo tumas-palette boot PALETTE {{light,dark}} ({PALETTE_AVVIO})"],
                )
                self.verifica_chiamate()

    def test_errori_localizzati(self):
        casi = (
            (("tumas-it",), "", ""),
            (("%s", "light"), "Palette sconosciuta: %s\n", "Unknown palette: %s\n"),
            (("tumas-it", "%s"), "Variante sconosciuta: %s\n", "Unknown variant: %s\n"),
            (("boot", "tumas-it", "auto"),
             "Variante sconosciuta per avvio: auto\n", "Unknown variant for boot: auto\n"),
        )
        for argomenti, italiano, inglese in casi:
            for lingua, errore, uso, avvio in (
                ({"LANG": "it_IT.UTF-8"}, italiano, "Uso", "Per avvio e accesso"),
                ({}, inglese, "Usage", "For boot and login"),
            ):
                with self.subTest(argomenti=argomenti, lingua=lingua):
                    esito = self.avvia(*argomenti, lingua=lingua, euid=0)
                    self.assertEqual(esito.returncode, 1, esito.stderr)
                    self.assertEqual(esito.stderr, f"{errore}{uso}: {SINTASSI}\n{avvio}: {PALETTE_AVVIO}\n")
                    self.assertEqual(esito.stdout, "")
                    self.verifica_chiamate()
                    self.assertEqual(list(self.plasmalogin.iterdir()), [])

    def test_avvio_rifiuta_la_palette_riservata_al_desktop(self):
        casi = (
            ({"LANG": "it_IT.UTF-8"}, "Palette riservata al desktop", "Uso", "Per avvio e accesso"),
            ({"LANG": "en_US.UTF-8"}, "Desktop-only palette", "Usage", "For boot and login"),
        )
        prima = set(self.cartella.rglob("*"))
        for lingua, messaggio, uso, avvio in casi:
            for variante in (("light",), ("dark",), ("sbagliata",), ("auto",), ()):
                with self.subTest(lingua=lingua, variante=variante):
                    esito = self.avvia("boot", "tumas-contrasto", *variante, euid=1000, lingua=lingua)
                    atteso = (f"{messaggio}: tumas-contrasto.\n" if variante else
                              f"{uso}: {SINTASSI}\n{avvio}: {PALETTE_AVVIO}\n")
                    self.assertEqual(esito.returncode, 1, esito.stderr)
                    self.assertEqual(esito.stderr, atteso)
                    self.assertEqual(esito.stdout, "")
                    self.verifica_chiamate()
                    self.assertEqual(set(self.cartella.rglob("*")), prima)

    def test_errore_di_permessi_localizzato(self):
        casi = (
            ({"LANG": "it_IT.UTF-8"}, "Per modificare avvio e accesso, rilancia il comando con sudo."),
            ({}, "To change boot and login, run the command again with sudo."),
        )
        for lingua, messaggio in casi:
            with self.subTest(lingua=lingua):
                esito = self.avvia("boot", "tumas-it", "light", euid=1000, lingua=lingua)
                self.assertEqual(esito.returncode, 1, esito.stderr)
                self.assertEqual(esito.stderr, messaggio + "\n")
                self.assertEqual(esito.stdout, "")
                self.verifica_chiamate()
                self.assertEqual(list(self.plasmalogin.iterdir()), [])

    def test_successo_di_avvio_localizzato(self):
        casi = (
            ({"LANG": "it_IT.UTF-8"}, "Le modifiche ad avvio e accesso saranno attive dal prossimo riavvio."),
            ({}, "Boot and login changes will take effect after the next restart."),
        )
        for lingua, messaggio in casi:
            with self.subTest(lingua=lingua):
                esito = self.avvia("boot", "tumas-it", "light", euid=0, lingua=lingua)
                self.assertEqual(esito.returncode, 0, esito.stderr)
                self.assertEqual(esito.stdout, messaggio + "\n")
                self.assertEqual(esito.stderr, "")

    def test_errore_di_rpm_ostree_in_avvio(self):
        esito = self.avvia("boot", "tumas-it", "dark", euid=0, esito_rpm_ostree=77)
        self.assertEqual(esito.returncode, 77, esito.stderr)
        self.assertEqual(esito.stdout, "")
        self.assertEqual(
            esito.stderr,
            "Staging deployment... done\n"
            'Changes queued for next boot. Run "systemctl reboot" to start a reboot\n',
        )
        self.verifica_chiamate([
            "rpm-ostree", "kargs",
            *(f"--delete-if-present=plymouth.splash={id_vecchio}"
              for id_vecchio in ELIMINAZIONI_PLYMOUTH),
            "--append=plymouth.splash=tumas-it",
        ])

    def test_varianti_manuali(self):
        for nome, (chiara, scura) in PALETTE.items():
            for variante, tema in (("light", chiara), ("dark", scura)):
                with self.subTest(palette=nome, variante=variante):
                    esito = self.avvia(nome, variante)
                    self.assertEqual(esito.returncode, 0, esito.stderr)
                    self.verifica_chiamate(
                        ["plasma-apply-lookandfeel", "-a", tema],
                        scrittura("AutomaticLookAndFeel", "false"),
                        *scritture_blocco_schermo(nome, variante),
                    )

    def verifica_auto(self, nome, ora, esito_date, di_giorno):
        chiara, scura = PALETTE[nome]
        esito = self.avvia(nome, "auto", ora=ora, esito_date=esito_date)
        self.assertEqual(esito.returncode, 0, esito.stderr)
        self.verifica_chiamate(
            scrittura("DefaultLightLookAndFeel", chiara),
            scrittura("DefaultDarkLookAndFeel", scura),
            ["date", "+%H"],
            ["plasma-apply-lookandfeel", "-a", chiara if di_giorno else scura],
            *scritture_blocco_schermo(nome, "light" if di_giorno else "dark"),
            ["kwriteconfig6", "--notify", "--file", "kdeglobals", "--group", "KDE",
             "--key", "AutomaticLookAndFeel", "true"],
        )

    def test_cambio_automatico_dopo_applicazione_del_tema(self):
        configurazione = self.config / "kdeglobals.json"
        chiave = "AutomaticLookAndFeel"
        for variante, atteso in (("auto", "true"), ("light", "false"), ("dark", "false")):
            with self.subTest(variante=variante):
                configurazione.write_text(json.dumps({chiave: "true"}), encoding="utf-8")
                esito = self.avvia("solarized", variante)
                self.assertEqual(esito.returncode, 0, esito.stderr)
                valori = json.loads(configurazione.read_text(encoding="utf-8"))
                self.assertEqual(valori.get(chiave), atteso)

    def test_auto_configura_ogni_palette(self):
        for nome in PALETTE:
            for ora, di_giorno in (("12", True), ("22", False)):
                with self.subTest(palette=nome, ora=ora):
                    self.verifica_auto(nome, ora, 0, di_giorno)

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
            (("tumas-it", "light", "extra"), "Uso"),
        )
        for argomenti, messaggio in casi:
            with self.subTest(argomenti=argomenti):
                esito = self.avvia(*argomenti)
                self.assertNotEqual(esito.returncode, 0)
                self.assertIn(messaggio, esito.stderr)
                self.verifica_chiamate()

    def test_argomenti_italiani_rifiutati(self):
        casi = (
            (("elenco",), "Uso:"),
            (("avvio",), "Uso:"),
            (("avvio", "tumas-it", "light"), "Uso:"),
            (("tumas-it", "chiaro"), "Variante sconosciuta: chiaro"),
            (("tumas-it", "scuro"), "Variante sconosciuta: scuro"),
            (("boot", "tumas-it", "chiaro"), "Variante sconosciuta: chiaro"),
            (("boot", "tumas-it", "scuro"), "Variante sconosciuta: scuro"),
        )
        for argomenti, messaggio in casi:
            with self.subTest(argomenti=argomenti):
                esito = self.avvia(*argomenti, euid=0)
                self.assertEqual(esito.returncode, 1, esito.stderr)
                self.assertTrue(esito.stderr.startswith(messaggio), esito.stderr)
                self.assertEqual(esito.stdout, "")
                self.verifica_chiamate()
                self.assertEqual(list(self.plasmalogin.iterdir()), [])

    def test_avvio_senza_root(self):
        esito = self.avvia("boot", "tumas-it", "light", euid=1000)
        self.assertNotEqual(esito.returncode, 0)
        self.assertIn("sudo", esito.stderr)
        self.verifica_chiamate()
        self.assertEqual(list(self.plasmalogin.iterdir()), [])

    def test_avvio_come_root(self):
        configurazione = self.plasmalogin / "50-tumas-palette.conf"
        for nome, (chiaro, scuro) in ID_PLYMOUTH.items():
            for variante, plymouth_id in (("light", chiaro), ("dark", scuro)):
                with self.subTest(palette=nome, variante=variante):
                    esito = self.avvia("boot", nome, variante, euid=0)
                    self.assertEqual(esito.returncode, 0, esito.stderr)
                    self.assertIn("avvio e accesso", esito.stdout)
                    self.assertIn("prossimo riavvio", esito.stdout)
                    sfondo = uri_sfondo(nome, variante)
                    self.assertEqual(
                        configurazione.read_bytes(),
                        (
                            "[Greeter]\nWallpaperPlugin=org.kde.image\n\n"
                            "[Greeter][Wallpaper][org.kde.image][General]\n"
                            f"Image={sfondo}\nPreviewImage={sfondo}\n"
                        ).encode("utf-8"),
                    )
                    self.assertEqual(configurazione.stat().st_mode & 0o777, 0o644)
                    self.assertEqual(list(self.plasmalogin.iterdir()), [configurazione])
                    self.verifica_chiamate([
                        "rpm-ostree", "kargs",
                        *(f"--delete-if-present=plymouth.splash={id_vecchio}"
                          for id_vecchio in ELIMINAZIONI_PLYMOUTH),
                        f"--append=plymouth.splash={plymouth_id}",
                    ])

    def test_argomenti_non_validi_di_avvio(self):
        casi = (
            (("boot",), "Uso"),
            (("boot", "light"), "Uso"),
            (("boot", "tumas-it"), "Uso"),
            (("boot", "tumas-it", "auto"), "Variante sconosciuta"),
            (("boot", "sconosciuta", "light"), "Palette sconosciuta"),
        )
        for argomenti, messaggio in casi:
            with self.subTest(argomenti=argomenti):
                esito = self.avvia(*argomenti, euid=1000)
                self.assertNotEqual(esito.returncode, 0)
                self.assertIn(messaggio, esito.stderr)
                self.assertIn("boot PALETTE {light,dark}", esito.stderr)
                self.verifica_chiamate()
                self.assertEqual(list(self.plasmalogin.iterdir()), [])

    def test_avvio_id_plymouth_e_controllo_euid(self):
        sorgente = SCRIPT.read_text(encoding="utf-8")
        build = (RADICE / "build_files/build.sh").read_text(encoding="utf-8")
        temi = re.search(r"^TEMI_GLOBALI=\(\n(.*?)^\)", build, re.MULTILINE | re.DOTALL)
        self.assertIsNotNone(temi)
        id_validi = {"tumas-it", *re.findall(r'^\s*"([^|]+)\|', temi[1], re.MULTILINE)}

        assegnazioni = set(re.findall(r'^\s*plymouth_id=[\'\"]?([^\s\'\"]+)', sorgente, re.MULTILINE))
        kernel = set(re.findall(r'--(?:delete-if-present|append)=plymouth\.splash=([^\s\'\"]+)', sorgente))
        self.assertTrue(assegnazioni)
        self.assertIn("$plymouth_id", kernel)
        kernel.remove("$plymouth_id")
        self.assertTrue(kernel)
        self.assertLessEqual(assegnazioni | kernel, id_validi)
        self.assertRegex(
            sorgente,
            r"(?m)^\s*if \[\[ \$\{TUMAS_PALETTE_EUID_PROVA-\$EUID\} != 0 \]\]; then$",
        )
