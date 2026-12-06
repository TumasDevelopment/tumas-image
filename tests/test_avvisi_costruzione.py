from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


RADICE = Path(__file__).resolve().parents[1]
SCRIPT = RADICE / "scripts/avvisi-costruzione.py"
ESECUZIONE = "dracut[I]: Executing: /usr/bin/dracut ... --install ./buildstamp ...\n"
ERRORE = "dracut-install: ERROR: installing './buildstamp'\n"
FALLIMENTO = "dracut[E]: FAILED: /usr/lib/dracut/dracut-install ... ./buildstamp\n"
AVVISO = ("Avvisi noti: buildstamp di dracut ({}; innocuo: "
          "la versione la mette il ritocco in images/product.img)\n")
NESSUNO = "Avvisi noti: nessuno\n"


class TestAvvisiCostruzione(unittest.TestCase):
    def avvia(self, percorso):
        return subprocess.run(
            [sys.executable, "-I", str(SCRIPT), str(percorso)],
            stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8", timeout=10,
        )

    def verifica_log(self, contenuto, atteso):
        with tempfile.TemporaryDirectory() as cartella:
            log = Path(cartella) / "costruzione.log"
            log.write_text(contenuto, encoding="utf-8")
            esito = self.avvia(log)
        self.assertEqual(esito.returncode, 0, esito.stderr)
        self.assertEqual(esito.stdout, atteso)
        self.assertEqual(esito.stderr, "")

    def test_coppia_del_06_12(self):
        self.verifica_log(ESECUZIONE + ERRORE + FALLIMENTO, AVVISO.format("1 occorrenza"))

    def test_solo_errore_di_installazione(self):
        self.verifica_log(ERRORE, AVVISO.format("1 occorrenza"))

    def test_solo_riepilogo_del_fallimento(self):
        self.verifica_log(FALLIMENTO, AVVISO.format("1 occorrenza"))

    def test_piu_occorrenze(self):
        self.verifica_log((ESECUZIONE + ERRORE + FALLIMENTO) * 2, AVVISO.format("2 occorrenze"))

    def test_distinte_esecuzioni_di_dracut(self):
        self.verifica_log(ESECUZIONE + ERRORE + ESECUZIONE + FALLIMENTO, AVVISO.format("2 occorrenze"))

    def test_richiesta_di_installazione_e_contenuto_di_product_img(self):
        self.verifica_log(ESECUZIONE + '"install": ["./buildstamp"]\n' + ".buildstamp\n", NESSUNO)

    def test_errori_estranei(self):
        self.verifica_log(
            "dracut-install: ERROR: installing './altro'\n"
            "dracut[E]: FAILED: /usr/lib/dracut/dracut-install ... altro\n"
            "dracut-install: ERROR: installing './buildstamp.bak'\n"
            "dracut[E]: FAILED: /usr/lib/dracut/dracut-install ... ./buildstamp.bak\n"
            "dracut[E]: FAILED: /bin/altro ... ./buildstamp\n",
            NESSUNO,
        )

    def test_log_vuoto(self):
        self.verifica_log("", NESSUNO)

    def test_log_illeggibile(self):
        with tempfile.TemporaryDirectory() as cartella:
            esito = self.avvia(cartella)
        self.assertNotEqual(esito.returncode, 0)
        self.assertEqual(esito.stdout, "")
        self.assertIn(f"Impossibile leggere il log {cartella}", esito.stderr)

    def test_avviso_nel_txt_di_provenienza(self):
        sorgente = (RADICE / "scripts/windows/costruisci-iso.sh").read_text(encoding="utf-8")
        prima_del_txt, destinazione, _ = sorgente.partition('\n} > "$uscita/$nome.txt"')
        self.assertTrue(destinazione)
        preparazione, blocco = prima_del_txt.rsplit("\n{\n", 1)
        self.assertIn('python3 -I scripts/avvisi-costruzione.py "$log"', preparazione)
        self.assertIn('    echo "$avvisi"', blocco.splitlines())
