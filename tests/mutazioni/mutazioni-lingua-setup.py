#!/usr/bin/env python3
"""Verifica i test di lingua e Plasma Setup su copie temporanee del repository."""

import argparse
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import tempfile


LINGUA = Path("system_files/usr/libexec/tumas-lingua-accesso")
SETUP = Path("system_files/etc/xdg/plasma-workspace/env/tumas-plasma-setup.sh")
TEST_PLASMA = Path("tests/test_tumas_plasma_setup.py")

ASSEGNAZIONE_DATI = (
    'XDG_DATA_DIRS="/usr/share/tumas/plasma-setup:'
    '${XDG_DATA_DIRS:-/usr/local/share:/usr/share}"'
)
MUTAZIONI = (
    (LINGUA, "ML1", "prima LANG invece dell'ultima", "| tail -n 1 |", "| head -n 1 |"),
    (LINGUA, "ML2", "indentazione non ammessa", "s/^[[:space:]]*LANG=//p", "s/^LANG=//p"),
    (LINGUA, "ML3", "solo virgolette doppie rimosse", r'''tr -d "\"'"''', """tr -d '"'"""),
    (LINGUA, "ML4", "virgolette conservate", r'''| tail -n 1 | tr -d "\"'")''', "| tail -n 1)"),
    (LINGUA, "ML5", "chiocciola rifiutata", "^[A-Za-z0-9_.@-]+$", "^[A-Za-z0-9_.-]+$"),
    (
        LINGUA, "ML6", "controllo limitato a una sottostringa",
        "=~ ^[A-Za-z0-9_.@-]+$ ]]", "=~ [A-Za-z0-9_.@-]+ ]]",
    ),
    (LINGUA, "ML7", "rifiuto con uscita 1", "exit 0", "exit 1"),
    (LINGUA, "ML8", "prosegue dopo un rifiuto", "exit 0", ":"),
    (LINGUA, "ML9", "pipefail rimosso", "set -euo pipefail", "set -eu"),
    (LINGUA, "ML10", "gruppo General", "--group Formats", "--group General"),
    (LINGUA, "ML11", "scrittura in plasmarc", '"$cartella/plasma-localerc"', '"$cartella/plasmarc"'),
    (LINGUA, "ML12", "creazione della cartella rimossa", 'mkdir -p "$cartella"', ":"),
    (
        LINGUA, "ML13", "accetta anche LANGUAGE",
        "s/^[[:space:]]*LANG=//p", "s/^[[:space:]]*LANG[A-Z]*=//p",
    ),
    (
        LINGUA, "ML14", "esegue locale.conf",
        r'''lingua=$(sed -n 's/^[[:space:]]*LANG=//p' /etc/locale.conf | tail -n 1 | tr -d "\"'")''',
        '''lingua=$(. /etc/locale.conf; printf '%s' "$LANG")''',
    ),
    (LINGUA, "ML15", "percorso del file senza virgolette", '"$cartella/plasma-localerc"', "$cartella/plasma-localerc"),
    (LINGUA, "ML16", "percorso di mkdir senza virgolette", 'mkdir -p "$cartella"', "mkdir -p $cartella"),
    (
        LINGUA, "ML17", "accetta LANG in mezzo alla riga",
        "s/^[[:space:]]*LANG=//p", "s/[[:space:]]*LANG=//p",
    ),
    (LINGUA, "ML18", "mkdir senza -p", 'mkdir -p "$cartella"', 'mkdir "$cartella"'),
    (SETUP, "MS1", "confronto utente invertito", '" = plasma-setup ]', '" != plasma-setup ]'),
    (
        SETUP, "MS2", "nessun valore predefinito per la variabile vuota",
        "${XDG_DATA_DIRS:-/usr/local/share:/usr/share}",
        "${XDG_DATA_DIRS-/usr/local/share:/usr/share}",
    ),
    (SETUP, "MS3", "esportazione della variabile rimossa", "export XDG_DATA_DIRS", ":"),
    (
        SETUP, "MS4", "percorso di Plasma Setup aggiunto in coda", ASSEGNAZIONE_DATI,
        'XDG_DATA_DIRS="${XDG_DATA_DIRS:-/usr/local/share:/usr/share}:/usr/share/tumas/plasma-setup"',
    ),
    (SETUP, "MS5", "stderr di id visibile", "$(id -un 2>/dev/null)", "$(id -un)"),
    (SETUP, "MS6", "predefinito senza /usr/local/share", ":-/usr/local/share:/usr/share}", ":-/usr/share}"),
    (SETUP, "MS7", "id senza -n", "id -un 2>/dev/null", "id -u 2>/dev/null"),
    (
        LINGUA, "ML19", "stderr di mkdir soppresso",
        'mkdir -p "$cartella"', 'mkdir -p "$cartella" 2>/dev/null',
    ),
    (
        LINGUA, "ML20", "stderr di sed soppresso",
        "/etc/locale.conf | tail", "/etc/locale.conf 2>/dev/null | tail",
    ),
    (
        TEST_PLASMA, "MS8", "guardia di Plasma Setup sostituita con pass",
        """    def verifica_copia(self):
        for riga in leggi_script(self.copia).split("\\n"):
            if not riga.lstrip(" \\t").startswith("#"):
                residuo = re.sub(PERCORSI_AMMESSI, " ", riga)
                if re.search(PERCORSI_VIETATI, residuo) or re.search(COSTRUTTI_VIETATI, residuo):
                    self.fail(f"{COSTRUZIONE} Percorso esterno nella copia: {riga}")
""",
        "    def verifica_copia(self):\n        pass\n",
    ),
)
EQUIVALENTI = (
    (LINGUA, "EL1", "valore LANG senza virgolette", '--key LANG "$lingua"', "--key LANG $lingua"),
    (LINGUA, "EL2", "ultima riga con sed", "| tail -n 1 |", "| sed -n '$p' |"),
    (
        SETUP, "ES1", "assegnazione ed export insieme",
        f"    {ASSEGNAZIONE_DATI}\n    export XDG_DATA_DIRS", f"    export {ASSEGNAZIONE_DATI}",
    ),
    (
        SETUP, "ES2", "operandi del confronto scambiati",
        '[ "$(id -un 2>/dev/null)" = plasma-setup ]',
        '[ plasma-setup = "$(id -un 2>/dev/null)" ]',
    ),
)


def verifica_sorgente(repository, percorso):
    if percorso.is_symlink() or not percorso.resolve(strict=True).is_relative_to(repository):
        raise ValueError(f"Sorgente collegata o esterna al repository: {percorso}")


def verifica_albero_test(repository, cartella):
    verifica_sorgente(repository, cartella)
    for percorso in cartella.iterdir():
        if not percorso.is_symlink() and percorso.is_dir():
            verifica_albero_test(repository, percorso)
        else:
            verifica_sorgente(repository, percorso)
            if not percorso.is_file():
                raise ValueError(f"Sorgente dei test non regolare: {percorso}")


def termina_sessione(pid):
    # Bash usa un gruppo distinto per il timeout del singolo test. Il PID del
    # caposessione resta riservato fino alla wait del processo unittest.
    try:
        os.killpg(pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass
    gruppi = set()
    try:
        for voce in Path("/proc").iterdir():
            if voce.name.isdecimal():
                try:
                    # Dopo il nome del processo seguono stato, ppid, pgrp e sessione.
                    campi = (voce / "stat").read_bytes().rsplit(b") ", 1)[1].split()
                    gruppo, sessione = int(campi[2]), int(campi[3])
                except (FileNotFoundError, ProcessLookupError, PermissionError, IndexError, ValueError):
                    continue
                if sessione == pid:
                    gruppi.add(gruppo)
    except OSError:
        pass
    for gruppo in gruppi:
        try:
            os.killpg(gruppo, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass


def esegui_suite(repository, modifica=None):
    verifica_albero_test(repository, repository / "tests")
    for script in (LINGUA, SETUP):
        sorgente = repository
        for componente in script.parts:
            sorgente = sorgente / componente
            verifica_sorgente(repository, sorgente)
    with tempfile.TemporaryDirectory() as temporanea:
        copia = (Path(temporanea) / "repository").resolve()
        tmp = copia.parent / "tmp"
        tmp.mkdir()
        shutil.copytree(
            repository / "tests", copia / "tests", symlinks=True, ignore=shutil.ignore_patterns("__pycache__"),
        )
        for percorso in (LINGUA, SETUP):
            destinazione = copia / percorso
            destinazione.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(repository / percorso, destinazione, follow_symlinks=False)
            if not destinazione.resolve().is_relative_to(copia):
                raise ValueError(f"{percorso} punta fuori dalla copia")
        if modifica is not None:
            percorso, prima, dopo = modifica
            script = copia / percorso
            if not script.resolve().is_relative_to(copia):
                raise ValueError(f"{percorso} punta fuori dalla copia")
            codice = script.read_bytes()
            originale = prima.encode("utf-8")
            occorrenze = codice.count(originale)
            if occorrenze != 1:
                raise ValueError(f"{percorso}: {prima!r} compare {occorrenze} volte, attesa una sola")
            script.write_bytes(codice.replace(originale, dopo.encode("utf-8"), 1))

        with subprocess.Popen(
            [sys.executable, "-I", "-B", "-m", "unittest", "discover", "-s", "tests",
             "-p", "test_tumas_[lp]*.py"],
            cwd=copia,
            env={
                "PATH": os.environ.get("PATH", os.defpath),
                "TUMAS_SESSIONE_MUTAZIONE": "1",
                "TMPDIR": str(tmp),
                "PYTHONDONTWRITEBYTECODE": "1",
                "LC_ALL": "C.UTF-8",
            },
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            start_new_session=True,
        ) as processo:
            try:
                uscita, errori = processo.communicate(timeout=180)
            except subprocess.TimeoutExpired:
                termina_sessione(processo.pid)
                raise
            return subprocess.CompletedProcess(processo.args, processo.returncode, uscita, errori)


def mostra_output(esito):
    for flusso in (esito.stdout, esito.stderr):
        if flusso:
            print(flusso.rstrip(), flush=True)


def prova(repository, etichetta, modifica=None, *, test_attesi=None):
    try:
        esito = esegui_suite(repository, modifica)
    except (OSError, ValueError, subprocess.TimeoutExpired) as errore:
        print(f"[ERRORE] {etichetta} — {errore}", flush=True)
        return None, 0
    if "[COSTRUZIONE]" in esito.stdout or "[COSTRUZIONE]" in esito.stderr:
        print(f"[ERRORE] {etichetta} — costruzione dei test fallita", flush=True)
        mostra_output(esito)
        return None, 0
    riepilogo = re.search(r"^Ran ([1-9][0-9]*) tests? in ", esito.stderr, re.MULTILINE)
    if not riepilogo:
        print(f"[ERRORE] {etichetta} — unittest non ha completato alcun test", flush=True)
        mostra_output(esito)
        return None, 0
    eseguiti = int(riepilogo[1])
    if test_attesi is not None and eseguiti != test_attesi:
        print(f"[ERRORE] {etichetta} — eseguiti {eseguiti} test, attesi {test_attesi}", flush=True)
        mostra_output(esito)
        return None, eseguiti
    return esito, eseguiti


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", type=Path)
    repository = parser.parse_args().repository.resolve()

    controllo, test_attesi = prova(repository, "Controllo senza mutazioni")
    if controllo is None:
        return 1
    if controllo.returncode != 0:
        print("[ERRORE] Controllo senza mutazioni", flush=True)
        mostra_output(controllo)
        return 1
    if test_attesi < 25:
        print(f"[ERRORE] Controllo senza mutazioni — eseguiti {test_attesi} test, attesi almeno 25", flush=True)
        return 1
    print(f"[passa] Controllo senza mutazioni — {test_attesi} test", flush=True)

    rilevate = 0
    for percorso, sigla, descrizione, prima, dopo in MUTAZIONI:
        etichetta = f"{sigla} {descrizione}"
        esito, _ = prova(repository, etichetta, (percorso, prima, dopo), test_attesi=test_attesi)
        if esito is None:
            continue
        if esito.returncode == 0:
            print(f"[NON rilevata] {etichetta}", flush=True)
            continue
        falliti = re.findall(
            r"^(?:FAIL|ERROR): (test_\w+) \(test_tumas_(?:lingua_accesso|plasma_setup)\.",
            esito.stderr,
            re.MULTILINE,
        )
        if not falliti:
            print(f"[ERRORE] {etichetta} — uscita {esito.returncode} senza test falliti", flush=True)
            mostra_output(esito)
            continue
        rilevate += 1
        print(f"[rilevata] {etichetta} — {', '.join(dict.fromkeys(falliti))}", flush=True)

    equivalenti_passate = 0
    for percorso, sigla, descrizione, prima, dopo in EQUIVALENTI:
        etichetta = f"{sigla} {descrizione}"
        esito, _ = prova(repository, etichetta, (percorso, prima, dopo), test_attesi=test_attesi)
        if esito is None:
            continue
        if esito.returncode != 0:
            print(f"[falso allarme] {etichetta}", flush=True)
            mostra_output(esito)
            continue
        equivalenti_passate += 1
        print(f"[passa] {etichetta}", flush=True)

    print(f"Mutazioni rilevate: {rilevate}/{len(MUTAZIONI)}")
    print(f"Mutazioni equivalenti passate: {equivalenti_passate}/{len(EQUIVALENTI)}")
    return 0 if 28 <= rilevate == len(MUTAZIONI) and 4 <= equivalenti_passate == len(EQUIVALENTI) else 1


if __name__ == "__main__":
    sys.exit(main())
