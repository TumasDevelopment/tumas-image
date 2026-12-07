from pathlib import Path
import subprocess
import sys
import unittest


RADICE = Path(__file__).resolve().parents[1]
HELPER = "scripts/immagine-pubblicata.py"
BASH = RADICE / "scripts/windows/costruisci-iso.sh"
POWERSHELL = RADICE / "scripts/windows/costruisci-iso.ps1"


class TestImmaginePubblicata(unittest.TestCase):
    def avvia(self, *argomenti):
        return subprocess.run(
            [sys.executable, "-I", "-B", str(RADICE / HELPER), *argomenti],
            capture_output=True, encoding="utf-8", timeout=10,
        )

    def test_riferimento(self):
        for organizzazione, nome, tag, commit in (
            ("tumasdevelopment", "tumas-os", "latest", "2760f52"),
            ("TumasDevelopment", "Tumas-OS", "LATEST", "2760F52"),
        ):
            with self.subTest(organizzazione=organizzazione, nome=nome, tag=tag, commit=commit):
                esito = self.avvia(organizzazione, nome, tag, commit)
                self.assertEqual(esito.returncode, 0, esito.stderr)
                self.assertEqual(esito.stdout, "ghcr.io/tumasdevelopment/tumas-os:latest-2760f52\n")
                self.assertEqual(esito.stderr, "")

    def test_riferimento_senza_data(self):
        esito = self.avvia("org", "nome", "1.0_RC-1", "2760f52")
        self.assertEqual(esito.returncode, 0, esito.stderr)
        self.assertNotRegex(esito.stdout, r"[0-9]{8}")
        self.assertEqual(esito.stdout, "ghcr.io/org/nome:1.0_rc-1-2760f52\n")

    def test_numero_di_argomenti_errato(self):
        argomenti = ("org", "nome", "latest", "2760f52")
        for errati in ((), argomenti[:-1], (*argomenti, "altro")):
            with self.subTest(argomenti=errati):
                esito = self.avvia(*errati)
                self.assertEqual(esito.returncode, 2)
                self.assertEqual(esito.stdout, "")
                self.assertEqual(
                    esito.stderr, "Uso: immagine-pubblicata.py <organizzazione> <nome> <tag> <commit>\n",
                )

    def test_tag_o_commit_non_validi(self):
        for tag, commit, errore in (
            ("", "2760f52", "Tag non valido"),
            ("-latest", "2760f52", "Tag non valido"),
            ("latest/altro", "2760f52", "Tag non valido"),
            ("latest\n", "2760f52", "Tag non valido"),
            ("latest", "2760f5z", "Commit non valido"),
            ("latest", "2760f5", "Commit non valido"),
            ("latest", "a" * 41, "Commit non valido"),
        ):
            with self.subTest(tag=tag, commit=commit):
                esito = self.avvia("org", "nome", tag, commit)
                self.assertEqual(esito.returncode, 2)
                self.assertEqual(esito.stdout, "")
                self.assertIn(errore, esito.stderr)

    def test_scelta_immagine_in_bash(self):
        sorgente = BASH.read_text(encoding="utf-8")
        self.assertIn(HELPER, sorgente)
        chiamata, = (riga for riga in sorgente.splitlines() if HELPER in riga)
        self.assertIn('"$DEFAULT_TAG" "$commit"', chiamata)
        self.assertNotIn("$data", chiamata)
        self.assertIn("--immagine-locale", sorgente)
        self.assertIn('podman pull --quiet "$riferimento"', sorgente)
        self.assertRegex(sorgente, r'echo "[^"\n]*CI[^"\n]*--immagine-locale[^"\n]*" >&2')
        self.assertIn('origine="pubblicata dalla CI"', sorgente)
        self.assertIn('origine="costruita in locale"', sorgente)

    def test_riga_immagine_nel_txt_di_provenienza(self):
        sorgente = BASH.read_text(encoding="utf-8")
        prima_del_txt, destinazione, _ = sorgente.partition('\n} > "$uscita/$nome.txt"')
        self.assertTrue(destinazione)
        _, blocco = prima_del_txt.rsplit("\n{\n", 1)
        righe = [riga.strip() for riga in blocco.splitlines()]
        indici = [i for i, riga in enumerate(righe) if riga.startswith('echo "Immagine: ')]
        self.assertEqual(len(indici), 1)
        indice = indici[0]
        self.assertTrue(righe[indice - 1].startswith('echo "tumas-image: '))
        self.assertTrue(righe[indice + 1].startswith('echo "tumas-artwork: '))
        self.assertIn('scripts/riferimento-immagine.py', righe[indice])
        self.assertIn('($origine)', righe[indice])

    def test_opzione_in_powershell(self):
        sorgente = POWERSHELL.read_text(encoding="utf-8-sig")
        self.assertIn("[switch]$ImmagineLocale", sorgente)
        self.assertIn("--immagine-locale", sorgente)

    def test_sintassi_bash(self):
        esito = subprocess.run(
            ["bash", "-n", str(BASH)], capture_output=True, encoding="utf-8", timeout=10,
        )
        self.assertEqual(esito.returncode, 0, esito.stderr)

    def test_codifica_script(self):
        self.assertNotIn(b"\r", BASH.read_bytes())
        sorgente = POWERSHELL.read_bytes()
        self.assertTrue(sorgente.decode("utf-8").startswith("\ufeff"))

    def test_documentazione(self):
        note = (RADICE / "docs/windows/DA-CORREGGERE.md").read_text(encoding="utf-8")
        self.assertIn("### La ISO si costruisce dall'immagine pubblicata dalla CI", note)
