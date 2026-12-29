import re
import unittest
from pathlib import Path


RADICE = Path(__file__).resolve().parents[1]
TITOLO_GIRO = "## Giro 0.5.2 (Fase 5, Wine a 32 bit e OneDrive)"
GUIDA = "docs/MACCHINA-VIRTUALE.md"


class TestGiro052(unittest.TestCase):
    def test_giro_0_5_2_elenca_le_sei_prove(self):
        documento = (RADICE / "docs/windows/DA-CORREGGERE.md").read_text(encoding="utf-8")
        titoli = re.findall(r"(?m)^## .+$", documento)
        self.assertEqual(titoli.count(TITOLO_GIRO), 1)
        indice = titoli.index(TITOLO_GIRO)
        self.assertEqual(titoli[indice - 1:indice + 7], [
            "## Giro 0.5.1 (Fase 5, accanto a Windows)",
            TITOLO_GIRO,
            "## Giro 0.5.3 (Fase 5, codec)",
            "## Giro 0.5.4 (Fase 5, correzione KDE Frameworks)",
            "## Giro 0.5.5 (Fase 5, H.264, scanner e italiano)",
            "## Giro 0.5.6 (Fase 5, accesso, guida dei tester e rapporto)",
            "## Giro 0.5.7 (Fase 5, app complete, Benvenuto corretto e guide)",
            "## Ancora da correggere",
        ])
        sezione = documento.split(f"\n{TITOLO_GIRO}\n", 1)[1].split("\n## ", 1)[0]
        prima_riga = next((riga for riga in sezione.splitlines() if riga.strip()), "")
        self.assertEqual(prima_riga, "La versione dell'immagine è 0.5.2.")
        self.assertEqual(len(re.findall(r"(?m)^- ", sezione)), 6)
        self.assertIn(GUIDA, sezione)
        self.assertTrue((RADICE / GUIDA).is_file())
