from pathlib import Path
import unittest


RADICE = Path(__file__).resolve().parents[1]
PACCHETTI_GTK = ("kde-gtk-config", "breeze-gtk-gtk3", "breeze-gtk-gtk4")


class TestPaletteGTK(unittest.TestCase):
    def setUp(self):
        self.testo = (RADICE / "build_files/build.sh").read_text(encoding="utf-8")

    def test_controllo_pacchetti_gtk_prima_del_portafogli(self):
        sezione, _ = self.testo.split("\n### 10.", 1)[1].split("\n### 11.", 1)
        righe = sezione.splitlines()
        controllo_portafogli = (
            'python3 -I /ctx/tumas-portafogli-mo.py --controlla "${CATALOGHI_PORTAFOGLI[@]}"'
        )
        self.assertIn(controllo_portafogli, righe)
        indice = righe.index(controllo_portafogli)
        self.assertEqual(
            righe[indice - 2 : indice],
            [
                "rpm -q " + " ".join(PACCHETTI_GTK),
                '# Nei cataloghi italiani del portafogli non deve più comparire "KWallet".',
            ],
        )

    def test_i_pacchetti_gtk_non_vengono_rimossi(self):
        sezione, _ = self.testo.split("\n### 1.", 1)[1].split("\n### 2.", 1)
        rimozioni = [
            riga.split()[3:]
            for riga in sezione.replace("\\\n", "").splitlines()
            if riga.startswith("dnf5 -y remove ")
        ]
        self.assertTrue(rimozioni)
        for pacchetti in rimozioni:
            for pacchetto in PACCHETTI_GTK:
                self.assertNotIn(pacchetto, pacchetti)


if __name__ == "__main__":
    unittest.main()
