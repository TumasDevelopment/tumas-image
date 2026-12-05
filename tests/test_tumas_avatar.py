import json
import os
from pathlib import Path
import re
import shlex
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
from threading import Thread
import unicodedata
import unittest
from unittest.mock import patch


SCRIPT = Path(__file__).resolve().parents[1] / "system_files/usr/libexec/tumas-avatar"
# I mutanti che sostituiscono install con cp e tail con head devono poter eseguire i sostituti.
PROGRAMMI = ("bash", "cmp", "install", "mktemp", "mv", "rm", "mkdir", "sed", "stat", "tail", "cp", "head")
FINTI = ("busctl", "selinuxenabled", "restorecon")
VARIABILI_FINTI = {
    "RIFIUTA_SET", "NEGA_UTENTE", "RISPOSTA_STRANA", "UID_SBAGLIATO", "SELINUX_ATTIVO",
    "ESITO_RESTORECON", "AGGIUNGI_UTENTE", "TOCCA_PASSWD", "CONSUMA_STDIN",
}
PERCORSI_VIETATI = (
    r"/(?:etc|var|usr|run|home|root|bin|sbin|lib|lib32|lib64|libx32|boot|sys|proc|dev|tmp|opt|"
    r"srv|mnt|media|sysroot|ostree|efi|afs|nix|snap)(?![\w.-])"
)
COSTRUTTI_VIETATI = r"~|\bHOME\b|\bcommand[ \t]+-p\b|\bPATH\+?=|\.\.|\b(?:cd|pushd|popd)\b|(?<!<)<<(?!<)"
ECHO_SEMPLICE = r'[ \t]*echo "(?:[^"$`\\]|\$[A-Za-z_]\w*|\$\{[A-Za-z_]\w*\})*"(?: >&2)?[ \t]*'
COSTRUZIONE = "[COSTRUZIONE]"
PASSWD_BASE = (
    ("root", 0),
    ("sistema", 990),
    ("prova", 1000),
    ("servizio", 1001, "/sbin/nologin"),
    ("altro", 1002),
)

COMANDO_FINTO = r"""
import sys

sys.dont_write_bytecode = True

import json
import os
from pathlib import Path
import tempfile


def aggiungi_utente(passwd, specifica):
    nome, uid = specifica.split(":", 1)
    contenuto = passwd.read_text(encoding="utf-8")
    if any(riga.split(":", 1)[0] == nome for riga in contenuto.splitlines()):
        return
    casa = passwd.parent / "casa" / nome
    casa.mkdir(parents=True, exist_ok=True)
    if contenuto and not contenuto.endswith("\n"):
        contenuto += "\n"
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=passwd.parent, delete=False
    ) as nuovo:
        nuovo.write(contenuto + f"{nome}:x:{uid}:{uid}::{casa}:/bin/bash\n")
    os.replace(nuovo.name, passwd)


def in_lista(variabile, nome):
    return nome in os.environ.get(variabile, "").split(",")


def main():
    comando = Path(sys.argv[0]).name
    argomenti = sys.argv[1:]
    if comando == "busctl" and os.environ.get("CONSUMA_STDIN") == "1":
        sys.stdin.buffer.read()

    imposta_icona = comando == "busctl" and "SetIconFile" in argomenti[:-1]
    chiamata = {"comando": comando, "argomenti": argomenti}
    if imposta_icona or (comando == "restorecon" and argomenti):
        icona = Path(argomenti[-1])
        esiste = icona.is_file()
        logo = Path(os.environ["PROVA_LOGO"])
        chiamata["file_esiste"] = esiste
        chiamata["file_uguale_al_logo"] = esiste and icona.read_bytes() == logo.read_bytes()

    with open(os.environ["PROVA_REGISTRO"], "a+", encoding="utf-8") as registro:
        # La prima SetIconFile può aggiungere un account anche se la chiamata fallirà.
        aggiunta = os.environ.get("AGGIUNGI_UTENTE") if imposta_icona else None
        if aggiunta:
            registro.seek(0)
            if any(
                evento["comando"] == "busctl" and "SetIconFile" in evento["argomenti"][:-1]
                for evento in map(json.loads, registro)
            ):
                aggiunta = None
        registro.write(json.dumps(chiamata) + "\n")

    if comando == "selinuxenabled":
        return 0 if os.environ.get("SELINUX_ATTIVO") == "1" else 1
    if comando == "restorecon":
        return int(os.environ.get("ESITO_RESTORECON", "0"))
    if comando == "mv":
        return 1

    passwd = Path(os.environ["PROVA_PASSWD"])
    if imposta_icona:
        if aggiunta:
            aggiungi_utente(passwd, aggiunta)
        return 1 if in_lista("RIFIUTA_SET", icona.name) else 0
    if "FindUserByName" not in argomenti[:-1]:
        print(f"Chiamata busctl inattesa: {argomenti!r}", file=sys.stderr)
        return 2

    nome = argomenti[-1]
    if os.environ.get("TOCCA_PASSWD") == "1":
        contatore = passwd.with_name("tocchi-passwd")
        tocco = int(contatore.read_text()) + 1 if contatore.exists() else 1
        contatore.write_text(str(tocco))
        data_ns = (1_700_000_000 + 10 * tocco) * 1_000_000_000
        os.utime(passwd, ns=(passwd.stat().st_atime_ns, data_ns))
    if in_lista("NEGA_UTENTE", nome):
        return 1
    if in_lista("RISPOSTA_STRANA", nome):
        print('o "/altro/percorso"')
        return 0
    if in_lista("UID_SBAGLIATO", nome):
        print('o "/org/freedesktop/Accounts/User99999"')
        return 0
    for riga in passwd.read_text(encoding="utf-8").splitlines():
        campi = riga.split(":")
        if campi[0] == nome:
            print(f'o "/org/freedesktop/Accounts/User{int(campi[2], 10)}"')
            return 0
    return 1


sys.exit(main())
"""


def messaggi_assegnazione(*nomi):
    return [f"Immagine Tumas assegnata all'utente {nome}" for nome in nomi]


class TestTumasAvatar(unittest.TestCase):
    def setUp(self):
        self.assertTrue(
            sys.executable and not any(carattere.isspace() for carattere in sys.executable),
            f"{COSTRUZIONE} Il percorso dell'interprete Python deve essere senza spazi: {sys.executable!r}",
        )

        temporanea = tempfile.TemporaryDirectory(prefix="tumas-avatar-")
        self.addCleanup(temporanea.cleanup)
        self.cartella = Path(temporanea.name).resolve()
        self.assertNotIn(os.pathsep, str(self.cartella), f"{COSTRUZIONE} Separatore PATH nella cartella temporanea")
        self.passwd = self.cartella / "passwd"
        self.login_defs = self.cartella / "login.defs"
        self.icone = self.cartella / "icons"
        self.utenti = self.cartella / "users"
        self.segni = self.cartella / "segni"
        self.logo = self.cartella / "avatars" / "Tumas Logo.png"
        self.case = self.cartella / "casa"
        self.bin = self.cartella / "bin"
        self.tmp = self.cartella / "tmp"
        self.registro = self.cartella / "registro.jsonl"
        self.copia = self.cartella / "tumas-avatar"
        for directory in (self.icone, self.utenti, self.logo.parent, self.case, self.bin, self.tmp):
            directory.mkdir()
        self.logo.write_bytes(bytes(range(256)) * 2)
        self.login_defs.write_text("UID_MIN 1000\nUID_MAX 60000\n", encoding="utf-8")
        self.scrivi_passwd(*PASSWD_BASE)
        self.riscrivi_script()
        for nome in PROGRAMMI:
            programma = shutil.which(nome)
            self.assertIsNotNone(programma, f"{COSTRUZIONE} Programma necessario assente dal PATH: {nome}")
            (self.bin / nome).symlink_to(Path(programma).absolute())
        for nome in FINTI:
            self.scrivi_comando_finto(nome)

    def scrivi_passwd(self, *account, a_capo=True):
        righe = []
        for nome, uid, *shell in account:
            casa = self.case / nome
            casa.mkdir(parents=True, exist_ok=True)
            shell = shell[0] if shell else "/bin/bash"
            righe.append(f"{nome}:x:{uid}:{uid}::{casa}:{shell}")
        testo = "\n".join(righe) + ("\n" if a_capo else "")
        self.passwd.write_text(testo, encoding="utf-8")

    @staticmethod
    def riga_di_codice(riga):
        return not (
            re.match(r"^[ \t]*#", riga)
            or re.fullmatch(ECHO_SEMPLICE, riga)
        )

    def leggi_script(self, percorso):
        # La lettura in byte conserva anche CR e CRLF per il controllo prima della riscrittura.
        try:
            testo = percorso.read_bytes().decode("utf-8")
        except (OSError, UnicodeDecodeError) as errore:
            self.fail(f"{COSTRUZIONE} Impossibile leggere {percorso}: {errore}")
        for carattere in testo:
            if carattere in " \t\n":
                continue
            if carattere.isspace() or unicodedata.category(carattere) in {"Cc", "Cf"}:
                self.fail(f"{COSTRUZIONE} Carattere non standard U+{ord(carattere):04X} in {percorso}")
        return testo

    def riscrivi_script(self):
        testo = self.leggi_script(SCRIPT)
        avviso = f"{COSTRUZIONE} tumas-avatar è cambiato: aggiornare il test"
        assegnazioni = (
            ("avatar", '"/usr/share/plasma/avatars/Tumas Logo.png"', self.logo),
            ("icone", "/var/lib/AccountsService/icons", self.icone),
            ("utenti", "/var/lib/AccountsService/users", self.utenti),
            ("segni", "/var/lib/tumas/avatar", self.segni),
        )
        for nome, originale, nuovo in assegnazioni:
            trovate = list(re.finditer(rf"(?m)^{nome}=(.*)$", testo))
            self.assertEqual(len(trovate), 1, f"{avviso} ({nome}=)")
            assegnazione = trovate[0]
            self.assertEqual(assegnazione[1], originale, f"{avviso} ({nome}=)")
            inizio, fine = assegnazione.span(1)
            testo = testo[:inizio] + shlex.quote(str(nuovo)) + testo[fine:]

        righe = testo.split("\n")
        codice = [indice for indice, riga in enumerate(righe) if self.riga_di_codice(riga)]
        for originale, nuovo, attese in (
            ("/etc/login.defs", self.login_defs, 1),
            ("/etc/passwd", self.passwd, 2),
        ):
            occorrenze = sum(righe[indice].count(originale) for indice in codice)
            self.assertEqual(occorrenze, attese, f"{avviso} ({originale})")
            for indice in codice:
                righe[indice] = righe[indice].replace(originale, shlex.quote(str(nuovo)))
        self.copia.write_text("\n".join(righe), encoding="utf-8")

    def scrivi_comando_finto(self, nome):
        percorso = self.bin / nome
        percorso.unlink(missing_ok=True)
        fd = os.open(percorso, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o700)
        with os.fdopen(fd, "w", encoding="utf-8") as comando:
            comando.write(f"#!{sys.executable} -I\n{COMANDO_FINTO}")

    def leggi_registro(self):
        return [
            json.loads(riga)
            for riga in self.registro.read_text(encoding="utf-8").splitlines()
        ]

    def stato_segni(self):
        stato = {}
        for segno in self.segni.glob("*"):
            metadati = segno.stat()
            stato[segno.name] = (metadati.st_ino, metadati.st_mtime_ns, segno.read_bytes())
        return stato

    def avvia(self, *, codice_atteso=0, stdout=(), stderr=(), **variabili):
        for riga in self.leggi_script(self.copia).split("\n"):
            if self.riga_di_codice(riga):
                residuo = riga.replace(str(self.cartella), " ").replace(" =~ ", " ")
                residuo = re.sub(r"(?<![\w./-])/dev/null(?![\w./-])", " ", residuo)
                if re.search(PERCORSI_VIETATI, residuo) or re.search(COSTRUTTI_VIETATI, residuo):
                    self.fail(f"{COSTRUZIONE} Percorso esterno nella copia di tumas-avatar: {riga}")

        icone_prima = {icona: icona.lstat().st_ino for icona in self.icone.glob("*")}
        segni_prima = self.stato_segni()
        inattese = variabili.keys() - VARIABILI_FINTI
        self.assertFalse(inattese, f"{COSTRUZIONE} Variabili dei finti non ammesse: {sorted(inattese)}")
        ambiente = {
            "PATH": str(self.bin),
            "HOME": str(self.case),
            "TMPDIR": str(self.tmp),
            "DBUS_SYSTEM_BUS_ADDRESS": f"unix:path={self.cartella}/nessun-bus",
            "DBUS_SESSION_BUS_ADDRESS": f"unix:path={self.cartella}/nessun-bus",
            "PROVA_PASSWD": str(self.passwd),
            "PROVA_LOGO": str(self.logo),
            "PROVA_REGISTRO": str(self.registro),
            **variabili,
        }
        self.assertEqual(ambiente["PATH"], str(self.bin), f"{COSTRUZIONE} PATH deve contenere solo la cartella dei finti")
        for nome in (*PROGRAMMI, *FINTI):
            percorso = self.bin / nome
            self.assertTrue(os.access(percorso, os.X_OK), f"{COSTRUZIONE} Comando non eseguibile: {percorso}")
            self.assertEqual(shutil.which(nome, path=ambiente["PATH"]), str(percorso),
                             f"{COSTRUZIONE} Programma risolto fuori dalla cartella dei finti o assente: {nome}")
        self.registro.write_text("", encoding="utf-8")
        # Il runner può terminare l'intera sessione anche mentre bash sta lavorando.
        nella_sessione_del_runner = os.environ.get("TUMAS_SESSIONE_MUTAZIONE") == "1"
        processo = subprocess.Popen(
            ["bash", str(self.copia)],
            cwd=self.cartella,
            env=ambiente,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            start_new_session=not nella_sessione_del_runner,
            process_group=0 if nella_sessione_del_runner else None,
            umask=0o077,
        )
        try:
            try:
                uscita, errori = processo.communicate(timeout=60)
            except subprocess.TimeoutExpired as primo:
                try:
                    os.killpg(processo.pid, signal.SIGKILL)
                except (ProcessLookupError, PermissionError):
                    pass
                try:
                    uscita, errori = processo.communicate(timeout=5)
                except subprocess.TimeoutExpired as secondo:
                    try:
                        processo.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        # Raccoglie il processo quando termina senza bloccare il test.
                        Thread(target=processo.wait, daemon=True).start()
                    uscita = (secondo.stdout or primo.stdout or b"").decode("utf-8", errors="replace")
                    errori = (secondo.stderr or primo.stderr or b"").decode("utf-8", errors="replace")
                self.fail(f"Tempo scaduto dopo 60 s\nstdout:\n{uscita}\nstderr:\n{errori}")
            esito = subprocess.CompletedProcess(processo.args, processo.returncode, uscita, errori)
        finally:
            if processo.returncode is None:
                # communicate ha sollevato un errore diverso dal timeout.
                try:
                    os.killpg(processo.pid, signal.SIGKILL)
                except (ProcessLookupError, PermissionError):
                    pass
                try:
                    processo.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    pass
            processo.stdout.close()
            processo.stderr.close()
        self.verifica_uscite(esito, stdout, stderr)
        self.chiamate = self.leggi_registro()
        self.assertEqual(list(self.icone.glob(".tumas-avatar.*")), [], self.diagnostica)
        for icona in self.icone.glob("*"):
            if icona.lstat().st_ino != icone_prima.get(icona):
                self.verifica_icona(icona.name)

        # I segni preesistenti possono essere vuoti o di un UID precedente.
        segni_dopo = self.stato_segni()
        if segni_dopo != segni_prima:
            utenti = {
                campi[0]: campi[2]
                for campi in (
                    riga.split(":") for riga in self.passwd.read_text(encoding="utf-8").splitlines()
                )
            }
            for nome, stato in segni_dopo.items():
                if stato != segni_prima.get(nome):
                    self.assertIn(nome, utenti, self.diagnostica)
                    self.verifica_segno(nome, int(utenti[nome], 10))

        if codice_atteso is None:
            self.assertNotEqual(esito.returncode, 0, self.diagnostica)
        else:
            self.assertEqual(esito.returncode, codice_atteso, self.diagnostica)

    def verifica_uscite(self, esito, stdout=(), stderr=()):
        self.diagnostica = f"stdout:\n{esito.stdout}\nstderr:\n{esito.stderr}"
        self.assertEqual(esito.stdout.splitlines(), list(stdout), self.diagnostica)
        self.assertEqual(esito.stderr.splitlines(), list(stderr), self.diagnostica)

    def verifica_icona(self, nome):
        icona = self.icone / nome
        self.assertTrue(icona.is_file(), f"Manca {icona}\n{self.diagnostica}")
        self.assertEqual(icona.read_bytes(), self.logo.read_bytes(), self.diagnostica)
        self.assertEqual(stat.S_IMODE(icona.stat().st_mode), 0o644, self.diagnostica)

    def verifica_segno(self, nome, uid):
        segno = self.segni / nome
        self.assertTrue(segno.is_file(), f"Manca {segno}\n{self.diagnostica}")
        self.assertEqual(segno.read_bytes(), f"{uid}\n".encode("ascii"), self.diagnostica)

    def verifica_assegnazioni(self, *account):
        for nome, uid in account:
            self.verifica_icona(nome)
            self.verifica_segno(nome, uid)

    def verifica_assenze(self, *nomi):
        for nome in nomi:
            for percorso in (self.icone / nome, self.segni / nome):
                self.assertFalse(percorso.exists(), f"Presente {percorso}\n{self.diagnostica}")

    def chiamate_bus(self):
        return [chiamata for chiamata in self.chiamate if chiamata["comando"] == "busctl"]

    @staticmethod
    def find_user_by_name(nome):
        return [
            "--timeout=10", "call", "org.freedesktop.Accounts", "/org/freedesktop/Accounts",
            "org.freedesktop.Accounts", "FindUserByName", "s", nome,
        ]

    def set_icon_file(self, nome, uid):
        return [
            "--timeout=10", "call", "org.freedesktop.Accounts", f"/org/freedesktop/Accounts/User{uid}",
            "org.freedesktop.Accounts.User", "SetIconFile", "s", str(self.icone / nome),
        ]

    def verifica_bus(self, *attese):
        chiamate = [c["argomenti"] for c in self.chiamate_bus()]
        self.assertEqual(chiamate, list(attese), self.diagnostica)

    def verifica_registrazioni(self, *account):
        attese = []
        for nome, uid in account:
            attese.extend((self.find_user_by_name(nome), self.set_icon_file(nome, uid)))
        self.verifica_bus(*attese)

    def test_guardia_blocca_percorso_di_sistema(self):
        with self.copia.open("a", encoding="utf-8") as script:
            script.write("\ncat /etc/passwd\n")
        with patch.object(subprocess, "Popen") as popen:
            with self.assertRaisesRegex(AssertionError, r"\[COSTRUZIONE\] Percorso esterno nella copia.*cat /etc/passwd"):
                self.avvia()
            popen.assert_not_called()
        self.assertFalse(self.registro.exists())

    def test_programma_mancante_blocca_avvio(self):
        (self.bin / "install").unlink()
        with patch.object(subprocess, "Popen") as popen:
            with self.assertRaisesRegex(AssertionError, r"\[COSTRUZIONE\] Comando non eseguibile: .*?/bin/install"):
                self.avvia()
            popen.assert_not_called()
        self.assertFalse(self.registro.exists())

    def test_guardia_blocca_caratteri_di_formato(self):
        originale = self.copia.read_bytes()
        for carattere in ("\u200b", "\ufeff", "\u202e"):
            codice = f"{ord(carattere):04X}"
            with self.subTest(codice=codice), patch.object(subprocess, "Popen") as popen:
                self.copia.write_bytes(originale + f"\n# {carattere}\n".encode("utf-8"))
                with self.assertRaisesRegex(AssertionError, rf"\[COSTRUZIONE\] Carattere non standard U\+{codice}"):
                    self.avvia()
                popen.assert_not_called()
        self.assertFalse(self.registro.exists())

    def test_cartella_icone_mancante(self):
        self.icone.rmdir()
        self.avvia(
            codice_atteso=1, stderr=[f"Manca {self.icone}: AccountsService non è pronto"]
        )
        self.assertEqual(self.chiamate, [], self.diagnostica)
        self.assertFalse(self.segni.exists(), self.diagnostica)

    def test_primo_avvio_e_secondo_idempotente(self):
        self.avvia(stdout=messaggi_assegnazione("prova", "altro"))
        self.verifica_assegnazioni(("prova", 1000), ("altro", 1002))
        self.verifica_assenze("root", "sistema", "servizio")
        self.verifica_registrazioni(("prova", 1000), ("altro", 1002))
        imposta = self.chiamate_bus()[1]
        self.assertTrue(imposta["file_esiste"], self.diagnostica)
        self.assertTrue(imposta["file_uguale_al_logo"], self.diagnostica)
        self.assertNotIn("restorecon", [c["comando"] for c in self.chiamate], self.diagnostica)

        self.avvia()
        self.assertEqual(self.chiamate, [], self.diagnostica)
        self.verifica_assegnazioni(("prova", 1000), ("altro", 1002))

    def test_set_rifiutata_rimuove_la_nuova_icona_e_riprova(self):
        self.scrivi_passwd(("terzo", 1003))
        self.avvia(
            RIFIUTA_SET="terzo",
            stderr=["AccountsService non ha accettato l'immagine per l'utente terzo: riproverò"],
        )
        self.verifica_registrazioni(("terzo", 1003))
        self.assertTrue(self.chiamate_bus()[-1]["file_uguale_al_logo"], self.diagnostica)
        self.verifica_assenze("terzo")

        self.avvia(stdout=messaggi_assegnazione("terzo"))
        self.verifica_registrazioni(("terzo", 1003))
        self.verifica_assegnazioni(("terzo", 1003))

    def test_icona_personale_conservata(self):
        self.scrivi_passwd(("quarto", 1004))
        icona = self.icone / "quarto"
        contenuto = b"Immagine personale"
        icona.write_bytes(contenuto)
        self.avvia()
        self.assertEqual(self.chiamate, [], self.diagnostica)
        self.assertTrue(icona.is_file(), self.diagnostica)
        self.assertEqual(icona.read_bytes(), contenuto, self.diagnostica)
        self.verifica_segno("quarto", 1004)

    def test_find_fallita_o_inattesa_non_ferma_gli_altri_e_riprova(self):
        da_riprovare = (("quinto", 1005), ("sesto", 1006), ("settimo", 1007))
        self.scrivi_passwd(*da_riprovare, ("ottavo", 1008))
        self.avvia(
            NEGA_UTENTE="quinto", RISPOSTA_STRANA="sesto", UID_SBAGLIATO="settimo",
            stdout=messaggi_assegnazione("ottavo"),
            stderr=[
                "AccountsService non trova l'utente quinto: riproverò",
                "Risposta inattesa di AccountsService per l'utente sesto (UID 1006): riproverò",
                "Risposta inattesa di AccountsService per l'utente settimo (UID 1007): riproverò",
            ],
        )
        self.verifica_assenze("quinto", "sesto", "settimo")
        self.verifica_assegnazioni(("ottavo", 1008))
        self.verifica_bus(
            *(self.find_user_by_name(nome) for nome, _ in da_riprovare),
            self.find_user_by_name("ottavo"), self.set_icon_file("ottavo", 1008),
        )

        self.avvia(stdout=messaggi_assegnazione("quinto", "sesto", "settimo"))
        self.verifica_registrazioni(*da_riprovare)
        self.verifica_assegnazioni(*da_riprovare, ("ottavo", 1008))

    def test_set_rifiutata_conserva_icona_precedente_e_riprova(self):
        self.scrivi_passwd(("prova", 1000))
        self.avvia(stdout=messaggi_assegnazione("prova"))
        self.verifica_registrazioni(("prova", 1000))
        self.verifica_assegnazioni(("prova", 1000))
        segno = self.segni / "prova"
        segno.unlink()
        icona = self.icone / "prova"
        inode = icona.stat().st_ino

        self.avvia(
            RIFIUTA_SET="prova", SELINUX_ATTIVO="1",
            stderr=["AccountsService non ha accettato l'immagine per l'utente prova: riproverò"],
        )
        self.verifica_registrazioni(("prova", 1000))
        self.assertNotIn("restorecon", [c["comando"] for c in self.chiamate], self.diagnostica)
        self.verifica_icona("prova")
        self.assertEqual(icona.stat().st_ino, inode, self.diagnostica)
        self.assertFalse(segno.exists(), self.diagnostica)

        self.avvia(stdout=messaggi_assegnazione("prova"))
        self.verifica_registrazioni(("prova", 1000))
        self.verifica_assegnazioni(("prova", 1000))
        self.assertEqual(icona.stat().st_ino, inode, self.diagnostica)

    def test_segno_di_un_altro_uid_rinnova_la_registrazione(self):
        self.scrivi_passwd(("altro", 1002))
        self.avvia(stdout=messaggi_assegnazione("altro"))
        self.verifica_registrazioni(("altro", 1002))
        self.verifica_assegnazioni(("altro", 1002))
        (self.segni / "altro").write_bytes(b"9999\n")

        self.avvia(stdout=messaggi_assegnazione("altro"))
        self.verifica_registrazioni(("altro", 1002))
        self.verifica_assegnazioni(("altro", 1002))

    def test_segno_vuoto_valido(self):
        self.scrivi_passwd(("prova", 1000))
        self.avvia(stdout=messaggi_assegnazione("prova"))
        self.verifica_registrazioni(("prova", 1000))
        self.verifica_assegnazioni(("prova", 1000))
        (self.icone / "prova").unlink()
        segno = self.segni / "prova"
        segno.write_bytes(b"")

        self.avvia()
        self.assertEqual(self.chiamate, [], self.diagnostica)
        self.assertFalse((self.icone / "prova").exists(), self.diagnostica)
        self.assertTrue(segno.is_file(), self.diagnostica)
        self.assertEqual(segno.read_bytes(), b"", self.diagnostica)

    def test_icon_registrata_in_accountsservice(self):
        assegnati = (("decimo", 1010), ("undicesimo", 1011), ("due-icon", 1014), ("senza-icon", 1016))
        self.scrivi_passwd(("nono", 1009), *assegnati)
        anello = self.logo.with_name("Tumas Anello.png")
        anello.write_bytes(b"Un altro avatar")
        face = self.case / "decimo" / ".face"
        face.write_bytes(b"Avatar predefinito della home")
        inesistente = self.cartella / "avatars" / "Mancante.png"
        configurazioni = {
            "nono": f"Icon={anello}\n",
            "decimo": f"Icon={face}\n",
            "undicesimo": f"Icon={inesistente}\n",
            "due-icon": f"Icon={anello}\nIcon={inesistente}\n",
            "senza-icon": "Language=it_IT\n",
        }
        for nome, impostazioni in configurazioni.items():
            (self.utenti / nome).write_text("[User]\n" + impostazioni, encoding="utf-8")

        self.avvia(stdout=messaggi_assegnazione(*(nome for nome, _ in assegnati)))
        self.verifica_segno("nono", 1009)
        self.assertFalse((self.icone / "nono").exists(), self.diagnostica)
        self.verifica_registrazioni(*assegnati)
        self.verifica_assegnazioni(*assegnati)

    def test_rilegge_il_passwd_sostituito(self):
        self.scrivi_passwd(("dodicesimo", 1012))
        inode = self.passwd.stat().st_ino
        self.avvia(
            AGGIUNGI_UTENTE="tredicesimo:1013",
            stdout=[
                "Immagine Tumas assegnata all'utente dodicesimo",
                "/etc/passwd è cambiato durante il giro 1: lo rileggo",
                "Immagine Tumas assegnata all'utente tredicesimo",
            ],
        )
        self.assertNotEqual(self.passwd.stat().st_ino, inode, self.diagnostica)
        self.verifica_registrazioni(("dodicesimo", 1012), ("tredicesimo", 1013))
        self.verifica_assegnazioni(("dodicesimo", 1012), ("tredicesimo", 1013))

    def test_passwd_instabile_al_massimo_tre_giri(self):
        self.scrivi_passwd(("quattordicesimo", 1020))
        self.avvia(
            TOCCA_PASSWD="1", NEGA_UTENTE="quattordicesimo",
            stdout=[
                "/etc/passwd è cambiato durante il giro 1: lo rileggo",
                "/etc/passwd è cambiato durante il giro 2: lo rileggo",
                "/etc/passwd cambia ancora: lo rileggerà il prossimo avvio dello script",
            ],
            stderr=["AccountsService non trova l'utente quattordicesimo: riproverò"] * 3,
        )
        self.verifica_bus(*([self.find_user_by_name("quattordicesimo")] * 3))
        self.verifica_assenze("quattordicesimo")

    def test_passwd_cambia_una_volta_dopo_una_registrazione(self):
        self.scrivi_passwd(("quattordicesimo", 1020))
        self.avvia(
            TOCCA_PASSWD="1",
            stdout=[
                "Immagine Tumas assegnata all'utente quattordicesimo",
                "/etc/passwd è cambiato durante il giro 1: lo rileggo",
            ],
        )
        self.verifica_registrazioni(("quattordicesimo", 1020))
        self.verifica_assegnazioni(("quattordicesimo", 1020))

    def test_uid_con_zeri_iniziali_in_base_dieci(self):
        self.scrivi_passwd(("zeri", "01015"), ("dieci-cifre", "0000001050"))
        self.avvia(stdout=messaggi_assegnazione("zeri", "dieci-cifre"))
        self.verifica_registrazioni(("zeri", 1015), ("dieci-cifre", 1050))
        self.verifica_assegnazioni(("zeri", 1015), ("dieci-cifre", 1050))

    def test_ultima_riga_passwd_senza_a_capo(self):
        self.scrivi_passwd(("prova", 1000), ("ultimo", 1017), a_capo=False)
        self.avvia(stdout=messaggi_assegnazione("prova", "ultimo"))
        self.verifica_registrazioni(("prova", 1000), ("ultimo", 1017))
        self.verifica_assegnazioni(("prova", 1000), ("ultimo", 1017))

    def test_logo_mancante_anche_senza_cartella_icone(self):
        self.logo.unlink()
        for icone_presenti in (True, False):
            with self.subTest(icone_presenti=icone_presenti):
                if not icone_presenti:
                    self.icone.rmdir()
                self.avvia(stdout=[f"Manca {self.logo}: nessuna immagine da assegnare"])
                self.assertEqual(self.chiamate, [], self.diagnostica)
                self.assertFalse(self.segni.exists(), self.diagnostica)

    def test_nomi_utente_ammessi(self):
        scartati = (("a/b", 1021), ("-meno", 1022), (".nascosto", 1023))
        ammessi = (("macchina$", 1024), ("mario.rossi", 1025), ("_utente_2", 1026), ("Nove9", 1027))
        self.scrivi_passwd(*scartati, *ammessi)
        self.avvia(
            stdout=messaggi_assegnazione(*(nome for nome, _ in ammessi)),
            stderr=[f"Nome utente con caratteri non previsti, saltato (UID {uid})" for _, uid in scartati],
        )
        self.verifica_registrazioni(*ammessi)
        self.verifica_assegnazioni(*ammessi)
        self.verifica_assenze(*(nome for nome, _ in scartati))

    def test_uid_non_validi_scartati_in_silenzio(self):
        scartati = (
            ("undici-cifre", "12345678901"), ("undici-con-zeri", "00000001000"),
            ("lettere", "abc"), ("vuoto", ""),
        )
        self.scrivi_passwd(*scartati, ("prova", 1000))
        self.avvia(stdout=messaggi_assegnazione("prova"))
        self.verifica_registrazioni(("prova", 1000))
        self.assertEqual(
            [c["comando"] for c in self.chiamate], ["busctl", "selinuxenabled", "busctl"],
            self.diagnostica,
        )
        self.verifica_assegnazioni(("prova", 1000))
        self.verifica_assenze(*(nome for nome, _ in scartati))

    def test_shell_non_interattive_scartate_in_silenzio(self):
        scartati = (
            ("senza-shell", 1021, ""),
            ("nologin-sbin", 1022, "/sbin/nologin"),
            ("nologin-usr", 1023, "/usr/sbin/nologin"),
            ("false", 1024, "/bin/false"),
        )
        self.scrivi_passwd(*scartati, ("zsh", 1025, "/bin/zsh"))
        self.avvia(stdout=messaggi_assegnazione("zsh"))
        self.verifica_assenze(*(nome for nome, _, _ in scartati))
        self.verifica_registrazioni(("zsh", 1025))
        self.verifica_assegnazioni(("zsh", 1025))

    def verifica_limiti_uid(self, ammessi, scartati):
        self.scrivi_passwd(*scartati, *ammessi)
        self.avvia(stdout=messaggi_assegnazione(*(nome for nome, _ in ammessi)))
        self.verifica_registrazioni(*ammessi)
        self.verifica_assegnazioni(*ammessi)
        self.verifica_assenze(*(nome for nome, _ in scartati))

    def test_login_defs_limiti_inclusivi(self):
        self.login_defs.write_text("UID_MIN 2000\nUID_MAX 3000\n", encoding="utf-8")
        self.verifica_limiti_uid(
            (("minimo", 2000), ("massimo", 3000)), (("sotto", 1999), ("sopra", 3001))
        )

    def test_login_defs_zeri_iniziali_in_base_dieci(self):
        self.login_defs.write_text("UID_MIN 01000\nUID_MAX 060000\n", encoding="utf-8")
        self.verifica_limiti_uid((("minimo", 1000), ("interno", 30000)), (("sotto", 600),))

    def test_login_defs_commenti_ignorati(self):
        self.login_defs.write_text("#UID_MIN 5000\n# UID_MAX 1500\n", encoding="utf-8")
        self.verifica_limiti_uid(
            (("minimo", 1000), ("massimo", 60000)), (("sotto", 999), ("sopra", 60001))
        )

    def test_login_defs_ultima_riga_valida(self):
        self.login_defs.write_text("UID_MIN 500\nUID_MIN 1500\n", encoding="utf-8")
        self.verifica_limiti_uid((("minimo", 1500),), (("sotto", 1000),))

    def test_login_defs_assente(self):
        self.login_defs.unlink()
        self.verifica_limiti_uid(
            (("minimo", 1000), ("massimo", 60000)), (("sotto", 999), ("sopra", 60001))
        )

    def test_selinux_restorecon_dopo_la_copia_e_prima_della_registrazione(self):
        self.scrivi_passwd(("prova", 1000))
        self.avvia(SELINUX_ATTIVO="1", stdout=messaggi_assegnazione("prova"))
        self.verifica_registrazioni(("prova", 1000))
        self.assertEqual(
            [c["comando"] for c in self.chiamate],
            ["busctl", "selinuxenabled", "restorecon", "busctl"],
            self.diagnostica,
        )
        restorecon = self.chiamate[2]
        self.assertEqual(restorecon["argomenti"], ["--", str(self.icone / "prova")], self.diagnostica)
        self.assertTrue(restorecon["file_uguale_al_logo"], self.diagnostica)
        self.verifica_assegnazioni(("prova", 1000))

    def test_selinux_errore_restorecon_non_impedisce_la_registrazione(self):
        self.scrivi_passwd(("prova", 1000))
        self.avvia(
            SELINUX_ATTIVO="1", ESITO_RESTORECON="1",
            stdout=messaggi_assegnazione("prova"),
            stderr=[f"restorecon non riuscito su {self.icone / 'prova'}"],
        )
        self.assertIn("restorecon", [c["comando"] for c in self.chiamate], self.diagnostica)
        self.verifica_registrazioni(("prova", 1000))
        self.verifica_assegnazioni(("prova", 1000))

    def test_busctl_che_consuma_stdin_non_consuma_passwd(self):
        account = (("prova", 1000), ("altro", 1002), ("terzo", 1003))
        self.scrivi_passwd(*account)
        self.avvia(CONSUMA_STDIN="1", stdout=messaggi_assegnazione(*(nome for nome, _ in account)))
        self.verifica_registrazioni(*account)
        self.verifica_assegnazioni(*account)

    def test_mv_fallita_elimina_il_temporaneo_senza_registrare(self):
        self.scrivi_passwd(("prova", 1000))
        self.scrivi_comando_finto("mv")
        self.avvia(codice_atteso=None)
        self.verifica_bus(self.find_user_by_name("prova"))
        self.assertEqual([c["comando"] for c in self.chiamate], ["busctl", "mv"], self.diagnostica)
        argomenti = self.chiamate[-1]["argomenti"]
        self.assertEqual(len(argomenti), 4, self.diagnostica)
        self.assertEqual(argomenti[:2], ["-fT", "--"], self.diagnostica)
        self.assertEqual(argomenti[3], str(self.icone / "prova"), self.diagnostica)
        sorgente = Path(argomenti[2])
        self.assertEqual(sorgente.parent, self.icone, self.diagnostica)
        self.assertRegex(sorgente.name, r"^\.tumas-avatar\.[A-Za-z0-9]{6}\Z", self.diagnostica)
        self.verifica_assenze("prova")


if __name__ == "__main__":
    unittest.main()
