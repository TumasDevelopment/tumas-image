import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


RADICE = Path(__file__).resolve().parents[1]
PREFISSO_WOW64 = "/usr/lib64/wine-wow64"
REGOLA = "semanage fcontext -a -f f -t textrel_shlib_t '/usr/lib/wine-wow64/wine/.+-windows/.+'"
MATCHPATHCON_FINTO = """\
[[ "$1" == -n && "$#" -ge 2 ]] || exit 2
shift
printf '%s\\n' "$@" >> chiamate-matchpathcon
if [[ "$ESITO" == vuoto ]]; then
    exit 0
fi
for percorso in "$@"; do
    if [[ "$ESITO" == lib_t && "$percorso" == */"file di Wine.dat" ]]; then
        printf '%s\\n' 'system_u:object_r:lib_t:s0'
    else
        printf '%s\\n' 'system_u:object_r:textrel_shlib_t:s0'
    fi
done
if [[ "$ESITO" == errore ]]; then
    exit 2
fi
"""


class TestTumasWineSelinux(unittest.TestCase):
    def setUp(self):
        self.build = (RADICE / "build_files/build.sh").read_text(encoding="utf-8")

    def senza_commenti(self, testo):
        return "\n".join(riga for riga in testo.splitlines() if not riga.lstrip().startswith("#"))

    def test_regola_dopo_i_pacchetti(self):
        REGOLA_OPENH264 = "semanage fcontext -a -t lib_t '/var/lib/tumas/openh264(/.*)?'"
        comandi = self.senza_commenti(self.build)
        regole = re.findall(r"(?m)^[ \t]*semanage\b.*$", comandi)
        self.assertEqual(regole, [REGOLA, REGOLA_OPENH264])
        self.assertNotIn(PREFISSO_WOW64, regole[0])

        pacchetti = self.build.split("\n### 1. Pacchetti\n", 1)[1].split("\n### 2. ", 1)[0]
        pacchetti = self.senza_commenti(pacchetti)
        comandi_dnf = re.sub(r"\\\n[ \t]*", " ", pacchetti)
        installazioni = list(re.finditer(r"(?m)^dnf5\b[^\n]*\binstall\b.*$", comandi_dnf))
        self.assertTrue(installazioni, "Installazioni dnf5 assenti nella sezione 1")
        self.assertLess(installazioni[-1].end(), comandi_dnf.index(REGOLA))
        self.assertTrue(pacchetti.rstrip().endswith(REGOLA_OPENH264))

    def test_selinux_resta_attivo(self):
        self.assertNotRegex(
            self.senza_commenti(self.build),
            r"\bsetenforce\b|\bSELINUX=['\"]?(?:permissive|disabled)\b|\bsemanage\s+permissive\b",
        )

    def blocco_controlli(self):
        sezione = self.build.split("\n### 10. Controlli", 1)[1].split("\n### 11.", 1)[0]
        inizio = sezione.index(f"\ntest -d {PREFISSO_WOW64}/wine/i386-windows\n")
        inizio = sezione.index("\n", inizio + 1) + 1
        fine = sezione.index("\npacchetti_installati=", inizio - 1)
        return sezione[inizio:fine]

    def test_posizione_e_uso_di_matchpathcon(self):
        self.assertRegex(self.senza_commenti(self.blocco_controlli()), r"\bmatchpathcon[ \t]+-n\b")

    def verifica_blocco(self, esito, codice, *, dll=True, preludio="", errore="ERRORE:"):
        blocco = self.blocco_controlli().replace(PREFISSO_WOW64, "$PWD")
        for opzioni in ([], ["-ouex", "pipefail"]):
            with self.subTest(opzioni=opzioni), tempfile.TemporaryDirectory() as temporanea:
                cartella = Path(temporanea).resolve()
                binari = cartella / "bin"
                binari.mkdir()
                for nome in ("bash", "find", "xargs", "awk"):
                    programma = shutil.which(nome)
                    self.assertIsNotNone(programma, f"Programma assente: {nome}")
                    (binari / nome).symlink_to(Path(programma).absolute())
                bash = binari / "bash"
                matchpathcon = binari / "matchpathcon"
                matchpathcon.write_text(f"#!{bash}\n{MATCHPATHCON_FINTO}", encoding="utf-8")
                matchpathcon.chmod(0o700)

                i386 = cartella / "wine/i386-windows"
                i386.mkdir(parents=True)
                file_wine = cartella / "wine/x86_64-windows/cartella interna/file di Wine.dat"
                file_wine.parent.mkdir(parents=True)
                file_wine.touch()
                (cartella / "wine/da ignorare.dll").touch()
                dll_wine = i386 / "kernel 32.dll"
                if dll:
                    dll_wine.touch()

                risultato = subprocess.run(
                    [str(bash), *opzioni, "-c", preludio + blocco],
                    cwd=cartella, env={"PATH": str(binari), "ESITO": esito},
                    stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8", timeout=10,
                )
                self.assertEqual(risultato.returncode, codice, risultato.stderr)
                if codice:
                    self.assertTrue(
                        any(riga.startswith(errore) for riga in risultato.stderr.splitlines()),
                        risultato.stderr,
                    )

                registro = cartella / "chiamate-matchpathcon"
                ricevuti = registro.read_text(encoding="utf-8").splitlines() if registro.exists() else []
                self.assertCountEqual(ricevuti, [str(dll_wine), str(file_wine)] if dll else [])

    def test_etichette_corrette(self):
        self.verifica_blocco("corretto", 0)

    def test_etichetta_errata_su_un_file(self):
        self.verifica_blocco("lib_t", 1)

    def test_dll_a_32_bit_assenti(self):
        self.verifica_blocco("corretto", 1, dll=False, errore="ERRORE: nessuna DLL")

    def test_errore_di_matchpathcon(self):
        self.verifica_blocco("errore", 1)

    def test_nessuna_etichetta_restituita(self):
        self.verifica_blocco("vuoto", 1)

    def test_errore_di_find_nella_pipeline(self):
        self.verifica_blocco(
            "corretto", 1,
            preludio='find() { command find "$@" && [[ "$1" != "$PWD/wine" ]]; }\n',
        )
