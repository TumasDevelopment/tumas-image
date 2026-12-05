import os
import signal
import subprocess
from threading import Thread
import unicodedata


COSTRUZIONE = "[COSTRUZIONE]"
PERCORSI_VIETATI = (
    r"/(?:etc|var|usr|run|home|root|bin|sbin|lib|lib64|lib32|libx32|boot|efi|sys|proc|dev|"
    r"tmp|opt|srv|mnt|media|sysroot|ostree|afs|nix|snap)(?![\w.-])"
)
COSTRUTTI_VIETATI = r"~|\bHOME\b|\bcommand[ \t]+-p\b|\bPATH\+?=|\.\.|\b(?:cd|pushd|popd)\b|(?<!<)<<(?!<)"


def leggi_script(percorso):
    try:
        testo = percorso.read_bytes().decode("utf-8")
    except (OSError, UnicodeDecodeError) as errore:
        raise AssertionError(f"{COSTRUZIONE} Impossibile leggere {percorso}: {errore}") from errore
    for carattere in testo:
        if carattere in " \t\n":
            continue
        if carattere.isspace() or unicodedata.category(carattere) in {"Cc", "Cf"}:
            raise AssertionError(f"{COSTRUZIONE} Carattere non standard U+{ord(carattere):04X} in {percorso}")
    return testo


def comunica(processo):
    try:
        return processo.communicate(timeout=60)
    except subprocess.TimeoutExpired as primo:
        try:
            os.killpg(processo.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
        try:
            stdout, stderr = processo.communicate(timeout=5)
        except subprocess.TimeoutExpired as secondo:
            try:
                processo.wait(timeout=5)
            except subprocess.TimeoutExpired:
                # Raccoglie il processo quando termina senza bloccare il test.
                Thread(target=processo.wait, daemon=True).start()
            stdout = (secondo.stdout or primo.stdout or b"").decode("utf-8", errors="replace")
            stderr = (secondo.stderr or primo.stderr or b"").decode("utf-8", errors="replace")
        raise AssertionError(f"Tempo scaduto dopo 60 s\nstdout:\n{stdout}\nstderr:\n{stderr}") from primo


def avvia_processo(argomenti, cartella, ambiente):
    nella_sessione_del_runner = os.environ.get("TUMAS_SESSIONE_MUTAZIONE") == "1"
    processo = subprocess.Popen(
        argomenti,
        cwd=cartella,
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
        stdout, stderr = comunica(processo)
        return subprocess.CompletedProcess(processo.args, processo.returncode, stdout, stderr)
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
