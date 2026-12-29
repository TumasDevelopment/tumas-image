import re
import unittest
from pathlib import Path


RADICE = Path(__file__).resolve().parents[1]
TITOLO_GIRO = "## Giro 0.5.6 (Fase 5, accesso, guida dei tester e rapporto)"


class TestGiro056(unittest.TestCase):
    def setUp(self):
        self.documento = (RADICE / "docs/windows/DA-CORREGGERE.md").read_text(
            encoding="utf-8"
        )

    def sezione(self):
        return self.documento.split(f"{TITOLO_GIRO}\n", 1)[1].split(
            "\n## Giro 0.5.7", 1
        )[0]

    def test_titolo_unico_e_in_ordine(self):
        titoli = re.findall(r"(?m)^## .+$", self.documento)
        self.assertEqual(titoli.count(TITOLO_GIRO), 1)
        indice = titoli.index(TITOLO_GIRO)
        self.assertEqual(titoli[indice - 1:indice + 3], [
            "## Giro 0.5.5 (Fase 5, H.264, scanner e italiano)",
            TITOLO_GIRO,
            "## Giro 0.5.7 (Fase 5, app complete, Benvenuto corretto e guide)",
            "## Ancora da correggere",
        ])

    def test_prima_riga_e_la_versione(self):
        prima_riga = next(
            (riga for riga in self.sezione().splitlines() if riga.strip()), ""
        )
        self.assertEqual(prima_riga, "La versione dell'immagine è 0.5.6.")

    def test_elenca_le_cinque_voci(self):
        sezione = self.sezione()
        self.assertEqual(len(re.findall(r"(?m)^- ", sezione)), 5)
        for voce in (
            "10-tumas-it.conf", "50-tumas-palette.conf", "Plasma Setup",
            "tumas-konsole-colori", "docs/GUIDA-TESTER.md", "tumas report",
            "build.yml",
        ):
            with self.subTest(voce=voce):
                self.assertIn(voce, sezione)

    def test_ogni_voce_ha_resta_da_provare(self):
        voci = re.findall(r"(?m)^- .+(?:\n  .+)*", self.sezione())
        self.assertEqual(len(voci), 5)
        for voce in voci:
            with self.subTest(voce=voce.splitlines()[0]):
                self.assertIn("Resta da provare", voce)

    def test_nessun_comando_di_installazione(self):
        self.assertNotRegex(
            self.sezione(),
            r"(?i)rpmfusion|rpm fusion|dnf install|rpm-ostree install|flatpak install",
        )

    def test_nessun_comando_non_pubblicato(self):
        sezione = self.sezione()
        for comando in ("tumas libs", "tumas compat add", "tumas update"):
            with self.subTest(comando=comando):
                self.assertNotIn(comando, sezione)
