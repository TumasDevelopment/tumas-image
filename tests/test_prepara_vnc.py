import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "windows" / "vnc" / "prepara-vnc.ps1"


class TestPreparaVncTesto(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.testo = SCRIPT.read_text(encoding="ascii")

    def test_ricerca_vm(self):
        self.assertNotIn(r"vm\TumasOS-prova\TumasOS-prova.vmx", self.testo)
        self.assertIn("TumasOS-prova*", self.testo)
        self.assertIn("Get-ChildItem", self.testo)

    def test_password_pronte_prima_del_throw(self):
        prima, file_vm, dopo = self.testo.lower().partition("vm-password.txt")
        self.assertTrue(file_vm)
        self.assertNotIn("throw", prima)
        self.assertIn("throw", dopo)
        self.assertIn("preparati solo i file delle password", self.testo)

    def test_password_e_vmx_non_stampati(self):
        usi = [riga.strip() for riga in self.testo.splitlines() if "$parolavnc" in riga.lower()]
        self.assertEqual(usi, [
            "$parolaVnc = [System.IO.File]::ReadAllText((Join-Path $cartella 'vnc-password.txt')).Trim()",
            '$righe += "RemoteDisplay.vnc.password = `"$parolaVnc`""',
        ])
        self.assertNotIn("get-content", self.testo.lower())


@unittest.skipUnless(os.name == "nt", "Le ACL richiedono Windows")
class TestPreparaVncWindows(unittest.TestCase):
    def setUp(self):
        self.powershell = shutil.which("pwsh") or shutil.which("powershell")
        if not self.powershell:
            self.skipTest("PowerShell non disponibile")

        temporanea = tempfile.TemporaryDirectory()
        self.addCleanup(temporanea.cleanup)
        self.radice = Path(temporanea.name).resolve()
        self.script = self.radice / "repo" / "scripts" / "windows" / "vnc" / SCRIPT.name
        self.script.parent.mkdir(parents=True)
        shutil.copyfile(SCRIPT, self.script)
        self.profilo = self.radice / "profilo"
        self.profilo.mkdir()
        self.password = self.profilo / ".tumasos"

    def avvia(self):
        ambiente = os.environ.copy()
        ambiente["USERPROFILE"] = str(self.profilo)
        return subprocess.run(
            [self.powershell, "-NoProfile", "-NonInteractive", "-ExecutionPolicy",
             "Bypass", "-File", str(self.script)],
            env=ambiente, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            timeout=60, encoding="utf-8", errors="replace",
        )

    def crea_vm(self, suffisso):
        nome = f"TumasOS-prova-{suffisso}"
        vmx = self.radice / "vm" / nome / f"{nome}.vmx"
        vmx.parent.mkdir(parents=True)
        vmx.write_text(f'displayName = "{nome}"\n', encoding="ascii")
        return vmx

    def verifica_file_password(self):
        self.assertTrue((self.password / "vnc-password.txt").is_file())
        self.assertTrue((self.password / "vm-password.txt").is_file())

    def test_nessuna_vm(self):
        esito = self.avvia()
        self.assertEqual(esito.returncode, 0)
        self.assertIn("VM di VMware non trovata", esito.stdout)
        self.assertIn("preparati solo i file delle password", esito.stdout)
        self.assertIn("--- permessi della cartella", esito.stdout)
        self.verifica_file_password()

    def test_piu_vm(self):
        vmx_a = self.crea_vm("a")
        vmx_b = self.crea_vm("b")
        prima_a, prima_b = vmx_a.read_bytes(), vmx_b.read_bytes()

        esito = self.avvia()
        self.assertNotEqual(esito.returncode, 0)
        self.assertIn(vmx_a.name, esito.stdout)
        self.assertIn(vmx_b.name, esito.stdout)
        self.assertIn("-Vmx", esito.stdout)
        self.verifica_file_password()
        self.assertTrue(vmx_a.read_bytes() == prima_a, f"{vmx_a.name} modificato")
        self.assertTrue(vmx_b.read_bytes() == prima_b, f"{vmx_b.name} modificato")

    def test_una_vm(self):
        vmx = self.crea_vm("a")
        esito = self.avvia()
        self.assertEqual(esito.returncode, 0)
        self.verifica_file_password()
        parola = (self.password / "vnc-password.txt").read_text(encoding="utf-8").strip()
        self.assertTrue(parola not in esito.stdout, "Password VNC presente nell'output")
        self.assertIn(f"VM trovata: {vmx}", esito.stdout)
        self.assertTrue(
            'RemoteDisplay.vnc.enabled = "TRUE"' in vmx.read_text(encoding="utf-8"),
            "VNC non abilitato nel file .vmx",
        )
