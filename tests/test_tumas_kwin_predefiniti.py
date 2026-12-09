from pathlib import Path
import unittest


RADICE = Path(__file__).resolve().parents[1]


class TestKWinPredefiniti(unittest.TestCase):
    def setUp(self):
        script = (RADICE / "build_files/build.sh").read_text(encoding="utf-8")
        _, sezione = script.split('cat > "$LNF/contents/defaults" << \'EOF\'\n', 1)
        self.defaults, self.dopo_defaults = sezione.split("\nEOF\n", 1)

    def righe_del_gruppo(self, gruppo):
        righe = self.defaults.splitlines()
        self.assertIn(gruppo, righe)
        inizio = righe.index(gruppo) + 1
        fine = next(
            (indice for indice in range(inizio, len(righe)) if righe[indice].startswith("[")),
            len(righe),
        )
        return righe[inizio:fine]

    def test_ancoraggio_finestre(self):
        righe = self.righe_del_gruppo("[kwinrc][Windows]")
        self.assertIn("ElectricBorderMaximize=true", righe)
        self.assertIn("ElectricBorderTiling=true", righe)
        self.assertIn("ElectricBorderCornerRatio=0.25", righe)

    def test_le_palette_ereditano_le_impostazioni_kwin(self):
        righe = self.dopo_defaults.splitlines()
        inizio_funzione = righe.index("installa_tema_globale() {") + 1
        fine_funzione = righe.index("}", inizio_funzione)
        funzione = righe[inizio_funzione:fine_funzione]
        self.assertIn('cp -a "$LNF" "$dest"', [riga.strip() for riga in funzione])
        self.assertNotIn("ElectricBorder", "\n".join(funzione))

        inizio = righe.index('for riga in "${TEMI_GLOBALI[@]}"; do') + 1
        fine = righe.index("done", inizio)
        ciclo = righe[inizio:fine]
        self.assertIn('installa_tema_globale "$riga"', [riga.strip() for riga in ciclo])
        self.assertNotIn("ElectricBorder", "\n".join(ciclo))

    def test_tema_plasma_predefinito(self):
        righe = self.righe_del_gruppo("[plasmarc][Theme]")
        self.assertEqual([riga for riga in righe if riga.strip()], ["name=default"])


if __name__ == "__main__":
    unittest.main()
