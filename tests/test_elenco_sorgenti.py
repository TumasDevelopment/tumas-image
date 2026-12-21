import ast
import csv
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


RADICE = Path(__file__).resolve().parents[1]
SCRIPT = RADICE / "scripts" / "elenco-sorgenti.py"
FILE_ATTESI = {"pacchetti.csv", "sorgenti.csv", "riepilogo.md"}
LICENZA_LUNGA = "(GPL-3.0-or-later OR MIT) AND (BSD-2-Clause OR Apache-2.0)"
INGRESSO = (
    f"zeta\t2-1\tnoarch\t{LICENZA_LUNGA}\tzeta-2-1.src.rpm\tTerzi\n"
    "alfa-tools\t1-1\tx86_64\tMIT\talfa-1-1.src.rpm\tFedora Project\n"
    "orfano\t1-1\tnoarch\t\t(none)\t\n"
    "gpg-pubkey\t1-1\t(none)\tpubkey\t(none)\t(none)\n"
    "alfa\t2-1\tnoarch\tMIT\talfa-1-1.src.rpm\tFedora Project\n"
    "alfa\t1-1\tx86_64\tBSD-3-Clause\talfa-1-1.src.rpm\tAltro\n"
    "alfa\t1-1\ti686\tBSD-3-Clause\talfa-1-1.src.rpm\tAltro\n"
    "alfa\t1-1\tx86_64\tBSD-3-Clause\talfa-1-1.src.rpm\tAltro\n"
)


def esegui(*argomenti, ingresso=None):
    return subprocess.run(
        [sys.executable, "-B", str(SCRIPT), *map(str, argomenti)],
        input=ingresso, capture_output=True, encoding="utf-8",
    )


def righe_csv(percorso):
    with percorso.open(encoding="utf-8", newline="") as file:
        return list(csv.reader(file))


def contenuto(cartella):
    return {file.name: file.read_bytes() for file in cartella.iterdir()}


class ElencoSorgenti(unittest.TestCase):
    def setUp(self):
        temporanea = tempfile.TemporaryDirectory()
        self.addCleanup(temporanea.cleanup)
        self.cartella = Path(temporanea.name)
        self.ingresso = self.cartella / "rpm.tsv"
        self.uscita = self.cartella / "uscita"

    def da_file(self, testo):
        self.ingresso.write_bytes(testo.encode("utf-8"))
        return esegui(self.ingresso, "--uscita", self.uscita)

    def riepilogo(self):
        return (self.uscita / "riepilogo.md").read_text(encoding="utf-8")

    def verifica_errore(self, esito, messaggio):
        self.assertEqual(esito.returncode, 1, esito.stderr)
        self.assertTrue(esito.stderr.startswith(f"elenco-sorgenti.py: {messaggio}"), esito.stderr)

    def test_elenco_pacchetti_e_sorgenti(self):
        esito = self.da_file(INGRESSO)
        self.assertEqual(esito.returncode, 0, esito.stderr)
        self.assertEqual({file.name for file in self.uscita.iterdir()}, FILE_ATTESI)

        intestazione, *pacchetti = righe_csv(self.uscita / "pacchetti.csv")
        self.assertEqual(intestazione, ["nome", "versione", "architettura", "licenza", "srpm", "fornitore"])
        self.assertEqual(len(pacchetti), 6)
        self.assertNotIn("gpg-pubkey", [riga[0] for riga in pacchetti])
        self.assertIn(["zeta", "2-1", "noarch", LICENZA_LUNGA, "zeta-2-1.src.rpm", "Terzi"], pacchetti)
        self.assertIn(["orfano", "1-1", "noarch", "", "(none)", "(none)"], pacchetti)

        self.assertEqual(righe_csv(self.uscita / "sorgenti.csv"), [
            ["srpm", "fornitore", "licenze", "pacchetti"],
            ["(none)", "(none)", "", "orfano"],
            ["alfa-1-1.src.rpm", "Altro; Fedora Project", "BSD-3-Clause; MIT", "alfa; alfa-tools"],
            ["zeta-2-1.src.rpm", "Terzi", LICENZA_LUNGA, "zeta"],
        ])
        riepilogo = self.riepilogo()
        self.assertIn("- Pacchetti: 6\n- Pacchetti ignorati (gpg-pubkey): 1\n- SRPM: 3\n", riepilogo)
        self.assertIn("| (none) | 1 |\n| Altro | 2 |\n| Fedora Project | 2 |\n| Terzi | 1 |\n", riepilogo)
        self.assertIn("- zeta 2-1 (Terzi)\n", riepilogo)
        self.assertIn("- orfano 1-1 (SRPM: (none), licenza: )\n", riepilogo)

    def test_licenze_gpl_e_mpl(self):
        licenze = ("gpl-3.0-or-later", "LGPL-2.1-or-later", "AGPL-3.0-only", "MPL-2.0", "MIT")
        ingresso = "".join(
            f"p{numero}\t1-1\tnoarch\t{licenza}\tcomune.src.rpm\tFedora Project\n"
            for numero, licenza in enumerate(licenze)
        )
        esito = self.da_file(ingresso)
        self.assertEqual(esito.returncode, 0, esito.stderr)
        riepilogo = self.riepilogo()
        self.assertIn("4 pacchetti nominano GPL, LGPL, AGPL o MPL.", riepilogo)
        self.assertIn("Il conteggio è una ricerca nel testo e non un parere legale.", riepilogo)
        self.assertEqual(riepilogo.count("- Nessuno.\n"), 2)

    def test_licenze_gpl_mpl_solo_se_la_sigla_comincia_li(self):
        licenze = (
            "GPL-2.0-or-later",
            "gpl-2.0-or-later",
            "LGPLv2+",
            "AGPL-3.0-only",
            "MPL-2.0",
            "MPLv1.1",
            "LicenseRef-Callaway-LGPLv2+",
            "(GPL-3.0-or-later OR MIT)",
            "(MPL-2.0 OR GPL-2.0-only)",
            "HPND-Pbmplus",
            "LicenseRef-BSD-3-Clause-Clear-WITH-AdditionRef-AOMPL-1.0",
            "LicenseRef-BSD-3-Clause-Clear-WITH-AdditionRef-AOMPL-1.0",
            "MIT",
        )
        ingresso = "".join(
            f"p{numero}\t1-1\tnoarch\t{licenza}\tcomune.src.rpm\tFedora Project\n"
            for numero, licenza in enumerate(licenze)
        )
        esito = self.da_file(ingresso)
        self.assertEqual(esito.returncode, 0, esito.stderr)
        riepilogo = self.riepilogo()
        self.assertIn("9 pacchetti nominano GPL, LGPL, AGPL o MPL.", riepilogo)
        self.assertIn("Il conteggio è una ricerca nel testo e non un parere legale.", riepilogo)

    def test_srpm_o_licenza_mancanti(self):
        casi = (("a", "MIT", "(none)"), ("b", "", "b.src.rpm"), ("c", "(none)", "c.src.rpm"))
        ingresso = "".join(f"{nome}\t1-1\tnoarch\t{licenza}\t{srpm}\tFedora Project\n"
                           for nome, licenza, srpm in casi)
        esito = self.da_file(ingresso)
        self.assertEqual(esito.returncode, 0, esito.stderr)
        for nome, licenza, srpm in casi:
            self.assertIn(f"- {nome} 1-1 (SRPM: {srpm}, licenza: {licenza})\n", self.riepilogo())

    def test_ordine_e_ripetibilita(self):
        esito = self.da_file(INGRESSO)
        self.assertEqual(esito.returncode, 0, esito.stderr)
        prima_uscita = contenuto(self.uscita)
        pacchetti = righe_csv(self.uscita / "pacchetti.csv")[1:]
        chiavi = [riga[:3] for riga in pacchetti]
        self.assertEqual(chiavi, sorted(chiavi))
        sorgenti = [riga[0] for riga in righe_csv(self.uscita / "sorgenti.csv")[1:]]
        self.assertEqual(sorgenti, sorted(sorgenti))
        self.uscita = self.cartella / "altra-uscita"
        esito = self.da_file(INGRESSO)
        self.assertEqual(esito.returncode, 0, esito.stderr)
        self.assertEqual(prima_uscita, contenuto(self.uscita))
        for dati in prima_uscita.values():
            self.assertNotIn(b"\r", dati)
            self.assertTrue(dati.endswith(b"\n"))

    def test_errori_ingresso_senza_file_scritti(self):
        valida = "ok\t1-1\tnoarch\tMIT\tok.src.rpm\tFedora Project\n"
        casi = (
            (valida + "nome\t1-1\n", "riga 2: numero di campi 2, attesi 6."),
            (valida + "\t1-1\tnoarch\tMIT\t(none)\t(none)\n", "riga 2: nome del pacchetto vuoto."),
            ("", "riga 1: ingresso vuoto."),
        )
        for testo, messaggio in casi:
            with self.subTest(messaggio=messaggio):
                self.verifica_errore(self.da_file(testo), messaggio)
                self.assertFalse(self.uscita.exists())

    def test_file_illeggibile(self):
        esito = esegui(self.ingresso, "--uscita", self.uscita)
        self.verifica_errore(esito, "operazione sui file non riuscita (")
        self.assertFalse(self.uscita.exists())

    def test_errore_di_scrittura_rimuove_il_temporaneo(self):
        (self.uscita / "pacchetti.csv").mkdir(parents=True)
        self.verifica_errore(self.da_file(INGRESSO), "operazione sui file non riuscita (")
        self.assertEqual([file.name for file in self.uscita.iterdir()], ["pacchetti.csv"])

    def test_stdin(self):
        ingresso = INGRESSO.replace("Terzi", "Società terza").replace("\n", "\r\n")
        esito = self.da_file(ingresso)
        self.assertEqual(esito.returncode, 0, esito.stderr)
        da_file = contenuto(self.uscita)
        da_stdin = self.cartella / "stdin"
        esito = esegui("-", "--uscita", da_stdin, ingresso=ingresso)
        self.assertEqual(esito.returncode, 0, esito.stderr)
        self.assertEqual(da_file, contenuto(da_stdin))

    def test_celle_pericolose_e_markdown(self):
        ingresso = (
            "=1+1\t1-1\tnoarch\t-x\t+uno.src.rpm\t@SUM(A1)\n"
            "due\t1-1\tnoarch\tMIT\tdue.src.rpm\tDue|Tre\rQuattro\n"
        )
        esito = self.da_file(ingresso)
        self.assertEqual(esito.returncode, 0, esito.stderr)
        pacchetti = righe_csv(self.uscita / "pacchetti.csv")
        self.assertEqual(pacchetti[1], ["'=1+1", "1-1", "noarch", "'-x", "'+uno.src.rpm", "'@SUM(A1)"])
        self.assertEqual(pacchetti[2][-1], "Due|Tre\rQuattro")
        sorgenti = righe_csv(self.uscita / "sorgenti.csv")
        self.assertEqual(sorgenti[1], ["'+uno.src.rpm", "'@SUM(A1)", "'-x", "'=1+1"])
        self.assertIn(r"| Due\|Tre Quattro | 1 |" + "\n", self.riepilogo())
        self.assertIn(r"- due 1-1 (Due\|Tre Quattro)" + "\n", self.riepilogo())

    def test_nessun_programma_o_rete(self):
        albero = ast.parse(SCRIPT.read_text(encoding="utf-8"))
        vietati = {"subprocess", "urllib", "http", "socket", "requests"}
        alias_os = {"os"}
        for nodo in ast.walk(albero):
            if isinstance(nodo, ast.Import):
                for alias in nodo.names:
                    self.assertNotIn(alias.name.split(".")[0], vietati)
                    if alias.name == "os":
                        alias_os.add(alias.asname or "os")
            elif isinstance(nodo, ast.ImportFrom) and nodo.module:
                self.assertNotIn(nodo.module.split(".")[0], vietati)
                if nodo.module == "os":
                    self.assertTrue({"system", "popen"}.isdisjoint(alias.name for alias in nodo.names))
        for nodo in ast.walk(albero):
            if isinstance(nodo, ast.Attribute) and isinstance(nodo.value, ast.Name) and nodo.value.id in alias_os:
                self.assertNotIn(nodo.attr, {"system", "popen"})

    def test_aiuto(self):
        esito = esegui("--help")
        self.assertEqual(esito.returncode, 0, esito.stderr)
        self.assertIn(
            r"rpm -qa --qf '%{NAME}\t%{VERSION}-%{RELEASE}\t%{ARCH}\t%{LICENSE}\t%{SOURCERPM}\t%{VENDOR}\n'",
            esito.stdout,
        )
        self.assertIn("- per leggere da stdin", esito.stdout)
