import re
import unittest
from pathlib import Path


RADICE = Path(__file__).resolve().parents[1]
GUIDA = RADICE / "docs/GUIDA-SISTEMA-INSTALLATO.md"
TITOLI = (
    "## Aggiornare e tornare indietro",
    "## Cambiare il tema di avvio (schermata della passphrase del disco cifrato)",
    '## Avviso "fstab has been modified" sui sistemi installati prima della 0.1.11',
    "## Verifica della firma degli aggiornamenti",
)
VOCE_FSTAB = '### Avviso "fstab has been modified" a ogni comando bootc'
COLLEGAMENTO = (
    "Per chi ha già installato Tumas OS: "
    "[Guida al sistema installato](docs/GUIDA-SISTEMA-INSTALLATO.md)."
)


class TestGuidaSistemaInstallato(unittest.TestCase):
    def setUp(self):
        self.assertTrue(GUIDA.is_file(), f"Guida mancante: {GUIDA.name}")
        self.guida = GUIDA.read_bytes().decode("utf-8")

    def corpo_sezione(self, documento, titolo):
        inizio = re.search(rf"^{re.escape(titolo)}\n", documento, re.MULTILINE)
        self.assertIsNotNone(inizio, f"Intestazione mancante: {titolo}")
        livello = titolo.index(" ")
        return re.split(
            rf"^#{{1,{livello}}} ", documento[inizio.end():],
            maxsplit=1, flags=re.MULTILINE,
        )[0]

    def blocco_sh(self, sezione):
        blocchi = re.findall(r"^```sh\n(.*?)^```$", sezione, re.MULTILINE | re.DOTALL)
        self.assertEqual(len(blocchi), 1)
        return blocchi[0].removesuffix("\n")

    def test_intestazioni_in_ordine(self):
        intestazioni = re.findall(r"^## .+$", self.guida, re.MULTILINE)
        self.assertEqual(intestazioni, list(TITOLI))

    def test_comando_fstab_identico_alla_voce_di_riferimento(self):
        riferimento = (RADICE / "docs/windows/DA-CORREGGERE.md").read_bytes()
        sezione_guida = self.corpo_sezione(self.guida, TITOLI[2])
        sezione_riferimento = self.corpo_sezione(riferimento.decode("utf-8"), VOCE_FSTAB)
        self.assertEqual(self.blocco_sh(sezione_guida), self.blocco_sh(sezione_riferimento))

    def test_sezione_della_firma(self):
        _, titolo, corpo = self.guida.partition(f"\n{TITOLI[3]}\n")
        self.assertTrue(titolo, "Intestazione della firma mancante")
        self.assertNotIn("Questa sezione la completa Claude.", corpo)
        self.assertIn("`signature: containerPolicy`", corpo)
        self.assertIn(
            "sudo bootc switch --enforce-container-sigpolicy "
            "ghcr.io/tumasdevelopment/tumas-os:latest",
            self.blocco_sh(corpo),
        )

    def test_temi_installati(self):
        sezione = self.corpo_sezione(self.guida, TITOLI[1])
        for tema in ("tumas-it", "solarized", "solarized-chiaro", "tumas-net", "tumas-org"):
            with self.subTest(tema=tema):
                self.assertIn(f"`{tema}`", sezione)

    def test_collegamento_nel_readme(self):
        readme = (RADICE / "README.md").read_text(encoding="utf-8")
        righe = readme.splitlines()
        self.assertEqual(righe.count(COLLEGAMENTO), 1)
        self.assertLess(righe.index(COLLEGAMENTO), righe.index("## Versione"))
