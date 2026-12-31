import shlex
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


RADICE = Path(__file__).resolve().parents[1]
SCRIPT = "/usr/libexec/tumas-orologio-windows"
SERVIZIO = "/usr/lib/systemd/system/tumas-orologio-windows.service"
GUID_MICROSOFT = "e3c9e316-0b5c-4db8-817d-f92df00215ae"
ELENCO_DISCHI = "lsblk -d -n -r -o PATH,TRAN"
IMPOSTA_ORA_LOCALE = "timedatectl set-local-rtc 1"
MESSAGGIO_WINDOWS = "Windows rilevato: orologio impostato in ora locale (RTC locale).\n"


class TestTumasOrologioWindows(unittest.TestCase):
    def test_script(self):
        script = (RADICE / f"system_files{SCRIPT}").read_text(encoding="utf-8")
        for testo in (
            "#!/bin/bash",
            "set -euo pipefail",
            ELENCO_DISCHI,
            "lsblk -n -r -o PARTTYPE,FSTYPE",
            GUID_MICROSOFT,
            "bitlocker",
            IMPOSTA_ORA_LOCALE,
            "hwclock --systohc",
        ):
            with self.subTest(testo=testo):
                self.assertIn(testo, script)
        self.assertNotIn("HOTPLUG", script)

    def test_servizio(self):
        servizio = (RADICE / f"system_files{SERVIZIO}").read_text(encoding="utf-8")
        direttive = [riga for riga in servizio.splitlines() if riga and not riga.startswith("#")]
        self.assertEqual(direttive, [
            "[Unit]",
            "Description=Orologio in ora locale quando c'è Windows",
            "After=local-fs.target",
            "[Service]",
            "Type=oneshot",
            "RemainAfterExit=yes",
            f"ExecStart={SCRIPT}",
            f"ExecStop={SCRIPT} --allinea",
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


class TestEsecuzioneOrologioWindows(unittest.TestCase):
    def setUp(self):
        temporanea = tempfile.TemporaryDirectory()
        self.addCleanup(temporanea.cleanup)
        radice = Path(temporanea.name)
        comandi = radice / "bin"
        comandi.mkdir()
        self.dati = radice / "dati"
        self.dati.mkdir()
        self.registro = radice / "registro"
        self.adjtime = radice / "adjtime"
        cartella_marcatore = radice / "tumas"
        self.marcatore = cartella_marcatore / ".orologio-windows"
        self.script = radice / "tumas-orologio-windows"
        testo = (RADICE / f"system_files{SCRIPT}").read_text(encoding="utf-8")
        for originale, temporaneo in (("/var/lib/tumas", cartella_marcatore), ("/etc/adjtime", self.adjtime)):
            self.assertIn(originale, testo)
            testo = testo.replace(originale, shlex.quote(str(temporaneo)))
            self.assertNotIn(originale, testo)
        self.script.write_text(testo, encoding="utf-8")

        for nome in ("cat", "grep", "mkdir", "touch"):
            percorso = shutil.which(nome)
            self.assertIsNotNone(percorso)
            (comandi / nome).symlink_to(percorso)
        for nome, corpo in (
            ("lsblk", '''case "$*" in
    "-d -n -r -o PATH,TRAN") file=$DATI/dischi ;;
    "-n -r -o PARTTYPE,FSTYPE /dev/"*) disco=${!#}; file=$DATI/${disco##*/} ;;
    *) exit 2 ;;
esac
cat "$file" && [[ ! -e "$file.errore" ]]
'''),
            ("timedatectl", 'exit "$ESITO_TIMEDATECTL"\n'),
            ("hwclock", ""),
        ):
            comando = comandi / nome
            comando.write_text(
                f'#!/bin/bash\nprintf "%s %s\\n" "{nome}" "$*" >> "$REGISTRO"\n{corpo}',
                encoding="utf-8",
            )
            comando.chmod(0o755)
        self.ambiente = {
            "PATH": str(comandi), "DATI": str(self.dati), "REGISTRO": str(self.registro),
            "ESITO_TIMEDATECTL": "0",
        }

    def esegui(self, *argomenti):
        self.registro.write_text("", encoding="utf-8")
        return subprocess.run(
            ["/bin/bash", self.script, *argomenti], env=self.ambiente,
            capture_output=True, text=True, timeout=5,
        )

    def controlla_avvio(self, *dischi_esaminati, rilevato=False):
        esito = self.esegui()
        self.assertEqual((esito.returncode, esito.stderr), (0, ""))
        self.assertEqual(esito.stdout, MESSAGGIO_WINDOWS if rilevato else "")
        self.assertEqual(self.marcatore.is_file(), rilevato)
        comandi = [ELENCO_DISCHI, *(f"lsblk -n -r -o PARTTYPE,FSTYPE /dev/{disco}" for disco in dischi_esaminati)]
        if rilevato:
            comandi.append(IMPOSTA_ORA_LOCALE)
        self.assertEqual(self.registro.read_text(encoding="utf-8").splitlines(), comandi)

    def test_rileva_guid_e_bitlocker(self):
        (self.dati / "dischi").write_text("/dev/sda sata\n", encoding="utf-8")
        for partizioni in (GUID_MICROSOFT, GUID_MICROSOFT.upper(), " BitLocker", " BITLOCKER"):
            with self.subTest(partizioni=partizioni):
                (self.dati / "sda").write_text(partizioni + "\n", encoding="utf-8")
                self.controlla_avvio("sda", rilevato=True)
                self.marcatore.unlink()

    def test_senza_dischi(self):
        (self.dati / "dischi").write_text("", encoding="utf-8")
        self.controlla_avvio()

    def test_riprova_dopo_un_avvio_con_solo_ntfs(self):
        (self.dati / "dischi").write_text("/dev/sda sata\n", encoding="utf-8")
        (self.dati / "sda").write_text(" ntfs\n", encoding="utf-8")
        self.controlla_avvio("sda")
        (self.dati / "sda").write_text(GUID_MICROSOFT, encoding="utf-8")
        self.controlla_avvio("sda", rilevato=True)

    def test_ignora_usb_e_rileva_disco_con_trasporto_vuoto(self):
        (self.dati / "dischi").write_text("/dev/sdc usb\n", encoding="utf-8")
        (self.dati / "sdc").write_text(GUID_MICROSOFT, encoding="utf-8")
        self.controlla_avvio()
        (self.dati / "dischi").write_text("/dev/sdc usb\n/dev/sda \n", encoding="utf-8")
        (self.dati / "sda").write_text(" BitLocker\n", encoding="utf-8")
        self.controlla_avvio("sda", rilevato=True)

    def test_due_dischi_windows_impostano_l_ora_una_volta(self):
        (self.dati / "dischi").write_text("/dev/sda sata\n/dev/sdb sata\n", encoding="utf-8")
        for disco in ("sda", "sdb"):
            (self.dati / disco).write_text(GUID_MICROSOFT, encoding="utf-8")
        self.controlla_avvio("sda", rilevato=True)

    def test_marcatore_presente(self):
        self.marcatore.parent.mkdir()
        self.marcatore.touch()
        esito = self.esegui()
        self.assertEqual((esito.returncode, esito.stdout, esito.stderr), (0, "", ""))
        self.assertEqual(self.registro.read_text(encoding="utf-8"), "")

    def test_timedatectl_fallisce(self):
        (self.dati / "dischi").write_text("/dev/sda sata\n", encoding="utf-8")
        (self.dati / "sda").write_text(GUID_MICROSOFT, encoding="utf-8")
        self.ambiente["ESITO_TIMEDATECTL"] = "1"
        esito = self.esegui()
        self.assertNotEqual(esito.returncode, 0)
        self.assertEqual(esito.stdout, "")
        self.assertFalse(self.marcatore.exists())
        self.assertEqual(self.registro.read_text(encoding="utf-8").splitlines(), [
            ELENCO_DISCHI, "lsblk -n -r -o PARTTYPE,FSTYPE /dev/sda", IMPOSTA_ORA_LOCALE,
        ])

    def test_lsblk_fallisce(self):
        (self.dati / "dischi").write_text("/dev/sda sata\n/dev/sdb sata\n", encoding="utf-8")
        (self.dati / "sda").write_text(GUID_MICROSOFT, encoding="utf-8")
        (self.dati / "sdb").write_text(" BitLocker\n", encoding="utf-8")
        errore_elenco = self.dati / "dischi.errore"
        errore_elenco.touch()
        self.controlla_avvio()
        errore_elenco.unlink()
        (self.dati / "sda.errore").touch()
        self.controlla_avvio("sda", "sdb", rilevato=True)

    def test_allinea_solo_con_riga_local(self):
        for contenuto in (None, "0.0 0 0.0\n0\nUTC\n", "LOCAL \n", "0.0 0 0.0\n0\nLOCAL\n"):
            with self.subTest(contenuto=contenuto):
                if contenuto is not None:
                    self.adjtime.write_text(contenuto, encoding="utf-8")
                esito = self.esegui("--allinea")
                self.assertEqual((esito.returncode, esito.stdout, esito.stderr), (0, "", ""))
                atteso = "hwclock --systohc\n" if contenuto and "LOCAL" in contenuto.splitlines() else ""
                self.assertEqual(self.registro.read_text(encoding="utf-8"), atteso)
                self.assertFalse(self.marcatore.exists())

    def test_argomento_sconosciuto(self):
        esito = self.esegui("--sconosciuto")
        self.assertEqual(esito.returncode, 2)
        self.assertEqual(esito.stdout, "")
        self.assertTrue(esito.stderr.strip())
        self.assertEqual(self.registro.read_text(encoding="utf-8"), "")


if __name__ == "__main__":
    unittest.main()
