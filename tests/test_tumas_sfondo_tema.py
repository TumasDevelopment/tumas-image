import configparser
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


RADICE = Path(__file__).resolve().parents[1]
SCRIPT = RADICE / "system_files/usr/libexec/tumas-sfondo-tema"
UNITA = RADICE / "system_files/usr/lib/systemd/user"
TEMA_VECCHIO = "org.tumas.vecchio"
TEMA_CHIARO = "org.tumas.tumasaltocontrastochiaro.desktop"
TEMA_SCURO = "org.tumas.tumasaltocontrastoscuro.desktop"
GRUPPO_BLOCCO = "Greeter][Wallpaper][org.kde.image][General"
OPZIONI_BLOCCO = ["--group", "Greeter", "--group", "Wallpaper",
                  "--group", "org.kde.image", "--group", "General"]
NOMI_NON_VALIDI = ("cartella/nome", "../nome", ".", "..", "nome$", "nome;", "nome*", "nome\naltro")

COMANDO_FINTO = r"""
import sys

sys.dont_write_bytecode = True

import argparse
import configparser
import json
import os
from pathlib import Path

nome = Path(sys.argv[0]).name
cartella = Path(os.environ["PROVA_CARTELLA"])
with Path(os.environ["PROVA_REGISTRO"]).open("a", encoding="utf-8") as registro:
    registro.write(json.dumps([nome, *sys.argv[1:]]) + "\n")

analizzatore = argparse.ArgumentParser()
if nome == "plasma-apply-wallpaperimage":
    analizzatore.add_argument("sfondo", type=Path)
    sfondo = analizzatore.parse_args().sfondo
    if not sfondo.is_absolute() or not sfondo.resolve().is_relative_to(cartella):
        analizzatore.error(f"Sfondo fuori dalla cartella temporanea: {sfondo}")
    sys.exit(int(os.environ["ESITO_PLASMA"]))

analizzatore.add_argument("--file", type=Path, required=True)
analizzatore.add_argument("--group", action="append", required=True)
analizzatore.add_argument("--key", required=True)
if nome == "kwriteconfig6":
    analizzatore.add_argument("valore")
opzioni = analizzatore.parse_args()
percorso = (Path(os.environ["XDG_CONFIG_HOME"]) / opzioni.file).resolve()
if not percorso.is_relative_to(cartella):
    analizzatore.error(f"Percorso fuori dalla cartella temporanea: {percorso}")

config = configparser.ConfigParser(interpolation=None)
config.optionxform = str
config.read(percorso, encoding="utf-8")
gruppo = "][".join(opzioni.group)

if nome == "kwriteconfig6":
    if opzioni.key == os.environ["ERRORE_SCRITTURA"]:
        sys.exit(9)
    if not config.has_section(gruppo):
        config.add_section(gruppo)
    config.set(gruppo, opzioni.key, opzioni.valore)
    with percorso.open("w", encoding="utf-8") as file_ini:
        config.write(file_ini, space_around_delimiters=False)
    sys.exit(0)

# Nei valori di prova KConfig rappresenta gli a capo con \n.
valore = config.get(gruppo, opzioni.key, fallback="")
print(valore.replace(r"\n", "\n"))
"""


def leggi_ini(percorso):
    config = configparser.ConfigParser(interpolation=None)
    config.optionxform = str
    with percorso.open(encoding="utf-8") as file_ini:
        config.read_file(file_ini)
    return config


class TestTumasSfondoTema(unittest.TestCase):
    def setUp(self):
        temporanea = tempfile.TemporaryDirectory(prefix="tumas-sfondo-tema-")
        self.addCleanup(temporanea.cleanup)
        self.cartella = Path(temporanea.name).resolve()
        self.casa = self.cartella / "casa"
        self.config = self.cartella / "config utente"
        self.dati = self.cartella / "dati utente"
        self.stati = self.cartella / "stato utente"
        self.bin = self.cartella / "bin"
        self.globali = self.config / "kdeglobals"
        self.blocco = self.config / "kscreenlockerrc"
        self.stato = self.stati / "tumas/sfondo-tema"
        self.temi = self.dati / "plasma/look-and-feel"
        self.sfondi = self.dati / "wallpapers"
        self.registro = self.cartella / "chiamate.jsonl"
        # Un nome unico anche quando lo script cerca nei percorsi di sistema.
        self.tema = self.cartella.name
        for cartella in (self.casa, self.config, self.temi, self.sfondi, self.bin):
            cartella.mkdir(parents=True)

        for nome in ("bash", "cat", "mkdir", "mv"):
            programma = shutil.which(nome)
            self.assertIsNotNone(programma, f"Programma necessario assente dal PATH: {nome}")
            (self.bin / nome).symlink_to(Path(programma).absolute())
        self.assertTrue(
            sys.executable and not any(carattere.isspace() for carattere in sys.executable),
            f"Il percorso dell'interprete Python deve essere senza spazi: {sys.executable!r}",
        )
        for nome in ("kreadconfig6", "kwriteconfig6", "plasma-apply-wallpaperimage"):
            comando = self.bin / nome
            comando.write_text(f"#!{sys.executable} -I\n{COMANDO_FINTO}", encoding="utf-8")
            comando.chmod(0o700)

    def scrivi_globali(self, tema=None):
        contenuto = "[KDE]\n"
        if tema is not None:
            valore = tema.replace("\n", r"\n")
            contenuto += f"LookAndFeelPackage={valore}\n"
        self.globali.write_text(contenuto, encoding="utf-8")

    def scrivi_stato(self, tema=TEMA_VECCHIO):
        self.stato.parent.mkdir(parents=True, exist_ok=True)
        self.stato.write_text(f"{tema}\n", encoding="utf-8")

    def crea_predefiniti(self, tema, immagine=None, *, schema=None):
        percorso = self.temi / tema / "contents/defaults"
        percorso.parent.mkdir(parents=True, exist_ok=True)
        contenuto = "[General]\nName=Tema di prova\n"
        if schema is not None:
            contenuto += f"\n[kdeglobals][General]\nColorScheme={schema}\n"
        if immagine is not None:
            valore = str(immagine).replace("\n", r"\n")
            contenuto += f"\n[Wallpaper]\nImage={valore}\n"
        percorso.write_text(contenuto, encoding="utf-8")
        return percorso

    def crea_sfondo(self, nome):
        percorso = self.sfondi / nome
        percorso.mkdir(parents=True, exist_ok=True)
        return percorso

    def crea_tema_tumas(self, tema, schema, *, nome="TumasAltoContrasto", immagini=("accesso", "accesso_dark")):
        predefiniti = self.crea_predefiniti(tema, nome, schema=schema)
        sfondo = self.crea_sfondo(nome)
        for variante in immagini:
            cartella = sfondo / "contents" / variante
            cartella.mkdir(parents=True, exist_ok=True)
            (cartella / "3840x2160.png").touch()
        return predefiniti, sfondo

    def scrivi_blocco(self, immagine=None, *, plugin=None):
        contenuto = "[Greeter]\n"
        if plugin is not None:
            contenuto += f"WallpaperPlugin={plugin}\n"
        contenuto += f"\n[{GRUPPO_BLOCCO}]\nPreviewImage=anteprima-precedente\n"
        if immagine is not None:
            contenuto += f"Image={immagine}\n"
        self.blocco.write_text(contenuto, encoding="utf-8")
        return self.blocco.read_bytes()

    def avvia(self, *, errore_plasma=0, errore_scrittura="", traccia=False):
        self.registro.unlink(missing_ok=True)
        ambiente = {
            "PATH": str(self.bin),
            "HOME": str(self.casa),
            "XDG_CONFIG_HOME": str(self.config),
            "XDG_DATA_HOME": str(self.dati),
            "XDG_STATE_HOME": str(self.stati),
            "TMPDIR": str(self.cartella),
            "LC_ALL": "C",
            "PROVA_CARTELLA": str(self.cartella),
            "PROVA_REGISTRO": str(self.registro),
            "ESITO_PLASMA": str(errore_plasma),
            "ERRORE_SCRITTURA": errore_scrittura,
        }
        argomenti = [str(self.bin / "bash")]
        if traccia:
            argomenti.append("-x")
        esito = subprocess.run(
            [*argomenti, str(SCRIPT)], cwd=self.cartella, env=ambiente,
            stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8", timeout=10,
        )
        self.diagnostica = f"stdout:\n{esito.stdout}\nstderr:\n{esito.stderr}"
        self.assertEqual(esito.returncode, errore_plasma or (9 if errore_scrittura else 0), self.diagnostica)
        return esito

    def verifica_chiamate(self, *, globali=True, predefiniti=None, sfondo=None, blocco=()):
        attese = []
        if globali:
            attese.append([
                "kreadconfig6", "--file", str(self.globali), "--group", "KDE", "--key", "LookAndFeelPackage",
            ])
        if predefiniti is not None:
            attese.append([
                "kreadconfig6", "--file", str(predefiniti), "--group", "Wallpaper", "--key", "Image",
            ])
        if sfondo is not None:
            attese.append(["plasma-apply-wallpaperimage", str(sfondo)])
        attese.extend(blocco)
        chiamate = []
        if self.registro.exists():
            chiamate = [json.loads(riga) for riga in self.registro.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(chiamate, attese, self.diagnostica)

    def letture_blocco(self, predefiniti):
        return [
            ["kreadconfig6", "--file", str(predefiniti), "--group", "kdeglobals",
             "--group", "General", "--key", "ColorScheme"],
            ["kreadconfig6", "--file", str(self.blocco), "--group", "Greeter", "--key", "WallpaperPlugin"],
            ["kreadconfig6", "--file", str(self.blocco), *OPZIONI_BLOCCO, "--key", "Image"],
        ]

    def scritture_blocco(self, uri):
        return [
            ["kwriteconfig6", "--file", "kscreenlockerrc", *OPZIONI_BLOCCO, "--key", chiave, uri]
            for chiave in ("Image", "PreviewImage")
        ]

    def verifica_blocco(self, uri):
        gruppo = leggi_ini(self.blocco)[GRUPPO_BLOCCO]
        self.assertEqual(gruppo["Image"], uri, self.diagnostica)
        self.assertEqual(gruppo["PreviewImage"], uri, self.diagnostica)

    def verifica_cambio_blocco(self, predefiniti, sfondo, variante, *, gia_presente=True):
        uri = f"file://{sfondo}/contents/{variante}/3840x2160.png"
        letture = self.letture_blocco(predefiniti)
        self.verifica_chiamate(
            predefiniti=predefiniti, sfondo=sfondo,
            blocco=[*(letture if gia_presente else letture[:1]), *self.scritture_blocco(uri)],
        )
        self.verifica_blocco(uri)

    def verifica_stato(self, tema):
        self.assertTrue(self.stato.is_file(), self.diagnostica)
        self.assertEqual(self.stato.read_bytes(), f"{tema}\n".encode(), self.diagnostica)

    def test_primo_avvio_annota_il_tema_senza_applicarlo(self):
        self.scrivi_globali(self.tema)
        self.crea_predefiniti(self.tema, "Sfondo")
        self.crea_sfondo("Sfondo")

        self.avvia()

        self.verifica_chiamate()
        self.verifica_stato(self.tema)

    def test_primo_avvio_annota_il_tema_vuoto(self):
        self.scrivi_globali("")

        self.avvia()

        self.verifica_chiamate()
        self.verifica_stato("")

    def test_tema_invariato_non_riscrive_lo_stato(self):
        self.scrivi_stato(self.tema)
        self.scrivi_globali(self.tema)
        self.crea_predefiniti(self.tema, "Sfondo")
        self.crea_sfondo("Sfondo")
        data = 1_000_000_000
        os.utime(self.stato, ns=(data, data))
        prima = self.stato.stat()

        self.avvia()

        self.verifica_chiamate()
        self.verifica_stato(self.tema)
        dopo = self.stato.stat()
        self.assertEqual((dopo.st_ino, dopo.st_mtime_ns), (prima.st_ino, prima.st_mtime_ns))

    def test_cambio_tema_applica_lo_sfondo_nei_dati_utente(self):
        self.scrivi_stato()
        self.scrivi_globali(self.tema)
        predefiniti = self.crea_predefiniti(self.tema, "Sfondo")
        sfondo = self.crea_sfondo("Sfondo")

        self.avvia()

        self.verifica_chiamate(predefiniti=predefiniti, sfondo=sfondo)
        self.verifica_stato(self.tema)

    def test_tema_e_sfondo_con_spazi(self):
        tema = "Il mio tema"
        self.scrivi_stato()
        self.scrivi_globali(tema)
        predefiniti = self.crea_predefiniti(tema, "Il mio sfondo")
        sfondo = self.crea_sfondo("Il mio sfondo")

        self.avvia()

        self.verifica_chiamate(predefiniti=predefiniti, sfondo=sfondo)
        self.verifica_stato(tema)

    def test_percorso_assoluto_esistente(self):
        immagine = self.cartella / "Immagine personale.png"
        immagine.touch()
        self.scrivi_stato()
        self.scrivi_globali(self.tema)
        predefiniti = self.crea_predefiniti(self.tema, immagine)

        self.avvia()

        self.verifica_chiamate(predefiniti=predefiniti, sfondo=immagine)
        self.verifica_stato(self.tema)

    def test_percorso_assoluto_inesistente(self):
        self.scrivi_stato()
        self.scrivi_globali(self.tema)
        predefiniti = self.crea_predefiniti(self.tema, self.cartella / "assente.png")

        self.avvia()

        self.verifica_chiamate(predefiniti=predefiniti)
        self.verifica_stato(self.tema)

    def test_sfondo_non_installato(self):
        self.scrivi_stato()
        self.scrivi_globali(self.tema)
        immagine = f"{self.tema}-assente"
        predefiniti = self.crea_predefiniti(self.tema, immagine)

        esito = self.avvia(traccia=True)

        self.assertIn(f"/usr/share/wallpapers/{immagine}", esito.stderr)
        self.verifica_chiamate(predefiniti=predefiniti)
        self.verifica_stato(self.tema)

    def test_tema_senza_defaults(self):
        self.scrivi_stato()
        self.scrivi_globali(self.tema)
        (self.temi / self.tema / "contents").mkdir(parents=True)

        self.avvia()

        self.verifica_chiamate()
        self.verifica_stato(self.tema)

    def test_defaults_senza_gruppo_wallpaper(self):
        self.scrivi_stato()
        self.scrivi_globali(self.tema)
        predefiniti = self.crea_predefiniti(self.tema)

        self.avvia()

        self.verifica_chiamate(predefiniti=predefiniti)
        self.verifica_stato(self.tema)

    def test_tema_inesistente(self):
        self.scrivi_stato()
        self.scrivi_globali(self.tema)

        esito = self.avvia(traccia=True)

        self.assertIn(f"/usr/share/plasma/look-and-feel/{self.tema}/contents/defaults", esito.stderr)
        self.verifica_chiamate()
        self.verifica_stato(self.tema)

    def test_nomi_di_tema_non_validi_non_cercano_defaults(self):
        self.crea_sfondo("Sfondo")
        for tema in NOMI_NON_VALIDI:
            with self.subTest(tema=tema):
                self.scrivi_stato()
                self.scrivi_globali(tema)
                self.crea_predefiniti(tema, "Sfondo")

                esito = self.avvia(traccia=True)

                self.verifica_chiamate()
                self.assertNotIn(str(self.temi), esito.stderr)
                self.assertNotIn("/usr/share/", esito.stderr)
                self.verifica_stato(tema)

    def test_nomi_di_sfondo_non_validi_non_cercano_file(self):
        self.scrivi_globali(self.tema)
        for immagine in NOMI_NON_VALIDI:
            with self.subTest(immagine=immagine):
                self.scrivi_stato()
                predefiniti = self.crea_predefiniti(self.tema, immagine)
                self.crea_sfondo(immagine)

                esito = self.avvia(traccia=True)

                self.verifica_chiamate(predefiniti=predefiniti)
                self.assertNotIn(str(self.sfondi), esito.stderr)
                self.assertNotIn("/usr/share/wallpapers/", esito.stderr)
                self.verifica_stato(self.tema)

    def test_a_capo_finale_nel_nome_del_tema(self):
        # Lo script toglie solo l'a capo aggiunto da kreadconfig6, non quelli
        # del valore: "tema<a capo>" non deve passare il controllo come "tema".
        tema = f"{self.tema}\n"
        self.scrivi_stato()
        self.scrivi_globali(tema)
        self.crea_predefiniti(self.tema, "Sfondo")
        self.crea_sfondo("Sfondo")

        self.avvia()

        self.verifica_chiamate()
        self.verifica_stato(tema)

    def test_a_capo_finale_nel_nome_dello_sfondo(self):
        # Come sopra, per il valore di Image.
        self.scrivi_stato()
        self.scrivi_globali(self.tema)
        predefiniti = self.crea_predefiniti(self.tema, "Sfondo\n")
        self.crea_sfondo("Sfondo")

        self.avvia()

        self.verifica_chiamate(predefiniti=predefiniti)
        self.verifica_stato(self.tema)

    def test_rimozione_della_chiave_annota_il_tema_vuoto(self):
        self.scrivi_stato()
        self.scrivi_globali(TEMA_VECCHIO)
        self.avvia()

        self.scrivi_globali()
        self.avvia()

        self.verifica_chiamate()
        self.verifica_stato("")

    def test_kdeglobals_assente_equivale_a_tema_vuoto(self):
        self.scrivi_stato()

        self.avvia()

        self.verifica_chiamate(globali=False)
        self.verifica_stato("")

    def test_errore_di_plasma_lascia_lo_stato_e_permette_di_riprovare(self):
        self.scrivi_stato()
        self.scrivi_globali(self.tema)
        predefiniti = self.crea_predefiniti(self.tema, "Sfondo")
        sfondo = self.crea_sfondo("Sfondo")

        self.avvia(errore_plasma=7)

        self.verifica_chiamate(predefiniti=predefiniti, sfondo=sfondo)
        self.verifica_stato(TEMA_VECCHIO)

        self.avvia()

        self.verifica_chiamate(predefiniti=predefiniti, sfondo=sfondo)
        self.verifica_stato(self.tema)

    def test_temi_tumas_chiaro_e_scuro_scrivono_il_blocco(self):
        casi = ((TEMA_CHIARO, "Chiaro", "accesso"), (TEMA_SCURO, "Scuro", "accesso_dark"))
        for tema, suffisso, variante in casi:
            with self.subTest(tema=tema):
                self.blocco.unlink(missing_ok=True)
                self.scrivi_stato()
                self.scrivi_globali(tema)
                predefiniti, sfondo = self.crea_tema_tumas(tema, f"TumasAltoContrasto{suffisso}")

                self.avvia()

                self.verifica_cambio_blocco(predefiniti, sfondo, variante, gia_presente=False)
                self.verifica_stato(tema)

    def test_variante_dal_color_scheme_anche_se_il_nome_del_tema_non_la_indica(self):
        casi = (
            ("org.tumas.tumasfoundation.desktop", "TumasFoundation", "Chiaro", "accesso"),
            ("org.tumas.tumasit.desktop", "TumasIT", "Scuro", "accesso_dark"),
        )
        for tema, nome, suffisso, variante in casi:
            with self.subTest(tema=tema):
                self.scrivi_stato()
                self.scrivi_globali(tema)
                self.scrivi_blocco()
                predefiniti, sfondo = self.crea_tema_tumas(tema, nome + suffisso, nome=nome)

                self.avvia()

                self.verifica_cambio_blocco(predefiniti, sfondo, variante)
                self.verifica_stato(tema)

    def test_sostituisce_image_assente_vuota_o_di_tumas(self):
        predefiniti, sfondo = self.crea_tema_tumas(TEMA_SCURO, "TumasAltoContrastoScuro")
        self.scrivi_globali(TEMA_SCURO)
        casi = (
            None, "", "file:///usr/share/wallpapers/TumasIT/contents/images/3840x2160.png",
            "/usr/share/wallpapers/Solarized/contents/images_dark/3840x2160.png",
            "/usr/share/wallpapers/TumasDevelopment/contents/images/3840x2160.png",
            "file:///usr/share/wallpapers/TumasFoundation/contents/images_dark/3840x2160.png",
            f"file://{sfondo}/contents/images/3840x2160.png",
            "file:///usr/share/wallpapers/TumasIT/contents/accesso/3840x2160.png",
            "/usr/share/wallpapers/Solarized/contents/accesso_dark/3840x2160.png",
        )
        for immagine in casi:
            with self.subTest(immagine=immagine):
                self.scrivi_blocco(immagine)
                self.scrivi_stato()

                self.avvia()

                self.verifica_cambio_blocco(predefiniti, sfondo, "accesso_dark")
                self.verifica_stato(TEMA_SCURO)

    def test_preserva_immagini_personali_anche_con_il_nome_di_una_cartella_tumas(self):
        predefiniti, sfondo = self.crea_tema_tumas(TEMA_CHIARO, "TumasAltoContrastoChiaro")
        self.scrivi_globali(TEMA_CHIARO)
        casi = (
            "file:///foto/paesaggio.png",
            "/foto/TumasIT/contents/images/3840x2160.png",
            "/foto/wallpapers/TumasIT/contents/images/foto.png",
            "/foto/wallpapers/TumasIT/contents/images/3840x2160.png.bak",
            "/foto/wallpapers/TumasIT-personale/contents/images/3840x2160.png",
            "https://example.test/wallpapers/TumasIT/contents/images/3840x2160.png",
            "/foto/wallpapers/TumasIT/contents/accesso_mio/3840x2160.png",
        )
        for immagine in casi:
            with self.subTest(immagine=immagine):
                self.scrivi_stato()
                prima = self.scrivi_blocco(immagine, plugin="org.kde.image")

                self.avvia()

                self.verifica_chiamate(predefiniti=predefiniti, sfondo=sfondo, blocco=self.letture_blocco(predefiniti))
                self.assertEqual(self.blocco.read_bytes(), prima)
                self.verifica_stato(TEMA_CHIARO)

    def test_wallpaper_plugin(self):
        predefiniti, sfondo = self.crea_tema_tumas(TEMA_CHIARO, "TumasAltoContrastoChiaro")
        self.scrivi_globali(TEMA_CHIARO)
        for plugin in ("", "org.kde.image", "org.kde.slideshow"):
            with self.subTest(plugin=plugin):
                self.scrivi_stato()
                prima = self.scrivi_blocco(plugin=plugin)

                self.avvia()

                if plugin == "org.kde.slideshow":
                    self.verifica_chiamate(predefiniti=predefiniti, sfondo=sfondo,
                                           blocco=self.letture_blocco(predefiniti)[:2])
                    self.assertEqual(self.blocco.read_bytes(), prima)
                else:
                    self.verifica_cambio_blocco(predefiniti, sfondo, "accesso")
                    self.assertEqual(leggi_ini(self.blocco)["Greeter"]["WallpaperPlugin"], plugin)
                self.verifica_stato(TEMA_CHIARO)

    def test_salta_il_blocco_senza_file_o_senza_variante_nello_schema(self):
        self.scrivi_globali(TEMA_CHIARO)
        prima = self.scrivi_blocco()
        casi = (("TumasChiaro", ("accesso_dark",)), (None, ("accesso",)), ("Tumas", ("accesso",)))
        for schema, immagini in casi:
            with self.subTest(schema=schema, immagini=immagini):
                self.scrivi_stato()
                predefiniti, sfondo = self.crea_tema_tumas(TEMA_CHIARO, schema, immagini=immagini)

                self.avvia()

                self.verifica_chiamate(predefiniti=predefiniti, sfondo=sfondo,
                                       blocco=self.letture_blocco(predefiniti)[:1])
                self.assertEqual(self.blocco.read_bytes(), prima)
                self.verifica_stato(TEMA_CHIARO)

    def test_tema_non_tumas_non_accede_al_blocco(self):
        self.scrivi_stato()
        self.scrivi_globali(self.tema)
        prima = self.scrivi_blocco()
        predefiniti, sfondo = self.crea_tema_tumas(self.tema, "AltroChiaro")

        self.avvia()

        self.verifica_chiamate(predefiniti=predefiniti, sfondo=sfondo)
        self.assertEqual(self.blocco.read_bytes(), prima)
        self.verifica_stato(self.tema)

    def test_primo_avvio_e_tema_tumas_invariato_non_accedono_al_blocco(self):
        self.scrivi_globali(TEMA_CHIARO)
        self.crea_tema_tumas(TEMA_CHIARO, "TumasAltoContrastoChiaro")
        prima = self.scrivi_blocco()

        for giro in ("primo avvio", "tema invariato"):
            with self.subTest(giro=giro):
                self.avvia()

                self.verifica_chiamate()
                self.assertEqual(self.blocco.read_bytes(), prima)
                self.verifica_stato(TEMA_CHIARO)

    def test_errore_di_plasma_non_tocca_il_blocco_e_lascia_lo_stato(self):
        self.scrivi_stato()
        self.scrivi_globali(TEMA_SCURO)
        prima = self.scrivi_blocco()
        predefiniti, sfondo = self.crea_tema_tumas(TEMA_SCURO, "TumasAltoContrastoScuro")

        self.avvia(errore_plasma=7)

        self.verifica_chiamate(predefiniti=predefiniti, sfondo=sfondo)
        self.assertEqual(self.blocco.read_bytes(), prima)
        self.verifica_stato(TEMA_VECCHIO)

    def test_errore_di_kwriteconfig_lascia_lo_stato_e_permette_di_riprovare(self):
        self.scrivi_stato()
        self.scrivi_globali(TEMA_SCURO)
        self.scrivi_blocco()
        predefiniti, sfondo = self.crea_tema_tumas(TEMA_SCURO, "TumasAltoContrastoScuro")
        uri = f"file://{sfondo}/contents/accesso_dark/3840x2160.png"

        self.avvia(errore_scrittura="Image")

        letture = self.letture_blocco(predefiniti)
        scritture = self.scritture_blocco(uri)
        self.verifica_chiamate(predefiniti=predefiniti, sfondo=sfondo, blocco=letture + scritture[:1])
        self.assertNotIn("Image", leggi_ini(self.blocco)[GRUPPO_BLOCCO])
        self.verifica_stato(TEMA_VECCHIO)

        self.avvia(errore_scrittura="PreviewImage")

        self.verifica_chiamate(predefiniti=predefiniti, sfondo=sfondo, blocco=letture + scritture)
        gruppo = leggi_ini(self.blocco)[GRUPPO_BLOCCO]
        self.assertEqual(gruppo["Image"], uri)
        self.assertEqual(gruppo["PreviewImage"], "anteprima-precedente")
        self.verifica_stato(TEMA_VECCHIO)

        self.avvia()

        self.verifica_cambio_blocco(predefiniti, sfondo, "accesso_dark")
        self.verifica_stato(TEMA_SCURO)

    def test_giro_completo_chiaro_scuro_chiaro(self):
        chiaro, sfondo = self.crea_tema_tumas(TEMA_CHIARO, "TumasAltoContrastoChiaro")
        scuro, _ = self.crea_tema_tumas(TEMA_SCURO, "TumasAltoContrastoScuro")
        self.scrivi_stato()
        self.scrivi_blocco()

        for tema, predefiniti, variante in (
            (TEMA_CHIARO, chiaro, "accesso"), (TEMA_SCURO, scuro, "accesso_dark"), (TEMA_CHIARO, chiaro, "accesso"),
        ):
            with self.subTest(tema=tema):
                self.scrivi_globali(tema)

                self.avvia()

                self.verifica_cambio_blocco(predefiniti, sfondo, variante)
                self.verifica_stato(tema)


class TestIntegrazioneTumasSfondoTema(unittest.TestCase):
    def test_unita_path(self):
        unita = leggi_ini(UNITA / "tumas-sfondo-tema.path")
        self.assertEqual(unita["Path"]["PathChanged"], "%h/.config/kdeglobals")
        self.assertEqual(unita["Path"]["Unit"], "tumas-sfondo-tema.service")
        self.assertEqual(unita["Install"]["WantedBy"], "default.target")

    def test_unita_service(self):
        unita = leggi_ini(UNITA / "tumas-sfondo-tema.service")
        self.assertEqual(unita["Unit"]["StartLimitIntervalSec"], "0")
        self.assertEqual(unita["Service"]["Type"], "oneshot")
        self.assertEqual(unita["Service"]["ExecStart"], "/usr/libexec/tumas-sfondo-tema")
        self.assertEqual(unita["Install"]["WantedBy"], "default.target")

    def test_build_abilita_le_unita_e_rende_eseguibile_lo_script(self):
        testo = (RADICE / "build_files/build.sh").read_text(encoding="utf-8")
        comandi = {riga.strip() for riga in testo.splitlines()}
        self.assertIn("chmod 0755 /usr/libexec/tumas-sfondo-tema", comandi)
        self.assertIn(
            "systemctl --global enable tumas-sfondo-tema.service tumas-sfondo-tema.path", comandi,
        )


if __name__ == "__main__":
    unittest.main()
