import os
import shlex
import subprocess
import tempfile
import unittest
from pathlib import Path


RADICE = Path(__file__).resolve().parents[1]
BACKEND_FWUPD = "/usr/lib64/qt6/plugins/discover/fwupd-backend.so"
PACCHETTI_PER_ARGOMENTO = {
    "firmware": ("fwupd", "fwupd-efi", "plasma-discover"),
    "stampanti": ("cups", "cups-filters", "ipp-usb", "gutenprint-cups", "hplip", "plasma-print-manager"),
    "scanner": ("sane-backends", "sane-airscan"),
    "accessibilità": ("orca", "speech-dispatcher", "speech-dispatcher-espeak-ng", "espeak-ng", "brltty"),
    "macchine virtuali": (
        "open-vm-tools", "open-vm-tools-desktop", "virtualbox-guest-additions",
        "hyperv-daemons", "qemu-guest-agent", "spice-vdagent",
    ),
}
PACCHETTI = [nome for gruppo in PACCHETTI_PER_ARGOMENTO.values() for nome in gruppo]

CONTROLLI = """# Verifica i componenti per firmware, stampa, scanner, accessibilità e macchine virtuali.
if ! rpm -q fwupd fwupd-efi plasma-discover; then echo "ERRORE: mancano pacchetti per il firmware del PC" >&2; exit 1; fi
if [[ ! -f /usr/lib64/qt6/plugins/discover/fwupd-backend.so ]]; then echo "ERRORE: manca il backend fwupd per il firmware di Discover" >&2; exit 1; fi
if ! rpm -q cups cups-filters ipp-usb gutenprint-cups hplip plasma-print-manager; then echo "ERRORE: mancano pacchetti per le stampanti" >&2; exit 1; fi
if ! rpm -q sane-backends sane-airscan; then echo "ERRORE: mancano pacchetti per gli scanner" >&2; exit 1; fi
if ! rpm -q orca speech-dispatcher speech-dispatcher-espeak-ng espeak-ng brltty; then echo "ERRORE: mancano pacchetti per l'accessibilità" >&2; exit 1; fi
if ! rpm -q open-vm-tools open-vm-tools-desktop virtualbox-guest-additions hyperv-daemons qemu-guest-agent spice-vdagent; then echo "ERRORE: mancano pacchetti per le macchine virtuali" >&2; exit 1; fi"""

RPM_FINTO = """rpm() {
    shift
    for nome in "$@"; do
        case " $PACCHETTI " in
            *" $nome "*) ;;
            *) return 1 ;;
        esac
    done
}
"""


class TestPacchettiIndispensabili(unittest.TestCase):
    def setUp(self):
        build = (RADICE / "build_files/build.sh").read_text(encoding="utf-8")
        self.sezione = build.split("\n### 10. Controlli", 1)[1].split("\n### 11. Pulizia", 1)[0]

    def blocco(self):
        inizio = CONTROLLI.splitlines()[0]
        _, commento, seguito = self.sezione.partition(inizio)
        self.assertEqual(commento, inizio)
        return commento + seguito.split("\n\n", 1)[0]

    def prepara_prova(self, cartella):
        backend = Path(cartella) / "fwupd-backend.so"
        blocco = self.blocco().replace(BACKEND_FWUPD, shlex.quote(str(backend)))
        (Path(cartella) / "prova.sh").write_text(
            RPM_FINTO + blocco + "\necho OK\n", encoding="utf-8",
        )
        return backend

    def esegui_prova(self, cartella, pacchetti):
        return subprocess.run(
            ["bash", "prova.sh"], cwd=cartella,
            env={**os.environ, "PACCHETTI": " ".join(pacchetti)},
            capture_output=True, text=True,
        )

    def test_testo_del_blocco(self):
        self.assertIn(CONTROLLI, self.sezione)
        self.assertIn(BACKEND_FWUPD, self.blocco())

    def test_pacchetti_nei_controlli(self):
        pacchetti_verificati = []
        for riga in self.blocco().splitlines():
            if riga.startswith("if "):
                self.assertIn("; exit 1;", riga)
            if riga.startswith("if ! rpm -q "):
                pacchetti_verificati.extend(riga.split(";", 1)[0].split()[4:])
        self.assertCountEqual(pacchetti_verificati, PACCHETTI)

    def test_pacchetto_mancante_per_ogni_argomento(self):
        with tempfile.TemporaryDirectory() as cartella:
            backend = self.prepara_prova(cartella)
            backend.touch()
            for argomento, gruppo in PACCHETTI_PER_ARGOMENTO.items():
                mancante = gruppo[0]
                with self.subTest(argomento=argomento, mancante=mancante):
                    presenti = [nome for nome in PACCHETTI if nome != mancante]
                    esito = self.esegui_prova(cartella, presenti)
                    self.assertEqual(esito.returncode, 1, esito.stderr)
                    self.assertNotIn("OK", esito.stdout)
                    self.assertIn(argomento, esito.stderr)

    def test_backend_fwupd_presente_o_mancante(self):
        with tempfile.TemporaryDirectory() as cartella:
            backend = self.prepara_prova(cartella)
            backend.touch()
            esito = self.esegui_prova(cartella, PACCHETTI)
            self.assertEqual(esito.returncode, 0, esito.stderr)
            self.assertEqual(esito.stdout.strip(), "OK")

            backend.unlink()
            esito = self.esegui_prova(cartella, PACCHETTI)
            self.assertEqual(esito.returncode, 1, esito.stderr)
            self.assertNotIn("OK", esito.stdout)
            self.assertIn("firmware", esito.stderr)

    def test_guida_virtualbox_e_hyper_v(self):
        guida = (RADICE / "docs/MACCHINA-VIRTUALE.md").read_text(encoding="utf-8")
        piattaforme = guida.split("\n## Piattaforme\n", 1)[1].split("\n## ", 1)[0]
        sezione = guida.split("\n## VirtualBox e Hyper-V\n", 1)[1].split("\n## ", 1)[0]
        opzioni = next(riga for riga in guida.splitlines() if riga.startswith("- Scegli un programma"))
        for nome in ("VirtualBox", "Hyper-V"):
            with self.subTest(piattaforma=nome):
                self.assertIn(nome, opzioni)
                righe = [
                    riga.split("|")[1:-1] for riga in piattaforme.splitlines()
                    if riga.startswith("|") and nome in riga.split("|")[1]
                ]
                self.assertEqual(len(righe), 1)
                self.assertEqual(len(righe[0]), 4)
                self.assertEqual(righe[0][3].strip(), "Non provato.")
        self.assertIn("Nessuno dei due è stato provato.", sezione)
