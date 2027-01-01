from pathlib import Path
import unittest


RADICE = Path(__file__).resolve().parents[1]


class TestTemiGlobali(unittest.TestCase):
    def setUp(self):
        self.testo = (RADICE / "build_files/build.sh").read_text(encoding="utf-8")

    def test_varianti_nella_tabella_dei_temi(self):
        righe = self.testo.splitlines()
        inizio = righe.index("TEMI_GLOBALI=(") + 1
        fine = righe.index(")", inizio)
        temi = {}
        for riga in righe[inizio:fine]:
            campi = riga.strip().strip('"').split("|")
            self.assertEqual(len(campi), 5, riga)
            self.assertNotIn(campi[0], temi, f"Id del tema duplicato: {campi[0]}")
            temi[campi[0]] = campi

        self.assertIn("solarized-chiaro", temi)
        self.assertEqual(temi["solarized-chiaro"], [
            "solarized-chiaro", "org.tumas.solarizedchiaro.desktop", "Solarized Chiaro",
            "SolarizedChiaro", "Solarized",
        ])
        self.assertIn("solarized", temi)
        self.assertEqual(temi["solarized"][3], "SolarizedScuro")
        self.assertNotEqual(temi["solarized"][3], temi["solarized-chiaro"][3])

        self.assertEqual(temi.get("tumas-it-chiaro"), [
            "tumas-it-chiaro", "org.tumas.tumasitchiaro.desktop", "Tumas IT Chiaro",
            "TumasITChiaro", "TumasIT",
        ])
        self.assertEqual(temi.get("tumas-net-chiaro"), [
            "tumas-net-chiaro", "org.tumas.tumasdevelopmentchiaro.desktop", "Tumas Development Chiaro",
            "TumasDevelopmentChiaro", "TumasDevelopment",
        ])
        self.assertEqual(temi.get("tumas-org-scuro"), [
            "tumas-org-scuro", "org.tumas.tumasfoundationscuro.desktop", "Tumas Foundation Scuro",
            "TumasFoundationScuro", "TumasFoundation",
        ])

    def test_ciclo_plymouth_richiede_il_file_di_ogni_tema(self):
        sezione, _ = self.testo.split("\n### 7.", 1)[1].split("\n### 8.", 1)
        righe = sezione.splitlines()
        inizio = righe.index('for riga in "${TEMI_GLOBALI[@]}"; do') + 1
        fine = righe.index("done", inizio)
        comandi = [riga.strip() for riga in righe[inizio:fine]]
        self.assertIn('test -f "$ARTWORK/generata/sistema/$id/plymouth/$id.plymouth"', comandi)


if __name__ == "__main__":
    unittest.main()
