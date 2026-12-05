#!/usr/bin/env python3
"""Verifica la suite di tumas-avatar su copie temporanee del repository."""

import argparse
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import tempfile


SCRIPT = Path("system_files/usr/libexec/tumas-avatar")
REDIREZIONI_BUSCTL = (
    ('FindUserByName s "$nome" < /dev/null', 'FindUserByName s "$nome"'),
    ('SetIconFile s "$icone/$nome" < /dev/null', 'SetIconFile s "$icone/$nome"'),
)
LETTURA_STDIN = (
    ("read -r -u 3", "read -r"),
    ("done 3< /etc/passwd", "done < /etc/passwd"),
)
MUTAZIONI = (
    ("UID passwd senza base dieci", (("uid=$((10#$uid))", "uid=$(($uid))"),)),
    ("ultima riga senza a capo ignorata", ((" || [[ -n $nome ]]; do", "; do"),)),
    ("massimo due giri", (("(( giro == 3 ))", "(( giro == 2 ))"),)),
    ("icona appena creata conservata al rifiuto", (('rm -f -- "$icone/$nome"', ":"),)),
    ("icona preesistente cancellata al rifiuto", (("if (( creato )); then", "if true; then"),)),
    ("eccezione per .face.icon anziché .face", (('"$casa/.face"', '"$casa/.face.icon"'),)),
    ("lettura del passwd da stdin senza redirezioni di busctl", LETTURA_STDIN + REDIREZIONI_BUSCTL),
    ("cp al posto di install -m 0644", (("install -m 0644 --", "cp --"),)),
    (
        "avviso restorecon rimosso",
        ((' || echo "restorecon non riuscito su $icone/$nome" >&2', ""),),
    ),
    (
        "segno vuoto considerato non valido",
        (('[[ -z $contenuto || $contenuto == "$2" ]]', '[[ $contenuto == "$2" ]]'),),
    ),
    ("confronto dell'icona invertito", (("if ! cmp -s --", "if cmp -s --"),)),
    ("limite UID inferiore escluso", (("uid >= uid_min", "uid > uid_min"),)),
    ("limite UID superiore escluso", (("uid <= uid_max", "uid < uid_max"),)),
    ("shell false ammessa", ((" | */false", ""),)),
    (
        "nomi con punto o trattino iniziale ammessi",
        (("^[A-Za-z0-9_][A-Za-z0-9_.-]*", "^[A-Za-z0-9_.-][A-Za-z0-9_.-]*"),),
    ),
    ("creazione di segni rimossa", (('mkdir -p "$segni"', ":"),)),
    (
        "prima riga valida di login.defs",
        (("/etc/login.defs 2>/dev/null | tail -n 1)", "/etc/login.defs 2>/dev/null | head -n 1)"),),
    ),
    (
        "UID_MIN senza base dieci",
        (("$((10#$(valore_login_defs UID_MIN 1000)))", "$(($(valore_login_defs UID_MIN 1000)))"),),
    ),
    ("Icon= accettata anche se il file non esiste", ((" && -f $icona", ""),)),
    (
        "uscita alla prima FindUserByName fallita",
        (
            (
                'echo "AccountsService non trova l\'utente $nome: riproverò" >&2\n        return 0',
                'echo "AccountsService non trova l\'utente $nome: riproverò" >&2\n        exit 0',
            ),
        ),
    ),
    ("trap EXIT rimossa", (("trap pulisci EXIT", ":"),)),
    (
        "(a) return 0 tolto dopo FindUserByName fallita",
        (('echo "AccountsService non trova l\'utente $nome: riproverò" >&2\n        return 0',
          'echo "AccountsService non trova l\'utente $nome: riproverò" >&2'),),
    ),
    (
        "(b) 2>/dev/null tolto dal sed di valore_login_defs",
        (("/etc/login.defs 2>/dev/null | tail -n 1)", "/etc/login.defs | tail -n 1)"),),
    ),
    ("(c) cmp -s diventa cmp", (("if ! cmp -s --", "if ! cmp --"),)),
    (
        "(d) UID senza limite di 10 cifre",
        (("^[0-9]{1,10}$ ]] || continue", "^[0-9]+$ ]] || continue"),),
    ),
    (
        "(e) UID non valido: break al posto di continue",
        (("^[0-9]{1,10}$ ]] || continue", "^[0-9]{1,10}$ ]] || break"),),
    ),
    (
        "(f) SetIconFile sull'oggetto sbagliato",
        (('call org.freedesktop.Accounts "$percorso"', "call org.freedesktop.Accounts /org/freedesktop/Accounts"),),
    ),
    (
        "temporaneo in TMPDIR",
        (('temporaneo=$(mktemp "$icone/.tumas-avatar.XXXXXX")', "temporaneo=$(mktemp)"),),
    ),
    (
        "punto vietato nei nomi utente",
        (("[A-Za-z0-9_][A-Za-z0-9_.-]*", "[A-Za-z0-9_][A-Za-z0-9_-]*"),),
    ),
    ("mv senza -T", (("mv -fT --", "mv -f --"),)),
    ("successo se manca la cartella delle icone", (("    exit 1\n", "    exit 0\n"),)),
)
EQUIVALENTI = (
    ("E1", "descrittore 3 senza redirezioni di busctl", REDIREZIONI_BUSCTL),
    ("E2", "lettura da stdin con le redirezioni di busctl", LETTURA_STDIN),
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


def esegui_suite(repository, sostituzioni):
    verifica_albero_test(repository, repository / "tests")
    percorso = repository
    for componente in SCRIPT.parts:
        percorso = percorso / componente
        verifica_sorgente(repository, percorso)
    with tempfile.TemporaryDirectory() as temporanea:
        radice = Path(temporanea).resolve()
        copia = (radice / "repository").resolve()
        shutil.copytree(
            repository / "tests",
            copia / "tests",
            symlinks=True,
            ignore=shutil.ignore_patterns("__pycache__"),
        )
        script = copia / SCRIPT
        script.parent.mkdir(parents=True)
        shutil.copy2(repository / SCRIPT, script, follow_symlinks=False)
        if not script.resolve().is_relative_to(copia):
            raise ValueError(f"{SCRIPT} punta fuori dalla copia")
        if sostituzioni:
            codice = script.read_bytes().decode("utf-8")
            for prima, dopo in sostituzioni:
                occorrenze = codice.count(prima)
                if occorrenze != 1:
                    raise ValueError(f"{prima!r} compare {occorrenze} volte, attesa una sola")
                codice = codice.replace(prima, dopo, 1)
            script.write_text(codice, encoding="utf-8")
        tmp = radice / "tmp"
        tmp.mkdir()
        with subprocess.Popen(
            [sys.executable, "-I", "-B", "-m", "unittest", "discover", "-s", "tests",
             "-p", "test_tumas_avatar.py"],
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


def numero_test(esito):
    conteggio = re.search(r"^Ran ([1-9][0-9]*) tests? in ", esito.stderr, re.MULTILINE)
    return int(conteggio[1]) if conteggio else 0


def prova(repository, etichetta, sostituzioni=(), test_attesi=None):
    try:
        esito = esegui_suite(repository, sostituzioni)
    except (OSError, ValueError, subprocess.TimeoutExpired) as errore:
        print(f"[ERRORE] {etichetta} — {errore}", flush=True)
        return None
    eseguiti = numero_test(esito)
    if not eseguiti:
        print(f"[ERRORE] {etichetta} — unittest non ha completato alcun test", flush=True)
        mostra_output(esito)
        return None
    if test_attesi is not None and eseguiti != test_attesi:
        print(f"[ERRORE] {etichetta} — eseguiti {eseguiti} test, attesi {test_attesi}", flush=True)
        mostra_output(esito)
        return None
    if "[COSTRUZIONE]" in esito.stdout or "[COSTRUZIONE]" in esito.stderr:
        print(f"[ERRORE] {etichetta} — costruzione dei test fallita", flush=True)
        mostra_output(esito)
        return None
    if "command not found" in esito.stdout or "command not found" in esito.stderr:
        print(f"[ERRORE] {etichetta} — command not found", flush=True)
        mostra_output(esito)
        return None
    return esito


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", type=Path)
    repository = parser.parse_args().repository.resolve()

    controllo = prova(repository, "Controllo senza mutazioni")
    if controllo is None:
        return 1
    if controllo.returncode != 0:
        print("[ERRORE] Controllo senza mutazioni", flush=True)
        mostra_output(controllo)
        return 1
    test_attesi = numero_test(controllo)
    if test_attesi < 29:
        print(f"[ERRORE] Controllo senza mutazioni — eseguiti {test_attesi} test, attesi almeno 29", flush=True)
        return 1
    print(f"[passa] Controllo senza mutazioni — {test_attesi} test", flush=True)

    rilevate = 0
    for numero, (descrizione, sostituzioni) in enumerate(MUTAZIONI, start=1):
        etichetta = f"{numero:02d} {descrizione}"
        esito = prova(repository, etichetta, sostituzioni, test_attesi)
        if esito is None:
            continue
        if esito.returncode == 0:
            print(f"[NON rilevata] {etichetta}", flush=True)
            continue
        falliti = re.findall(
            r"^(?:FAIL|ERROR): (test_\w+) \(test_tumas_avatar\.",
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
    for sigla, descrizione, sostituzioni in EQUIVALENTI:
        etichetta = f"{sigla} {descrizione}"
        esito = prova(repository, etichetta, sostituzioni, test_attesi)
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
    if len(MUTAZIONI) < 31:
        print("[ERRORE] Attese almeno 31 mutazioni", flush=True)
        return 1
    if len(EQUIVALENTI) < 2:
        print("[ERRORE] Attese almeno 2 mutazioni equivalenti", flush=True)
        return 1
    return 0 if (rilevate, equivalenti_passate) == (len(MUTAZIONI), len(EQUIVALENTI)) else 1


if __name__ == "__main__":
    sys.exit(main())
