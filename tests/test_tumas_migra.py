import re
import unittest
from pathlib import Path


RADICE = Path(__file__).resolve().parents[1]
TITOLO_GUIDA = "## Copiare i file da Windows (Tumas Migra)"
TITOLO_GIRO = "## Giro 0.4.5 (Fase 4, Tumas Migra)"
VOCE_README = "- **Tumas Migra**"
ANCORA_GUIDA = "copiare-i-file-da-windows-tumas-migra"


class TestTumasMigra(unittest.TestCase):
    def leggi(self, percorso):
        return (RADICE / percorso).read_text(encoding="utf-8")

    def verifica_contenuto(self, testo, frammenti):
        testo = " ".join(testo.split())
        for frammento in frammenti:
            with self.subTest(frammento=frammento):
                self.assertIn(frammento, testo)

    def test_controlli_della_build(self):
        build = self.leggi("build_files/build.sh").replace("\\\n", " ")
        _, controlli, _ = re.split(r"(?m)^### (?:10|11)\. .+$", build, maxsplit=2)
        build = "\n".join(
            riga for riga in build.splitlines() if not riga.lstrip().startswith("#")
        )
        verifica_rpm = (
            r"(?m)^if ! rpm -q udisks2 xdg-user-dirs ntfs-3g; "
            r"then [^\n]*exit 1; fi$"
        )
        self.assertEqual(len(re.findall(verifica_rpm, build)), 1)
        blocco_migra = controlli.split(
            "# Verifica il caricamento all'avvio, i permessi di /dev/ntsync", 1
        )[0].split("if ! grep -qx 'DefaultZone=FedoraWorkstation'", 1)[1]
        blocco_migra = "\n".join(
            riga for riga in blocco_migra.splitlines() if not riga.lstrip().startswith("#")
        )
        self.assertRegex(blocco_migra, verifica_rpm)
        self.assertRegex(
            blocco_migra,
            r'(?m)^if ! modulo_ntfs3=\$\(find "/usr/lib/modules/\$KVER" -type f '
            r"-name 'ntfs3\.ko\*' -print -quit\) "
            r'\|\| \[\[ -z "\$modulo_ntfs3" \]\]; then\n'
            r'    echo "ERRORE: [^\n]+" >&2\n'
            r'    exit 1\nfi$',
        )
        self.assertIn("test -x /usr/bin/tumas", controlli.splitlines())
        self.assertEqual(build.splitlines().count("test -x /usr/bin/tumas"), 1)

    def test_guida_descrive_la_copia(self):
        guida = self.leggi("docs/GUIDA-SISTEMA-INSTALLATO.md")
        titoli = re.findall(r"(?m)^## .+$", guida)
        self.assertEqual(titoli.count(TITOLO_GUIDA), 1)
        indice = titoli.index(TITOLO_GUIDA)
        self.assertEqual(titoli[indice - 1:indice + 2], [
            "## Dual boot con Windows", TITOLO_GUIDA, "## Reti Windows",
        ])
        sezione = guida.split(f"\n{TITOLO_GUIDA}\n", 1)[1].split("\n## ", 1)[0]
        self.verifica_contenuto(sezione, (
            "tumas migrate find", "tumas migrate copy --from", "--dry-run",
            "--folders", "udisksctl mount -b PERCORSO -o ro", "BitLocker",
            "chiave di ripristino", "Scrivania", "Documenti", "Immagini", "Musica",
            "Video", "Scaricati", "non sovrascrive mai", "collegamenti simbolici",
            "desktop.ini", "thumbs.db", "OneDrive", "impostazioni di Windows",
            "programmi", "powercfg /h off", "Avvio rapido", "spazio libero",
        ))

    def test_readme_presenta_tumas_migra(self):
        readme = self.leggi("README.md")
        self.assertEqual(len(re.findall(r"(?m)^" + re.escape(VOCE_README), readme)), 1)
        elenco = readme.split("\n## Cosa cambia rispetto a Fedora Kinoite\n", 1)[1]
        elenco, firma, _ = elenco.partition("\n### Cambiare la chiave di firma\n")
        self.assertTrue(firma)
        voci = re.findall(r"(?m)^- \*\*([^*]+)\*\*", elenco)
        self.assertEqual(voci[-3:], ["Reti Windows", "Tumas Migra", "Windows in macchina virtuale"])
        voce = elenco.split(f"\n{VOCE_README}:", 1)[1].split("\n- ", 1)[0]
        self.verifica_contenuto(voce, (
            "tumas migrate find", "tumas migrate copy --from CARTELLA --dry-run",
            "tumas migrate copy --from CARTELLA",
            "Scrivania, Documenti, Immagini, Musica, Video e Scaricati",
            "Non sovrascrive mai", "collegamenti",
            f"docs/GUIDA-SISTEMA-INSTALLATO.md#{ANCORA_GUIDA}",
        ))

    def test_giro_0_4_5_elenca_le_sette_prove(self):
        documento = self.leggi("docs/windows/DA-CORREGGERE.md")
        titoli = re.findall(r"(?m)^## .+$", documento)
        self.assertEqual(titoli.count(TITOLO_GIRO), 1)
        indice = titoli.index(TITOLO_GIRO)
        self.assertEqual(titoli[indice - 1:indice + 10], [
            "## Giro 0.4.4 (Fase 4, reti Windows)", TITOLO_GIRO,
            "## Giro 0.4.6 (Fase 4, Windows in macchina virtuale)",
            "## Giro 0.5.1 (Fase 5, accanto a Windows)",
            "## Giro 0.5.2 (Fase 5, Wine a 32 bit e OneDrive)",
            "## Giro 0.5.3 (Fase 5, codec)",
            "## Giro 0.5.4 (Fase 5, correzione KDE Frameworks)",
            "## Giro 0.5.5 (Fase 5, H.264, scanner e italiano)",
            "## Giro 0.5.6 (Fase 5, accesso, guida dei tester e rapporto)",
            "## Giro 0.5.7 (Fase 5, app complete, Benvenuto corretto e guide)",
            "## Ancora da correggere",
        ])
        sezione = documento.split(f"\n{TITOLO_GIRO}\n\n", 1)[1].split("\n## ", 1)[0]
        self.assertTrue(sezione.startswith("La versione dell'immagine è 0.4.5.\n"))
        self.assertEqual(len(re.findall(r"(?m)^- ", sezione)), 7)
        self.verifica_contenuto(sezione, (
            "udisks2", "xdg-user-dirs", "ntfs-3g", "ntfs3", "tumas migrate find",
            "tumas migrate copy --from CARTELLA --dry-run", "udisksctl mount -b PERCORSO -o ro",
            "BitLocker", "Già presenti", "Saltati", "desktop.ini", "thumbs.db",
            "--folders documents", "powercfg /h off",
            f"../GUIDA-SISTEMA-INSTALLATO.md#{ANCORA_GUIDA}",
        ))

    def test_versione_0_5_7(self):
        for percorso, riga in (
            ("image-template.env", 'VERSIONE_TUMAS="0.5.7"'),
            ("Containerfile", "ARG VERSIONE_TUMAS=0.5.7"),
            ("build_files/build.sh", 'VERSIONE_TUMAS="${VERSIONE_TUMAS:-0.5.7}"'),
            ("scripts/windows/costruisci-iso.sh",
             '# L\'etichetta vale per esempio "0.5.7.AAAAMMGG": versione e data della costruzione.'),
        ):
            with self.subTest(percorso=percorso):
                contenuto = self.leggi(percorso)
                self.assertIn(riga, contenuto.splitlines())
                if percorso == "build_files/build.sh":
                    self.assertNotRegex(contenuto, r"(?m)^VERSIONE_TUMAS=.*0\.5\.6")
                else:
                    self.assertNotIn("0.5.6", contenuto)
        readme = self.leggi("README.md")
        self.assertRegex(readme, r'(?m)^- \*\*Identità\*\*: "Tumas OS 0\.5\.7 Alpha"')
        self.assertNotIn("0.5.6", readme)
