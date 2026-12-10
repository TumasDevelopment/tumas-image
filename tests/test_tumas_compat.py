import configparser
import re
import shlex
import shutil
import subprocess
import unittest
from pathlib import Path


RADICE = Path(__file__).resolve().parents[1]
DESKTOP = Path("/usr/share/applications/tumas-compat.desktop")
TIPI_MIME = (
    "application/x-ms-dos-executable",
    "application/x-msdownload",
    "application/x-msi",
)
PACCHETTI = {
    "wine-core", "wine-common", "wine-mono", "mingw32-wine-gecko",
    "mingw64-wine-gecko", "google-carlito-fonts", "google-crosextra-caladea-fonts",
}


class TestTumasCompat(unittest.TestCase):
    def setUp(self):
        self.build = (RADICE / "build_files/build.sh").read_text(encoding="utf-8")

    def test_file_desktop(self):
        percorso = RADICE / "system_files" / DESKTOP.relative_to("/")
        desktop = configparser.ConfigParser(interpolation=None)
        desktop.optionxform = str
        desktop.read_string(percorso.read_text(encoding="utf-8"))
        self.assertIn("Desktop Entry", desktop.sections())
        voce = desktop["Desktop Entry"]
        for chiave, valore in (
            ("Type", "Application"),
            ("Name", "Esegui programma Windows"),
            ("Exec", "tumas compat run %f"),
            ("NoDisplay", "true"),
        ):
            with self.subTest(chiave=chiave):
                self.assertEqual(voce.get(chiave), valore)
        self.assertCountEqual(voce["MimeType"].removesuffix(";").split(";"), TIPI_MIME)

    def test_pacchetti_installati(self):
        righe = self.build.replace("\\\n", " ").splitlines()
        pacchetti_installati = set()
        for riga in righe:
            if not riga.lstrip().startswith("dnf5 "):
                continue
            argomenti = shlex.split(riga, comments=True)
            if "install" in argomenti:
                pacchetti_installati.update(argomenti[argomenti.index("install") + 1:])
        self.assertFalse(PACCHETTI - pacchetti_installati)
        self.assertFalse({"wine", "wine-desktop"} & pacchetti_installati)

        verifica_rpm = re.search(r"(?m)^rpm -q wine-core .+$", "\n".join(righe))
        self.assertIsNotNone(verifica_rpm, "Verifica dei pacchetti Wine mancante")
        self.assertCountEqual(shlex.split(verifica_rpm.group())[2:], PACCHETTI)

    def test_controlli_della_build(self):
        righe = [riga.strip() for riga in self.build.splitlines()]
        for comando in (
            r"wine --version | grep '^wine-11\.' > /dev/null",
            "test -d /usr/lib64/wine-wow64/wine/i386-windows",
            r"pacchetti_installati=$(rpm -qa --qf '%{NAME}.%{ARCH}\n')",
            "famiglie_font=$(fc-list : family)",
            'grep -qw Carlito <<< "$famiglie_font"',
            'grep -qw Caladea <<< "$famiglie_font"',
            f"desktop-file-validate {DESKTOP}",
        ):
            with self.subTest(comando=comando):
                self.assertIn(comando, righe)
        self.assertRegex(
            self.build, r'''(?m)^if grep -q '\\\.i686\$' <<< "\$pacchetti_installati";[^\n]*exit 1;''',
        )

    def test_associazioni_predefinite_generate(self):
        self.assertRegex(self.build, r"(?m)^MIMEAPPS=/usr/share/applications/mimeapps\.list$")
        tipi = re.search(r"(?m)^TIPI_MIME_WINDOWS=\(([^\n]+)\)$", self.build)
        self.assertIsNotNone(tipi, "Elenco dei tipi MIME mancante")
        tipi_mime = shlex.split(tipi[1])
        self.assertCountEqual(tipi_mime, TIPI_MIME)

        scrittura = re.search(
            r'''(?ms)^awk -F '([^']+)' -v tipi="\$\{TIPI_MIME_WINDOWS\[\*\]\}" '(.*?)'''
            r'''^' "\$sorgente_mimeapps" > "\$mimeapps_aggiornato"$''',
            self.build,
        )
        self.assertIsNotNone(scrittura, "Programma AWK delle associazioni mancante")
        self.assertIn('cat "$mimeapps_aggiornato" > "$MIMEAPPS"', self.build.splitlines())

        awk = shutil.which("awk")
        if awk is None:
            self.skipTest("awk non è disponibile nel PATH")

        associazioni = {tipo: "tumas-compat.desktop;" for tipo in TIPI_MIME}
        for sorgente in ("", "[Default Applications]\napplication/x-msi=wine.desktop;\n"):
            with self.subTest(sorgente=sorgente):
                risultato = subprocess.run(
                    [awk, "-F", scrittura[1], "-v", "tipi=" + " ".join(tipi_mime), scrittura[2]],
                    input=sorgente, text=True, capture_output=True, check=True, timeout=30,
                )
                mimeapps = configparser.ConfigParser(interpolation=None)
                mimeapps.read_string(risultato.stdout)
                self.assertEqual(dict(mimeapps["Default Applications"]), associazioni)
