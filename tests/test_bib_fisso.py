from pathlib import Path
import re
import unittest


RADICE = Path(__file__).resolve().parents[1]
DIGEST = "sha256:851523884a476a8131415c07084bd73d8d7d9ed084e3d3faf210feda59b64332"
IMMAGINE = f"quay.io/centos-bootc/bootc-image-builder@{DIGEST}"
TITOLO = "### bootc-image-builder: la `latest` del 07/12/2026 rompe la costruzione"


class TestBibFisso(unittest.TestCase):
    def test_riferimento_fissato(self):
        for percorso, modello in (
            ("image-template.env", r"^[ \t]*BIB_IMAGE=(.*)$"),
            (".github/workflows/build-disk.yml", r"^[ \t]*BIB_IMAGE:[ \t]*(.*)$"),
        ):
            with self.subTest(percorso=percorso):
                testo = (RADICE / percorso).read_text(encoding="utf-8")
                valori = re.findall(modello, testo, re.MULTILINE)
                self.assertEqual(valori, [f'"{IMMAGINE}"'])
                self.assertRegex(valori[0], r'@sha256:[0-9a-f]{64}"\Z')
                self.assertNotIn("bootc-image-builder:latest", testo)

    def test_nota_sul_digest(self):
        testo = (RADICE / "docs/windows/DA-CORREGGERE.md").read_text(encoding="utf-8")
        self.assertIn(TITOLO, testo.splitlines())
        self.assertIn(DIGEST, testo)
