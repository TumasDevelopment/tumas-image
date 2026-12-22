import os
import re
import shlex
import shutil
import subprocess
import unittest
from pathlib import Path


RADICE = Path(__file__).resolve().parents[1]
PACCHETTI = ("haruna", "vlc", "gwenview", "okular")
TIPI_AUDIO = (
    "audio/aac",
    "audio/ac3",
    "audio/flac",
    "audio/mp4",
    "audio/mpeg",
    "audio/ogg",
    "audio/vnd.wave",
    "audio/webm",
    "audio/x-flac+ogg",
    "audio/x-matroska",
    "audio/x-mpegurl",
    "audio/x-ms-wma",
    "audio/x-opus+ogg",
    "audio/x-speex+ogg",
    "audio/x-vorbis+ogg",
    "audio/x-wav",
)
PERCORSI = (
    "/usr/share/applications/org.kde.haruna.desktop",
    "/usr/share/applications/vlc.desktop",
    "/usr/share/applications/org.kde.gwenview.desktop",
    "/usr/share/applications/org.kde.okular.desktop",
    "/etc/xdg/kde-mimeapps.list",
)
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


class TestAppMultimediali(unittest.TestCase):
    def setUp(self):
        self.build = (RADICE / "build_files/build.sh").read_text(encoding="utf-8")

    def sezione(self, inizio, fine):
        return self.build.split(inizio, 1)[1].split(fine, 1)[0]

    def controlli(self):
        sezione = self.sezione("\n### 10. Controlli", "\n### 11. Pulizia")
        _, commento, blocco = sezione.partition("\n# Verifica le app per immagini, video, musica e PDF.\n")
        self.assertTrue(commento, "Controlli delle app multimediali mancanti")
        return blocco.split("\n# Verifica i componenti", 1)[0]

    def blocco_rpm(self):
        blocco = re.search(
            r"^if ! rpm -q haruna [^\n]+; then\n.*?^fi$",
            self.controlli(), re.MULTILINE | re.DOTALL,
        )
        self.assertIsNotNone(blocco, "Controllo dei pacchetti multimediali mancante")
        return blocco[0]

    def esegui_bash(self, blocco, presenti):
        return subprocess.run(
            ["bash", "-euo", "pipefail", "-c", RPM_FINTO + blocco],
            env={**os.environ, "PACCHETTI": " ".join(presenti)},
            capture_output=True, text=True, timeout=30,
        )

    def test_pacchetti_in_una_sola_transazione(self):
        sezione = self.sezione("\n### 1. Pacchetti\n", "\n### 2. ")
        punto = sezione.split("rm -r /var/log/firebird\n", 1)[1].split(
            "# Scanner e controllo ortografico.", 1,
        )[0]
        comando = "dnf5 -y install --setopt=install_weak_deps=False"
        self.assertIn(f"{comando} \\\n    {' '.join(PACCHETTI)}\n", punto)

        transazioni = [
            shlex.split(riga, comments=True)
            for riga in self.build.replace("\\\n", " ").splitlines()
            if re.match(r"^\s*dnf5\s", riga)
        ]
        installazioni = [riga for riga in transazioni if set(PACCHETTI).intersection(riga)]
        self.assertEqual(installazioni, [comando.split() + list(PACCHETTI)])

    def test_associazioni_audio_di_kde(self):
        percorso = RADICE / "system_files/etc/xdg/kde-mimeapps.list"
        self.assertTrue(percorso.is_file(), f"File mancante: {percorso}")
        contenuto = percorso.read_text(encoding="utf-8")
        self.assertTrue(contenuto.endswith("\n"))
        commenti, sezione, associazioni = contenuto.partition("[Default Applications]\n")
        self.assertTrue(sezione, "Sezione [Default Applications] mancante")
        self.assertTrue(commenti)
        self.assertTrue(all(riga.startswith("#") for riga in commenti.splitlines()))
        self.assertEqual(associazioni.splitlines(), [f"{tipo}=vlc.desktop" for tipo in TIPI_AUDIO])

    def test_controlli_nella_sezione_dieci(self):
        self.assertEqual(
            self.blocco_rpm().splitlines()[0], f"if ! rpm -q {' '.join(PACCHETTI)}; then",
        )
        blocco_file = re.search(
            r'^for percorso in (.+); do\n    if \[\[ ! -f "\$percorso" \]\]; then\n'
            r'        echo "ERRORE: [^\n]+" >&2\n        exit 1\n    fi\ndone$',
            self.controlli().replace("\\\n", " "), re.MULTILINE,
        )
        self.assertIsNotNone(blocco_file, "Controllo dei file delle app multimediali mancante")
        self.assertEqual(blocco_file[1].split(), list(PERCORSI))

    def test_controllo_pacchetti_con_rpm_finto(self):
        if shutil.which("bash") is None:
            self.skipTest("bash non è disponibile nel PATH")
        blocco = self.blocco_rpm()
        esito = self.esegui_bash(blocco, PACCHETTI)
        self.assertEqual(esito.returncode, 0, esito.stderr)
        for mancante in PACCHETTI:
            with self.subTest(mancante=mancante):
                presenti = [nome for nome in PACCHETTI if nome != mancante]
                esito = self.esegui_bash(blocco, presenti)
                self.assertEqual(esito.returncode, 1, esito.stderr)
                self.assertTrue(esito.stderr.startswith("ERRORE:"), esito.stderr)
