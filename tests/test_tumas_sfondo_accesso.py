import shlex
import subprocess
import tempfile
import unittest
from pathlib import Path


RADICE = Path(__file__).resolve().parents[1]
BUILD = RADICE / "build_files/build.sh"
PREDEFINITO = "/etc/plasmalogin.conf.d/10-tumas-it.conf"
CONF = RADICE / "system_files" / PREDEFINITO.lstrip("/")
PALETTE = RADICE / "system_files/usr/bin/tumas-palette"
GRUPPO = "[Greeter][Wallpaper][org.kde.image][General]"
ANCORA_FINE = '# Sfondo di ripiego dei temi di Plasma ("Next", di KDE).'
DEFAULTS = "/usr/lib/plasmalogin/defaults.conf"
BLOCCO_SCHERMO = "/usr/share/kde-settings/kde-profile/default/xdg/kscreenlockerrc"


class TestTumasSfondoAccesso(unittest.TestCase):
    def setUp(self):
        righe = BUILD.read_text(encoding="utf-8").splitlines()
        inizio = next((i for i, riga in enumerate(righe) if riga.startswith("SFONDO=")), None)
        avviso = "build_files/build.sh: blocco dello sfondo"
        self.assertIsNotNone(inizio, f"{avviso}: manca la riga SFONDO=")
        self.assertIn(ANCORA_FINE, righe, f"{avviso}: manca il commento finale")
        fine = righe.index(ANCORA_FINE)
        self.assertLess(inizio, fine, f"{avviso}: ancore in ordine errato")
        self.assegnazione = righe[inizio]
        self.blocco = "\n".join(righe[inizio:fine])

    def test_file_predefinito(self):
        self.assertTrue(CONF.is_file(), f"File mancante: {CONF}")
        modo = subprocess.run(
            ["git", "ls-files", "-s", "--", "system_files/etc/plasmalogin.conf.d/10-tumas-it.conf"],
            cwd=RADICE,
            check=True,
            capture_output=True,
            encoding="utf-8",
        )
        righe_modo = [riga for riga in modo.stdout.splitlines() if riga.strip()]
        self.assertEqual(len(righe_modo), 1)
        self.assertEqual(righe_modo[0].split()[0], "100644")
        contenuto = CONF.read_bytes()
        self.assertNotIn(b"\r", contenuto)
        self.assertTrue(contenuto.endswith(b"\n"))
        testo = contenuto.decode("utf-8")
        self.assertNotIn("WallpaperPlugin", testo)
        righe = [riga for riga in testo.splitlines() if riga.strip() and not riga.startswith("#")]
        self.assertEqual(righe[:1], [GRUPPO])
        uri = "file://" + self.assegnazione.removeprefix("SFONDO=")
        self.assertCountEqual(righe[1:], [f"Image={uri}", f"PreviewImage={uri}"])

    def test_ordine_e_gruppo_di_tumas_palette(self):
        nome_scelta = "50-tumas-palette.conf"
        self.assertLess(CONF.name, nome_scelta)
        testo_palette = PALETTE.read_text(encoding="utf-8")
        self.assertIn(f"/{nome_scelta}", testo_palette)
        self.assertIn(GRUPPO, testo_palette)

    def test_blocco_build(self):
        for chiavi_errate in ((), ("Image",), ("PreviewImage",), ("Image", "PreviewImage")):
            with self.subTest(chiavi_errate=chiavi_errate), tempfile.TemporaryDirectory() as nome:
                cartella = Path(nome)
                sfondo = cartella / "sfondo.png"
                sfondo.touch()
                uri = f"file://{sfondo}"

                defaults = cartella / "defaults.conf"
                greeter = "[Greeter]\nWallpaperPlugin=org.kde.image\n"
                altra_sezione = "\n[AltraSezione]\nAltraChiave=valore\n"
                vecchie_chiavi = "Image=file:///vecchio.png\nPreviewImage=file:///vecchio.png\n"
                defaults.write_text(greeter + vecchie_chiavi + altra_sezione, encoding="utf-8")
                blocco_schermo = cartella / "kscreenlockerrc"
                blocco_schermo.write_text(vecchie_chiavi, encoding="utf-8")
                predefinito = cartella / CONF.name
                uri_errato = f"file://{cartella / 'diverso.png'}"
                chiavi = "".join(
                    f"{chiave}={uri_errato if chiave in chiavi_errate else uri}\n"
                    for chiave in ("Image", "PreviewImage")
                )
                predefinito.write_text(f"{GRUPPO}\n{chiavi}", encoding="utf-8")

                blocco = self.blocco.replace(self.assegnazione, f"SFONDO={shlex.quote(str(sfondo))}", 1)
                for originale, temporaneo in (
                    (DEFAULTS, defaults),
                    (BLOCCO_SCHERMO, blocco_schermo),
                    (PREDEFINITO, predefinito),
                ):
                    blocco = blocco.replace(originale, shlex.quote(str(temporaneo)))
                esito = subprocess.run(
                    ["bash", "-c", "set -euo pipefail\n" + blocco],
                    capture_output=True,
                    text=True,
                )

                if chiavi_errate:
                    self.assertNotEqual(esito.returncode, 0)
                else:
                    self.assertEqual(esito.returncode, 0, esito.stderr)
                    self.assertEqual(defaults.read_bytes(), (greeter + altra_sezione).encode("utf-8"))
                    self.assertEqual(
                        blocco_schermo.read_text(encoding="utf-8"),
                        f"Image={uri}\nPreviewImage={uri}\n",
                    )
