import json
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


RADICE = Path(__file__).resolve().parents[1]
SCRIPT = RADICE / "scripts" / "windows" / "controlla-pc.ps1"
POWERSHELL = shutil.which("pwsh") or shutil.which("powershell.exe")
CONTROLLI = (
    "Avvio", "Disco di sistema", "Controller dei dischi", "Avvio rapido",
    "BitLocker", "Spazio", "RAM", "Processore",
)
ESITI = ("OK", "ATTENZIONE", "NO", "NON VERIFICABILE")
CONSIGLIO_ADMIN = "Non verificabile: riapri il terminale come amministratore"
ESITO_PRONTO = "pronto"
VERBI_APPROVATI = {
    "Get", "Test", "ConvertTo", "Format", "Write", "Read", "Import", "Join",
    "Split", "Measure", "Select", "Where", "Sort", "Out",
}


class TestControllaPcWindows(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.testo = SCRIPT.read_text(encoding="utf-8-sig")

    def test_codifica(self):
        dati = SCRIPT.read_bytes()
        self.assertTrue(dati.startswith(b"\xef\xbb\xbf"))
        dati.decode("utf-8")

    def test_sola_lettura(self):
        self.assertNotRegex(
            self.testo,
            r"(?i)\b(?:Set|Resize|Remove|Disable|Suspend)-"
            r"|\b(?:New-Partition|bcdedit|diskpart|Invoke-Expression|"
            r"Invoke-WebRequest|Start-Process)\b|\breg(?:\.exe)?[ \t]+add\b"
            r"|#requires\b",
        )
        for comando in re.finditer(r"(?i)\bmanage-bde(?:\.exe)?\b", self.testo):
            with self.subTest(posizione=comando.start()):
                self.assertRegex(self.testo[comando.end():], r"(?i)^[ \t]+-status(?![\w-])")

    def test_privacy(self):
        self.assertNotRegex(
            self.testo,
            r"(?i)COMPUTERNAME|USERNAME|SerialNumber|RecoveryPassword|KeyProtector",
        )

    def test_controlli_esiti_e_consigli(self):
        for nome in CONTROLLI:
            with self.subTest(controllo=nome):
                self.assertIn(f"Get-Controllo '{nome}' ", self.testo)
        for esito in ESITI:
            with self.subTest(esito=esito):
                self.assertIn(f"'{esito}'", self.testo)
        self.assertRegex(self.testo, r"\bGet-BitLockerVolume\s+-MountPoint\b")
        self.assertIn("  Consiglio: ", self.testo)
        self.assertIn(CONSIGLIO_ADMIN, self.testo)

    def test_aiuto_e_funzioni(self):
        aiuto = re.match(r"<#(.*?)#>", self.testo, re.DOTALL)
        self.assertIsNotNone(aiuto)
        for sezione in (".SYNOPSIS", ".DESCRIPTION", ".PARAMETER Simula", ".EXAMPLE"):
            self.assertIn(sezione, aiuto[1])
        self.assertIn("-Simula", aiuto[1])
        self.assertRegex(self.testo, r"(?s)\bparam\s*\(.*?\[string\]\$Simula\b")
        funzioni = re.findall(r"(?im)^\s*function\s+([^\s({]+)", self.testo)
        self.assertTrue(
            {"Get-SpazioNonAllocatoGb", "Get-EsitoSpazio", "Get-EsitoFinale"}
            .issubset(funzioni)
        )
        for funzione in funzioni:
            with self.subTest(funzione=funzione):
                self.assertIn(funzione.split("-", 1)[0], VERBI_APPROVATI)

    def test_esito_predefinito(self):
        riepilogo = re.search(
            r"(?ms)^function Get-EsitoFinale\b.*?^    return '([^']+)'\n^}",
            self.testo,
        )
        self.assertIsNotNone(riepilogo)
        self.assertEqual(riepilogo[1], ESITO_PRONTO)


@unittest.skipUnless(POWERSHELL, "PowerShell non disponibile")
class TestSimulazionePcWindows(unittest.TestCase):
    def verifica_simulazione(
        self, esito_finale, *, codice=0, esiti=None, testo_atteso=(), **variazioni
    ):
        dati = {
            "firmware": "UEFI",
            "secure_boot": True,
            "disco": {
                "gpt": True,
                "dimensione_gb": 500,
                "partizioni": [
                    {"inizio_gb": 0, "fine_gb": 0.25},
                    {"inizio_gb": 20, "fine_gb": 319.75},
                ],
            },
            "controller": ["Controller SATA di prova"],
            "avvio_rapido": False,
            "bitlocker": "spento",
            "unita_sistema": {"libera_gb": 100},
            "ram_gb": 16,
            "cpu": "x86_64",
        }
        dati.update(variazioni)
        with tempfile.TemporaryDirectory() as cartella:
            simulazione = Path(cartella) / "pc-prova.json"
            simulazione.write_text(json.dumps(dati), encoding="utf-8")
            processo = subprocess.run(
                [POWERSHELL, "-NoProfile", "-NonInteractive", "-ExecutionPolicy",
                 "Bypass", "-File", str(SCRIPT), "-Simula", str(simulazione)],
                capture_output=True, encoding="utf-8", errors="replace", timeout=30,
            )
        self.assertEqual(processo.returncode, codice, processo.stdout + processo.stderr)
        self.assertEqual(processo.stderr, "")
        righe = processo.stdout.splitlines()
        self.assertEqual(righe[-1:], [f"Esito: {esito_finale}"])
        self.assertEqual(len(righe), 2 * len(CONTROLLI) + 1, processo.stdout)
        for i, nome in enumerate(CONTROLLI):
            with self.subTest(controllo=nome):
                esito = (esiti or {}).get(nome, "OK")
                self.assertRegex(righe[2 * i], rf"^{nome}: {esito} - \S")
                self.assertRegex(righe[2 * i + 1], r"^  Consiglio: \S")
                if esito == "NON VERIFICABILE":
                    self.assertIn(CONSIGLIO_ADMIN, righe[2 * i + 1])
        for frammento in testo_atteso:
            self.assertIn(frammento, processo.stdout)

    def test_pronto(self):
        self.verifica_simulazione(ESITO_PRONTO, testo_atteso=("200 GB", "100 GB"))

    def test_pronto_con_avvisi(self):
        self.verifica_simulazione(
            "pronto con avvisi",
            disco={"gpt": True, "dimensione_gb": 500,
                   "partizioni": [{"inizio_gb": 0, "fine_gb": 400}]},
            avvio_rapido=True, bitlocker="attivo",
            controller=["Controller SATA di prova", "Intel RST VMD Controller"],
            ram_gb=4,
            esiti=dict.fromkeys(("Controller dei dischi", "Avvio rapido", "BitLocker", "RAM"),
                                "ATTENZIONE"),
            testo_atteso=("100 GB", "powercfg /h off", "chiave di ripristino"),
        )

    def test_non_pronto(self):
        self.verifica_simulazione(
            "non pronto", codice=1, firmware="BIOS", secure_boot=False,
            disco={"gpt": False, "dimensione_gb": 500,
                   "partizioni": [{"inizio_gb": 0, "fine_gb": 490}]},
            bitlocker="attivo", unita_sistema={"libera_gb": 20},
            esiti={"Avvio": "NO", "Disco di sistema": "NO",
                   "Spazio": "NO", "BitLocker": "ATTENZIONE"},
            testo_atteso=("10 GB", "20 GB"),
        )

    def test_controllo_incompleto(self):
        self.verifica_simulazione(
            "controllo incompleto", secure_boot=None, bitlocker="sconosciuto",
            disco={"gpt": None, "dimensione_gb": 500,
                   "partizioni": [{"inizio_gb": 0, "fine_gb": 300}]},
            avvio_rapido=True,
            esiti={"Avvio": "NON VERIFICABILE", "Disco di sistema": "NON VERIFICABILE",
                   "Avvio rapido": "ATTENZIONE", "BitLocker": "NON VERIFICABILE"},
            testo_atteso=("200 GB",),
        )

    def test_soglie_spazio(self):
        casi = (
            (64, 0, ESITO_PRONTO, "OK", 0),
            (63, 84, "pronto con avvisi", "ATTENZIONE", 0),
            (63, 83, "non pronto", "NO", 1),
        )
        for non_allocato, libero, finale, esito, codice in casi:
            with self.subTest(non_allocato=non_allocato, libero=libero):
                self.verifica_simulazione(
                    finale, codice=codice, esiti={"Spazio": esito},
                    disco={"gpt": True, "dimensione_gb": 500,
                           "partizioni": [{"inizio_gb": 0, "fine_gb": 500 - non_allocato}]},
                    unita_sistema={"libera_gb": libero},
                    testo_atteso=("Gestione disco",) if esito == "ATTENZIONE" else (),
                )

    def test_architettura_incompatibile_e_controlli_sconosciuti(self):
        self.verifica_simulazione(
            "non pronto", codice=1, cpu="arm64", ram_gb=3,
            controller=None, avvio_rapido=None,
            esiti={"Controller dei dischi": "NON VERIFICABILE",
                   "Avvio rapido": "NON VERIFICABILE", "RAM": "NO", "Processore": "NO"},
        )
