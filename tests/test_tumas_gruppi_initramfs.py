from pathlib import Path
import re
import unittest


RADICE = Path(__file__).resolve().parents[1]
CONF = RADICE / "system_files/usr/lib/dracut/dracut.conf.d/50-tumas-gruppi.conf"
GRUPPI = ("sgx", "audio", "video", "lp", "disk", "kvm")


class TestGruppiInitramfs(unittest.TestCase):
    def test_dracut_installa_il_file_dei_gruppi(self):
        righe = CONF.read_text(encoding="utf-8").splitlines()
        commenti = "\n".join(riga for riga in righe if riga.lstrip().startswith("#"))
        impostazioni = [riga for riga in righe if riga.strip() and not riga.lstrip().startswith("#")]
        self.assertEqual(impostazioni, ['install_items+=" /usr/lib/group "'])
        for gruppo in GRUPPI:
            with self.subTest(gruppo=gruppo):
                self.assertRegex(commenti, rf"\b{gruppo}\b")

    def test_build_controlla_i_gruppi_dopo_lsinitrd(self):
        testo = (RADICE / "build_files/build.sh").read_text(encoding="utf-8")
        sezione = testo.split("\n### 7.", 1)[1].split("\n### 8.", 1)
        self.assertEqual(len(sezione), 2)
        righe = sezione[0].splitlines()
        elenco = righe.index('lsinitrd "/usr/lib/modules/$KVER/initramfs.img" > /tmp/initramfs.txt')
        self.assertIn("grep -q 'usr/lib/group' /tmp/initramfs.txt", righe[elenco + 1:])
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
        self.assertIn("Da provare con la prossima ISO", corretta)
        for errore in ("tmpfiles", "fchmod", "hostnamed", "plasmalogin-helper"):
            self.assertIn(errore, aperta)
        self.assertIn("Fedora Kinoite 45 senza modifiche", " ".join(aperta.split()))


if __name__ == "__main__":
    unittest.main()
