import subprocess
import tempfile
import unittest
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[1] / "scripts/windows/ritocca-iso.sh"
MISURA = 'size=Size("2GiB")'
SORGENTE = f'''\
class Platform:
    @property
    def _boot_partition(self):
        return PartSpec(
            mountpoint="/boot",
            {MISURA},
        )

class S390(Platform):
    @property
    def _boot_partition(self):
        return PartSpec(mountpoint="/boot", {MISURA})
'''


class TestBoot3GiB(unittest.TestCase):
    def test_estrazione_da_install_img(self):
        script = SCRIPT.read_text(encoding="utf-8")
        self.assertIn('unsquashfs -l "$lavoro/install.img"', script)
        self.assertIn(r'usr/lib64/python[^/]*/site-packages/pyanaconda/modules/storage/(platform\.py', script)
        self.assertIn('"$percorso_platform" "${pyc_platform[@]}" > /dev/null', script)
        self.assertIn('unsquashfs -f -q -n -d "$lavoro/stage2" "$lavoro/install.img" \\\n    "$percorso_platform" "${pyc_platform[@]}" > /dev/null', script)
        self.assertNotIn("python3.15", script)

    def test_correzione_e_bytecode(self):
        script = SCRIPT.read_text(encoding="utf-8")
        for frammento in (MISURA, 'size=Size("3GiB")', 'misure_classe("Platform", attesa)',
                          'misure_classe("S390", misura)', 'len(misure) != 1',
                          'Anaconda è cambiato', '__pycache__/platform',
                          'int.from_bytes(intestazione[4:8], "little")',
                          'flags & 1 and not flags & 2', 'unchecked-hash'):
            with self.subTest(frammento=frammento):
                self.assertIn(frammento, script)

    def test_archivio_e_verifica_finale(self):
        script = SCRIPT.read_text(encoding="utf-8")
        self.assertRegex(script.split("set -euo pipefail")[0], r"/boot[^\n]*3 GiB")
        copia = 'install -D -m 644 "$lavoro/stage2/$percorso_platform" "$lavoro/product/$percorso_platform"'
        self.assertLess(script.index(copia), script.index('cpio --quiet -o -H newc'))
        verifica = script.split('-extract /images/product.img "$lavoro/verifica-product.img"', 1)[1]
        self.assertIn('gzip -dc "$lavoro/verifica-product.img"', verifica)
        self.assertIn('cpio --quiet -i --to-stdout -- "./$percorso_platform" \\\n', verifica)
        self.assertIn('cmp -s "$lavoro/verifica-platform.py" "$lavoro/product/$percorso_platform"', verifica)
        self.assertIn('controlla_platform verifica "$lavoro/verifica-platform.py"', verifica)

    def correggi(self, sorgente):
        with tempfile.TemporaryDirectory() as cartella:
            file = Path(cartella) / "platform.py"
            file.write_bytes(sorgente.encode())
            esito = subprocess.run(["bash", str(SCRIPT), "--correggi-platform", str(file)],
                                   capture_output=True, text=True, timeout=10)
            return esito, file.read_bytes()

    def test_corregge_solo_platform(self):
        esito, contenuto = self.correggi(SORGENTE)
        self.assertEqual(esito.returncode, 0, esito.stderr)
        self.assertEqual(contenuto, SORGENTE.replace(MISURA, 'size=Size("3GiB")', 1).encode())

    def test_rifiuta_misure_inattese_senza_scrivere(self):
        casi = {
            "assente": SORGENTE.replace(MISURA, 'size=Size("1GiB")'),
            "duplicata": SORGENTE.replace(
                "        return PartSpec(",
                f"        altra_partizione = PartSpec({MISURA})\n        return PartSpec(", 1,
            ),
            "S390 cambiata": SORGENTE.replace(f'"/boot", {MISURA}', '"/boot", size=Size("1GiB")'),
        }
        for caso, sorgente in casi.items():
            with self.subTest(caso=caso):
                esito, contenuto = self.correggi(sorgente)
                self.assertNotEqual(esito.returncode, 0)
                self.assertIn("Anaconda", esito.stderr)
                self.assertEqual(contenuto, sorgente.encode())
