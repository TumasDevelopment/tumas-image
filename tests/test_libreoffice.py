import os
import re
import shlex
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


RADICE = Path(__file__).resolve().parents[1]
PACCHETTI = ("libreoffice", "libreoffice-kf6", "libreoffice-langpack-it", "libreoffice-help-it")
COMPONENTI = (
    "libreoffice-writer", "libreoffice-calc", "libreoffice-impress",
    "libreoffice-draw", "libreoffice-math", "libreoffice-base", *PACCHETTI[1:],
)
INSTALLAZIONE = (
    "dnf5 -y install --setopt=install_weak_deps=False \\\n"
    "    " + " ".join(PACCHETTI) + "\n"
)
FIREBIRD = (
    "install -d /usr/share/factory/var/lib\n"
    "mv -T /var/lib/firebird /usr/share/factory/var/lib/firebird\n"
    "rm -r /var/log/firebird\n"
)
PDF_OKULAR = "application/pdf=org.kde.okular.desktop;\n"
PDF_FIREFOX = "application/pdf=org.mozilla.firefox.desktop;\n"
PDF_DRAW = "application/pdf=libreoffice-draw.desktop;\n"
PREDEFINITI = "[Default Applications]\n"
RPM_FINTO = """rpm() {
    [[ $1 == -q ]] || return 2
    shift
    for nome in "$@"; do
        case " $PACCHETTI " in
            *" $nome "*) ;;
            *) return 1 ;;
        esac
    done
}
"""


class TestLibreOffice(unittest.TestCase):
    def setUp(self):
        self.build = (RADICE / "build_files/build.sh").read_text(encoding="utf-8")

    def sezione(self, inizio, fine):
        return self.build.split(inizio, 1)[1].split(fine, 1)[0]

    def controlli(self):
        sezione = self.sezione("\n### 10. Controlli", "\n### 11. Pulizia")
        dopo_scanner = sezione.split("org.kde.skanpage.desktop; do\n", 1)[1]
        return dopo_scanner.split("\ndone\n", 1)[1].split("\n# Verifica le app per immagini", 1)[0]

    def blocco_rpm(self):
        blocco = re.search(
            r"^if ! rpm -q libreoffice-writer [^\n]+; then\n.*?^fi$",
            self.controlli(), re.MULTILINE | re.DOTALL,
        )
        self.assertIsNotNone(blocco, "Controllo dei pacchetti LibreOffice mancante")
        return blocco[0]

    def esegui_bash(self, blocco, **variabili):
        return subprocess.run(
            ["bash", "-euo", "pipefail", "-c", blocco],
            env={**os.environ, **variabili}, capture_output=True, text=True, timeout=30,
        )

    def richiedi_comandi(self, *comandi):
        for comando in comandi:
            if shutil.which(comando) is None:
                self.skipTest(f"{comando} non è disponibile nel PATH")

    def test_pacchetti_in_una_sola_transazione(self):
        sezione = self.sezione("\n### 1. Pacchetti\n", "\n### 2. ")
        self.assertIn(INSTALLAZIONE, sezione)
        transazioni = [
            shlex.split(riga, comments=True)
            for riga in self.build.replace("\\\n", " ").splitlines()
            if riga.lstrip().startswith("dnf5 ")
        ]
        installazioni = [riga for riga in transazioni if set(PACCHETTI).intersection(riga)]
        self.assertEqual(installazioni, [
            ["dnf5", "-y", "install", "--setopt=install_weak_deps=False", *PACCHETTI],
        ])

    def test_firebird_e_tmpfiles(self):
        sezione = self.sezione(
            "chmod 0755 /usr/lib/winboat/chrome-sandbox\n", "# Scanner e controllo ortografico.",
        )
        self.assertIn(INSTALLAZIONE, sezione)
        self.assertIn(FIREBIRD, sezione)
        self.assertLess(sezione.index(INSTALLAZIONE), sezione.index(FIREBIRD))

        conf = (RADICE / "system_files/usr/lib/tmpfiles.d/tumas-firebird.conf").read_text(
            encoding="utf-8",
        )
        righe = conf.splitlines()
        self.assertTrue(any(riga.startswith("# ") for riga in righe))
        self.assertTrue(conf.endswith("\n"))
        self.assertEqual([riga for riga in righe if riga and not riga.startswith("#")], [
            "C /var/lib/firebird - - - -",
            "Z /var/lib/firebird/* - firebird firebird -",
            "d /var/log/firebird 0750 firebird firebird - -",
        ])

    def test_permessi_cartelle_log_tmpfiles(self):
        trovata = False
        cartella = RADICE / "system_files/usr/lib/tmpfiles.d"
        for conf in sorted(cartella.glob("*.conf")):
            for numero, riga in enumerate(conf.read_text(encoding="utf-8").splitlines(), 1):
                if not riga.strip() or riga.lstrip().startswith("#"):
                    continue
                tipo, percorso, *campi = shlex.split(riga)
                if not tipo.startswith(("d", "D")) or not percorso.startswith("/var/log/"):
                    continue
                trovata = True
                modo = campi[0].lstrip("~:") if campi else "-"
                permessi = 0o755 if modo == "-" else int(modo, 8)
                self.assertEqual(
                    permessi & 0o022, 0,
                    f"{conf.name}:{numero}: {percorso} è scrivibile dal gruppo o dagli altri",
                )
        self.assertTrue(trovata, "Nessuna cartella sotto /var/log/ nei file tmpfiles.d")

    def test_associazione_pdf(self):
        self.richiedi_comandi("bash", "awk")
        blocco = self.sezione('rm "$mimeapps_aggiornato"\n', "\n### 3. ")
        prima = "# Preferenze\n" + PREDEFINITI + "application/x-msi=tumas-compat.desktop;\n"
        testo = "text/plain=org.kde.kate.desktop;\n"
        dopo = "[Added Associations]\n" + PDF_DRAW + "\n[Removed Associations]\n" + PDF_FIREFOX
        casi = (
            ("assente", prima + testo + dopo, prima + testo + PDF_OKULAR + dopo),
            ("Draw", prima + PDF_DRAW + testo + dopo, prima + PDF_OKULAR + testo + dopo),
            ("Firefox", prima + PDF_FIREFOX + dopo, prima + PDF_OKULAR + dopo),
            ("Okular", prima + PDF_OKULAR + dopo, prima + PDF_OKULAR + dopo),
            ("doppia", prima + PDF_DRAW + testo + PDF_FIREFOX + dopo,
             prima + PDF_OKULAR + testo + dopo),
            ("senza sezione", dopo, dopo + PREDEFINITI + PDF_OKULAR),
            ("vuoto", "", PREDEFINITI + PDF_OKULAR),
        )
        with tempfile.TemporaryDirectory() as cartella:
            originale = Path(cartella) / "preferenze.list"
            mimeapps = Path(cartella) / "mimeapps.list"
            mimeapps.symlink_to(originale)
            for caso, sorgente, atteso in casi:
                with self.subTest(caso=caso):
                    originale.write_text(sorgente, encoding="utf-8")
                    esito = self.esegui_bash(blocco, MIMEAPPS=str(mimeapps))
                    self.assertEqual(esito.returncode, 0, esito.stderr)
                    self.assertTrue(mimeapps.is_symlink())
                    self.assertEqual(originale.read_text(encoding="utf-8"), atteso)

    def test_controlli_libreoffice_e_firebird(self):
        self.assertEqual(
            self.blocco_rpm().splitlines()[0], f"if ! rpm -q {' '.join(COMPONENTI)}; then",
        )
        controlli = self.controlli().replace("\\\n", " ")
        percorsi_per_controllo = {
            condizione: percorsi.split()
            for percorsi, condizione in re.findall(
                r"^for percorso in (.+); do\n    if \[\[ (.+) \]\]; then$",
                controlli, re.MULTILINE,
            )
        }
        file_desktop = [
            f"/usr/share/applications/libreoffice-{nome}.desktop"
            for nome in ("base", "calc", "draw", "impress", "math", "startcenter", "writer")
        ]
        self.assertCountEqual(percorsi_per_controllo['! -f "$percorso"'], [
            *file_desktop, "/usr/lib64/libreoffice/program/libvclplug_kf6lo.so",
        ])
        self.assertCountEqual(percorsi_per_controllo['! -d "$percorso"'], [
            "/usr/lib64/libreoffice/help/it", "/usr/lib64/libreoffice/program/resource/it",
            "/usr/share/factory/var/lib/firebird",
        ])
        self.assertCountEqual(percorsi_per_controllo['-e "$percorso" || -L "$percorso"'], [
            "/var/lib/firebird", "/var/log/firebird",
        ])
        self.assertIn("if [[ $(systemctl is-enabled firebird.service) == enabled ]]; then", controlli)

    def test_controllo_associazione_pdf(self):
        self.richiedi_comandi("bash", "awk")
        _, inizio, resto = self.controlli().partition("\nif ! awk '\n")
        self.assertTrue(inizio, "Controllo dell'associazione PDF mancante")
        blocco = inizio + resto
        altre_associazioni = "[Added Associations]\n" + PDF_OKULAR
        casi = (
            ("corretta", PREDEFINITI + PDF_OKULAR + altre_associazioni, 0),
            ("assente", PREDEFINITI + altre_associazioni, 1),
            ("Draw", PREDEFINITI + PDF_DRAW, 1),
            ("Firefox", PREDEFINITI + PDF_FIREFOX, 1),
            ("due app", PREDEFINITI + PDF_OKULAR + PDF_DRAW, 1),
            ("Okular doppio", PREDEFINITI + PDF_OKULAR * 2, 1),
        )
        with tempfile.TemporaryDirectory() as cartella:
            mimeapps = Path(cartella) / "mimeapps.list"
            for caso, sorgente, codice in casi:
                with self.subTest(caso=caso):
                    mimeapps.write_text(sorgente, encoding="utf-8")
                    esito = self.esegui_bash(blocco, MIMEAPPS=str(mimeapps))
                    self.assertEqual(esito.returncode, codice, esito.stderr)
                    if codice:
                        self.assertTrue(esito.stderr.startswith("ERRORE:"), esito.stderr)

    def test_controllo_pacchetti_con_rpm_finto(self):
        self.richiedi_comandi("bash")
        blocco = RPM_FINTO + self.blocco_rpm()
        esito = self.esegui_bash(blocco, PACCHETTI=" ".join(COMPONENTI))
        self.assertEqual(esito.returncode, 0, esito.stderr)
        for mancante in COMPONENTI:
            with self.subTest(mancante=mancante):
                presenti = [nome for nome in COMPONENTI if nome != mancante]
                esito = self.esegui_bash(blocco, PACCHETTI=" ".join(presenti))
                self.assertEqual(esito.returncode, 1, esito.stderr)
                self.assertTrue(esito.stderr.startswith("ERRORE:"), esito.stderr)
