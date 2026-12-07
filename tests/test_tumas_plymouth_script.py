from pathlib import Path
import unittest


RADICE = Path(__file__).resolve().parents[1]


class TestPlymouthScript(unittest.TestCase):
    def setUp(self):
        testo = (RADICE / "build_files/build.sh").read_text(encoding="utf-8")
        self.pacchetti, _ = testo.split("\n### 1.", 1)[1].split("\n### 2.", 1)
        avvio, _ = testo.split("\n### 7.", 1)[1].split("\n### 8.", 1)
        self.avvio = avvio.splitlines()

    def test_installa_il_plugin_script(self):
        pacchetti = []
        for riga in self.pacchetti.splitlines():
            parole = riga.partition("#")[0].split()
            if parole[:3] == ["dnf5", "-y", "install"]:
                pacchetti.extend(parole[3:])
        self.assertIn("plymouth-plugin-script", pacchetti)

    def test_immagini_spinner_e_controlli_del_tema(self):
        inizio = self.avvio.index("for f in entry bullet lock capslock keyboard keymap-render; do")
        fine = self.avvio.index("done", inizio)
        self.assertIn(
            'install -m644 "/usr/share/plymouth/themes/spinner/$f.png" "$TEMA_AVVIO/$f.png"',
            [riga.strip() for riga in self.avvio[inizio + 1:fine]],
        )
        palette = self.avvio.index('for riga in "${TEMI_GLOBALI[@]}"; do')
        controlli = self.avvio[fine + 1:palette]
        self.assertIn("grep -qx 'ModuleName=script' \"$TEMA_AVVIO/tumas-it.plymouth\"", controlli)
        self.assertIn('test -f "$TEMA_AVVIO/tumas-it.script"', controlli)

    def test_controlli_nell_initramfs(self):
        posizione = self.avvio.index('lsinitrd "/usr/lib/modules/$KVER/initramfs.img" > /tmp/initramfs.txt')
        for percorso in (
            "usr/share/plymouth/themes/tumas-it/throbber-0060.png",
            "usr/lib64/plymouth/script.so",
            "usr/share/plymouth/themes/tumas-it/tumas-it.script",
        ):
            posizione = self.avvio.index(f"grep -q '{percorso}' /tmp/initramfs.txt", posizione + 1)


if __name__ == "__main__":
    unittest.main()
