import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import tempfile
import unittest


RADICE = Path(__file__).resolve().parents[1]
SCRIPT = RADICE / "scripts/ritocca-iso-immagine.sh"
GRAFICA = ("sidebar-bg.png", "sidebar-logo.png", "topbar-bg.png", "anaconda_header.png", "fedora.css")
ORIGINALE = b"ISO originale\n"

PODMAN_FINTO = r"""#!/usr/bin/env bash
set -euo pipefail
printf '%s\n' "$@" >> "$PROVA/podman"
case $1 in
    image)
        [[ $2 == exists && $ESITO != immagine ]]
        ;;
    create)
        [[ $ESITO != create ]]
        : > "$PROVA/contenitore"
        printf 'contenitore-finto\n'
        ;;
    cp)
        [[ $# == 3 && -f $PROVA/contenitore && -d $3 ]]
        [[ $2 == contenitore-finto:/usr/share/tumas/installatore/. ]]
        for file in sidebar-bg.png sidebar-logo.png topbar-bg.png anaconda_header.png fedora.css; do
            [[ $ESITO != grafica || $file != fedora.css ]] || continue
            printf 'grafica\n' > "$3/$file"
            [[ $ESITO != cp ]]
        done
        ;;
    rm)
        [[ $2 == contenitore-finto ]]
        rm -- "$PROVA/contenitore"
        ;;
    *) exit 2 ;;
esac
"""

RITOCCO_FINTO = r"""#!/usr/bin/env bash
set -euo pipefail
printf '%s\n' "$@" > "$PROVA/argomenti"
[[ $# == 4 && -f $1 && -d $4 ]]
for file in "$4"/*; do
    [[ -s $file ]]
    printf '%s\n' "${file##*/}"
done > "$PROVA/grafica"
case $ESITO in
    ritocco) exit 1 ;;
    mancante) exit 0 ;;
    vuota) : > "$2" ;;
    *) printf 'ISO ritoccata\n' > "$2" ;;
esac
"""


class TestCollegamentiRitoccoIso(unittest.TestCase):
    def test_ricetta_just(self):
        testo = (RADICE / "Justfile").read_text(encoding="utf-8")
        intestazione = (
            "[group('Build Virtal Machine Image')]\n"
            'ritocca-iso $iso="output/bootiso/install.iso" $target_image=("localhost/" + image_name) '
            '$tag=default_tag $nuova="output/bootiso/tumas.iso":\n'
        )
        self.assertIn(intestazione, testo)
        corpo = testo.split(intestazione, 1)[1].split("\n#", 1)[0]
        comando = re.search(r"^    comando=\((.*)\)$", corpo, re.MULTILINE)
        self.assertIsNotNone(comando)
        self.assertEqual(shlex.split(comando[1]), [
            "scripts/ritocca-iso-immagine.sh", "${target_image}:${tag}", "$iso", "$nuova", "$VERSIONE_TUMAS",
        ])
        self.assertIn('        "${comando[@]}"', corpo)
        self.assertIn('        sudo "${comando[@]}"', corpo)

    def test_chiamata_da_windows(self):
        testo = (RADICE / "scripts/windows/costruisci-iso.sh").read_text(encoding="utf-8")
        testo = re.sub(r"\\\n[ \t]*", " ", testo)
        chiamata = re.search(r"^[ \t]*if ! (bash scripts/windows/ritocca-iso\.sh .*?);", testo, re.MULTILINE)
        self.assertIsNotNone(chiamata)
        self.assertEqual(shlex.split(chiamata[1]), [
            "bash", "scripts/windows/ritocca-iso.sh", "$iso", "output/bootiso/tumas.iso",
            "$VERSIONE_TUMAS", "output/grafica-anaconda",
        ])


class TestRitoccoIso(unittest.TestCase):
    def setUp(self):
        temporanea = tempfile.TemporaryDirectory(prefix="tumas-iso-")
        self.addCleanup(temporanea.cleanup)
        self.cartella = Path(temporanea.name).resolve()
        binari = self.cartella / "bin"
        binari.mkdir()
        for nome in ("bash", "dirname", "mkdir", "mktemp", "rm"):
            programma = shutil.which(nome)
            self.assertIsNotNone(programma, f"Programma assente: {nome}")
            (binari / nome).symlink_to(Path(programma).absolute())
        podman = binari / "podman"
        podman.write_text(PODMAN_FINTO, encoding="utf-8")
        podman.chmod(0o700)

        self.copia = self.cartella / "script copiati" / SCRIPT.name
        windows = self.copia.parent / "windows"
        windows.mkdir(parents=True)
        shutil.copyfile(SCRIPT, self.copia)
        (windows / "ritocca-iso.sh").write_text(RITOCCO_FINTO, encoding="utf-8")

        self.iso = self.cartella / "ISO originale.iso"
        self.iso.write_bytes(ORIGINALE)
        self.nuova = self.cartella / "cartella di uscita" / "ISO nuova.iso"
        self.immagine = "localhost/tumas:test"
        self.versione = "0.1Test"
        self.argomenti = (self.immagine, self.iso, self.nuova, self.versione)
        self.bash = binari / "bash"
        self.ambiente = {"PATH": str(binari), "PROVA": str(self.cartella), "LC_ALL": "C"}

    def avvia(self, argomenti=None, *, esito=""):
        for nome in ("podman", "argomenti", "grafica"):
            (self.cartella / nome).unlink(missing_ok=True)
        risultato = subprocess.run(
            [self.bash, self.copia, *(self.argomenti if argomenti is None else argomenti)],
            cwd=self.cartella, env={**self.ambiente, "ESITO": esito},
            stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8", timeout=10,
        )
        self.assertFalse((self.cartella / "contenitore").exists(), risultato.stderr)
        self.assertEqual(list(self.nuova.parent.glob(".grafica-anaconda.*")), [], risultato.stderr)
        self.assertEqual(self.iso.read_bytes(), ORIGINALE)
        return risultato

    def registro(self, nome):
        file = self.cartella / nome
        return file.read_text(encoding="utf-8").splitlines() if file.exists() else []

    def verifica_errore(self, risultato, messaggio):
        self.assertNotEqual(risultato.returncode, 0, risultato.stdout)
        self.assertIn(messaggio, risultato.stderr)

    def test_passaggio_argomenti_e_grafica(self):
        risultato = self.avvia()
        self.assertEqual(risultato.returncode, 0, risultato.stderr)
        self.assertEqual(self.nuova.read_bytes(), b"ISO ritoccata\n")
        originale, nuova, versione, grafica = self.registro("argomenti")
        self.assertEqual((originale, nuova, versione), (str(self.iso), str(self.nuova), self.versione))
        self.assertEqual(Path(grafica).parent, self.nuova.parent)
        self.assertFalse(Path(grafica).exists())
        self.assertCountEqual(self.registro("grafica"), GRAFICA)
        self.assertEqual(self.registro("podman"), [
            "image", "exists", self.immagine, "create", self.immagine, "/usr/bin/true",
            "cp", "contenitore-finto:/usr/share/tumas/installatore/.", grafica + "/", "rm", "contenitore-finto",
        ])

    def test_argomenti_non_validi_si_fermano_prima_di_podman(self):
        vuota = self.cartella / "vuota.iso"
        vuota.touch()
        for argomenti, messaggio in (
            (self.argomenti[:3], "uso:"),
            ((*self.argomenti[:3], "0.1-rc"), "versione non valida"),
            ((self.immagine, self.cartella / "assente.iso", self.nuova, self.versione), "ISO originale"),
            ((self.immagine, vuota, self.nuova, self.versione), "ISO originale"),
        ):
            with self.subTest(argomenti=argomenti):
                self.verifica_errore(self.avvia(argomenti), messaggio)
                self.assertEqual(self.registro("podman"), [])
                self.assertEqual(self.registro("argomenti"), [])

    def test_destinazione_coincidente_con_la_iso_originale(self):
        collegamento = self.cartella / "collegamento.iso"
        os.link(self.iso, collegamento)
        percorso_equivalente = self.cartella / "da creare" / ".." / self.iso.name
        for nuova in (self.iso, collegamento, percorso_equivalente):
            with self.subTest(nuova=nuova):
                risultato = self.avvia((self.immagine, self.iso, nuova, self.versione))
                self.verifica_errore(risultato, "coincide con la ISO originale")
                self.assertEqual(self.registro("podman"), ["image", "exists", self.immagine])
                self.assertEqual(self.registro("argomenti"), [])

    def test_errori_di_estrazione_saltano_il_ritocco(self):
        for esito, messaggio in (
            ("immagine", "just build-iso"), ("create", "podman create"),
            ("cp", "podman cp"), ("grafica", "fedora.css"),
        ):
            with self.subTest(esito=esito):
                self.verifica_errore(self.avvia(esito=esito), messaggio)
                self.assertEqual(self.registro("argomenti"), [])
                self.assertFalse(self.nuova.exists())

    def test_ritocco_fallito_o_senza_output_valido(self):
        for esito, messaggio in (
            ("ritocco", "ritocco della ISO non riuscito"),
            ("mancante", "ISO nuova mancante o vuota"), ("vuota", "ISO nuova mancante o vuota"),
        ):
            with self.subTest(esito=esito):
                self.verifica_errore(self.avvia(esito=esito), messaggio)
                self.assertCountEqual(self.registro("grafica"), GRAFICA)
