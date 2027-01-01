"""Aggiunge i messaggi italiani alle richieste di autenticazione di polkit."""

import os, re, stat, sys, tempfile
from pathlib import Path
from xml.etree import ElementTree as ET
from xml.parsers import expat
from xml.sax.saxutils import escape

TRADUZIONI = {
    "Authentication is required to install software": "Autenticati per installare programmi",
    "Authentication is required to install software from $(path)": "Autenticati per installare programmi da $(path)",
    "Authentication is required to install software which is restricted by your parental controls policy": "Autenticati per installare programmi limitati dal controllo parentale",
    "Authentication is required to update software": "Autenticati per aggiornare i programmi",
    "Authentication is required to uninstall software": "Autenticati per disinstallare programmi",
    "Authentication is required to uninstall $(ref)": "Autenticati per disinstallare $(ref)",
    "Authentication is required to configure software repositories": "Autenticati per configurare le sorgenti dei programmi",
    "Authentication is required to configure software installation": "Autenticati per configurare l'installazione dei programmi",
    "Authentication is required to install and remove software": "Autenticati per installare e rimuovere programmi",
    "Authentication is required to override base OS software": "Autenticati per sostituire programmi del sistema di base",
    "Authentication is required to switch to a different base OS": "Autenticati per passare a un altro sistema di base",
    "Authentication is required to roll back software updates": "Autenticati per annullare gli aggiornamenti",
    "Authentication is required to change boot configuration": "Autenticati per modificare la configurazione di avvio",
    "Authentication is required to reload the rpmostree daemon state": "Autenticati per ricaricare lo stato del servizio rpm-ostree",
    "Authentication is required to cancel a transaction": "Autenticati per annullare un'operazione in corso",
    "Authentication is required to clear cache / pending data": "Autenticati per eliminare la cache e i dati in attesa",
    "Authentication is required to check available updates": "Autenticati per controllare gli aggiornamenti disponibili",
    "Authentication is required to modify repository settings": "Autenticati per modificare le impostazioni delle sorgenti",
    "Authentication is required to finalize staged deployment": "Autenticati per completare l'aggiornamento preparato",
    "System policy prevents inspecting and changing firewall": "Autenticati per vedere e modificare il firewall",
    "System policy prevents changing the firewall configuration": "Autenticati per modificare la configurazione del firewall",
    "System policy prevents using the firewall direct interface": "Autenticati per usare l'interfaccia diretta del firewall",
    "System policy prevents using the firewall policies interface": "Autenticati per usare l'interfaccia dei criteri del firewall",
    "Authentication is required to enroll thunderbolt devices": "Autenticati per registrare dispositivi Thunderbolt",
    "Authentication is required to authorize thunderbolt devices": "Autenticati per autorizzare dispositivi Thunderbolt",
    "Authentication is required to manage thunderbolt devices": "Autenticati per gestire i dispositivi Thunderbolt",
    "Authentication is required to join this machine to a realm or domain": "Autenticati per collegare questo computer a un dominio",
    "Authentication is required to remove this computer from a realm or domain.": "Autenticati per scollegare questo computer da un dominio",
    "Authentication is required to renew the credentials of this computer in a realm or domain.": "Autenticati per rinnovare le credenziali di questo computer nel dominio",
    "Authentication is required to change the policy of who can log in on this computer.": "Autenticati per modificare chi può accedere a questo computer",
    "Authentication is required to enable or disable a configured remote used for firmware updates": "Autenticati per attivare o disattivare una sorgente di aggiornamenti del firmware",
    "Manage files as administrator": "Autenticati per gestire i file come amministratore",
}
LINGUA = "{http://www.w3.org/XML/1998/namespace}lang"


def inserisci(dati, radice, traduzioni):
    if dati.startswith(b"\xff\xfe") or dati[1:2] == b"\0":
        lettura = scrittura = "utf-16-le"
    elif dati.startswith(b"\xfe\xff") or dati[:1] == b"\0":
        lettura = scrittura = "utf-16-be"
    else:
        lettura, scrittura = "latin-1", "utf-8"
    # Expat fornisce le posizioni in byte degli elementi letti da ElementTree.
    parser = expat.ParserCreate()
    nodi, pila, parti = iter(radice.iter()), [], []
    ultimo = 0

    def dichiarazione(_versione, codifica, _autonomo):
        nonlocal scrittura
        if codifica and lettura == "latin-1":
            scrittura = codifica

    def inizio(_nome, _attributi):
        pila.append((next(nodi), parser.CurrentByteIndex))

    def fine(_nome):
        nonlocal ultimo
        nodo, posizione = pila.pop()
        if nodo not in traduzioni:
            return
        indice = parser.CurrentByteIndex
        coda = dati[indice:].decode(lettura)
        chiusura = re.match(r"</message[ \t\r\n]*>(?:[ \t]*(?=[\r\n]))?", coda)
        if chiusura is None:
            raise ValueError("controllo XML fallito: chiusura del messaggio non trovata")
        indice += len(chiusura[0].encode(lettura))
        riga = re.split(r"\r\n|\r|\n", dati[:posizione].decode(lettura))[-1].lstrip("\ufeff")
        rientro = re.match(r"[ \t]*", riga)[0]
        a_capo = re.search(r"\r\n|\r|\n", coda[chiusura.end():])
        testo = escape(traduzioni[nodo])
        riga_it = (a_capo[0] if a_capo else "\n") + f'{rientro}<message xml:lang="it">{testo}</message>'
        parti.extend((dati[ultimo:indice], riga_it.encode(scrittura, errors="xmlcharrefreplace")))
        ultimo = indice

    parser.XmlDeclHandler, parser.StartElementHandler, parser.EndElementHandler = dichiarazione, inizio, fine
    parser.Parse(dati, True)
    return b"".join([*parti, dati[ultimo:]])


def verifica(prima, dopo, traduzioni):
    rimossi = 0
    for azione, modificata in zip(prima.findall("action"), dopo.findall("action")):
        for indice, nodo in enumerate(azione):
            if nodo not in traduzioni:
                continue
            if indice + 1 >= len(modificata):
                raise ValueError("controllo XML fallito: traduzione mancante")
            inglese, aggiunto = modificata[indice:indice + 2]
            # La riga inserita divide la coda del messaggio originale in due.
            separatore = re.search(r"\n[ \t]*\Z", inglese.tail or "")
            if (aggiunto.tag != "message" or aggiunto.attrib != {LINGUA: "it"}
                    or aggiunto.text != traduzioni[nodo] or len(aggiunto) or separatore is None):
                raise ValueError("controllo XML fallito: traduzione inattesa")
            inglese.tail = (inglese.tail[:separatore.start()] + (aggiunto.tail or "")) or None
            modificata.remove(aggiunto)
            rimossi += 1
    if rimossi != len(traduzioni) or ET.tostring(prima) != ET.tostring(dopo):
        raise ValueError("controllo XML fallito: le regole originali sono cambiate")


def elabora(percorso, trovate):
    try:
        destinazione = percorso.resolve(strict=True)
        with destinazione.open("rb") as file:
            dati = file.read()
            permessi = stat.S_IMODE(os.fstat(file.fileno()).st_mode)
    except FileNotFoundError:
        print(f"Avviso — file mancante {percorso}", file=sys.stderr)
        return
    radice = ET.fromstring(dati)
    traduzioni = {}
    for azione in radice.findall("action"):
        messaggi = azione.findall("message")
        gia_italiana = any(nodo.get(LINGUA) == "it" for nodo in messaggi)
        for nodo in messaggi:
            if nodo.attrib or len(nodo) or nodo.text is None:
                continue
            chiave = " ".join(nodo.text.split())
            if chiave in TRADUZIONI:
                trovate.add(chiave)
                if not gia_italiana:
                    traduzioni[nodo] = TRADUZIONI[chiave]
    if traduzioni:
        risultato = inserisci(dati, radice, traduzioni)
        verifica(radice, ET.fromstring(risultato), traduzioni)
        file = tempfile.NamedTemporaryFile(dir=destinazione.parent, prefix=f".{destinazione.name}.", delete=False)
        temporaneo = Path(file.name)
        try:
            with file:
                file.write(risultato)
            temporaneo.chmod(permessi)
            os.replace(temporaneo, destinazione)
        finally:
            temporaneo.unlink(missing_ok=True)
    unita = "messaggio aggiunto" if len(traduzioni) == 1 else "messaggi aggiunti"
    print(f"{percorso} — {len(traduzioni)} {unita}")


def main(argomenti):
    if not argomenti:
        print("Uso: python3 -I tumas-polkit-italiano.py FILE.policy [FILE.policy ...]", file=sys.stderr)
        return 2
    trovate = set()
    for nome in argomenti:
        try:
            elabora(Path(nome), trovate)
        except (OSError, RuntimeError, ValueError, LookupError, ET.ParseError, expat.ExpatError) as errore:
            print(f"Errore in {nome} ({errore})", file=sys.stderr)
            return 1
    for frase in sorted(TRADUZIONI.keys() - trovate):
        print(f"Avviso — messaggio non trovato: {frase}", file=sys.stderr)
    return 0

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
