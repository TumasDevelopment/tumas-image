from pathlib import Path
import subprocess
import sys
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "scripts/versione-interfaccia.py"


class TestVersioneInterfaccia(unittest.TestCase):
    def avvia(self, *argomenti):
        return subprocess.run(
            [sys.executable, "-I", "-B", str(SCRIPT), *argomenti],
            capture_output=True, encoding="utf-8", timeout=10,
        )

    def test_versioni(self):
        casi = (
            ("0.1.9", "0.1_9"),
            ("0.1.8", "0.1_8"),
            ("1.0.2", "1.0_2"),
            ("0.1", "0.1"),
            ("1", "1"),
        )
        for versione, attesa in casi:
            with self.subTest(versione=versione):
                esito = self.avvia(versione)
                self.assertEqual(esito.returncode, 0, esito.stderr)
                self.assertEqual(esito.stdout, attesa + "\n")
                self.assertEqual(esito.stderr, "")

    def test_numero_di_argomenti_errato(self):
        for argomenti in ((), ("0.1", "0.2")):
            with self.subTest(argomenti=argomenti):
                esito = self.avvia(*argomenti)
                self.assertEqual(esito.returncode, 2)
                self.assertEqual(esito.stdout, "")
                self.assertIn("Uso: versione-interfaccia.py <versione>", esito.stderr)
