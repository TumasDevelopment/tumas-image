import gettext
import os
from pathlib import Path
import runpy
import stat
import struct
import subprocess
import sys
import tempfile
import tomllib
import unittest


RADICE = Path(__file__).resolve().parents[1]
SCRIPT = RADICE / "build_files/tumas-portafogli-mo.py"
INTESTAZIONE = (
    "Content-Type: text/plain; charset=UTF-8\n"
    "Plural-Forms: nplurals=2; plural=(n != 1);\n"
)


def scrivi_mo(percorso, voci, *, ordine="<", tabella_hash=(), codifica="utf-8", ordina=True):
    voci = [(chiave.encode(codifica), testo.encode(codifica)) for chiave, testo in voci]
    if ordina:
        voci.sort()
    numero = len(voci)
    originali, traduzioni, hash_offset = 28, 28 + 8 * numero, 28 + 16 * numero
    dati = bytearray(struct.pack(
        ordine + "7I", 0x950412DE, 0, numero, originali, traduzioni, len(tabella_hash), hash_offset,
    ))
    dati.extend(b"\0" * (16 * numero))
    dati.extend(struct.pack(f"{ordine}{len(tabella_hash)}I", *tabella_hash))
    for indice, (chiave, testo) in enumerate(voci):
        for tabella, stringa in ((originali, chiave), (traduzioni, testo)):
            struct.pack_into(ordine + "2I", dati, tabella + 8 * indice, len(stringa), len(dati))
            dati.extend(stringa + b"\0")
    percorso.write_bytes(dati)


def leggi_voci(percorso):
    dati = percorso.read_bytes()
    ordine = "<" if dati.startswith(b"\xde\x12\x04\x95") else ">"
    _, _, numero, originali, traduzioni, _, _ = struct.unpack_from(ordine + "7I", dati)
    colonne = []
    for inizio in (originali, traduzioni):
        descrittori = dati[inizio:inizio + 8 * numero]
        colonne.append([
            dati[posizione:posizione + lunghezza]
            for lunghezza, posizione in struct.iter_unpack(ordine + "2I", descrittori)
        ])
    return list(zip(*colonne))


class TestTumasPortafogliMo(unittest.TestCase):
    def setUp(self):
        temporanea = tempfile.TemporaryDirectory(prefix="tumas-portafogli-mo-")
        self.addCleanup(temporanea.cleanup)
        self.cartella = Path(temporanea.name).resolve()
        self.catalogo = self.cartella / "portafogli.mo"

    def avvia(self, *argomenti, codice=0):
        esito = subprocess.run(
            [sys.executable, "-I", str(SCRIPT), *map(str, argomenti)],
            cwd=self.cartella, stdin=subprocess.DEVNULL, capture_output=True,
            encoding="utf-8", timeout=10,
        )
        diagnostica = f"stdout:\n{esito.stdout}\nstderr:\n{esito.stderr}"
        self.assertEqual(esito.returncode, codice, diagnostica)
        return esito

    def test_sostituzioni_e_log(self):
        frasi = (
            ("Utenti autorizzati ad accedere, le password sono archiviate in KWallet",
             "Utenti autorizzati ad accedere, le password sono archiviate nel Portafogli"),
            ("Che cos'è KWallet?", "Che cos'è il Portafogli?"),
            ("Che cos’è KWallet?", "Che cos’è il Portafogli?"),
            ("Usa &KWallet per l'interfaccia di Secret Service",
             "Usa &Portafogli per l'interfaccia di Secret Service"),
            ("Benvenuto in KWallet, il sistema di gestione portafogli di KDE.",
             "Benvenuto nel Portafogli, il sistema di gestione dei portafogli."),
            ("Copyright ©2013–2017, gli autori di KWallet Manager",
             "Copyright ©2013–2017, gli autori del Gestore dei portafogli"),
            ("Il sistema di portafogli di KDE non è abilitato.",
             "Il sistema dei portafogli non è abilitato."),
            ("Apri il sistema di portafogli di KDE.", "Apri il sistema dei portafogli."),
            ("Portafogli di KDE", "Portafogli"),
            ("Configura i portafogli di KDE", "Configura i portafogli"),
            ("KWallet Manager", "Gestore dei portafogli"),
            ("KWalletManager sarà terminato", "il Gestore dei portafogli sarà terminato"),
            ("Interfaccia di interrogazione di KWallet", "Interfaccia di interrogazione del Portafogli"),
            ("Apri KWallet", "Apri Portafogli"),
        )
        voci = [("", INTESTAZIONE)]
        voci.extend((f"Messaggio {indice:02d}", prima) for indice, (prima, _) in enumerate(frasi))
        scrivi_mo(self.catalogo, voci)

        esito = self.avvia(self.catalogo)

        with self.catalogo.open("rb") as file:
            catalogo = gettext.GNUTranslations(file)
        self.assertIn(f"{len(frasi)} traduzioni cambiate", esito.stdout)
        for indice, (prima, dopo) in enumerate(frasi):
            with self.subTest(prima=prima):
                self.assertEqual(catalogo.gettext(f"Messaggio {indice:02d}"), dopo)
                self.assertIn(prima, esito.stdout)
                self.assertIn(dopo, esito.stdout)

    def test_intestazione_msgid_contesto_e_plurali(self):
        intestazione = INTESTAZIONE + "X-Nota: Portafogli di KDE\n"
        scrivi_mo(self.catalogo, [
            ("", intestazione),
            ("menu KWallet\x04KWallet item\0KWallet items", "Voce di KWallet\0Voci in KWallet"),
            ("menu\x04KWallet", "portafogli di kde e kwallet"),
        ])
        voci_prima = leggi_voci(self.catalogo)

        esito = self.avvia(self.catalogo)

        voci_dopo = leggi_voci(self.catalogo)
        self.assertEqual([chiave for chiave, _ in voci_prima], [chiave for chiave, _ in voci_dopo])
        self.assertEqual(voci_dopo[0], (b"", intestazione.encode("utf-8")))
        self.assertIn("1 traduzione cambiata", esito.stdout)
        with self.catalogo.open("rb") as file:
            catalogo = gettext.GNUTranslations(file)
        self.assertEqual(catalogo.pgettext("menu", "KWallet"), "portafogli di kde e kwallet")
        self.assertEqual(
            catalogo.npgettext("menu KWallet", "KWallet item", "KWallet items", 1), "Voce del Portafogli",
        )
        self.assertEqual(
            catalogo.npgettext("menu KWallet", "KWallet item", "KWallet items", 2), "Voci nel Portafogli",
        )

    def test_riordina_le_voci_quando_riscrive(self):
        scrivi_mo(self.catalogo, [
            ("Z", "Ultima"), ("", INTESTAZIONE), ("A", "Apri KWallet"), ("M", "In mezzo"),
        ], ordina=False)

        esito = self.avvia(self.catalogo)

        self.assertEqual(esito.stderr.splitlines(), [f"Avviso — voci riordinate in {self.catalogo}"])
        self.assertIn("1 traduzione cambiata", esito.stdout)
        self.assertEqual(leggi_voci(self.catalogo), [
            (b"", INTESTAZIONE.encode("utf-8")),
            (b"A", b"Apri Portafogli"), (b"M", b"In mezzo"), (b"Z", b"Ultima"),
        ])

    def test_riordina_contesto_e_plurali_con_intestazione_fuori_ordine(self):
        intestazione = INTESTAZIONE.replace("UTF-8", "cp1252")
        scrivi_mo(self.catalogo, [
            ("zeta\x04Wallet\0Wallets", "Che cos’è KWallet?\0Voci in KWallet"),
            ("Wallet", "Portafogli"),
            ("", intestazione),
            ("alfa\x04Wallet", "Preferenze"),
        ], codifica="cp1252", ordina=False)

        self.avvia(self.catalogo)

        self.assertEqual(leggi_voci(self.catalogo), [
            (b"", intestazione.encode("cp1252")),
            (b"Wallet", b"Portafogli"),
            (b"alfa\x04Wallet", b"Preferenze"),
            (b"zeta\x04Wallet\0Wallets", "Che cos’è il Portafogli?\0Voci nel Portafogli".encode("cp1252")),
        ])

    def test_chiavi_duplicate_lasciano_intatto_originale(self):
        for duplicato in ("ctx\x04Wallet", "ctx\x04Wallet\0Wallets"):
            scrivi_mo(self.catalogo, [
                ("ctx\x04Wallet", "KWallet"), ("z", "Ultima"), (duplicato, "Portafogli"),
            ], ordina=False)
            dati = self.catalogo.read_bytes()
            for opzioni in ((), ("--controlla",)):
                with self.subTest(duplicato=duplicato, opzioni=opzioni):
                    esito = self.avvia(*opzioni, self.catalogo, codice=1)

                    self.assertIn("duplicati", esito.stderr)
                    self.assertEqual(self.catalogo.read_bytes(), dati)

    def test_catalogo_fuori_ordine_pulito_non_riscritto(self):
        scrivi_mo(self.catalogo, [("Z", "Ultima"), ("A", "Prima")], ordina=False)
        os.utime(self.catalogo, (1_000_000_000, 1_000_000_000))
        dati = self.catalogo.read_bytes()
        modifica = self.catalogo.stat().st_mtime_ns

        for opzioni in ((), ("--controlla",)):
            with self.subTest(opzioni=opzioni):
                esito = self.avvia(*opzioni, self.catalogo)

                self.assertIn("0 traduzioni cambiate", esito.stdout)
                self.assertEqual(esito.stderr, "")
                self.assertEqual(self.catalogo.read_bytes(), dati)
                self.assertEqual(self.catalogo.stat().st_mtime_ns, modifica)

    def test_ordine_dei_byte_e_rimozione_tabella_hash(self):
        for ordine, magico in (("<", b"\xde\x12\x04\x95"), (">", b"\x95\x04\x12\xde")):
            with self.subTest(ordine=ordine):
                scrivi_mo(self.catalogo, [("A", "KWallet")], ordine=ordine, tabella_hash=(0, 0, 1))

                self.avvia(self.catalogo)

                dati = self.catalogo.read_bytes()
                self.assertTrue(dati.startswith(magico))
                self.assertEqual(struct.unpack_from(ordine + "I", dati, 20)[0], 0)
                self.assertEqual(leggi_voci(self.catalogo), [(b"A", b"Portafogli")])
                with self.catalogo.open("rb") as file:
                    self.assertEqual(gettext.GNUTranslations(file).gettext("A"), "Portafogli")

    def test_apostrofi_nella_codifica_del_catalogo(self):
        intestazione = "Content-Type: text/plain; charset=cp1252\n"
        scrivi_mo(self.catalogo, [
            ("", intestazione), ("A", "Che cos'è KWallet?"), ("B", "Che cos’è KWallet?"),
        ], codifica="cp1252")

        self.avvia(self.catalogo)

        with self.catalogo.open("rb") as file:
            catalogo = gettext.GNUTranslations(file)
        self.assertEqual(catalogo.gettext("A"), "Che cos'è il Portafogli?")
        self.assertEqual(catalogo.gettext("B"), "Che cos’è il Portafogli?")

    def test_catalogo_pulito_non_riscritto(self):
        scrivi_mo(self.catalogo, [("KWallet", "Portafogli")])
        os.utime(self.catalogo, (1_000_000_000, 1_000_000_000))
        dati = self.catalogo.read_bytes()
        modifica = self.catalogo.stat().st_mtime_ns

        esito = self.avvia(self.catalogo)

        self.assertIn("0 traduzioni cambiate", esito.stdout)
        self.assertEqual(self.catalogo.read_bytes(), dati)
        self.assertEqual(self.catalogo.stat().st_mtime_ns, modifica)

    def test_file_mancante_passa_al_successivo(self):
        mancante = self.cartella / "mancante.mo"
        scrivi_mo(self.catalogo, [("Wallet", "KWallet")])

        esito = self.avvia(mancante, self.catalogo)

        self.assertIn("Avviso", esito.stderr)
        self.assertIn(str(mancante), esito.stderr)
        self.assertEqual(leggi_voci(self.catalogo), [(b"Wallet", b"Portafogli")])

    def test_catalogo_rovinato_lasciato_intatto(self):
        scrivi_mo(self.catalogo, [("Wallet", "KWallet")])
        originale = self.catalogo.read_bytes()
        for posizione, valore, messaggio in (
            (0, 0, "numero magico"),
            (4, 1, "revisione"),
            (12, len(originale) + 1, "tabella degli originali"),
            (16, len(originale) + 1, "tabella delle traduzioni"),
            (20, len(originale), "tabella hash"),
            (32, len(originale) + 1, "msgid"),
            (36, len(originale), "msgstr"),
        ):
            with self.subTest(messaggio=messaggio):
                dati = bytearray(originale)
                struct.pack_into("<I", dati, posizione, valore)
                self.catalogo.write_bytes(dati)

                esito = self.avvia(self.catalogo, codice=1)

                self.assertIn(messaggio, esito.stderr)
                self.assertEqual(self.catalogo.read_bytes(), dati)

    def test_controllo_del_temporaneo_lascia_intatto_originale(self):
        scrivi_mo(self.catalogo, [("", INTESTAZIONE + "X-Nota: KWallet\n"), ("Wallet", "KWallet")])
        dati = self.catalogo.read_bytes()

        esito = self.avvia(self.catalogo, codice=1)

        self.assertIn("contiene ancora «KWallet»", esito.stderr)
        self.assertEqual(self.catalogo.read_bytes(), dati)
        self.assertEqual(list(self.cartella.iterdir()), [self.catalogo])

    def test_temporaneo_fuori_ordine_lascia_intatto_originale(self):
        scrivi_mo(self.catalogo, [("A", "KWallet"), ("Z", "Ultima")])
        dati = self.catalogo.read_bytes()
        sostituisci_file = runpy.run_path(str(SCRIPT))["sostituisci_file"]

        with self.assertRaisesRegex(ValueError, "fuori ordine"):
            sostituisci_file(self.catalogo, 0o644, "<", [b"Z", b"A"], [b"Ultima", b"Portafogli"])

        self.assertEqual(self.catalogo.read_bytes(), dati)
        self.assertEqual(list(self.cartella.iterdir()), [self.catalogo])

    def test_controlla_legge_solo_le_traduzioni(self):
        scrivi_mo(self.catalogo, [("KWallet", "Portafogli")])
        dati = self.catalogo.read_bytes()
        self.avvia("--controlla", self.catalogo)
        self.assertEqual(self.catalogo.read_bytes(), dati)

        scrivi_mo(self.catalogo, [("Wallet\0Wallets", "Portafogli\0Voci in KWallet")])
        dati = self.catalogo.read_bytes()
        esito = self.avvia("--controlla", self.catalogo, codice=1)
        self.assertIn("contiene ancora «KWallet»", esito.stderr)
        self.assertEqual(self.catalogo.read_bytes(), dati)

    def test_permessi_conservati(self):
        scrivi_mo(self.catalogo, [("Wallet", "KWallet")])
        self.catalogo.chmod(0o640)

        self.avvia(self.catalogo)

        self.assertEqual(stat.S_IMODE(self.catalogo.stat().st_mode), 0o640)


class TestIsoItaliano(unittest.TestCase):
    def test_localizzazione_installatore(self):
        with (RADICE / "disk_config/iso.toml").open("rb") as file:
            installatore = tomllib.load(file)["customizations"]["installer"]
        modulo = "org.fedoraproject.Anaconda.Modules.Localization"
        self.assertIn(modulo, installatore["modules"]["enable"])
        self.assertNotIn(modulo, installatore["modules"]["disable"])

        righe = installatore["kickstart"]["contents"].splitlines()
        self.assertIn("lang it_IT.UTF-8", righe)
        self.assertIn("keyboard --vckeymap=it --xlayouts=it", righe)
        self.assertIn("timezone Europe/Rome --utc", righe)
        self.assertLess(righe.index("lang it_IT.UTF-8"), righe.index("timezone Europe/Rome --utc"))


if __name__ == "__main__":
    unittest.main()
