from pathlib import Path
import unittest


RADICE = Path(__file__).resolve().parents[1]
KDEGLOBALS = "/usr/share/kde-settings/kde-profile/default/xdg/kdeglobals"


class TestTumasGiornoNotte(unittest.TestCase):
    def setUp(self):
        self.testo = (RADICE / "build_files/build.sh").read_text(encoding="utf-8")

    def test_coppia_tumas_it_con_cambio_automatico_disattivato(self):
        sezione = self.testo.split("\n### 6. ", 1)[1].split("\n### 7. ", 1)[0]
        kdeglobals = sezione.split(f"cat > {KDEGLOBALS} << 'EOF'\n", 1)[1]
        kdeglobals = kdeglobals.split("\nEOF\n", 1)[0]
        gruppo = kdeglobals.split("\n[KDE]\n", 1)[1].split("\n[", 1)[0]
        righe = gruppo.splitlines()

        self.assertIn("DefaultLightLookAndFeel=org.tumas.tumasitchiaro.desktop", righe)
        self.assertIn("DefaultDarkLookAndFeel=org.tumas.tumasit.desktop", righe)
        self.assertIn("AutomaticLookAndFeel=false", righe)
        self.assertTrue(any(
            riga.startswith("#") and "lookandfeelautoswitcher" in riga for riga in righe
        ))

    def test_controllo_dei_temi_prima_della_ricerca_delle_mascotte(self):
        sezione = self.testo.split("\n### 10. ", 1)[1].split("\n### 11. ", 1)[0]
        controllo = sezione.split("\nRESTI=", 1)[0]
        righe = [riga.strip() for riga in controllo.splitlines()]

        self.assertIn("for chiave in DefaultLightLookAndFeel DefaultDarkLookAndFeel; do", righe)
        self.assertIn('tema=$(awk -v prefisso="$chiave=" \'', righe)
        self.assertIn(f"' {KDEGLOBALS})", righe)
        self.assertIn(
            'if [[ -z "$tema" || ! -d "/usr/share/plasma/look-and-feel/$tema" ]]; then',
            righe,
        )
        self.assertIn("exit 1", righe)
