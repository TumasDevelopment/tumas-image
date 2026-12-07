import gzip
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


RADICE = Path(__file__).resolve().parents[1]
SCRIPT = RADICE / "scripts/controlla-buildstamp.py"
RITOCCA_ISO = RADICE / "scripts/windows/ritocca-iso.sh"


def voce_newc(nome, contenuto, inode):
    nome = nome.encode("ascii") + b"\0"
    modo = 0 if nome == b"TRAILER!!!\0" else 0o100644
    campi = (inode, modo, 0, 0, 1, 0, len(contenuto), 0, 0, 0, 0, len(nome), 0)
    intestazione = ("070701" + "".join(f"{campo:08x}" for campo in campi)).encode("ascii")
    prefisso = intestazione + nome
    return (
        prefisso + b"\0" * (-len(prefisso) % 4)
        + contenuto + b"\0" * (-len(contenuto) % 4)
    )


class TestControllaBuildstamp(unittest.TestCase):
    def setUp(self):
        temporanea = tempfile.TemporaryDirectory()
        self.addCleanup(temporanea.cleanup)
        self.cartella = Path(temporanea.name)
        self.immagine = self.cartella / "product.img"

    def scrivi_archivio(self, *voci):
        dati = b"".join(
            voce_newc(nome, contenuto, inode)
            for inode, (nome, contenuto) in enumerate(voci, start=1)
        )
        dati += voce_newc("TRAILER!!!", b"", 0)
        self.immagine.write_bytes(gzip.compress(dati + b"\0" * (-len(dati) % 512)))

    def avvia(self):
        return subprocess.run(
            [sys.executable, "-I", str(SCRIPT), str(self.immagine), "0.1"],
            cwd=self.cartella, stdin=subprocess.DEVNULL, capture_output=True,
            encoding="utf-8", timeout=10,
        )

    def verifica_errore(self, *messaggi):
        esito = self.avvia()
        self.assertNotEqual(esito.returncode, 0, esito.stdout)
        for messaggio in messaggi:
            self.assertIn(messaggio, esito.stderr)

    def test_buildstamp_alla_radice(self):
        self.scrivi_archivio(("altro", b"abc"), (".buildstamp", b"version = 0.1\n"))
        esito = self.avvia()
        self.assertEqual(esito.returncode, 0, esito.stderr)
        self.assertIn("versione 0.1", esito.stdout)

    def test_buildstamp_con_prefisso_punto_e_spazi(self):
        self.scrivi_archivio(("./.buildstamp", b"[Main]\nversion\t = \t0.1  \r\n"))
        esito = self.avvia()
        self.assertEqual(esito.returncode, 0, esito.stderr)
        self.assertIn("versione 0.1", esito.stdout)

    def test_versione_diversa(self):
        self.scrivi_archivio((".buildstamp", b"version = 0.2\n"))
        self.verifica_errore('attesa "0.1"', 'trovata "0.2"')

    def test_versione_mancante(self):
        self.scrivi_archivio((".buildstamp", b"altra_version = 0.1\n"))
        self.verifica_errore("manca la riga version")

    def test_buildstamp_mancante(self):
        self.scrivi_archivio(("altro", b"version = 0.1\n"))
        self.verifica_errore("manca .buildstamp")

    def test_buildstamp_in_sottocartella(self):
        self.scrivi_archivio(("usr/.buildstamp", b"version = 0.1\n"))
        self.verifica_errore("manca .buildstamp")

    def test_file_non_gzip(self):
        self.immagine.write_bytes(b"non gzip")
        self.verifica_errore("non è gzip")

    def test_archivio_non_newc(self):
        voce = voce_newc(".buildstamp", b"version = 0.1\n", 1)
        self.immagine.write_bytes(gzip.compress(b"070702" + voce[6:]))
        self.verifica_errore("cpio newc non valido")

    def test_archivio_troncato_dopo_buildstamp(self):
        voce = voce_newc(".buildstamp", b"version = 0.1\n", 1)
        self.immagine.write_bytes(gzip.compress(voce))
        self.verifica_errore("cpio newc non valido o troncato")

    def test_ritocca_iso_scrive_la_versione_interfaccia(self):
        testo = RITOCCA_ISO.read_text(encoding="utf-8").replace("\\\n", "")
        calcolo = next(
            riga for riga in testo.splitlines()
            if 'versione_interfaccia="$(python3 -I' in riga
        )
        self.assertIn('/../versione-interfaccia.py" "$versione"', calcolo)
        scrittura = next(
            riga for riga in testo.splitlines()
            if riga.startswith("sed -E ") and '> "$lavoro/product/.buildstamp"' in riga
        )
        self.assertIn(r'\1${versione_interfaccia}/"', scrittura)
        self.assertLess(testo.index(calcolo), testo.index(scrittura))
        self.assertIn(
            'grep -q -x -F "version = ${versione_interfaccia}" '
            '"$lavoro/product/.buildstamp"',
            testo,
        )

    def test_ritocca_iso_controlla_la_copia_estratta(self):
        testo = RITOCCA_ISO.read_text(encoding="utf-8")
        chiamata = next(riga for riga in testo.splitlines() if "controlla-buildstamp.py" in riga)
        self.assertIn("python3 -I", chiamata)
        estrazione = '-extract /images/product.img "$lavoro/verifica-product.img"'
        spostamento = 'mv -f "$lavoro/nuova.iso" "$nuova"'
        self.assertLess(testo.index(estrazione), testo.index(chiamata))
        self.assertLess(testo.index(chiamata), testo.index(spostamento))
        argomenti, errore = testo.split(chiamata, 1)[1].splitlines()[1:3]
        self.assertIn('"$lavoro/verifica-product.img" "$versione_interfaccia"', argomenti)
        self.assertIn(
            '|| errore "images/product.img: .buildstamp senza versione '
            '$versione_interfaccia."',
            errore,
        )
