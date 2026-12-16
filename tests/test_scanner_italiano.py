import unittest
from pathlib import Path


RADICE = Path(__file__).resolve().parents[1]
PACCHETTI = ("skanpage", "hunspell-it", "hyphen-it", "mythes-it")
BLOCCO = (
    "# Scanner e controllo ortografico. sane-backends, sane-airscan e ipp-usb\n"
    "# sono già nell'immagine di base: manca l'app di scansione. I pacchetti *-it\n"
    "# aggiungono i dizionari italiani a hunspell, hyphen e mythes.\n"
    "dnf5 -y install --setopt=install_weak_deps=False \\\n"
    "    skanpage hunspell-it hyphen-it mythes-it\n"
    "\n"
    "# Flathub è la sorgente di applicazioni di Tumas OS. Il file del remoto viene da\n"
)
CONTROLLI = (
    "# Verifica lo scanner e i dizionari italiani del controllo ortografico.\n"
    "if ! rpm -q skanpage hunspell-it hyphen-it mythes-it; then\n"
    '    echo "ERRORE: mancano pacchetti per lo scanner o il controllo ortografico" >&2\n'
    "    exit 1\n"
    "fi\n"
    "for percorso in /usr/share/hunspell/it_IT.dic /usr/share/hunspell/it_IT.aff \\\n"
    "    /usr/share/applications/org.kde.skanpage.desktop; do\n"
    '    if [[ ! -f "$percorso" ]]; then\n'
    '        echo "ERRORE: manca $percorso" >&2\n'
    "        exit 1\n"
    "    fi\n"
    "done\n"
)


class TestScannerItaliano(unittest.TestCase):
    def setUp(self):
        self.build = (RADICE / "build_files/build.sh").read_text(encoding="utf-8")

    def sezione(self, inizio, fine):
        return self.build.split(inizio, 1)[1].split(fine, 1)[0]

    def test_blocco_nella_sezione_dei_pacchetti(self):
        sezione = self.sezione("\n### 1. Pacchetti\n", "\n### 2. ")
        self.assertIn(BLOCCO, sezione)

    def test_pacchetti_in_una_sola_transazione(self):
        sezione = self.sezione("\n### 1. Pacchetti\n", "\n### 2. ")
        transazioni = [
            riga.split()
            for riga in sezione.replace("\\\n", " ").splitlines()
            if riga.lstrip().startswith("dnf5 -y install")
            and "skanpage" in riga.split()
        ]
        self.assertEqual(len(transazioni), 1, "Transazione di skanpage mancante o doppia")
        self.assertEqual(
            transazioni[0][:4],
            ["dnf5", "-y", "install", "--setopt=install_weak_deps=False"],
        )
        self.assertEqual(transazioni[0][4:], list(PACCHETTI))

    def test_controlli_nella_sezione_dieci(self):
        sezione = self.sezione("\n### 10. Controlli", "\n### 11. Pulizia")
        self.assertIn(CONTROLLI, sezione)
        self.assertLess(
            sezione.index("if ! rpm -q remmina remmina-plugins-rdp"),
            sezione.index(CONTROLLI),
        )
        self.assertLess(
            sezione.index(CONTROLLI),
            sezione.index("# Le unità Samba devono essere installate"),
        )
