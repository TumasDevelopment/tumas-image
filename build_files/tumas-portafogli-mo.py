"""Corregge il nome del portafogli nei cataloghi italiani di Plasma."""

from itertools import chain, pairwise
import os
from pathlib import Path
import re
import stat
import struct
import sys
import tempfile


MAGICO = 0x950412DE
DIM_INTESTAZIONE = 28
DIM_DESCRITTORE = 8

SOSTITUZIONI = (
    ("il sistema di gestione portafogli di KDE", "il sistema di gestione dei portafogli"),
    ("Il sistema di portafogli di KDE", "Il sistema dei portafogli"),
    ("il sistema di portafogli di KDE", "il sistema dei portafogli"),
    ("Portafogli di KDE", "Portafogli"),
    ("portafogli di KDE", "portafogli"),
    ("di KWallet Manager", "del Gestore dei portafogli"),
    ("KWallet Manager", "Gestore dei portafogli"),
    ("KWalletManager", "il Gestore dei portafogli"),
    ("Che cos'è KWallet", "Che cos'è il Portafogli"),
    ("Che cos’è KWallet", "Che cos’è il Portafogli"),
    ("&KWallet", "&Portafogli"),
    ("in KWallet", "nel Portafogli"),
    ("di KWallet", "del Portafogli"),
    ("KWallet", "Portafogli"),
)


def si_sovrappone(inizio, fine, regioni):
    return any(inizio < fine_regione and inizio_regione < fine
               for inizio_regione, fine_regione in regioni)


def leggi_stringhe(dati, ordine, numero, tabella, regioni, tipo):
    stringhe = []
    for indice in range(numero):
        lunghezza, inizio = struct.unpack_from(ordine + "2I", dati, tabella + indice * DIM_DESCRITTORE)
        fine = inizio + lunghezza
        if fine >= len(dati) or si_sovrappone(inizio, fine + 1, regioni):
            raise ValueError(f"posizione o lunghezza non valida per {tipo} {indice}")
        if dati[fine] != 0:
            raise ValueError(f"terminatore NUL mancante per {tipo} {indice}")
        stringhe.append(dati[inizio:fine])
    return stringhe


def leggi_mo(dati):
    if len(dati) < DIM_INTESTAZIONE:
        raise ValueError("intestazione .mo incompleta")
    for ordine in ("<", ">"):
        if dati[:4] == struct.pack(ordine + "I", MAGICO):
            break
    else:
        raise ValueError("numero magico .mo non valido")

    _, revisione, numero, originali, traduzioni, numero_hash, tabella_hash = struct.unpack_from(
        ordine + "7I", dati,
    )
    if revisione != 0:
        raise ValueError(f"revisione .mo non supportata ({revisione})")

    regioni = [(0, DIM_INTESTAZIONE)]
    for inizio, dimensione, nome in (
        (originali, numero * DIM_DESCRITTORE, "degli originali"),
        (traduzioni, numero * DIM_DESCRITTORE, "delle traduzioni"),
        (tabella_hash, numero_hash * 4, "hash"),
    ):
        fine = inizio + dimensione
        if fine > len(dati) or (dimensione and si_sovrappone(inizio, fine, regioni)):
            raise ValueError(f"posizione o dimensione non valida per la tabella {nome}")
        if dimensione:
            regioni.append((inizio, fine))

    msgid = leggi_stringhe(dati, ordine, numero, originali, regioni, "msgid")
    msgstr = leggi_stringhe(dati, ordine, numero, traduzioni, regioni, "msgstr")
    return ordine, msgid, msgstr


def chiave_msgid(originale):
    # Gettext cerca con la parte singolare della chiave, compreso il contesto.
    return originale.split(b"\0", 1)[0]


def chiavi_in_ordine(chiavi):
    return all(prima < dopo for prima, dopo in pairwise(chiavi))


def crea_mo(ordine, msgid, msgstr):
    numero = len(msgid)
    traduzioni = DIM_INTESTAZIONE + numero * DIM_DESCRITTORE
    inizio_testi = traduzioni + numero * DIM_DESCRITTORE
    intestazione = struct.pack(
        ordine + "7I", MAGICO, 0, numero, DIM_INTESTAZIONE, traduzioni, 0, inizio_testi,
    )
    descrittori = bytearray()
    testi = bytearray()
    for testo in chain(msgid, msgstr):
        descrittori += struct.pack(ordine + "2I", len(testo), inizio_testi + len(testi))
        testi += testo + b"\0"
    return intestazione + descrittori + testi


def leggi_codifica(msgid, msgstr):
    intestazione = next((testo for originale, testo in zip(msgid, msgstr) if not originale), b"")
    risultato = re.search(rb'(?im)^Content-Type:[^\n]*\bcharset\s*=\s*"?([\w.-]+)', intestazione)
    if risultato:
        return risultato[1].decode("ascii")
    return "utf-8"


def codifica_regole(codifica):
    regole = []
    for prima, dopo in SOSTITUZIONI:
        try:
            regole.append((prima.encode(codifica), dopo.encode(codifica)))
        except UnicodeEncodeError:
            # Alcune codifiche non rappresentano l'apostrofo tipografico.
            continue
    return regole


def correggi(traduzione, regole):
    forme = traduzione.split(b"\0")
    for indice, forma in enumerate(forme):
        for prima, dopo in regole:
            forma = forma.replace(prima, dopo)
        forme[indice] = forma
    return b"\0".join(forme)


def verifica_traduzioni(msgstr):
    for indice, traduzione in enumerate(msgstr):
        if b"KWallet" in traduzione:
            raise ValueError(f"la traduzione {indice} contiene ancora «KWallet»")


def sostituisci_file(percorso, permessi, ordine, msgid, msgstr):
    dati = crea_mo(ordine, msgid, msgstr)
    file = tempfile.NamedTemporaryFile(dir=percorso.parent, prefix=f".{percorso.name}.", delete=False)
    temporaneo = Path(file.name)
    try:
        with file:
            file.write(dati)
        # Controlla il file riletto prima di sostituire l'originale.
        ordine_riletto, originali, traduzioni = leggi_mo(temporaneo.read_bytes())
        if not chiavi_in_ordine(map(chiave_msgid, originali)):
            raise ValueError("msgid fuori ordine o duplicati nel file temporaneo")
        if ordine_riletto != ordine or originali != msgid:
            raise ValueError("il file temporaneo ha alterato l'ordine dei byte o i msgid")
        verifica_traduzioni(traduzioni)
        if traduzioni != msgstr:
            raise ValueError("le traduzioni rilette differiscono da quelle attese")
        temporaneo.chmod(permessi)
        os.replace(temporaneo, percorso)
    finally:
        temporaneo.unlink(missing_ok=True)


def elabora(percorso, solo_controllo):
    try:
        with percorso.open("rb") as file:
            dati = file.read()
            permessi = stat.S_IMODE(os.fstat(file.fileno()).st_mode)
    except FileNotFoundError:
        print(f"Avviso — file mancante {percorso}", file=sys.stderr)
        return

    ordine, msgid, msgstr = leggi_mo(dati)
    chiavi = list(map(chiave_msgid, msgid))
    if len(set(chiavi)) != len(chiavi):
        raise ValueError("msgid duplicati")
    if solo_controllo:
        verifica_traduzioni(msgstr)
        print(f"{percorso} — 0 traduzioni cambiate (solo controllo)")
        return

    codifica = leggi_codifica(msgid, msgstr)
    regole = codifica_regole(codifica)
    traduzioni = [correggi(testo, regole) if originale else testo for originale, testo in zip(msgid, msgstr)]
    cambiate = [(prima, dopo) for prima, dopo in zip(msgstr, traduzioni) if prima != dopo]
    if cambiate:
        riordinate = not chiavi_in_ordine(chiavi)
        if riordinate:
            indici = sorted(range(len(chiavi)), key=chiavi.__getitem__)
            msgid = [msgid[indice] for indice in indici]
            traduzioni = [traduzioni[indice] for indice in indici]
        sostituisci_file(percorso, permessi, ordine, msgid, traduzioni)
        if riordinate:
            print(f"Avviso — voci riordinate in {percorso}", file=sys.stderr)
    else:
        verifica_traduzioni(msgstr)

    unita = "traduzione cambiata" if len(cambiate) == 1 else "traduzioni cambiate"
    print(f"{percorso} — {len(cambiate)} {unita}")
    for prima, dopo in cambiate:
        print(f"  Prima {prima.decode(codifica, errors='backslashreplace')!r}")
        print(f"  Dopo  {dopo.decode(codifica, errors='backslashreplace')!r}")


def main(argomenti):
    solo_controllo = argomenti[:1] == ["--controlla"]
    nomi = argomenti[1:] if solo_controllo else argomenti
    if not nomi or any(nome.startswith("--") for nome in nomi):
        print("Uso: python3 -I tumas-portafogli-mo.py [--controlla] FILE.mo [FILE.mo ...]", file=sys.stderr)
        return 2

    esito = 0
    for nome in nomi:
        try:
            elabora(Path(nome), solo_controllo)
        except (OSError, ValueError, LookupError, struct.error) as errore:
            print(f"Errore in {nome} ({errore})", file=sys.stderr)
            esito = 1
    return esito


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
