from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


RADICE = Path(__file__).resolve().parents[1]
SCRIPT = RADICE / "scripts/costruisci-vm.sh"

PODMAN_FINTO = r"""#!/bin/sh
printf '%s\n' "$*" >> "$REGISTRO"
if [ "$1" = build ]; then
    exit 125
fi
exit 0
"""


class TestBaseSempreScaricata(unittest.TestCase):
    def test_ricetta_build(self):
        justfile = (RADICE / "Justfile").read_text(encoding="utf-8")
        ricetta = justfile.split("\nbuild ", 1)[1].split("\nrechunk ", 1)[0]
        righe = [riga.lstrip() for riga in ricetta.splitlines()]
        assegnazioni = [riga for riga in righe if riga.startswith("PODMAN_BUILD_ARGS=")]
        self.assertEqual(len(assegnazioni), 1)
        self.assertIn("--pull=always", assegnazioni[0])
        self.assertNotIn("--pull=newer", "\n".join(riga for riga in righe if not riga.startswith("#")))

    def test_politica_pull_nello_script_vm(self):
        testo = SCRIPT.read_text(encoding="utf-8")
        self.assertEqual(testo.count("podman build "), 1)
        comando = testo.split("podman build ", 1)[1].split("\n\n", 1)[0]
        self.assertIn("--pull=always", comando)
        self.assertNotIn("--pull=newer", comando)

        self.assertEqual(testo.count("podman run "), 1)
        esecuzione = testo.split("podman run ", 1)[1].split("\n\n", 1)[0]
        self.assertIn("--pull=newer", esecuzione)

    def test_basi_del_containerfile(self):
        testo = (RADICE / "Containerfile").read_text(encoding="utf-8")
        stadi = set()
        basi = 0
        for riga in testo.splitlines():
            if not riga.lstrip().upper().startswith("FROM "):
                continue
            basi += 1
            with self.subTest(riga=riga):
                campi = riga.split()
                self.assertGreaterEqual(len(campi), 2)
                immagine = campi[1].lower()
                self.assertFalse(immagine.startswith("localhost/"))
                if immagine != "scratch" and not any(segno in immagine for segno in "/.:"):
                    self.assertIn(immagine, stadi)
                if len(campi) >= 4 and campi[2].upper() == "AS":
                    stadi.add(campi[3].lower())
        self.assertGreater(basi, 0)

    def test_lo_script_vm_si_ferma_se_la_build_fallisce(self):
        temporanea = tempfile.TemporaryDirectory()
        self.addCleanup(temporanea.cleanup)
        self.cartella = Path(temporanea.name).resolve()

        copia = self.cartella / "scripts" / SCRIPT.name
        copia.parent.mkdir()
        shutil.copyfile(SCRIPT, copia)
        shutil.copyfile(RADICE / "image-template.env", self.cartella / "image-template.env")
        prepara_grafica = copia.parent / "prepara-grafica.sh"
        prepara_grafica.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        prepara_grafica.chmod(0o755)

        binari = self.cartella / "bin"
        binari.mkdir()
        for nome in ("bash", "dirname", "date"):
            programma = shutil.which(nome)
            self.assertIsNotNone(programma, f"Programma assente: {nome}")
            (binari / nome).symlink_to(Path(programma).absolute())
        podman = binari / "podman"
        podman.write_text(PODMAN_FINTO, encoding="utf-8")
        podman.chmod(0o755)

        home = self.cartella / "home"
        home.mkdir()
        registro = self.cartella / "registro"
        risultato = subprocess.run(
            [str(binari / "bash"), str(copia)],
            cwd=self.cartella,
            env={"PATH": str(binari), "HOME": str(home), "REGISTRO": str(registro), "LC_ALL": "C"},
            stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8", timeout=10,
        )

        self.assertEqual(risultato.returncode, 125, risultato.stderr)
        testo = registro.read_text(encoding="utf-8") if registro.exists() else ""
        chiamate = [riga.split() for riga in testo.splitlines()]
        self.assertFalse(any(campi[:1] == ["run"] for campi in chiamate), chiamate)
        self.assertEqual(len(chiamate), 1, chiamate)
        self.assertEqual(chiamate[0][:1], ["build"])
        self.assertIn("--pull=always", chiamate[0][1:])
        self.assertNotIn("--pull=newer", chiamate[0][1:])
