import re
import subprocess
import tempfile
import tomllib
import unittest
from pathlib import Path


RADICE = Path(__file__).resolve().parents[1]
MARCATORE = "# Updated by bootc-fstab-edit.service"
ANACONDA = "# Created by anaconda"
VOCE_RADICE = "UUID=abcd / btrfs subvol=root,compress=zstd:1 0 0"
COMMENTO_ROOT = (
    "# Tumas OS: radice composefs montata da ostree-prepare-root (systemd-remount-fs)"
)
BOOT = "UUID=boot /boot ext4 defaults 1 2"
SWAP = "UUID=swap none swap defaults 0 0"


class TestFstabMarcatoreBootc(unittest.TestCase):
    def setUp(self):
        self.iso = (RADICE / "disk_config/iso.toml").read_text(encoding="utf-8")
        dati = tomllib.loads(self.iso)
        self.kickstart = dati["customizations"]["installer"]["kickstart"]["contents"]

    def trasforma(self, fstab):
        blocco = re.search(
            r"^if awk '([^']+)' /etc/fstab > /tmp/fstab\.tumas && test -s "
            r"/tmp/fstab\.tumas; then\n  cat /tmp/fstab\.tumas > /etc/fstab\nfi\n"
            r"rm -f /tmp/fstab\.tumas$",
            self.kickstart,
            re.MULTILINE,
        )
        self.assertIsNotNone(blocco, "Blocco awk dell'fstab assente dal kickstart")
        with tempfile.TemporaryDirectory() as cartella:
            file = Path(cartella) / "fstab"
            file.write_text(fstab, encoding="utf-8")
            return subprocess.run(
                ["awk", blocco.group(1), str(file)],
                check=True,
                capture_output=True,
                text=True,
                encoding="utf-8",
            ).stdout

    def test_radice_attiva_di_anaconda(self):
        fstab = f"{ANACONDA}\n\n{VOCE_RADICE}\n  {BOOT}\n{SWAP}\n"
        atteso = (
            f"{ANACONDA}\n\n{COMMENTO_ROOT}\n{MARCATORE}\n"
            f"# {VOCE_RADICE}\n  {BOOT}\n{SWAP}\n"
        )
        self.assertEqual(self.trasforma(fstab), atteso)

    def test_fstab_gia_sistemato(self):
        fstab = f"{ANACONDA}\n{MARCATORE}\n# {VOCE_RADICE}\n{BOOT}\n{SWAP}\n"
        self.assertEqual(self.trasforma(fstab), fstab)

    def test_fstab_senza_radice(self):
        fstab = f"{ANACONDA}\n{BOOT}\n# Swap\n{SWAP}\n"
        self.assertEqual(self.trasforma(fstab), fstab)

    def test_marcatore_dopo_la_radice(self):
        for marcatore in (MARCATORE, f" \t{MARCATORE}  \t"):
            with self.subTest(marcatore=marcatore):
                fstab = f"{ANACONDA}\n{VOCE_RADICE}\n{BOOT}\n{marcatore}\n{SWAP}\n"
                atteso = (
                    f"{ANACONDA}\n{COMMENTO_ROOT}\n# {VOCE_RADICE}\n"
                    f"{BOOT}\n{marcatore}\n{SWAP}\n"
                )
                self.assertEqual(self.trasforma(fstab), atteso)

    def test_fstab_con_solo_commenti_e_swap(self):
        for fine in ("", "\n"):
            with self.subTest(fine=fine):
                fstab = f"{ANACONDA}\n# Swap\n{SWAP}{fine}"
                self.assertEqual(self.trasforma(fstab), fstab)

    def test_kickstart_e_documentazione(self):
        self.assertIn(MARCATORE, self.iso)
        self.assertIn(
            "bootc switch --mutate-in-place --enforce-container-sigpolicy "
            "--transport registry ghcr.io/tumasdevelopment/tumas-os:latest",
            self.kickstart.splitlines(),
        )
        self.assertIn("vconsole.keymap=it", self.kickstart)
        documento = (RADICE / "docs/windows/DA-CORREGGERE.md").read_text(encoding="utf-8")
        self.assertIn(
            '### Avviso "fstab has been modified" a ogni comando bootc',
            documento.splitlines(),
        )
