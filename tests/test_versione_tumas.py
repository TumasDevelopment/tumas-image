from pathlib import Path
import re
import unittest


class TestVersioneTumas(unittest.TestCase):
    def test_formato_versione(self):
        percorso = Path(__file__).resolve().parents[1] / "image-template.env"
        testo = percorso.read_text(encoding="utf-8")
        prefisso = "VERSIONE_TUMAS="
        valori = [
            riga.removeprefix(prefisso)
            for riga in testo.splitlines()
            if riga.startswith(prefisso)
        ]
        self.assertEqual(
            len(valori), 1,
            f"image-template.env deve contenere una sola riga {prefisso} (trovate {len(valori)}).",
        )
        valore = valori[0]
        self.assertIsNotNone(
            re.fullmatch(r"""(['"]?)\d+\.\d+(?:\.\d+)?\1""", valore),
            f"VERSIONE_TUMAS={valore!r} in image-template.env deve avere il formato X.Y o X.Y.Z.",
        )
