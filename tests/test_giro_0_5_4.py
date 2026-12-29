import re
import unittest
from pathlib import Path


RADICE = Path(__file__).resolve().parents[1]
TITOLO_GIRO = "## Giro 0.5.4 (Fase 5, correzione KDE Frameworks)"


class TestGiro054(unittest.TestCase):
    def test_giro_0_5_4_rimanda_alla_correzione(self):
        documento = (RADICE / "docs/windows/DA-CORREGGERE.md").read_text(encoding="utf-8")
        titoli = re.findall(r"(?m)^## .+$", documento)
        self.assertEqual(titoli.count(TITOLO_GIRO), 1)
        indice = titoli.index(TITOLO_GIRO)
        self.assertEqual(titoli[indice - 1:indice + 5], [
            "## Giro 0.5.3 (Fase 5, codec)",
            TITOLO_GIRO,
            "## Giro 0.5.5 (Fase 5, H.264, scanner e italiano)",
            "## Giro 0.5.6 (Fase 5, accesso, guida dei tester e rapporto)",
            "## Giro 0.5.7 (Fase 5, app complete, Benvenuto corretto e guide)",
            "## Ancora da correggere",
        ])
        sezione = documento.split(f"{TITOLO_GIRO}\n", 1)[1].split(
            "\n## Giro 0.5.5", 1
        )[0]
        self.assertEqual(
            sezione.strip("\n"),
            "La versione dell'immagine è 0.5.4.\n\n"
            "La correzione della schermata di accesso nera è descritta nella voce "
            "«Schermata di accesso nera con KDE Frameworks a metà» del giro 0.5.3.\n\n"
            "**`/boot` da 3 GiB.** Il 15/12/2026 la ISO ufficiale 0.5.4 è stata\n"
            "provata in QEMU con l'installazione cifrata e il partizionamento automatico:\n"
            "`/boot` è di 3 GiB e ne sono usati 259 MB. Il sistema è regolare.",
        )
