import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path
RADICE = Path(__file__).resolve().parents[1]
VERSIONE = "3.2"
URL = "https://github.com/HansKristian-Work/vkd3d-proton/releases/download/v3.2/vkd3d-proton-3.2.tar.zst"
SHA256 = "48c7bec7ce0846d045d97998a66a9d1a34bc7643ef6dae75a3cb81e810d08d9b"
URL_LICENZA = "https://raw.githubusercontent.com/HansKristian-Work/vkd3d-proton/v3.2/LICENSE"
SHA256_LICENZA = "dc626520dcd53a22f727af3ee42c770e56c97a64fe3adb063799d8ab032fe551"
NOMI = ("dxgi", "d3d9", "d3d10core", "d3d11", "d3d12", "d3d12core")
class TestTumasVkd3d(unittest.TestCase):
    def leggi(self, percorso):
        return (RADICE / percorso).read_text(encoding="utf-8")
    def senza_commenti(self, testo):
        righe = (riga for riga in testo.splitlines(keepends=True)
                 if not riga.lstrip().startswith("#"))
        return re.sub(r"[ \t]*\\\n[ \t]*", " ", "".join(righe))
    def setUp(self):
        self.build = self.leggi("build_files/build.sh")
        inizio = self.build.index("# VKD3D-Proton")
        self.blocco = self.build[inizio:self.build.index("# Remmina", inizio)]
    def test_variabili_e_ordine_verifiche(self):
        codice = self.senza_commenti(self.blocco)
        for riga in (
            f"VKD3D_PROTON_VERSIONE={VERSIONE}",
            f"VKD3D_PROTON_URL={URL}",
            f"VKD3D_PROTON_SHA256={SHA256}",
            f"VKD3D_PROTON_LICENZA_URL={URL_LICENZA}",
            f"VKD3D_PROTON_LICENZA_SHA256={SHA256_LICENZA}",
        ):
            self.assertIn(riga, codice.splitlines())
        self.assertNotIn("x86/", self.blocco)
        verifiche = [m.start() for m in re.finditer(r"sha256sum -c", codice)]
        self.assertEqual(len(verifiche), 2)
        self.assertLess(max(verifiche), codice.index("tar --zstd"))
        self.assertLess(codice.index("tar --zstd"), codice.index("install -m 0644"))
    def test_controlli_della_build(self):
        sezione = self.build.split("\n### 10. Controlli", 1)[1].split("\n### 11.", 1)[0]
        controlli = sezione.split("test -x /usr/bin/gamemoded", 1)[1]
        self.assertIn(
            "rpm -q wine-dxvk wine-dxvk-dxgi wine-dxvk-d3d9 wine-dxvk-d3d10 "
            "steam-devices gamemode vulkan-tools", sezione.splitlines())
        for frammento in (
            "for nome in dxgi d3d9 d3d10core d3d11 d3d12 d3d12core; do",
            "dxvk-$nome.dll", "vkd3d-proton-$nome.dll", "readlink -f",
            'dd if="/usr/lib64/wine-wow64/wine/x86_64-windows/vkd3d-proton-$nome.dll"',
            "bs=1 skip=64 count=16", '"Wine builtin DLL"',
            "/usr/share/licenses/vkd3d-proton/LICENSE",
            "/usr/share/licenses/vkd3d-proton/NOTA.txt",
            "test -x /usr/bin/vulkaninfo",
        ):
            self.assertIn(frammento, controlli)
        self.assertGreaterEqual(controlli.count('echo "ERRORE:'), 4)
    def test_nota_licenza(self):
        testo = " ".join(self.leggi("system_files/usr/share/licenses/vkd3d-proton/NOTA.txt").split())
        for frammento in (
            "VKD3D-Proton 3.2", "LGPL 2.1", "LICENSE", "binari ufficiali",
            "https://github.com/HansKristian-Work/vkd3d-proton/tree/v3.2",
            "Tumas OS non modifica il codice", "firma", "Wine",
        ):
            with self.subTest(frammento=frammento):
                self.assertIn(frammento, testo)
    def esegui(self, prepara=None, fallisci_sha=False):
        with tempfile.TemporaryDirectory() as temporanea:
            base = Path(temporanea).resolve()
            binari = base / "bin"
            binari.mkdir()
            script_curl = (
                "#!/bin/sh\nout=\nwhile [ $# -gt 0 ]; do\n"
                "if [ \"$1\" = -o ]; then shift; out=$1; fi\nshift\ndone\n"
                "printf 'scaricato %s\\n' \"$out\" > \"$out\"\n")
            script_sha = (
                "#!/bin/sh\ncat > /dev/null\n"
                "if [ \"${FALLISCI_SHA:-}\" = 1 ]; then\n"
                "echo 'sha256sum: non corrisponde' >&2\nexit 1\nfi\nexit 0\n")
            script_tar = (
                "#!/bin/sh\ndest=.\nwhile [ $# -gt 0 ]; do\n"
                "if [ \"$1\" = -C ]; then shift; dest=$1; fi\nshift\ndone\n"
                "mkdir -p \"$dest/vkd3d-proton-3.2/x64\"\n"
                "for nome in d3d12 d3d12core; do\n"
                "printf 'contenuto vkd3d %s' \"$nome\" > \"$dest/vkd3d-proton-3.2/x64/$nome.dll\"\n"
                "head -c 200 /dev/zero >> \"$dest/vkd3d-proton-3.2/x64/$nome.dll\"\ndone\n")
            for nome, testo in (("curl", script_curl), ("sha256sum", script_sha), ("tar", script_tar)):
                (binari / nome).write_text(testo, encoding="utf-8")
                (binari / nome).chmod(0o755)
            wow64 = base / "wine-wow64"
            dll_dir = wow64 / "wine/x86_64-windows"
            dll_dir.mkdir(parents=True)
            alternative, licenze, tmp = base / "alternatives", base / "licenses", base / "tmp"
            alternative.mkdir()
            tmp.mkdir()
            for nome in NOMI:
                contenuto = f"Wine {nome}".encode() + b"\0" * 200
                nome_file = f"{nome}.dll" if nome in ("d3d12", "d3d12core") else f"wine-{nome}.dll"
                (dll_dir / nome_file).write_bytes(contenuto)
            if prepara:
                prepara(dll_dir, base)
            codice = (self.blocco.replace("/usr/lib64/wine-wow64", str(wow64))
                      .replace("/etc/alternatives", str(alternative))
                      .replace("/usr/share/licenses", str(licenze)))
            env = os.environ.copy()
            env["PATH"] = f"{binari}:{env['PATH']}"
            env["TMPDIR"] = str(tmp)
            if fallisci_sha:
                env["FALLISCI_SHA"] = "1"
            esito = subprocess.run(["bash", "-c", "set -euo pipefail\n" + codice],
                                   env=env, capture_output=True, encoding="utf-8", timeout=20)
            licenza = licenze / "vkd3d-proton/LICENSE"
            return {
                "esito": esito, "dll_dir": str(dll_dir), "alternative": str(alternative),
                "dll": {p.name: p.read_bytes() for p in dll_dir.iterdir()
                        if p.is_file() and not p.is_symlink()},
                "link": {n: os.readlink(dll_dir / f"{n}.dll")
                         if (dll_dir / f"{n}.dll").is_symlink() else None for n in NOMI},
                "alternatives": {
                    n: os.readlink(alternative / f"wine-{n}(x86-64)")
                    if (alternative / f"wine-{n}(x86-64)").is_symlink() else None
                    for n in NOMI},
                "licenza": licenza.read_bytes() if licenza.exists() else None,
                "tmp": list(tmp.iterdir()),
            }
    def test_installazione_eseguita(self):
        stato = self.esegui()
        self.assertEqual(stato["esito"].returncode, 0, stato["esito"].stderr)
        for nome in NOMI:
            with self.subTest(nome=nome):
                self.assertEqual(stato["dll"][f"wine-{nome}.dll"],
                                 f"Wine {nome}".encode() + b"\0" * 200)
                self.assertEqual(stato["alternatives"][nome],
                                 f"{stato['dll_dir']}/wine-{nome}.dll")
        for nome in ("d3d12", "d3d12core"):
            with self.subTest(nome=nome):
                self.assertEqual(stato["link"][nome],
                                 f"{stato['alternative']}/wine-{nome}(x86-64)")
                dati = stato["dll"][f"vkd3d-proton-{nome}.dll"]
                self.assertEqual(len(dati), len(f"contenuto vkd3d {nome}".encode() + b"\0" * 200))
                self.assertEqual(dati[64:96], b"Wine builtin DLL" + b"\0" * 16)
        self.assertIsNotNone(stato["licenza"])
        self.assertTrue(stato["licenza"].startswith(b"scaricato "))
        self.assertEqual(stato["tmp"], [])
    def test_arresto_se_d3d12_e_un_collegamento(self):
        def prepara(dll_dir, base):
            (dll_dir / "d3d12.dll").unlink()
            (dll_dir / "d3d12.dll").symlink_to(base / "originale")
        stato = self.esegui(prepara)
        self.assertNotEqual(stato["esito"].returncode, 0)
        self.assertIn("ERRORE:", stato["esito"].stderr)
        self.assertIsNotNone(stato["link"]["d3d12"])
        self.assertNotIn("wine-d3d12.dll", stato["dll"])
        self.assertNotIn("vkd3d-proton-d3d12.dll", stato["dll"])
        self.assertTrue(all(v is None for v in stato["alternatives"].values()))
    def test_arresto_se_sha256_fallisce(self):
        stato = self.esegui(fallisci_sha=True)
        self.assertNotEqual(stato["esito"].returncode, 0)
        self.assertIsNone(stato["link"]["d3d12"])
        self.assertEqual(stato["dll"]["d3d12.dll"], b"Wine d3d12" + b"\0" * 200)
        self.assertNotIn("wine-d3d12.dll", stato["dll"])
        self.assertNotIn("vkd3d-proton-d3d12.dll", stato["dll"])
        self.assertTrue(all(v is None for v in stato["alternatives"].values()))
        self.assertIsNone(stato["licenza"])
