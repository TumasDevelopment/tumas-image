import shutil
import subprocess
import unittest
from pathlib import Path


RADICE = Path(__file__).resolve().parents[1]
CONFIGURAZIONE = "/usr/lib/bootupd/grub2-static/configs.d/35_tumas-windows.cfg"


class TestTumasWindowsAvvio(unittest.TestCase):
    def setUp(self):
        self.percorso = RADICE / f"system_files{CONFIGURAZIONE}"
        self.configurazione = self.percorso.read_text(encoding="utf-8")

    def test_voce_solo_su_efi_con_windows(self):
        righe = [
            riga for riga in self.configurazione.splitlines()
            if riga.strip() and not riga.lstrip().startswith("#")
        ]
        self.assertEqual(righe, [
            'if [ "$grub_platform" = "efi" ]; then',
            "    search --no-floppy --file --set=tumas_windows /EFI/Microsoft/Boot/bootmgfw.efi",
            '    if [ -n "$tumas_windows" ]; then',
            '        if [ -z "$timeout" -o "$timeout" -lt 5 ]; then',
            "            set timeout=5",
            "        fi",
            "        set timeout_style=menu",
            '        menuentry "Windows" --class windows --id=tumas-windows {',
            "            search --no-floppy --file --set=root /EFI/Microsoft/Boot/bootmgfw.efi",
            "            chainloader /EFI/Microsoft/Boot/bootmgfw.efi",
            "        }",
            "    fi",
            "fi",
        ])

    def test_commenti_in_italiano(self):
        commenti = [
            riga.lstrip()[1:].strip() for riga in self.configurazione.splitlines()
            if riga.lstrip().startswith("#")
        ]
        self.assertIn("Voce di Windows nel menu di avvio. bootupd unisce questo file al grub.cfg", commenti)
        self.assertIn("Con Secure Boot attivo il file di Windows è firmato da Microsoft.", commenti)

    def test_assenza_di_dischi_fissi(self):
        self.assertNotIn("hd0", self.configurazione)
        self.assertNotIn("(hd", self.configurazione)

    def test_assenza_di_operatori_shell(self):
        self.assertNotIn("||", self.configurazione)
        self.assertNotIn("&&", self.configurazione)

    @unittest.skipUnless(shutil.which("grub2-script-check"), "grub2-script-check non disponibile")
    def test_sintassi_grub(self):
        esito = subprocess.run(
            ["grub2-script-check", self.percorso], capture_output=True, text=True
        )
        self.assertEqual(esito.returncode, 0, esito.stderr)

    def test_controlli_della_build(self):
        build = (RADICE / "build_files/build.sh").read_text(encoding="utf-8")
        sezione = build.split("\n### 10. Controlli", 1)[1].split("\n### 11.", 1)[0]
        righe = sezione.splitlines()
        inizio = righe.index("test -x /usr/bin/gamemoded") + 1
        self.assertEqual(righe[inizio:inizio + 5], [
            "# La voce di Windows nel menu di avvio, solo se Windows è installato.",
            f"test -f {CONFIGURAZIONE}",
            f"grep -qF 'bootmgfw.efi' {CONFIGURAZIONE}",
            f"grep -qF 'chainloader' {CONFIGURAZIONE}",
            f"grub2-script-check {CONFIGURAZIONE}",
        ])
