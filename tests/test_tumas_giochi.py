import re
import shlex
import unittest
from pathlib import Path


RADICE = Path(__file__).resolve().parents[1]
PACCHETTI = {
    "wine-dxvk", "wine-dxvk-dxgi", "wine-dxvk-d3d9", "wine-dxvk-d3d10",
    "steam-devices", "gamemode", "vulkan-tools",
}


class TestTumasGiochi(unittest.TestCase):
    def setUp(self):
        self.build = (RADICE / "build_files/build.sh").read_text(encoding="utf-8")

    def test_pacchetti_nella_transazione_di_wine(self):
        sezione = self.build.split("### 1. Pacchetti\n", 1)[1].split("\n### 2.", 1)[0]
        transazioni_wine = []
        for riga in sezione.replace("\\\n", " ").splitlines():
            if not riga.lstrip().startswith("dnf5 "):
                continue
            argomenti = shlex.split(riga, comments=True)
            if "install" not in argomenti:
                continue
            pacchetti = set(argomenti[argomenti.index("install") + 1:])
            self.assertFalse({"wine", "wine-desktop"} & pacchetti)
            self.assertFalse({nome for nome in pacchetti if nome.endswith(".i686")})
            if "wine-core" in pacchetti:
                transazioni_wine.append(argomenti)

        self.assertEqual(len(transazioni_wine), 1)
        transazione = transazioni_wine[0]
        self.assertEqual(transazione[:4], ["dnf5", "-y", "install", "--setopt=install_weak_deps=False"])
        self.assertTrue(PACCHETTI.issubset(transazione[4:]))

    def test_controlli_della_build(self):
        sezione = self.build.split("\n### 10. Controlli", 1)[1]
        prima_di_wine_desktop, dopo_wine_desktop = sezione.split("\nif rpm -q wine-desktop ", 1)
        controlli = dopo_wine_desktop.split(
            "\ntest -f /usr/share/applications/tumas-compat.desktop\n", 1,
        )[0]
        self.assertNotEqual(controlli, dopo_wine_desktop, "Controllo del file desktop mancante")
        self.assertRegex(
            prima_di_wine_desktop,
            r'''(?m)^if grep -q '\\\.i686\$' <<< "\$pacchetti_installati";[^\n]*exit 1;''',
        )

        verifica_rpm = re.search(r"(?m)^rpm -q .+$", controlli)
        self.assertIsNotNone(verifica_rpm, "Verifica RPM dei pacchetti per i giochi mancante")
        self.assertCountEqual(shlex.split(verifica_rpm.group())[2:], PACCHETTI)
        self.assertIn("test -x /usr/bin/gamemoded", controlli.splitlines())
        verifica_regole = (
            r"if ! rpm -ql steam-devices | grep -E "
            r"'^/usr/lib/udev/rules\.d/[^/]+\.rules$' > /dev/null; then"
        )
        self.assertRegex(
            controlli,
            rf"(?m)^{re.escape(verifica_regole)}\n"
            r'    echo "ERRORE: [^"\n]+" >&2\n'
            r"    exit 1\n"
            r"fi$",
        )
