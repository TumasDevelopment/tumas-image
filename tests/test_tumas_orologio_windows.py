import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


RADICE = Path(__file__).resolve().parents[1]
SCRIPT = "/usr/libexec/tumas-orologio-windows"
SERVIZIO = "/usr/lib/systemd/system/tumas-orologio-windows.service"
GUID_MICROSOFT = "e3c9e316-0b5c-4db8-817d-f92df00215ae"


class TestTumasOrologioWindows(unittest.TestCase):
    def test_script(self):
        script = (RADICE / f"system_files{SCRIPT}").read_text(encoding="utf-8")
        for testo in (
            "#!/bin/bash",
            "# Windows tiene l'orologio del PC in ora locale; Linux lo tiene in UTC.",
            "# Se nel PC c'è Windows (partizione riservata Microsoft o partizione",
            "# BitLocker), imposta l'orologio in ora locale come Windows. Le partizioni",
            "# solo NTFS non contano: possono essere dischi di dati.",
            "set -euo pipefail",
            "lsblk -n -o PARTTYPE,FSTYPE",
            GUID_MICROSOFT,
            "bitlocker",
            "timedatectl set-local-rtc 1",
        ):
            with self.subTest(testo=testo):
                self.assertIn(testo, script)

    def test_servizio(self):
        servizio = (RADICE / f"system_files{SERVIZIO}").read_text(encoding="utf-8")
        direttive = [riga for riga in servizio.splitlines() if riga and not riga.startswith("#")]
        self.assertEqual(direttive, [
            "[Unit]",
            "Description=Orologio in ora locale quando c'è Windows",
            "ConditionPathExists=!/var/lib/tumas/.orologio-windows",
            "After=local-fs.target",
            "[Service]",
            "Type=oneshot",
            "RemainAfterExit=yes",
            "ExecStartPre=/usr/bin/mkdir -p /var/lib/tumas",
            f"ExecStart={SCRIPT}",
            "ExecStartPost=/usr/bin/touch /var/lib/tumas/.orologio-windows",
            "[Install]",
            "WantedBy=multi-user.target",
        ])

    def test_abilitazione_nella_build(self):
        build = (RADICE / "build_files/build.sh").read_text(encoding="utf-8")
        sezione = build.split("\n### 9. Servizi", 1)[1].split("\n### 10.", 1)[0]
        righe = sezione.splitlines()
        inizio = righe.index("systemctl --global enable tumas-sfondo-tema.service tumas-sfondo-tema.path") + 1
        self.assertEqual(righe[inizio:inizio + 3], [
            "# Orologio in ora locale se il PC ha Windows (vedi lo script).",
            f"chmod 0755 {SCRIPT}",
            "systemctl enable tumas-orologio-windows.service",
        ])

    def test_controlli_della_build(self):
        build = (RADICE / "build_files/build.sh").read_text(encoding="utf-8")
        sezione = build.split("\n### 10. Controlli", 1)[1].split("\n### 11.", 1)[0]
        blocco_ntsync = sezione.rsplit("\nif ! modulo_ntsync=", 1)
        self.assertEqual(len(blocco_ntsync), 2)
        controlli = blocco_ntsync[1].split("\nfi\n", 1)[1].splitlines()
        self.assertEqual([riga for riga in controlli if riga][:4], [
            "# Lo script e il servizio dell'orologio con Windows devono esserci.",
            f"test -x {SCRIPT}",
            f"test -f {SERVIZIO}",
            "test -f /usr/share/applications/tumas-compat.desktop",
        ])

    def test_rilevamento_windows(self):
        script = RADICE / f"system_files{SCRIPT}"
        grep = shutil.which("grep")
        self.assertIsNotNone(grep)
        casi = (
            (GUID_MICROSOFT, True),
            (GUID_MICROSOFT.upper(), True),
            ("                                     BitLocker", True),
            ("                                     BITLOCKER", True),
            ("                                     ntfs", False),
            ("", False),
        )
        for dispositivi, rilevato in casi:
            with self.subTest(dispositivi=dispositivi), tempfile.TemporaryDirectory() as cartella:
                comandi = Path(cartella)
                (comandi / "grep").symlink_to(grep)
                registro = comandi / "argomenti"
                for nome, comando in (
                    ("lsblk", 'printf "%s" "$DISPOSITIVI"\n'),
                    ("timedatectl", 'printf "%s\\n" "$@" >> "$REGISTRO"\n'),
                ):
                    percorso = comandi / nome
                    percorso.write_text("#!/bin/bash\n" + comando, encoding="utf-8")
                    percorso.chmod(0o755)

                esito = subprocess.run(
                    ["/bin/bash", script],
                    env={"PATH": cartella, "DISPOSITIVI": dispositivi, "REGISTRO": str(registro)},
                    capture_output=True,
                    text=True,
                    timeout=5,
                )
                self.assertEqual(esito.returncode, 0, esito.stderr)
                self.assertEqual(esito.stderr, "")
                if rilevato:
                    self.assertEqual(registro.read_text(encoding="utf-8"), "set-local-rtc\n1\n")
                    self.assertEqual(
                        esito.stdout, "Windows rilevato: orologio impostato in ora locale (RTC locale).\n"
                    )
                else:
                    self.assertFalse(registro.exists())
                    self.assertEqual(esito.stdout, "")


if __name__ == "__main__":
    unittest.main()
