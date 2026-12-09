from pathlib import Path
import re
import unittest


RADICE = Path(__file__).resolve().parents[1]
CICLO_TEMI_GLOBALI = 'for riga in "${TEMI_GLOBALI[@]}"; do'


class TestPlymouthInitramfs(unittest.TestCase):
    def setUp(self):
        testo = (RADICE / "build_files/build.sh").read_text(encoding="utf-8")
        self.avvio = testo.split("\n### 7.", 1)[1].split("\n### 8.", 1)[0].splitlines()
        blocco = re.search(r"^TEMI_GLOBALI=\(\n(.*?)^\)$", testo, re.M | re.S)
        self.assertIsNotNone(blocco)
        self.id_globali = re.findall(r'^\s*"([^|"]+)\|', blocco[1], re.M)
        self.assertTrue(self.id_globali)

    def test_dracut_installa_i_file_di_tutti_i_temi(self):
        self.assertNotIn("tumas-it", self.id_globali)
        dracut = self.avvio.index(
            'DRACUT_NO_XATTR=1 dracut --reproducible --add ostree --no-hostonly --kver "$KVER" \\',
        )
        raccolta = self.avvio.index("ID_TEMI=(tumas-it)")
        comandi = [
            "ID_TEMI=(tumas-it)",
            CICLO_TEMI_GLOBALI,
            '    ID_TEMI+=("${riga%%|*}")',
            "done",
            "FILE_TEMI=()",
            'for id in "${ID_TEMI[@]}"; do',
            '    file_tema=$(find "/usr/share/plymouth/themes/$id" -type f)',
            '    test -n "$file_tema"',
            '    while IFS= read -r file; do',
            '        FILE_TEMI+=("$file")',
            '    done <<< "$file_tema"',
            "done",
        ]
        self.assertEqual(self.avvio[raccolta:dracut][:len(comandi)], comandi)
        self.assertEqual(self.avvio[dracut + 1:dracut + 3], [
            '    --install "${FILE_TEMI[*]}" \\',
            '    -f "/usr/lib/modules/$KVER/initramfs.img"',
        ])

    def test_controlla_i_file_essenziali_dopo_lsinitrd(self):
        elenco = self.avvio.index('lsinitrd "/usr/lib/modules/$KVER/initramfs.img" > /tmp/initramfs.txt')
        controlli = self.avvio[elenco + 1:]
        for nome in ("tumas-it.plymouth", "tumas-it.script", "entry.png", "bullet.png"):
            with self.subTest(file=nome):
                self.assertIn(f"grep -q 'usr/share/plymouth/themes/tumas-it/{nome}' /tmp/initramfs.txt", controlli)

        descrittore = controlli.index(
            "grep -q 'usr/share/plymouth/themes/tumas-it/tumas-it.plymouth' /tmp/initramfs.txt",
        )
        ciclo = controlli.index(CICLO_TEMI_GLOBALI, descrittore + 1)
        fine = controlli.index("done", ciclo + 1)
        with self.subTest(temi=self.id_globali):
            self.assertEqual(controlli[ciclo + 1:fine], [
                '    IFS=\'|\' read -r id _ <<< "$riga"',
                r'    grep -q " usr/share/plymouth/themes/$id/$id\.plymouth$" /tmp/initramfs.txt',
                r'    grep -q " usr/share/plymouth/themes/$id/$id\.script$" /tmp/initramfs.txt',
                r'    grep -q " usr/share/plymouth/themes/$id/entry\.png$" /tmp/initramfs.txt',
                r'    grep -q " usr/share/plymouth/themes/$id/bullet\.png$" /tmp/initramfs.txt',
            ])

    def test_scelta_del_tema_e_predefinito(self):
        commenti = "\n".join(riga for riga in self.avvio if riga.startswith("#"))
        self.assertIn("plymouth.splash=ID", commenti)
        self.assertNotIn("plymouth-set-default-theme", commenti)
        self.assertIn("sed -i 's/^Theme=.*/Theme=tumas-it/' /usr/share/plymouth/plymouthd.defaults", self.avvio)
        self.assertIn("grep -q '^Theme=tumas-it$' /usr/share/plymouth/plymouthd.defaults", self.avvio)


if __name__ == "__main__":
    unittest.main()
