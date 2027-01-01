import re
import unittest
from pathlib import Path
from urllib.parse import unquote, urlsplit


RADICE = Path(__file__).resolve().parents[1]
GUIDA = RADICE / "docs/INSTALLARE-ACCANTO-A-WINDOWS.md"
TITOLO_GIRO = "## Giro 0.5.1 (Fase 5, accanto a Windows)"
TITOLI = (
    "## Prima di iniziare",
    "## Controllare il PC",
    "## Preparare Windows",
    "## Preparare la chiavetta",
    "## Installare",
    "## Dopo l'installazione",
    "## Se qualcosa va storto",
    "## Cosa è stato provato",
)


class TestGuidaAccantoAWindows(unittest.TestCase):
    def setUp(self):
        self.guida = GUIDA.read_text(encoding="utf-8")

    def test_intestazioni_in_ordine(self):
        self.assertEqual(re.findall(r"(?m)^## .+$", self.guida), list(TITOLI))

    def test_avvertenze(self):
        testo = " ".join(self.guida.split())
        for voce in (
            "chiave di ripristino BitLocker", "Avvio rapido", "Non allocato",
            "NON sono stati provati", "64 GB",
        ):
            with self.subTest(voce=voce):
                self.assertIn(voce, testo)
        self.assertRegex(
            testo, r"\*\*Se l'installatore [^.!?]*propone di recuperare spazio, fermati"
        )

    def test_cosa_e_stato_provato(self):
        sezione = self.guida.split("\n## Cosa è stato provato\n", 1)[1]
        testo = " ".join(sezione.split("\n## ", 1)[0].split())
        prove, titolo, resto = testo.partition("**NON sono stati provati**")
        self.assertTrue(titolo)
        for voce in ("11/12/2026", "01/01/2027", "ISO 0.1.11", "ISO 0.5.7", "con cifratura"):
            with self.subTest(voce=voce):
                self.assertIn(voce, prove)
        frase = resto.split(".", 1)[0]
        for voce in ("Windows vero", "PC reale", "BitLocker", "RST", "VMD"):
            with self.subTest(voce=voce):
                self.assertIn(voce, frase)
        self.assertNotIn("cifratura", frase)

    def test_comandi_del_pacchetto_e_del_repository(self):
        sezione = self.guida.split("\n## Controllare il PC\n", 1)[1]
        sezione = sezione.split("\n## ", 1)[0]
        for voce in (
            "strumenti\\controlla-pc.ps1",
            "scripts\\windows\\controlla-pc.ps1",
            "Get-Help .\\strumenti\\controlla-pc.ps1 -Full",
            "Get-Help .\\scripts\\windows\\controlla-pc.ps1 -Full",
        ):
            with self.subTest(voce=voce):
                self.assertIn(voce, sezione)
        self.assertIn("solo per quell'esecuzione", sezione)

    def test_collegamenti_locali_e_ancore(self):
        collegamenti = re.findall(r"\[[^\]\n]+\]\(([^)\s]+)\)", self.guida)
        for ancora in ("dual-boot-con-windows", "copiare-i-file-da-windows-tumas-migra"):
            self.assertIn(f"GUIDA-SISTEMA-INSTALLATO.md#{ancora}", collegamenti)
        for collegamento in collegamenti:
            url = urlsplit(collegamento)
            if url.scheme or url.netloc:
                continue
            with self.subTest(collegamento=collegamento):
                destinazione = GUIDA.parent / unquote(url.path) if url.path else GUIDA
                self.assertTrue(destinazione.is_file(), f"File mancante: {destinazione}")
                if url.fragment:
                    contenuto = destinazione.read_text(encoding="utf-8")
                    titoli = re.findall(r"(?m)^#{1,6} (.+)$", contenuto)
                    ancore = {
                        re.sub(r"[^\w -]", "", titolo.lower()).replace(" ", "-")
                        for titolo in titoli
                    }
                    self.assertIn(unquote(url.fragment), ancore)

    def test_giro_0_5_1_elenca_le_sei_prove(self):
        documento = (RADICE / "docs/windows/DA-CORREGGERE.md").read_text(encoding="utf-8")
        titoli = re.findall(r"(?m)^## .+$", documento)
        self.assertEqual(titoli.count(TITOLO_GIRO), 1)
        indice = titoli.index(TITOLO_GIRO)
        self.assertEqual(titoli[indice - 1:indice + 8], [
            "## Giro 0.4.6 (Fase 4, Windows in macchina virtuale)",
            TITOLO_GIRO,
            "## Giro 0.5.2 (Fase 5, Wine a 32 bit e OneDrive)",
            "## Giro 0.5.3 (Fase 5, codec)",
            "## Giro 0.5.4 (Fase 5, correzione KDE Frameworks)",
            "## Giro 0.5.5 (Fase 5, H.264, scanner e italiano)",
            "## Giro 0.5.6 (Fase 5, accesso, guida dei tester e rapporto)",
            "## Giro 0.5.7 (Fase 5, app complete, Benvenuto corretto e guide)",
            "## Ancora da correggere",
        ])
        sezione = documento.split(f"{TITOLO_GIRO}\n", 1)[1].split("\n## ", 1)[0].strip()
        self.assertEqual(sezione.splitlines()[0], "La versione dell'immagine è 0.5.1.")
        self.assertEqual(len(re.findall(r"(?m)^- ", sezione)), 6)

    def test_soglia_spazio_coerente_con_lo_script(self):
        script = (RADICE / "scripts/windows/controlla-pc.ps1").read_text(encoding="utf-8-sig")
        soglia = re.search(r"\$NonAllocato\s+-ge\s+(\d+)\b", script)
        self.assertIsNotNone(soglia)
        self.assertEqual(soglia.group(1), "64")
        self.assertIn(f"almeno {soglia.group(1)} GB", self.guida)

    def test_collegamenti_alla_guida(self):
        for file in ("README.md", "docs/GUIDA-SISTEMA-INSTALLATO.md"):
            with self.subTest(file=file):
                percorso = RADICE / file
                documento = percorso.read_text(encoding="utf-8")
                sezione = documento.split("\n## Dual boot con Windows\n", 1)[1]
                sezione = sezione.split("\n## ", 1)[0]
                destinazione = GUIDA.relative_to(percorso.parent).as_posix()
                self.assertIn(f"[Installare accanto a Windows]({destinazione})", sezione)
