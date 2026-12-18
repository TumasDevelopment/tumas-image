import re
import subprocess
import tempfile
import unittest
from pathlib import Path


RADICE = Path(__file__).resolve().parents[1]
GUIDA = RADICE / "docs/CODEC.md"
SCRIPT = RADICE / "scripts/inventario-codec.sh"
TITOLI = (
    "## Cosa si riproduce",
    "## H.264: il codec di Cisco",
    "## Attivare e disattivare",
    "## Cosa manca",
    "## Controllare un PC",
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
        sezione = self.corpo_sezione("## Cosa si riproduce")
        self.assertCountEqual(re.findall(r"(?m)^- (.+)$", sezione), (
            "AV1", "H.264 (Baseline, Main e High a 8 bit)",
            "MPEG-2 video", "MPEG-4 parte 2", "VP8", "VP9", "AAC",
            "AC-3", "FLAC", "MP3", "Opus", "Vorbis",
        ))
        self.assertNotRegex(sezione, r"(?i)H\.265")

    def test_h264_cisco(self):
        sezione = self.corpo_sezione("## H.264: il codec di Cisco")
        for voce in (
            "Cisco", "fedora-cisco-openh264", "firma",
            "https://www.openh264.org/BINARY_LICENSE.txt", "riavviare", "browser",
        ):
            with self.subTest(voce=voce):
                self.assertIn(voce, sezione)
        self.assertIn(
            "OpenH264 Video Codec provided by Cisco Systems, Inc.",
            sezione.splitlines(),
        )

    def test_attivare_disattivare(self):
        sezione = self.corpo_sezione("## Attivare e disattivare")
        for comando in (
            "tumas codec status", "tumas codec enable",
            "tumas codec disable", "tumas codec license",
        ):
            with self.subTest(comando=comando):
                self.assertIn(comando, sezione)

    def test_codec_mancanti(self):
        sezione = self.corpo_sezione("## Cosa manca")
        for voce in ("H.265", "H.264", "High 10", "interlacciato", "Flatpak", "brevetti"):
            with self.subTest(voce=voce):
                self.assertIn(voce, sezione)
        self.assertIn(
            "https://docs.fedoraproject.org/en-US/quick-docs/fedora-and-software-patents/",
            sezione,
        )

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

    def test_comandi_del_pacchetto_e_del_repository(self):
        sezione = self.corpo_sezione("## Controllare un PC")
        for voce in (
            "bash strumenti/inventario-codec.sh",
            "bash scripts/inventario-codec.sh",
        ):
            with self.subTest(voce=voce):
                self.assertIn(voce, sezione)

    def test_nessuna_decisione_in_sospeso(self):
        self.assertNotIn("Decisione in sospeso", self.guida)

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

    def test_decodificatori_gstreamer_per_codec(self):
        decodificatori = {
            "av1": (
                "aom:av1dec:AV1 Decoder",
                "dav1d:dav1ddec:Dav1d AV1 Decoder",
            ),
            "vp8": ("libav:avdec_vp8:libav VP8 decoder", "vpx:vp8dec:VP8 decoder"),
            "vp9": ("vpx:vp9dec:VP9 decoder", "libav:avdec_vp9:libav VP9 decoder"),
            "mpeg2": ("libav:avdec_mpeg2video:libav MPEG-2 video decoder",),
            "aac": (
                "libav:avdec_aac:libav AAC decoder",
                "faad:faad:Free AAC Decoder",
                "fdkaac:fdkaacdec:Fraunhofer FDK audio decoder",
            ),
            "mp3": (
                "libav:avdec_mp3:libav MP3 decoder",
                "libav:avdec_mp3float:libav MP3 floating-point decoder",
                "mpg123:mpg123audiodec:mpg123 mp3 decoder",
            ),
            "opus": ("opus:opusdec:Opus decoder", "libav:avdec_opus:libav Opus decoder"),
            "vorbis": ("vorbis:vorbisdec:Vorbis decoder",),
            "flac": ("flac:flacdec:FLAC decoder", "libav:avdec_flac:libav FLAC decoder"),
            "h264": (
                "libav:avdec_h264:libav H.264 decoder",
                "openh264:openh264dec:OpenH264 video decoder",
                "va:vah264dec:VA-API video decoder",
            ),
            "h265": (
                "libav:avdec_h265:libav H.265 decoder",
                "libav:avdec_hevc:libav HEVC decoder",
                "va:vah265dec:VA-API video decoder",
            ),
        }
        esclusi = (
            "libav:avdec_wmav1:libav Windows Media Audio 1 decoder",
            "libav:avdec_wmav2:libav Windows Media Audio 2 decoder",
            "aom:av1enc:AV1 encoder",
            "x264:x264enc:H.264 encoder",
            "opus:opusenc:Opus encoder",
        )
        righe = [riga for voci in decodificatori.values() for riga in voci]
        funzionalita = "\n".join([*righe, *esclusi])

        bash = Path("/bin/bash")
        if not bash.is_file():
            bash = Path("/usr/bin/bash")
        with tempfile.TemporaryDirectory() as cartella:
            gst_inspect = Path(cartella) / "gst-inspect-1.0"
            gst_inspect.write_text(
                f"#!{bash}\nprintf '%s\\n' '{funzionalita}'\n", encoding="utf-8",
            )
            gst_inspect.chmod(0o755)
            esito = subprocess.run(
                [str(bash), str(SCRIPT.relative_to(RADICE))], cwd=RADICE,
                env={"PATH": cartella}, capture_output=True, text=True,
            )
        self.assertEqual(esito.returncode, 0, esito.stderr)

        _, intestazione, corpo = esito.stdout.partition("\n== Decodificatori di GStreamer ==\n")
        self.assertTrue(intestazione)
        sezione = corpo.split("\n== ", 1)[0]
        self.assertCountEqual(sezione.strip().splitlines(), [
            f"{codec}: {riga}" for codec, voci in decodificatori.items() for riga in voci
        ])
