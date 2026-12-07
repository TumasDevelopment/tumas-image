from pathlib import Path
import re
import unittest


RADICE = Path(__file__).resolve().parents[1]
CONF = RADICE / "system_files/usr/lib/dracut/dracut.conf.d/50-tumas-gruppi.conf"
GRUPPI = ("input", "video", "render", "sgx", "audio", "lp", "disk", "kvm")


class TestGruppiInitramfs(unittest.TestCase):
    def test_dracut_installa_il_file_dei_gruppi(self):
        righe = CONF.read_text(encoding="utf-8").splitlines()
        commenti = "\n".join(riga for riga in righe if riga.lstrip().startswith("#"))
        impostazioni = [riga for riga in righe if riga.strip() and not riga.lstrip().startswith("#")]
        self.assertEqual(impostazioni, [
            'install_items+=" /usr/lib/group /etc/nsswitch.conf /etc/authselect/nsswitch.conf "',
        ])
        self.assertIn("nsswitch.conf", commenti)
        self.assertIn("altfiles", commenti)
        self.assertIn("authselect", commenti)
        self.assertIn("collegamento", commenti)
        for gruppo in GRUPPI:
            with self.subTest(gruppo=gruppo):
                self.assertRegex(commenti, rf"\b{gruppo}\b")

    def test_build_controlla_i_gruppi_dopo_lsinitrd(self):
        testo = (RADICE / "build_files/build.sh").read_text(encoding="utf-8")
        sezione = testo.split("\n### 7.", 1)[1].split("\n### 8.", 1)
        self.assertEqual(len(sezione), 2)
        righe = sezione[0].splitlines()
        elenco = righe.index('lsinitrd "/usr/lib/modules/$KVER/initramfs.img" > /tmp/initramfs.txt')
        posizione = elenco
        for comando in (
            "grep -q 'usr/lib/group' /tmp/initramfs.txt",
            "grep -q 'etc/nsswitch.conf' /tmp/initramfs.txt",
            'lsinitrd -f etc/authselect/nsswitch.conf "/usr/lib/modules/$KVER/initramfs.img" > /tmp/nsswitch.txt',
            "grep -q '^group:.*altfiles' /tmp/nsswitch.txt",
            "grep -q 'usr/share/plymouth/themes/tumas-it/throbber-0060.png' /tmp/initramfs.txt",
        ):
            posizione = righe.index(comando, posizione + 1)
        self.assertNotIn("lsinitrd -f etc/nsswitch.conf ", testo)
        self.assertIn(
            'DRACUT_NO_XATTR=1 dracut --reproducible --add ostree --no-hostonly --kver "$KVER" \\',
            righe[:elenco],
        )

    def test_documento_distingue_la_correzione_dagli_errori_aperti(self):
        testo = (RADICE / "docs/windows/DA-CORREGGERE.md").read_text(encoding="utf-8")

        def voce(titolo):
            intestazione = f"\n### {titolo}\n"
            self.assertIn(intestazione, testo)
            return re.split(r"^#{1,3} ", testo.split(intestazione, 1)[1], maxsplit=1, flags=re.M)[0]

        corretta = voce("Gruppi di sistema nell'initramfs (errori udev nel journal)")
        aperta = voce("Errori nel journal")
        for gruppo in GRUPPI:
            with self.subTest(gruppo=gruppo):
                self.assertRegex(corretta, rf"\b{gruppo}\b")
                self.assertNotRegex(aperta, rf"\b{gruppo}\b")
        for dettaglio in (
            "Provato: NON basta", "nsswitch.conf", "altfiles", "authselect", "collegamento",
            "Verificato", "07/12/2026", "c808d33", "0 righe",
            "journalctl -b -p err", "Failed to resolve group",
        ):
            self.assertIn(dettaglio, corretta)
        self.assertNotIn("Da provare con la prossima ISO", corretta)
        self.assertNotIn("Failed to resolve group", aperta)
        for errore in ("TDX", "tmpfiles", "fchmod", "hostnamed", "plasmalogin-helper"):
            self.assertIn(errore, aperta)
        self.assertIn("Fedora Kinoite 45 senza modifiche", " ".join(aperta.split()))


if __name__ == "__main__":
    unittest.main()
