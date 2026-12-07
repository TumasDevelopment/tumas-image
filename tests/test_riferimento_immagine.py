from pathlib import Path
import subprocess
import sys
import unittest


RADICE = Path(__file__).resolve().parents[1]
HELPER = "scripts/riferimento-immagine.py"
SCRIPT = RADICE / HELPER


class TestRiferimentoImmagine(unittest.TestCase):
    def avvia(self, *argomenti):
        return subprocess.run(
            [sys.executable, "-I", "-B", str(SCRIPT), *argomenti],
            capture_output=True, encoding="utf-8", timeout=10,
        )

    def test_riferimenti(self):
        digest = "sha256:" + "a" * 64
        altro_digest = "sha256:" + "b" * 64
        tag = "quay.io/esempio/immagine:45"
        fissato = f"quay.io/esempio/immagine@{digest}"
        casi = (
            (fissato, digest, fissato),
            (fissato, altro_digest, fissato),
            (fissato, "", fissato),
            (tag, digest, f"{tag} @ {digest}"),
            (tag, "", f"{tag} @ ?"),
        )
        for riferimento, digest_ispezionato, atteso in casi:
            with self.subTest(riferimento=riferimento, digest=digest_ispezionato):
                esito = self.avvia(riferimento, digest_ispezionato)
                self.assertEqual(esito.returncode, 0, esito.stderr)
                self.assertEqual(esito.stdout, atteso + "\n")
                self.assertEqual(esito.stderr, "")

    def test_numero_di_argomenti_errato(self):
        for argomenti in ((), ("tag",), ("tag", "digest", "altro")):
            with self.subTest(argomenti=argomenti):
                esito = self.avvia(*argomenti)
                self.assertEqual(esito.returncode, 2)
                self.assertEqual(esito.stdout, "")
                self.assertEqual(
                    esito.stderr, "Uso: riferimento-immagine.py <riferimento> <digest>\n",
                )

    def test_righe_nel_txt_di_provenienza(self):
        sorgente = (RADICE / "scripts/windows/costruisci-iso.sh").read_text(encoding="utf-8")
        prima_del_txt, destinazione, _ = sorgente.partition('\n} > "$uscita/$nome.txt"')
        self.assertTrue(destinazione)
        _, blocco = prima_del_txt.rsplit("\n{\n", 1)
        for etichetta, variabile in (("Immagine base", "$base"), ("bootc-image-builder", "$BIB_IMAGE")):
            with self.subTest(etichetta=etichetta):
                righe = [riga for riga in blocco.splitlines() if f'echo "{etichetta}: ' in riga]
                self.assertEqual(len(righe), 1)
                self.assertIn(f'$(python3 -I "$radice_avvio/{HELPER}" "{variabile}"', righe[0])
        self.assertNotIn("$BIB_IMAGE @ $(podman image inspect", sorgente)
