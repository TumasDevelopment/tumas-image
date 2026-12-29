from pathlib import Path
import unittest


RADICE = Path(__file__).resolve().parents[1]


class TestVariantiGlobali(unittest.TestCase):
    def setUp(self):
        self.testo = (RADICE / "build_files/build.sh").read_text(encoding="utf-8")

    def leggi_temi(self, nome_array):
        righe = self.testo.splitlines()
        inizio = righe.index(f"{nome_array}=(") + 1
        fine = righe.index(")", inizio)
        temi = []
        for riga in righe[inizio:fine]:
            campi = riga.strip().strip('"').split("|")
            self.assertEqual(len(campi), 5, riga)
            temi.append(campi)
        return temi

    def test_tabella_delle_varianti(self):
        self.assertEqual(self.leggi_temi("VARIANTI_GLOBALI"), [
            ["tumas-it", "org.tumas.tumasitchiaro.desktop", "Tumas IT Chiaro",
             "TumasITChiaro", "TumasIT"],
            ["tumas-net", "org.tumas.tumasdevelopmentchiaro.desktop", "Tumas Development Chiaro",
             "TumasDevelopmentChiaro", "TumasDevelopment"],
            ["tumas-org", "org.tumas.tumasfoundationscuro.desktop", "Tumas Foundation Scuro",
             "TumasFoundationScuro", "TumasFoundation"],
            ["tumas-it", "org.tumas.tumasaltocontrastochiaro.desktop", "Tumas Alto Contrasto Chiaro",
             "TumasAltoContrastoChiaro", "TumasAltoContrasto"],
            ["tumas-it", "org.tumas.tumasaltocontrastoscuro.desktop", "Tumas Alto Contrasto Scuro",
             "TumasAltoContrastoScuro", "TumasAltoContrasto"],
        ])

    def test_id_look_and_feel_univoci(self):
        temi = self.leggi_temi("TEMI_GLOBALI") + self.leggi_temi("VARIANTI_GLOBALI")
        id_temi = {"org.tumas.tumasit.desktop"}
        for _, lnf, _, _, _ in temi:
            self.assertNotIn(lnf, id_temi, f"Id del look-and-feel duplicato: {lnf}")
            id_temi.add(lnf)

    def test_ogni_palette_ha_un_tema_chiaro_e_uno_scuro(self):
        temi = self.leggi_temi("TEMI_GLOBALI") + self.leggi_temi("VARIANTI_GLOBALI")
        schemi = {campi[3] for campi in temi}
        _, defaults = self.testo.split("cat > \"$LNF/contents/defaults\" << 'EOF'\n", 1)
        defaults, _ = defaults.split("\nEOF", 1)
        riga, = (riga for riga in defaults.splitlines() if riga.startswith("ColorScheme="))
        schema_base = riga.removeprefix("ColorScheme=")
        self.assertEqual(schema_base, "TumasITScuro")
        schemi.add(schema_base)

        for palette in ("TumasIT", "Solarized", "TumasDevelopment", "TumasFoundation",
                        "TumasAltoContrasto"):
            with self.subTest(palette=palette):
                self.assertIn(f"{palette}Chiaro", schemi)
                self.assertIn(f"{palette}Scuro", schemi)

    def test_il_ciclo_delle_varianti_installa_i_temi_globali(self):
        self.assertIn(
            '\nfor riga in "${VARIANTI_GLOBALI[@]}"; do\n'
            '    installa_tema_globale "$riga"\n'
            'done\n',
            self.testo,
        )

    def test_alto_contrasto_escluso_dai_temi_della_grafica_di_sistema(self):
        schemi = {schema for _, _, _, schema, _ in self.leggi_temi("TEMI_GLOBALI")}
        self.assertNotIn("TumasAltoContrastoChiaro", schemi)
        self.assertNotIn("TumasAltoContrastoScuro", schemi)

    def test_plymouth_usa_solo_i_temi_della_grafica_di_sistema(self):
        sezione, _ = self.testo.split("\n### 7.", 1)[1].split("\n### 8.", 1)
        self.assertNotIn("VARIANTI_GLOBALI", sezione)


if __name__ == "__main__":
    unittest.main()
