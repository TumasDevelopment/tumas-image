import re
import unittest
from pathlib import Path
from urllib.parse import unquote, urlsplit


RADICE = Path(__file__).resolve().parents[1]
GUIDA = RADICE / "docs/GUIDA-TESTER.md"
PROBLEMI = RADICE / "docs/PROBLEMI-NOTI.md"
README = RADICE / "README.md"
TITOLI_GUIDA = (
    "## Prima di iniziare",
    "## Controllare la ISO",
    "## Cosa provare",
    "## Come segnalare un problema",
    "## Raccogliere le informazioni tecniche",
    "## Se il sistema non parte",
)
TITOLI_PROBLEMI = ("## Non ancora provato",)
GRUPPI_PROVE = (
    "### Installazione",
    "### Primo avvio",
    "### Uso quotidiano",
    "### Video",
    "### Programmi",
    "### Aggiornamento",
)
COMANDI = (
    "sha256sum -c",
    "Get-FileHash",
    "tumas codec status",
    "tumas update",
    "tumas version",
    "tumas rollback",
    "tumas status",
    "tumas report",
    "systemctl --failed",
    "journalctl -b -p err --no-pager",
    "journalctl -b -1 -p err --no-pager",
    "sudo bootc rollback",
    "Ctrl+Alt+F3",
    "Ctrl+Alt+F1",
)
VOCI_PROVE = (
    "cifratura", "tastiera italiana", "Plasma Setup", "Tumas Benvenuto",
    "Wi-Fi", "Bluetooth", "audio", "microfono", "webcam", "sospensione",
    "luminosità", "secondo schermo", "stampante", "Skanpage", "H.264",
    "riavvio del browser", "Discover", ".exe", "doppio clic",
)
VOCI_PROBLEMI = (
    "Welcome to Plasma Desktop", "Italiano (Italia)", "Íslenska", "0.5_6",
    "Discover", "2 GiB", "3 GiB", "0.1.11", "0.5.3", "0.5.4", "H.265",
    "High 10", "interlacciato", "anti-cheat", "Adobe Creative Cloud",
    "Office", "WinBoat", "Podman", "USB", "NVIDIA", "x86_64", "ARM64",
)
VOCI_NON_PROVATE = ("BitLocker", "RST", "VMD", "scanner", "accelerazione video")


def collegamenti_http(testo):
    return {
        indirizzo.rstrip(".,;:")
        for indirizzo in re.findall(r"https?://[^\s)\]>]+", testo)
    }


class TestGuidaTester(unittest.TestCase):
    def setUp(self):
        for percorso in (GUIDA, PROBLEMI):
            self.assertTrue(percorso.is_file(), f"Documento mancante: {percorso.name}")
        self.guida = GUIDA.read_text(encoding="utf-8")
        self.problemi = PROBLEMI.read_text(encoding="utf-8")

    def corpo_sezione(self, documento, titolo):
        _, intestazione, corpo = documento.partition(f"\n{titolo}\n")
        self.assertTrue(intestazione, f"Intestazione mancante: {titolo}")
        return corpo.split("\n## ", 1)[0]

    def test_titoli_in_ordine(self):
        self.assertRegex(self.guida, r"\A# Guida per i tester\n")
        self.assertEqual(re.findall(r"(?m)^## .+$", self.guida), list(TITOLI_GUIDA))
        self.assertRegex(self.problemi, r"\A# Problemi noti\n")
        self.assertEqual(
            re.findall(r"(?m)^## .+$", self.problemi), list(TITOLI_PROBLEMI)
        )

    def test_versione_dei_problemi_noti(self):
        testa = self.problemi.split("\n## ", 1)[0]
        self.assertIn("0.5.6", testa)

    def test_elenco_delle_prove(self):
        sezione = self.corpo_sezione(self.guida, "## Cosa provare")
        self.assertEqual(re.findall(r"(?m)^### .+$", sezione), list(GRUPPI_PROVE))
        gruppi = sezione.split("\n### ")[1:]
        for gruppo in gruppi:
            with self.subTest(gruppo=gruppo.splitlines()[0]):
                self.assertIn("- [ ] ", gruppo)
        for voce in VOCI_PROVE:
            with self.subTest(voce=voce):
                self.assertIn(voce, sezione)

    def test_comandi(self):
        for comando in COMANDI:
            with self.subTest(comando=comando):
                self.assertIn(comando, self.guida)

    def test_avviso_sul_journal(self):
        sezione = self.corpo_sezione(
            self.guida, "## Raccogliere le informazioni tecniche"
        )
        for voce in ("nome del PC", "nome utente", "reti", "password", "passphrase"):
            with self.subTest(voce=voce):
                self.assertIn(voce, sezione)

    def test_report_prima_dei_comandi(self):
        sezione = self.corpo_sezione(
            self.guida, "## Raccogliere le informazioni tecniche"
        )
        self.assertIn("tumas report", sezione)
        self.assertLess(
            sezione.index("tumas report"), sezione.index("systemctl --failed")
        )
        self.assertIn("non invia", sezione)
        self.assertIn("rileggi", sezione.lower())

    def test_voci_nuove_su_librerie_e_componenti(self):
        sezione = self.corpo_sezione(self.guida, "## Cosa provare")
        programmi = sezione.split("\n### Programmi\n", 1)[1]
        programmi = programmi.split("\n### ", 1)[0]
        aggiornamento = sezione.split("\n### Aggiornamento\n", 1)[1]
        aggiornamento = aggiornamento.split("\n### ", 1)[0]
        for voce in (
            "tumas compat add vcredist", "licenze", "conferma",
            "tumas libs install gtk2", "dopo il riavvio", "tumas libs",
        ):
            with self.subTest(voce=voce):
                self.assertIn(voce, programmi)
        for voce in ("tumas update", "libreria", "dopo il riavvio"):
            with self.subTest(voce=voce):
                self.assertIn(voce, aggiornamento)

    def test_collegamenti_relativi(self):
        for documento, percorso in ((self.guida, GUIDA), (self.problemi, PROBLEMI)):
            for collegamento in re.findall(r"\[[^\]\n]+\]\(([^)\s]+)\)", documento):
                url = urlsplit(collegamento)
                if url.scheme or url.netloc:
                    continue
                with self.subTest(documento=percorso.name, collegamento=collegamento):
                    destinazione = (
                        percorso.parent / unquote(url.path) if url.path else percorso
                    )
                    self.assertTrue(
                        destinazione.is_file(), f"File mancante: {destinazione}"
                    )

    def test_readme_rimanda_ai_documenti(self):
        readme = README.read_text(encoding="utf-8")
        for voce in (
            "[Guida per i tester](docs/GUIDA-TESTER.md)",
            "[Problemi noti](docs/PROBLEMI-NOTI.md)",
            "| `docs/GUIDA-TESTER.md` |",
            "| `docs/PROBLEMI-NOTI.md` |",
        ):
            with self.subTest(voce=voce):
                self.assertIn(voce, readme)

    def test_problemi_noti(self):
        for voce in VOCI_PROBLEMI:
            with self.subTest(voce=voce):
                self.assertIn(voce, self.problemi)
        sezione = self.corpo_sezione(self.problemi, "## Non ancora provato")
        for voce in VOCI_NON_PROVATE:
            with self.subTest(voce=voce):
                self.assertIn(voce, sezione)

    def test_nessun_indirizzo(self):
        consentiti = set()
        for percorso in (RADICE / "docs").rglob("*.md"):
            if percorso in (GUIDA, PROBLEMI):
                continue
            consentiti |= collegamenti_http(percorso.read_text(encoding="utf-8"))
        for documento, percorso in ((self.guida, GUIDA), (self.problemi, PROBLEMI)):
            for collegamento in collegamenti_http(documento):
                with self.subTest(documento=percorso.name, collegamento=collegamento):
                    self.assertIn(collegamento, consentiti)
            with self.subTest(documento=percorso.name):
                self.assertNotRegex(documento, r"[\w.+-]+@[\w-]+\.[\w.-]+")
                self.assertNotRegex(documento, r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
                self.assertNotRegex(documento, r"(?i)\bserver\b")

    def test_nessuna_parola_inventare(self):
        for documento, percorso in ((self.guida, GUIDA), (self.problemi, PROBLEMI)):
            with self.subTest(documento=percorso.name):
                self.assertNotIn("inventare", documento)
