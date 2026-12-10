import re
import unittest
from pathlib import Path


RADICE = Path(__file__).resolve().parents[1]
CONFIGURAZIONE = "/usr/lib/modules-load.d/ntsync.conf"
REGOLA_UDEV = "/usr/lib/udev/rules.d/70-tumas-ntsync.rules"
REGOLA_ATTESA = 'KERNEL=="ntsync", MODE="0666"'


class TestTumasNtsync(unittest.TestCase):
    def verifica_file(self, percorso, direttiva):
        righe = (RADICE / f"system_files{percorso}").read_text(encoding="utf-8").splitlines()
        self.assertEqual(
            [riga for riga in righe if riga.strip() and not riga.lstrip().startswith("#")],
            [direttiva],
        )
        return " ".join(riga.lstrip()[1:].strip() for riga in righe if riga.lstrip().startswith("#"))

    def test_caricamento_all_avvio(self):
        commenti = self.verifica_file(CONFIGURAZIONE, "ntsync")
        self.assertRegex(commenti, r"\bNTSYNC\b.*sincronizzazione.*Windows")

    def test_accesso_senza_privilegi(self):
        commenti = self.verifica_file(REGOLA_UDEV, REGOLA_ATTESA)
        self.assertIn("Scelta dell'utente", commenti)
        self.assertIn("10/12/2026", commenti)
        self.assertIn("uso senza privilegi", commenti)

    def test_controlli_della_build(self):
        build = (RADICE / "build_files/build.sh").read_text(encoding="utf-8")
        sezione = build.split("\n### 10. Controlli", 1)[1].split("\n### 11.", 1)[0]
        inizio = sezione.index("\ntest -x /usr/bin/gamemoded\n")
        fine = sezione.index("\ntest -f /usr/share/applications/tumas-compat.desktop\n")
        controlli = sezione[inizio:fine]
        errore = r'    echo "ERRORE: [^"\n]+" >&2\n    exit 1\nfi$'

        for percorso, attesa in ((CONFIGURAZIONE, "ntsync"), (REGOLA_UDEV, f"'{REGOLA_ATTESA}'")):
            with self.subTest(percorso=percorso):
                verifica = (
                    f"if ! test -f {percorso} || ! awk -v attesa={attesa} '\n"
                    "    /^[[:blank:]]*(#|$)/ { next }\n"
                    "    { righe++; esatta = ($0 == attesa) }\n"
                    "    END { exit !(righe == 1 && esatta) }\n"
                    f"' {percorso}; then\n"
                )
                self.assertRegex(controlli, rf"(?m)^{re.escape(verifica)}{errore}")

        ricerca = (
            'if ! modulo_ntsync=$(find "/usr/lib/modules/$KVER" -type f '
            "-name 'ntsync.ko*' -print -quit) "
            '|| [[ -z "$modulo_ntsync" ]]; then\n'
        )
        self.assertRegex(controlli, rf"(?m)^{re.escape(ricerca)}{errore}")
