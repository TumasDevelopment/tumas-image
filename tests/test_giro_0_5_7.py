import re
import unittest
from pathlib import Path


RADICE = Path(__file__).resolve().parents[1]
TITOLO_GIRO = "## Giro 0.5.7 (Fase 5, app complete, Benvenuto corretto e guide)"
SOTTOTITOLO_PROVE = "### Prove riuscite in QEMU il 30/12/2026"


class TestGiro057(unittest.TestCase):
    def setUp(self):
        self.documento = (RADICE / "docs/windows/DA-CORREGGERE.md").read_text(
            encoding="utf-8"
        )

    def sezione(self):
        return self.documento.split(f"{TITOLO_GIRO}\n", 1)[1].split(
            "\n## Ancora da correggere", 1
        )[0]

    def sezione_voci(self):
        return self.sezione().split(f"\n{SOTTOTITOLO_PROVE}\n", 1)[0]

    def test_titolo_unico_e_in_ordine(self):
        titoli = re.findall(r"(?m)^## .+$", self.documento)
        self.assertEqual(titoli.count(TITOLO_GIRO), 1)
        indice = titoli.index(TITOLO_GIRO)
        self.assertEqual(titoli[indice - 1:indice + 2], [
            "## Giro 0.5.6 (Fase 5, accesso, guida dei tester e rapporto)",
            TITOLO_GIRO,
            "## Ancora da correggere",
        ])

    def test_prima_riga_e_la_versione(self):
        prima_riga = next(
            (riga for riga in self.sezione().splitlines() if riga.strip()), ""
        )
        self.assertEqual(prima_riga, "La versione dell'immagine è 0.5.7.")

    def test_elenca_le_quattordici_voci(self):
        sezione = self.sezione_voci()
        self.assertEqual(len(re.findall(r"(?m)^- ", sezione)), 14)
        for voce in (
            "LibreOffice", "Writer", "Calc", "Impress", "Base",
            "Haruna", "VLC", "Gwenview", "Okular",
            "App consigliate", "GIMP", "Thunderbird", "Kdenlive", "Flatseal",
            "ONLYOFFICE",
            "tumas libs list", "java", "opencl", "qt5",
            "docs/GUIDA-SISTEMA-INSTALLATO.md", "Firmware del PC",
            "Stampanti", "Accessibilità", "docs/PROBLEMI-NOTI.md",
            "build.yml", "03:17", "build-disk.yml",
            "Pagine di Tumas Center", "Alto Contrasto",
            "Blocco schermo in automatico", "Menu di avvio",
            "Reti Windows", "Operazioni lunghe", "Servizio `tumasd`",
            "**DirectX nel Wine di sistema**",
        ):
            with self.subTest(voce=voce):
                self.assertIn(voce, sezione)

    def test_ogni_voce_ha_resta_da_provare(self):
        voci = re.findall(r"(?m)^- .+(?:\n  .+)*", self.sezione_voci())
        self.assertEqual(len(voci), 14)
        for voce in voci:
            with self.subTest(voce=voce.splitlines()[0]):
                self.assertIn("Resta da provare", voce)

    def test_prove_in_qemu(self):
        sezione = self.sezione()
        self.assertEqual(self.documento.count(SOTTOTITOLO_PROVE), 1)
        self.assertEqual(sezione.count(SOTTOTITOLO_PROVE), 1)
        prove = sezione.split(f"\n{SOTTOTITOLO_PROVE}\n", 1)[1]
        self.assertIn(
            "Sono prove in macchina virtuale e non sostituiscono quelle su PC reale.",
            prove,
        )
        self.assertNotIn("Resta da provare", prove)

    def test_prove_in_qemu_del_31_dicembre_e_1_gennaio(self):
        titolo = "### Prove riuscite in QEMU dal 31/12/2026 al 01/01/2027"
        self.assertEqual(self.documento.splitlines().count(titolo), 1)

        sezione = self.sezione().splitlines()
        self.assertIn(titolo, sezione)
        indice = sezione.index(titolo)
        self.assertLess(sezione.index(SOTTOTITOLO_PROVE), indice)
        prove = re.split(
            r"(?m)^### ", "\n".join(sezione[indice + 1:]), maxsplit=1
        )[0]
        self.assertEqual(
            prove.strip().splitlines()[0],
            "Sono prove in macchina virtuale e non sostituiscono quelle su PC reale.",
        )

        intestazioni = re.findall(r"(?m)^- \*\*(.+?)\*\*:", prove)
        giri = {
            giro
            for intestazione in intestazioni
            for giro in intestazione.split(" e ")
        }
        for giro in (
            "0.2.1", "0.2.2", "0.2.3", "0.3", "0.4.1", "0.4.2", "0.4.3",
            "0.4.4", "0.4.5", "0.4.6", "0.5.2", "0.5.3", "0.5.5", "0.5.6",
        ):
            with self.subTest(giro=giro):
                self.assertIn(giro, giri)

        introduzione = self.documento.split("\n## ", 1)[0]
        date = re.findall(r"(?m)^Ultimo aggiornamento: (.+)$", introduzione)
        self.assertEqual(date, ["01/01/2027"])

    def test_nessun_comando_vecchio(self):
        testo = " ".join(self.documento.split())
        for comando in (
            r"tumas versione\b",
            r"tumas stato\b",
            r"tumas theme elenco\b",
            r"tumas theme avvio\b",
            r"tumas compat stato\b",
            r"tumas compat lista\b",
            r"tumas migra\b",
            r"tumas migra trova\b",
            r"tumas migra copia --da CARTELLA --prova\b",
            r"--prova\b",
            r"--cartelle documenti\b",
            r"tumas migra copia --onedrive --prova\b",
        ):
            with self.subTest(comando=comando):
                self.assertIsNone(re.search(comando, testo))
        self.assertIn("Tumas Migra", testo)

    def test_nessun_comando_di_installazione(self):
        self.assertNotRegex(
            self.sezione(),
            r"(?i)rpmfusion|rpm fusion|dnf install|rpm-ostree install|flatpak install",
        )
