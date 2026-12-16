import subprocess
import tempfile
import unittest
from pathlib import Path


RADICE = Path(__file__).resolve().parents[1]
SCRIPT = "scripts/inventario-codec.sh"
FFMPEG = "Decodificatori di ffmpeg"
GSTREAMER = "Decodificatori di GStreamer"
H264_NATIVO = " V....D h264                 H.264 / AVC (codec h264)"
H264_LIB = " V....D libopenh264          libopenh264 H.264 / AVC (codec h264)"
H264_GST = "openh264:openh264dec:OpenH264 video decoder"
SEGNAPOSTO = "h264: solo segnaposto (non riproduce)"


class TestInventarioCodec(unittest.TestCase):
    def inventario(self, *, ffmpeg=(), gstreamer=(), pacchetti=(),
                   libreria_presente=False, pacchetto_presente=False):
        bash = Path("/bin/bash")
        if not bash.is_file():
            bash = Path("/usr/bin/bash")
        comandi = {
            "ffmpeg": (
                '[[ $* = "-hide_banner -decoders" ]] || exit 1\n'
                'printf "%s\\n" "$FFMPEG_DECODIFICATORI"\n'
            ),
            "gst-inspect-1.0": 'printf "%s\\n" "$GST_DECODIFICATORI"\n',
            "rpm": (
                'case "$*" in\n'
                '    -qa) printf "%s\\n" "$RPM_PACCHETTI" ;;\n'
                '    "-q openh264") exit "$RPM_OPENH264_ESITO" ;;\n'
                '    *) exit 1 ;;\n'
                'esac\n'
            ),
        }
        with tempfile.TemporaryDirectory() as cartella:
            for nome, comando in comandi.items():
                percorso = Path(cartella) / nome
                percorso.write_text(f"#!{bash}\n{comando}", encoding="utf-8")
                percorso.chmod(0o755)

            libreria = Path(cartella) / "libopenh264.so.8"
            if libreria_presente:
                libreria.touch()
            esito = subprocess.run(
                [str(bash), SCRIPT], cwd=RADICE, capture_output=True, text=True,
                env={
                    "PATH": cartella,
                    "TUMAS_OPENH264_LIB": str(libreria),
                    "FFMPEG_DECODIFICATORI": "\n".join(ffmpeg),
                    "GST_DECODIFICATORI": "\n".join(gstreamer),
                    "RPM_PACCHETTI": "\n".join(pacchetti),
                    "RPM_OPENH264_ESITO": "0" if pacchetto_presente else "1",
                },
            )
        self.assertEqual(esito.returncode, 0, esito.stderr)
        return esito.stdout

    def righe_sezione(self, inventario, titolo):
        _, intestazione, corpo = inventario.partition(f"\n== {titolo} ==\n")
        self.assertTrue(intestazione, f"Intestazione mancante: {titolo}")
        return corpo.split("\n== ", 1)[0].strip().splitlines()

    def righe_codec(self, inventario, titolo, codec):
        return [riga for riga in self.righe_sezione(inventario, titolo)
                if riga.startswith(f"{codec}: ")]

    def test_ffmpeg_solo_segnaposto(self):
        inventario = self.inventario(ffmpeg=(H264_LIB,))
        self.assertEqual(self.righe_codec(inventario, FFMPEG, "h264"), [SEGNAPOSTO])

    def test_ffmpeg_openh264_con_libreria(self):
        inventario = self.inventario(ffmpeg=(H264_LIB,), libreria_presente=True)
        self.assertEqual(self.righe_codec(inventario, FFMPEG, "h264"), ["h264: presente"])

    def test_ffmpeg_openh264_con_pacchetto(self):
        inventario = self.inventario(ffmpeg=(H264_LIB,), pacchetto_presente=True)
        self.assertEqual(self.righe_codec(inventario, FFMPEG, "h264"), ["h264: presente"])

    def test_ffmpeg_h264_nativo(self):
        for decodificatori in ((H264_NATIVO,), (H264_LIB, H264_NATIVO)):
            with self.subTest(decodificatori=decodificatori):
                inventario = self.inventario(ffmpeg=decodificatori)
                self.assertEqual(self.righe_codec(inventario, FFMPEG, "h264"), ["h264: presente"])

    def test_h264_senza_decodificatori(self):
        inventario = self.inventario(libreria_presente=True)
        for titolo in (FFMPEG, GSTREAMER):
            with self.subTest(titolo=titolo):
                self.assertEqual(self.righe_codec(inventario, titolo, "h264"), ["h264: non trovato"])

    def test_gstreamer_solo_segnaposto(self):
        inventario = self.inventario(gstreamer=(H264_GST,))
        self.assertEqual(self.righe_codec(inventario, GSTREAMER, "h264"), [SEGNAPOSTO])

    def test_gstreamer_openh264_con_libreria(self):
        inventario = self.inventario(gstreamer=(H264_GST,), libreria_presente=True)
        self.assertEqual(self.righe_codec(inventario, GSTREAMER, "h264"), [f"h264: {H264_GST}"])

    def test_gstreamer_openh264_con_pacchetto(self):
        inventario = self.inventario(gstreamer=(H264_GST,), pacchetto_presente=True)
        self.assertEqual(self.righe_codec(inventario, GSTREAMER, "h264"), [f"h264: {H264_GST}"])

    def test_gstreamer_mpeg2(self):
        decodificatori = (
            "libav:avdec_mpeg2video:libav MPEG-2 video decoder",
            "mpeg2dec:mpeg2dec:MPEG-2 video decoder",
        )
        inventario = self.inventario(gstreamer=decodificatori)
        self.assertEqual(
            self.righe_codec(inventario, GSTREAMER, "mpeg2"),
            [f"mpeg2: {riga}" for riga in decodificatori],
        )

    def test_pacchetti_openh264(self):
        pacchetti = (
            "openh264-2.6.0-3.fc45.x86_64",
            "gstreamer1-plugin-openh264-1.28.9-1.fc45.x86_64",
            "noopenh264-2.6.0-3.fc45.x86_64",
            "mozilla-openh264-2.6.0-3.fc45.x86_64",
        )
        inventario = self.inventario(pacchetti=pacchetti)
        self.assertCountEqual(self.righe_sezione(inventario, "Pacchetti dei codec"), pacchetti)
