import re
import subprocess
import tempfile
import unittest
from pathlib import Path


RADICE = Path(__file__).resolve().parents[1]
GUIDA = RADICE / "docs/CODEC.md"
SCRIPT = RADICE / "scripts/inventario-codec.sh"
TITOLI = (
    "## Cosa si riproduce già",
    "## Cosa manca",
    "## Perché",
    "## Controllare un PC",
    "## Decisione in sospeso",
)
TITOLI_SCRIPT = (
    "== Versione ==",
    "== Pacchetti dei codec ==",
    "== Decodificatori di ffmpeg ==",
    "== Decodificatori di GStreamer ==",
    "== Accelerazione video (vainfo) ==",
    "== Firefox e mozilla-openh264 ==",
)


class TestGuidaCodec(unittest.TestCase):
    def setUp(self):
        self.assertTrue(GUIDA.is_file(), f"Guida mancante: {GUIDA.name}")
        self.guida = GUIDA.read_text(encoding="utf-8")

    def corpo_sezione(self, titolo):
        _, intestazione, corpo = self.guida.partition(f"\n{titolo}\n")
        self.assertTrue(intestazione, f"Intestazione mancante: {titolo}")
        return corpo.split("\n## ", 1)[0]

    def test_intestazioni_in_ordine(self):
        self.assertRegex(self.guida, r"\A# .+\n")
        self.assertEqual(re.findall(r"(?m)^## .+$", self.guida), list(TITOLI))

    def test_formati_verificati(self):
        sezione = self.corpo_sezione("## Cosa si riproduce già")
        self.assertCountEqual(re.findall(r"(?m)^- (.+)$", sezione), (
            "AV1", "MPEG-2 video", "MPEG-4 parte 2", "VP8", "VP9", "AAC",
            "AC-3", "FLAC", "MP3", "Opus", "Vorbis",
        ))
        self.assertNotRegex(sezione, r"(?i)H\.26[45]")

    def test_codec_mancanti(self):
        sezione = self.corpo_sezione("## Cosa manca")
        for voce in ("H.264", "H.265", "ffmpeg", "noopenh264", "GStreamer"):
            with self.subTest(voce=voce):
                self.assertIn(voce, sezione)
        self.assertRegex(sezione, r"\bscript\b")

    def test_fonte_fedora(self):
        self.assertIn(
            "https://docs.fedoraproject.org/en-US/quick-docs/fedora-and-software-patents/",
            self.guida,
        )

    def test_controllo_del_pc(self):
        sezione = self.corpo_sezione("## Controllare un PC")
        for voce in ("scripts/inventario-codec.sh", "vainfo", "mozilla-openh264"):
            with self.subTest(voce=voce):
                self.assertIn(voce, sezione)

    def test_decisione_in_sospeso(self):
        sezione = self.corpo_sezione("## Decisione in sospeso")
        for voce in ("legale", "H.264", "H.265"):
            with self.subTest(voce=voce):
                self.assertIn(voce, sezione)

    def test_rimando_dalla_guida_al_sistema_installato(self):
        guida = (RADICE / "docs/GUIDA-SISTEMA-INSTALLATO.md").read_text(encoding="utf-8")
        _, intestazione, corpo = guida.partition("\n## Codec\n")
        self.assertTrue(intestazione)
        self.assertIn("](CODEC.md)", corpo.split("\n## ", 1)[0])

    def test_nessuna_indicazione_di_installazione(self):
        for file in (GUIDA, SCRIPT):
            with self.subTest(file=file.name):
                contenuto = file.read_text(encoding="utf-8")
                self.assertNotRegex(
                    contenuto,
                    r"(?i)rpmfusion|rpm fusion|dnf install|rpm-ostree install|flatpak install",
                )

    def test_sintassi_script(self):
        esito = subprocess.run(
            ["bash", "-n", str(SCRIPT.relative_to(RADICE))],
            cwd=RADICE, capture_output=True, text=True,
        )
        self.assertEqual(esito.returncode, 0, esito.stderr)

    def test_script_senza_comandi_esterni(self):
        bash = Path("/bin/bash")
        if not bash.is_file():
            bash = Path("/usr/bin/bash")
        with tempfile.TemporaryDirectory() as cartella:
            esito = subprocess.run(
                [str(bash), str(SCRIPT.relative_to(RADICE))], cwd=RADICE,
                env={"PATH": cartella}, capture_output=True, text=True,
            )
        self.assertEqual(esito.returncode, 0, esito.stderr)
        self.assertEqual(re.findall(r"(?m)^== .+ ==$", esito.stdout), list(TITOLI_SCRIPT))
