import shlex
import subprocess
import tempfile
import unittest
from pathlib import Path


PROFILO = Path(__file__).resolve().parents[1] / "system_files/etc/profile.d/00-tumas-terminale.sh"
MESSAGGIO = (
    "Benvenuto in Tumas OS.\n"
    "Il sistema è un'immagine: si aggiorna tutto insieme e si può tornare indietro.\n"
    "Per installare le applicazioni usa Discover oppure «tumas install».\n"
    "Per gli strumenti di sviluppo crea un contenitore con «toolbox create».\n"
    "Questo messaggio compare una volta sola.\n\n"
)


class TestTumasTerminale(unittest.TestCase):
    def setUp(self):
        temporanea = tempfile.TemporaryDirectory()
        self.addCleanup(temporanea.cleanup)
        base = Path(temporanea.name)
        self.home = base / "home utente"
        self.home.mkdir()
        self.config = self.home / ".config"
        self.marcatore = self.config / "toolbox/host-welcome-shown"
        self.ostree = base / "ostree-booted"
        self.ostree.touch()
        self.toolboxenv = base / ".toolboxenv"
        self.profilo = base / PROFILO.name
        testo = PROFILO.read_text(encoding="utf-8")
        testo = testo.replace("/run/ostree-booted", shlex.quote(str(self.ostree)))
        testo = testo.replace("/run/.toolboxenv", shlex.quote(str(self.toolboxenv)))
        self.profilo.write_text(testo, encoding="utf-8")

    def esegui(self, comando='PS1=prompt; . "$1"', *, shell="bash", opzioni="-uc", env=None):
        esito = subprocess.run(
            [shell, opzioni, comando, shell, str(self.profilo)],
            env={"HOME": str(self.home)} if env is None else env,
            capture_output=True, encoding="utf-8",
        )
        self.assertEqual(esito.stderr, "")
        self.assertEqual(esito.returncode, 0)
        return esito.stdout

    def test_prima_e_seconda_apertura(self):
        self.assertEqual(self.esegui(), MESSAGGIO)
        self.assertTrue(self.marcatore.is_file())
        self.assertEqual(self.esegui(), "")

    def test_ps1_vuoto_o_assente(self):
        for comando in ('PS1=; . "$1"', 'unset PS1; . "$1"'):
            with self.subTest(comando=comando):
                self.assertEqual(self.esegui(comando), "")
                self.assertFalse(self.config.exists())

    def test_senza_ostree(self):
        self.ostree.unlink()
        self.assertEqual(self.esegui(), "")
        self.assertFalse(self.config.exists())

    def test_dentro_toolbx(self):
        self.toolboxenv.touch()
        self.assertEqual(self.esegui(), "")
        self.assertFalse(self.config.exists())

    def test_shell_sh(self):
        self.assertEqual(self.esegui('unset BASH_VERSION; PS1=prompt; . "$1"', shell="sh"), "")
        self.assertFalse(self.config.exists())

    def test_senza_home_e_xdg(self):
        self.assertEqual(self.esegui(env={}), "")
        self.assertFalse(self.config.exists())

    def test_config_xdg_con_spazi(self):
        config_xdg = self.home / "config utente"
        env = {"HOME": str(self.home), "XDG_CONFIG_HOME": str(config_xdg)}
        self.assertEqual(self.esegui(env=env), MESSAGGIO)
        self.assertTrue((config_xdg / "toolbox/host-welcome-shown").is_file())
        self.assertFalse(self.config.exists())

    def test_cartella_non_creabile(self):
        self.config.touch()
        comando = 'PS1=prompt; . "$1"; printf "profilo letto\n"'
        self.assertEqual(self.esegui(comando, opzioni="-euc"), MESSAGGIO + "profilo letto\n")
        self.assertFalse(self.marcatore.exists())

    def test_set_eu(self):
        comando = 'PS1=prompt; . "$1"; printf "profilo letto\n"'
        self.assertEqual(self.esegui(comando, opzioni="-euc"), MESSAGGIO + "profilo letto\n")
        self.assertTrue(self.marcatore.is_file())

    def test_nessuna_variabile_nuova(self):
        comando = '''
PS1=prompt
prima=$(compgen -v | grep -vxE '(_|PIPESTATUS|prima|dopo)' | sort -u)
. "$1"
dopo=$(compgen -v | grep -vxE '(_|PIPESTATUS|prima|dopo)' | sort -u)
[ "$prima" = "$dopo" ]
'''
        self.assertEqual(self.esegui(comando), MESSAGGIO)

    def test_nome_e_fine_riga(self):
        self.assertLess(PROFILO.name, "toolbox.sh")
        self.assertNotIn(b"\r", PROFILO.read_bytes())
