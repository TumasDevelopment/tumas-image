from pathlib import Path
import re
import unittest


RADICE = Path(__file__).resolve().parents[1]
SORGENTE_LAYOUT = "/usr/share/tumas/plasma/tumas-layout.js"
PERCORSO_LAYOUT = "contents/layouts/org.kde.plasma.desktop-layout.js"


class TestTumasLayout(unittest.TestCase):
    def setUp(self):
        self.layout = (RADICE / f"system_files{SORGENTE_LAYOUT}").read_text(
            encoding="utf-8"
        )
        self.build = (RADICE / "build_files/build.sh").read_text(encoding="utf-8")

    def test_pannello_in_basso_fluttuante_centrato_e_adattato_al_contenuto(self):
        self.assertEqual(self.layout.count("new Panel"), 1)
        righe = self.layout.splitlines()
        for impostazione in (
            'panel.location = "bottom"',
            "panel.floating = true",
            'panel.alignment = "center"',
            'panel.lengthMode = "fit"',
            "panel.height = 2 * Math.ceil(gridUnit * 2.5 / 2)",
        ):
            with self.subTest(impostazione=impostazione):
                self.assertIn(impostazione, righe)

    def test_ordine_dei_widget_e_icona_start(self):
        self.assertEqual(re.findall(r'panel\.addWidget\("([^"]+)"\)', self.layout), [
            "org.kde.plasma.kickoff",
            "org.kde.plasma.icontasks",
            "org.kde.plasma.marginsseparator",
            "org.kde.plasma.kimpanel",
            "org.kde.plasma.systemtray",
            "org.kde.plasma.digitalclock",
        ])
        self.assertIn(
            'var kickoff = panel.addWidget("org.kde.plasma.kickoff")\n'
            'kickoff.currentConfigGroup = ["General"]\n'
            'kickoff.writeConfig("icon", "tumas-os")',
            self.layout,
        )

    def test_kimpanel_solo_per_le_lingue_previste(self):
        self.assertIn(
            'var langIds = ["as", "bn", "bo", "brx", "doi", "gu", "hi", "ja", "kn", '
            '"ko", "kok", "ks", "lep", "mai", "ml", "mni", "mr", "ne", "or", "pa", '
            '"sa", "sat", "sd", "si", "ta", "te", "th", "ur", "vi", "zh_CN", "zh_TW"]',
            self.layout.splitlines(),
        )
        self.assertIn(
            'if (langIds.indexOf(languageId) != -1) {\n'
            '    panel.addWidget("org.kde.plasma.kimpanel")\n'
            '}',
            self.layout,
        )
        self.assertNotIn("Qt.", self.layout)

    def test_sfondo_per_tutti_i_desktop_dell_attivita_corrente(self):
        self.assertIn(
            'var desks = desktopsForActivity(currentActivity())\n'
            'for (var i = 0; i < desks.length; i++) {\n'
            '    desks[i].wallpaperPlugin = "org.kde.image"\n'
            '}',
            self.layout,
        )

    def test_layout_senza_widget_esclusi_o_rinvio_al_modello(self):
        for voce in ("org.kde.plasma.pager", "org.kde.plasma.showdesktop", "loadTemplate("):
            with self.subTest(voce=voce):
                self.assertNotIn(voce, self.layout)

    def test_installazione_del_layout_prima_delle_copie_dei_temi(self):
        righe = self.build.split("\n### 5.", 1)[1].split("\n### 6.", 1)[0].splitlines()
        destinazione = f'"$LNF/{PERCORSO_LAYOUT}"'
        creazione = righe.index(
            'cp -a /usr/share/plasma/look-and-feel/org.fedoraproject.fedora.desktop "$LNF"'
        )
        installazione = righe.index(f"install -m644 {SORGENTE_LAYOUT} {destinazione}")
        temi = righe.index("TEMI_GLOBALI=(")
        self.assertLess(creazione, installazione)
        self.assertLess(installazione, temi)
        controlli = righe[installazione + 1:temi]
        self.assertIn(f"grep -qF 'panel.floating' {destinazione}", controlli)
        self.assertIn(f"grep -qF 'org.kde.plasma.icontasks' {destinazione}", controlli)
        self.assertIn(f"if grep -q 'loadTemplate(' {destinazione}; then false; fi", controlli)

    def test_controllo_del_layout_nelle_copie_dei_temi(self):
        sezione = self.build.split("\n### 5.", 1)[1].split("\n### 6.", 1)[0]
        righe = sezione.splitlines()
        inizio = righe.index("installa_tema_globale() {") + 1
        comandi = righe[inizio:righe.index("}", inizio)]
        copia = comandi.index('    cp -a "$LNF" "$dest"')
        controllo = f'    cmp -s "$LNF/{PERCORSO_LAYOUT}" "$dest/{PERCORSO_LAYOUT}"'
        self.assertIn(controllo, comandi[copia + 1:])

    def test_file_di_sistema_copiati_nella_sezione_due_prima_della_cinque(self):
        prima_della_cinque = self.build.split("\n### 5.", 1)[0]
        sezione_due = prima_della_cinque.split("\n### 2.", 1)[1].split("\n### 3.", 1)[0]
        self.assertIn("cp -avf /ctx/system_files/. /", sezione_due.splitlines())


if __name__ == "__main__":
    unittest.main()
