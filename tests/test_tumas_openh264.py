import configparser
import fcntl
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path


RADICE = Path(__file__).resolve().parents[1]
SISTEMA = RADICE / "system_files"
SCRIPT = SISTEMA / "usr/libexec/tumas-openh264"
UNITA = SISTEMA / "usr/lib/systemd/system"
LIB64 = "/var/lib/tumas/openh264/lib64"
GMP = "mozilla/plugins/gmp-gmpopenh264/system-installed"
VERSIONE = "2.6.0-3.fc45"

# Ogni eseguibile registra gli argomenti separatamente, anche quando contengono spazi.
PROGRAMMA_FINTO = r'''
import fnmatch
import json
import os
import sys
from pathlib import Path

nome = Path(sys.argv[0]).name
args = sys.argv[1:]
caso = os.environ.get("CASO", "")
with open(os.environ["REGISTRO"], "a") as registro:
    print(json.dumps([nome, *args]), file=registro)
if nome == "id":
    assert args == ["-u"]
    print(os.environ.get("ID_FINTO", "0"))
elif nome == "dnf5":
    if caso == "rete":
        sys.exit(1)
    assert args[:3] == ["download", "--repo=fedora-cisco-openh264", "--arch=x86_64"]
    assert args[3].startswith("--destdir=")
    dest = Path(args[3].split("=", 1)[1])
    assert dest.stat().st_mode & 0o777 == 0o700
    assert args[4:] == ["openh264", "mozilla-openh264"]
    nomi = ["openh264", "mozilla-openh264"]
    if caso == "terzo":
        nomi.append("inatteso")
    if caso == "nome":
        nomi[1] = "altro"
    for pacchetto in nomi:
        (dest / (pacchetto + "-2.6.0-3.fc45.x86_64.rpm")).touch()
elif nome == "rpmkeys":
    assert args[0] == "--dbpath"
    db = Path(args[1])
    if args[2] == "--import":
        assert args[3:] == ["/usr/share/pki/rpm-gpg/RPM-GPG-KEY-fedora-45-x86_64"]
        assert db.is_dir() and not list(db.iterdir())
        (db / "importata").touch()
    else:
        assert args[2:5] == ["--define", "_pkgverify_level all", "--checksig"]
        assert {Path(p) for p in args[5:]} == set(db.parent.glob("*.rpm"))
        assert len(args[5:]) == 2 and (db / "importata").is_file()
        if caso == "firma":
            sys.exit(1)
elif nome == "rpm":
    if args == ["-E", "%fedora"]:
        if caso == "fedora":
            sys.exit(1)
        print("45")
    elif args == ["-qa"]:
        print("noopenh264")
    elif args == ["-q", "openh264"]:
        sys.exit(int(not os.environ.get("RPM_INSTALLATO")))
    else:
        assert args[:2] == ["-qp", "--qf"] and len(args) == 4
        pacchetto = Path(args[3]).name.split("-2.6.0")[0]
        if args[2] == r"%{NAME} %{ARCH}\n":
            print("openh264" if caso == "duplicato" else pacchetto,
                  "i686" if caso == "arch" else "x86_64")
        else:
            assert args[2] == r"%{VERSION}-%{RELEASE}\n" and pacchetto == "openh264"
            print("2.6.0-3.fc45")
elif nome == "rpm2cpio":
    assert len(args) == 1 and Path(args[0]).is_file()
    if caso == "rpm2cpio":
        sys.exit(1)
    try:
        print(Path(args[0]).name)
        sys.stdout.write("x" * (1024 * 1024))
        sys.stdout.flush()
    except BrokenPipeError:
        os._exit(1)
elif nome == "cpio":
    assert args == [
        "-idm", "--quiet", "--no-absolute-filenames",
        "usr/lib64/libopenh264.so*", "./usr/lib64/libopenh264.so*",
        "usr/lib64/mozilla/plugins/gmp-gmpopenh264*", "./usr/lib64/mozilla/plugins/gmp-gmpopenh264*",
    ]
    if caso == "cpio":
        sys.exit(1)
    rpm = sys.stdin.readline().strip()
    if rpm.startswith("openh264-"):
        archivio = ["./usr/lib64/libopenh264.so.2.6.0", "usr/lib64/libopenh264.so.8"]
    else:
        assert rpm.startswith("mozilla-openh264-")
        gmp = "usr/lib64/mozilla/plugins/gmp-gmpopenh264/system-installed/"
        archivio = [gmp + "gmpopenh264.info", "./" + gmp + "libgmpopenh264.so"]
    for voce in archivio + ["usr/lib64/estraneo"]:
        if any(fnmatch.fnmatchcase(voce, modello) for modello in args[3:]):
            p = Path(voce)
            p.parent.mkdir(parents=True, exist_ok=True)
            if p.name == "libopenh264.so.8":
                p.symlink_to("assente" if caso == "manca" else "libopenh264.so.2.6.0")
            else:
                p.write_text("contenuto simulato")
elif nome == "restorecon":
    assert args == ["-R", str(Path(os.environ["TUMAS_OPENH264_DATI"]) / "openh264")]
elif nome == "ldconfig":
    assert args in (["-p"], ["-X"])
    cache = Path(os.environ["CACHE_FATTA"])
    if args == ["-X"]:
        if caso == "ldconfig":
            sys.exit(1)
        cache.touch()
    else:
        if cache.exists() or os.environ.get("CACHE_VOCE"):
            libreria = Path(os.environ["TUMAS_OPENH264_DATI"]) / "openh264/lib64/libopenh264.so.8"
        else:
            libreria = "/lib64/libopenh264.so.8"
        print(f"\tlibopenh264.so.8 (libc6,x86-64) => {libreria}")
else:
    raise AssertionError(nome)
'''


@unittest.skipIf(os.geteuid() == 0, "I percorsi simulati richiedono un utente senza privilegi")
class TestComandi(unittest.TestCase):
    def setUp(self):
        temporanea = tempfile.TemporaryDirectory()
        self.addCleanup(temporanea.cleanup)
        base = Path(temporanea.name)
        self.bin = base / "bin"
        self.bin.mkdir()
        programma = self.bin / "programma"
        programma.write_text(f"#!{sys.executable}\n" + PROGRAMMA_FINTO)
        programma.chmod(0o755)
        for nome in ("id", "dnf5", "rpmkeys", "rpm", "rpm2cpio", "cpio", "restorecon", "ldconfig"):
            (self.bin / nome).symlink_to(programma)
        self.dati = base / "dati di prova"
        self.codec = self.dati / "openh264"
        self.lib = self.codec / "lib64/libopenh264.so.8"
        self.versione = self.codec / "versione"
        self.segno = self.dati / "openh264.disattivato"
        self.controllo = self.dati / "openh264.ultimo-controllo"
        self.licenza = base / "licenza"
        self.registro = base / "chiamate"
        self.cache = base / "cache-fatta"
        self.env = {
            "PATH": f"{self.bin}:/usr/bin:/bin",
            "LANG": "it_IT.UTF-8",
            "REGISTRO": str(self.registro),
            "CACHE_FATTA": str(self.cache),
            "TUMAS_OPENH264_DATI": str(self.dati),
            "TUMAS_OPENH264_LICENZA": str(self.licenza),
        }

    def esegui(self, *args, codice=0, **ambiente):
        esito = subprocess.run([SCRIPT, *args], env=self.env | ambiente,
                               capture_output=True, text=True, timeout=10)
        self.assertEqual(esito.returncode, codice, esito.stderr)
        return esito

    def chiamate(self):
        if not self.registro.exists():
            return []
        return [json.loads(riga)[0] for riga in self.registro.read_text().splitlines()]

    def comandi(self):
        if not self.registro.exists():
            return []
        return [json.loads(riga) for riga in self.registro.read_text().splitlines()]

    def installato(self, versione="vecchia", fedora="45"):
        self.lib.parent.mkdir(parents=True)
        self.lib.write_text("codec precedente")
        self.versione.write_text(f"versione={versione}\nfedora={fedora}\n")

    def test_status(self):
        self.assertEqual(self.esegui("status").stdout, "stato=da-scaricare\nversione=\n")
        self.assertFalse(self.dati.exists())
        self.installato()
        self.versione.write_text("fedora=45\nversione=prima\nversione=seconda\n")
        self.assertEqual(self.esegui("status").stdout, "stato=attivo\nversione=prima\n")
        self.segno.touch()
        self.assertEqual(self.esegui("status").stdout, "stato=disattivato\nversione=prima\n")
        self.assertCountEqual(self.dati.iterdir(), [self.codec, self.segno])

    def test_status_uguale_nelle_due_lingue(self):
        self.installato(VERSIONE)
        italiano = self.esegui("status", LANG="it_IT.UTF-8").stdout
        inglese = self.esegui("status", LANG="en_US.UTF-8").stdout
        self.assertEqual(italiano, "stato=attivo\nversione=2.6.0-3.fc45\n")
        self.assertEqual(inglese, italiano)

    def test_license(self):
        intestazione = ("OpenH264 Video Codec provided by Cisco Systems, Inc.\n"
                        "Licenza: https://www.openh264.org/BINARY_LICENSE.txt\n"
                        "Per disattivarlo: tumas codec disable\n")
        self.assertEqual(self.esegui("license").stdout, intestazione)
        self.licenza.touch()
        self.assertEqual(self.esegui("license").stdout, intestazione)
        testo = "Riga di prova\nUltima riga senza a capo"
        self.licenza.write_text(testo)
        self.assertEqual(self.esegui("license").stdout, intestazione + "\n" + testo)
        self.assertFalse(self.dati.exists())
        self.assertFalse(self.chiamate())

    def test_license_in_inglese(self):
        intestazione = ("OpenH264 Video Codec provided by Cisco Systems, Inc.\n"
                        "License: https://www.openh264.org/BINARY_LICENSE.txt\n"
                        "To disable it: tumas codec disable\n")
        self.assertEqual(self.esegui("license", LANG="en_US.UTF-8").stdout, intestazione)
        testo = "Riga di prova\nUltima riga senza a capo"
        self.licenza.write_text(testo)
        self.assertEqual(self.esegui("license", LANG="en_US.UTF-8").stdout,
                         intestazione + "\n" + testo)

    def test_lingua_assente_e_c(self):
        for ambiente in ({"LANG": ""}, {"LC_ALL": "C"}, {"LANG": "C"}, {"LANG": "POSIX"}):
            with self.subTest(ambiente=ambiente):
                self.assertEqual(self.esegui("license", **ambiente).stdout.splitlines()[1],
                                 "License: https://www.openh264.org/BINARY_LICENSE.txt")
        del self.env["LANG"]
        self.assertEqual(self.esegui("license").stdout.splitlines()[1],
                         "License: https://www.openh264.org/BINARY_LICENSE.txt")

    def test_precedenza_della_lingua(self):
        for ambiente, lingua in (
            ({"LC_ALL": "it_IT.UTF-8", "LANG": "en_US.UTF-8"}, "Licenza"),
            ({"LC_ALL": "C", "LANG": "it_IT.UTF-8"}, "License"),
            ({"LC_MESSAGES": "it_IT.UTF-8", "LANG": "en_US.UTF-8"}, "Licenza"),
            ({"LC_ALL": "C", "LC_MESSAGES": "it_IT.UTF-8", "LANG": "it_IT.UTF-8"}, "License"),
            ({"LC_ALL": "", "LC_MESSAGES": "", "LANG": "it_IT.UTF-8"}, "Licenza"),
            ({"LC_ALL": "", "LC_MESSAGES": "C", "LANG": "it_IT.UTF-8"}, "License"),
        ):
            with self.subTest(ambiente=ambiente):
                self.assertEqual(self.esegui("license", **ambiente).stdout.splitlines()[1],
                                 f"{lingua}: https://www.openh264.org/BINARY_LICENSE.txt")

    def test_varianti_italiane_e_altre_lingue(self):
        for lingue, etichetta in (
            (("it", "it_IT.UTF-8", "it_IT.utf8", "it.UTF-8", "it@euro"), "Licenza"),
            (("italiano", "en_US.UTF-8", "fr_FR.UTF-8", "C", "POSIX", ""), "License"),
        ):
            for lingua in lingue:
                with self.subTest(lingua=lingua):
                    self.assertEqual(self.esegui("license", LANG=lingua).stdout.splitlines()[1],
                                     f"{etichetta}: https://www.openh264.org/BINARY_LICENSE.txt")

    def test_uso(self):
        for args in ((), ("altro",), ("enable", "altro")):
            with self.subTest(args=args):
                self.assertIn("Uso:", self.esegui(*args, codice=2).stderr)
        self.assertFalse(self.dati.exists())

    def test_uso_in_inglese(self):
        for args in ((), ("altro",), ("enable", "altro")):
            with self.subTest(args=args):
                esito = self.esegui(*args, codice=2, LANG="en_US.UTF-8")
                self.assertEqual(esito.stderr, "Usage: tumas-openh264 {status|license|enable|disable|auto}\n")

    def test_serve_root(self):
        for azione in ("enable", "disable", "auto"):
            with self.subTest(azione=azione):
                stderr = self.esegui(azione, codice=1, ID_FINTO="1001").stderr
                self.assertIn("root", stderr)
                self.assertTrue(stderr.startswith("ERRORE: "), stderr)
        self.assertNotIn("dnf5", self.chiamate())
        self.assertFalse(self.dati.exists())

    def test_errori_in_inglese(self):
        for azione, ambiente, messaggio in (
            ("enable", {"ID_FINTO": "1001"}, "Root privileges are required."),
            ("auto", {"CASO": "firma"}, "RPM signature verification failed."),
            ("auto", {"CASO": "terzo"}, "Exactly two RPM packages were expected."),
            ("enable", {"CASO": "rete"}, "downloading OpenH264 from the Fedora repository failed."),
        ):
            with self.subTest(azione=azione, ambiente=ambiente):
                esito = self.esegui(azione, codice=1, LANG="en_US.UTF-8", **ambiente)
                self.assertEqual(esito.stderr, f"ERROR: {messaggio}\n")

    def test_firma_errata(self):
        self.installato()
        for azione in ("auto", "enable"):
            with self.subTest(azione=azione):
                self.assertIn("firme", self.esegui(azione, codice=1, CASO="firma").stderr)
                self.assertNotIn("rpm2cpio", self.chiamate())
                self.assertEqual(self.lib.read_text(), "codec precedente")
                self.assertEqual(self.versione.read_text(), "versione=vecchia\nfedora=45\n")
                self.assertCountEqual(self.dati.iterdir(), [self.codec, self.dati / "openh264.lock"])

    def test_pacchetti_inattesi(self):
        for caso, errore in (("terzo", "due pacchetti"), ("nome", "Nome"),
                             ("arch", "architettura"), ("duplicato", "Manca")):
            with self.subTest(caso=caso):
                self.assertIn(errore, self.esegui("auto", codice=1, CASO=caso).stderr)
                self.assertNotIn("rpm2cpio", self.chiamate())
                self.assertFalse(self.codec.exists())
                self.assertFalse(self.controllo.exists())

    def test_errori_di_rete(self):
        self.installato()
        for azione, codice in (("auto", 0), ("enable", 1)):
            with self.subTest(azione=azione):
                righe = self.esegui(azione, codice=codice, CASO="rete").stderr.splitlines()
                self.assertEqual(len(righe), 1)
                self.assertIn("scaricamento", righe[0])
                self.assertEqual(self.lib.read_text(), "codec precedente")
                self.assertFalse(self.controllo.exists())

    def test_auto_disattivato(self):
        self.dati.mkdir()
        self.segno.touch()
        self.esegui("auto")
        self.assertEqual(list(self.dati.iterdir()), [self.segno])
        self.assertNotIn("dnf5", self.chiamate())

    def test_disable_e_riattivazione(self):
        self.installato()
        for _ in range(2):
            self.esegui("disable")
            self.assertTrue(self.segno.is_file())
            self.assertFalse(self.codec.exists())
        self.assertNotIn("dnf5", self.chiamate())
        self.esegui("enable")
        self.assertFalse(self.segno.exists())
        self.assertEqual(self.esegui("status").stdout, f"stato=attivo\nversione={VERSIONE}\n")

    def test_frequenza_e_cambio_fedora(self):
        self.installato()
        self.controllo.touch()
        self.esegui("auto")
        self.assertNotIn("dnf5", self.chiamate())
        self.versione.write_text("versione=vecchia\nfedora=44\n")
        self.esegui("auto")
        self.assertEqual(self.chiamate().count("dnf5"), 1)
        self.assertEqual(self.versione.read_text(), f"versione={VERSIONE}\nfedora=45\n")
        self.assertTrue(self.lib.is_symlink())
        self.assertEqual(self.lib.read_text(), "contenuto simulato")
        for nome in ("gmpopenh264.info", "libgmpopenh264.so"):
            self.assertTrue((self.lib.parent / GMP / nome).is_file())
        self.assertFalse((self.lib.parent / "estraneo").exists())
        for p in [self.dati, self.codec, *self.codec.rglob("*")]:
            with self.subTest(p=p):
                self.assertEqual(p.stat().st_mode & 0o777, 0o755 if p.is_dir() else 0o644)
        chiamate = self.chiamate()
        self.assertEqual(chiamate.count("rpmkeys"), 2)
        self.assertLess(max(i for i, n in enumerate(chiamate) if n == "rpmkeys"),
                        chiamate.index("rpm2cpio"))
        self.assertEqual(chiamate[-2:], ["restorecon", "ldconfig"])
        self.assertEqual(self.comandi()[-1], ["ldconfig", "-p"])

    def test_cache_dopo_nuova_installazione(self):
        self.esegui("auto")
        comandi = self.comandi()
        self.assertEqual(comandi.count(["ldconfig", "-X"]), 1)
        self.assertTrue(self.cache.is_file())
        self.assertEqual(comandi[-3:], [
            ["restorecon", "-R", str(self.codec)], ["ldconfig", "-p"], ["ldconfig", "-X"],
        ])

    def test_cache_assente_con_codec_recente(self):
        self.installato(VERSIONE)
        self.controllo.touch()
        self.esegui("auto")
        self.assertTrue(self.cache.is_file())
        self.assertNotIn("dnf5", self.chiamate())

    def test_cache_presente_con_codec_recente(self):
        self.installato(VERSIONE)
        self.controllo.touch()
        self.esegui("auto", CACHE_VOCE="1")
        self.assertEqual([comando for comando in self.comandi() if comando[0] == "ldconfig"],
                         [["ldconfig", "-p"]])
        self.assertFalse(self.cache.exists())
        self.assertNotIn("dnf5", self.chiamate())

    def test_cache_riparata_senza_rete(self):
        self.installato()
        self.controllo.touch()
        scaduto = time.time() - 8 * 86400
        os.utime(self.controllo, (scaduto, scaduto))
        esito = self.esegui("auto", CASO="rete")
        self.assertEqual(len(esito.stderr.splitlines()), 1)
        self.assertTrue(self.cache.is_file())
        self.assertEqual(self.lib.read_text(), "codec precedente")
        self.assertEqual(self.versione.read_text(), "versione=vecchia\nfedora=45\n")

    def test_cache_ignorata_dai_comandi_che_non_installano(self):
        self.installato(VERSIONE)
        self.esegui("status")
        self.esegui("disable")
        self.esegui("auto")
        self.assertNotIn("ldconfig", self.chiamate())

    def test_errore_aggiornamento_cache(self):
        for lingua, prefisso in (("it_IT.UTF-8", "ERRORE: "), ("en_US.UTF-8", "ERROR: ")):
            with self.subTest(lingua=lingua):
                esito = self.esegui("auto", codice=1, CASO="ldconfig", LANG=lingua)
                self.assertTrue(esito.stderr.startswith(prefisso), esito.stderr)
                self.assertIn("cache", esito.stderr)
                self.assertFalse(self.controllo.exists())

    def test_stessa_versione_dopo_sette_giorni(self):
        self.installato(VERSIONE)
        sentinella = self.codec / "sentinella"
        sentinella.touch()
        self.controllo.touch()
        ieri_laltro = time.time() - 8 * 86400
        os.utime(self.controllo, (ieri_laltro, ieri_laltro))
        self.esegui("auto")
        self.assertTrue(sentinella.is_file())
        self.assertGreater(self.controllo.stat().st_mtime, ieri_laltro)
        self.assertIn("dnf5", self.chiamate())
        self.assertNotIn("rpm2cpio", self.chiamate())

    def test_blocco_occupato(self):
        self.dati.mkdir()
        with (self.dati / "openh264.lock").open("w") as blocco:
            fcntl.flock(blocco, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.esegui("auto")
            for azione in ("enable", "disable"):
                self.assertIn("in corso", self.esegui(azione, codice=1).stderr)
        self.assertNotIn("dnf5", self.chiamate())
        self.assertFalse(self.segno.exists())

    def test_errore_di_rpm2cpio(self):
        self.installato()
        for lingua, messaggio in (
            ("it_IT.UTF-8", "ERRORE: Estrazione del pacchetto OpenH264 non riuscita.\n"),
            ("en_US.UTF-8", "ERROR: Extracting the OpenH264 package failed.\n"),
        ):
            with self.subTest(lingua=lingua):
                esito = self.esegui("auto", codice=1, CASO="rpm2cpio", LANG=lingua)
                self.assertEqual(esito.stderr, messaggio)
                self.assertEqual(self.lib.read_text(), "codec precedente")
                self.assertEqual(self.versione.read_text(), "versione=vecchia\nfedora=45\n")
                self.assertFalse(self.controllo.exists())
                self.assertCountEqual(self.dati.iterdir(), [self.codec, self.dati / "openh264.lock"])
        self.assertNotIn("cpio", self.chiamate())

    def test_errore_di_cpio(self):
        self.installato()
        for lingua, messaggio in (
            ("it_IT.UTF-8", "ERRORE: Estrazione dei file dal pacchetto OpenH264 non riuscita.\n"),
            ("en_US.UTF-8", "ERROR: Extracting the files from the OpenH264 package failed.\n"),
        ):
            with self.subTest(lingua=lingua):
                esito = self.esegui("auto", codice=1, CASO="cpio", LANG=lingua)
                self.assertEqual(esito.stderr, messaggio)
                self.assertEqual(self.lib.read_text(), "codec precedente")
                self.assertEqual(self.versione.read_text(), "versione=vecchia\nfedora=45\n")
                self.assertFalse(self.controllo.exists())
                self.assertCountEqual(self.dati.iterdir(), [self.codec, self.dati / "openh264.lock"])
        self.assertEqual(self.chiamate().count("cpio"), 2)
        self.assertEqual(self.chiamate().count("rpm2cpio"), 2)

    def test_libreria_assente(self):
        self.installato()
        self.assertIn("libopenh264.so.8", self.esegui("auto", codice=1, CASO="manca").stderr)
        self.assertEqual(self.lib.read_text(), "codec precedente")
        self.assertFalse(self.controllo.exists())

    def test_errore_versione_fedora(self):
        self.esegui("auto", codice=1, CASO="fedora")
        self.assertNotIn("dnf5", self.chiamate())

    def test_ripristina_se_la_seconda_rinomina_fallisce(self):
        self.installato()
        mv = self.bin / "mv"
        mv.write_text('#!/bin/sh\ncase "$*" in */estrazione/usr*) exit 1;; esac\nexec /bin/mv "$@"\n')
        mv.chmod(0o755)
        self.esegui("enable", codice=1)
        self.assertEqual(self.lib.read_text(), "codec precedente")
        self.assertCountEqual(self.dati.iterdir(), [self.codec, self.dati / "openh264.lock"])


class TestIntegrazione(unittest.TestCase):
    def test_unita_systemd(self):
        servizio = configparser.ConfigParser(interpolation=None)
        servizio.optionxform = str
        servizio.read(UNITA / "tumas-openh264.service")
        self.assertEqual(servizio.sections(), ["Unit", "Service"])
        self.assertTrue(servizio["Unit"]["Description"])
        self.assertEqual(servizio["Unit"]["Wants"], "network-online.target")
        self.assertEqual(servizio["Unit"]["After"], "network-online.target")
        self.assertEqual(servizio["Unit"]["ConditionPathExists"], "!/var/lib/tumas/openh264.disattivato")
        self.assertEqual(dict(servizio["Service"]), {
            "Type": "oneshot", "ExecStart": "/usr/libexec/tumas-openh264 auto",
            "TimeoutStartSec": "300", "PrivateTmp": "yes", "ProtectHome": "yes",
        })
        timer = configparser.ConfigParser(interpolation=None)
        timer.read(UNITA / "tumas-openh264.timer")
        self.assertTrue(timer["Unit"]["Description"])
        self.assertEqual(dict(timer["Timer"]), {
            "onbootsec": "1min", "onunitinactivesec": "15min", "unit": "tumas-openh264.service",
        })
        self.assertEqual(timer["Install"]["WantedBy"], "timers.target")

    def test_polkit(self):
        policy = ET.parse(SISTEMA / "usr/share/polkit-1/actions/net.tumas.openh264.policy")
        self.assertEqual(policy.findtext("vendor"), "Tumas OS")
        self.assertEqual(policy.findtext("vendor_url"), "https://tumas.net")
        azione = policy.find("action[@id='net.tumas.openh264']")
        self.assertIsNotNone(azione)
        for tag in ("description", "message"):
            self.assertEqual({e.get("{http://www.w3.org/XML/1998/namespace}lang")
                              for e in azione.findall(tag) if e.text}, {None, "it"})
        for tag, valore in (("allow_any", "auth_admin"), ("allow_inactive", "auth_admin"),
                            ("allow_active", "auth_admin_keep")):
            self.assertEqual(azione.findtext("defaults/" + tag), valore)
        self.assertEqual(azione.findtext("annotate[@key='org.freedesktop.policykit.exec.path']"),
                         "/usr/libexec/tumas-openh264")

    def test_profilo_e_caricatore(self):
        profilo = (SISTEMA / "etc/profile.d/tumas-openh264.sh").read_text()
        self.assertIn("${MOZ_GMP_PATH:-}", profilo)
        percorso = f"{LIB64}/{GMP}"
        self.assertIn(percorso, profilo)
        with tempfile.TemporaryDirectory() as base:
            plugin = Path(base) / "system-installed"
            prova = profilo.replace(percorso, str(plugin)) + '\nprintf "%s" "${MOZ_GMP_PATH:-}"'
            for shell in ("sh", "bash"):
                for esiste, iniziale in ((False, None), (True, None), (True, "altro")):
                    with self.subTest(shell=shell, esiste=esiste, iniziale=iniziale):
                        if esiste:
                            plugin.mkdir(exist_ok=True)
                        env = {} if iniziale is None else {"MOZ_GMP_PATH": iniziale}
                        esito = subprocess.run([shell, "-uc", prova], env=env, capture_output=True,
                                               text=True, check=True)
                        self.assertEqual(esito.stdout, iniziale or (str(plugin) if esiste else ""))
                plugin.rmdir()
        conf = SISTEMA / "etc/ld.so.conf.d/00-tumas-openh264.conf"
        self.assertEqual(conf.read_text(), LIB64 + "\n")

    def test_build(self):
        build = (RADICE / "build_files/build.sh").read_text()
        pacchetti = build.split("\n### 1. Pacchetti", 1)[1].split("\n### 2.", 1)[0]
        self.assertRegex(pacchetti, r"(?m)^dnf5 -y install .*\bgstreamer1-plugin-openh264\b")
        self.assertIn("semanage fcontext -a -t lib_t '/var/lib/tumas/openh264(/.*)?'", pacchetti)
        servizi, controlli = build.split("\n### 9. Servizi", 1)[1].split("\n### 10.", 1)
        self.assertIn("chmod 0755 /usr/libexec/tumas-openh264", servizi)
        self.assertIn("systemctl enable tumas-openh264.timer", servizi)
        self.assertNotIn("systemctl enable tumas-openh264.service", build)
        controlli = controlli.split("\n### 11.", 1)[0].split("\ncontrolla_simboli\n", 1)[1]
        for voce in (
            "rpm -q openh264", "rpm -q mozilla-openh264", "rpm -q noopenh264 gstreamer1-plugin-openh264",
            "test -x /usr/libexec/tumas-openh264", "/usr/lib/systemd/system/tumas-openh264.service",
            "/usr/lib/systemd/system/tumas-openh264.timer", "/usr/share/polkit-1/actions/net.tumas.openh264.policy",
            "/etc/ld.so.conf.d/00-tumas-openh264.conf", "test -s /usr/share/licenses/tumas-openh264/BINARY_LICENSE.txt",
            '/usr/share/pki/rpm-gpg/RPM-GPG-KEY-fedora-$(rpm -E %fedora)-x86_64',
            r"grep -rqs '^\[fedora-cisco-openh264\]' /usr/share/dnf5/repos.d",
            "ldconfig -p", f"{LIB64}/libopenh264.so.8", "test ! -e /var/lib/tumas/openh264",
        ):
            with self.subTest(voce=voce):
                self.assertIn(voce, controlli)
        self.assertIn("\n".join([
            f"install -d -m 0755 {LIB64}",
            f"install -m 0755 /usr/lib64/libopenh264.so.8 {LIB64}/libopenh264.so.8",
            "ldconfig", "rm -rf /var/lib/tumas/openh264", "rmdir /var/lib/tumas 2>/dev/null || true",
        ]), controlli)

    def test_script(self):
        testo = SCRIPT.read_text()
        for voce in ("#!/bin/bash", "set -euo pipefail", "umask 022", "export LC_ALL=C",
                     "id -u", "$EUID", "flock", "mktemp", "rpmkeys", "_pkgverify_level all", "restorecon",
                     "aggiorna_cache", "ldconfig -X"):
            self.assertIn(voce, testo)
