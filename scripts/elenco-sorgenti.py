import argparse
from collections import Counter, defaultdict
import csv
import io
from itertools import chain
import os
from pathlib import Path
import re
import sys
import tempfile
from typing import NamedTuple


NESSUNO = "(none)"
COMANDO_RPM = r"rpm -qa --qf '%{NAME}\t%{VERSION}-%{RELEASE}\t%{ARCH}\t%{LICENSE}\t%{SOURCERPM}\t%{VENDOR}\n'"
LICENZE_GPL_MPL = re.compile(r"(?<![A-Za-z])(?:[AL]?GPL|MPL)", re.IGNORECASE | re.ASCII)


class Pacchetto(NamedTuple):
    nome: str
    versione: str
    architettura: str
    licenza: str
    srpm: str
    fornitore: str


class Argomenti(argparse.ArgumentParser):
    def error(self, messaggio):
        raise ValueError(messaggio)


def leggi_pacchetti(ingresso):
    pacchetti = set()
    ignorati = 0
    for numero, riga in enumerate(ingresso, 1):
        campi = riga.removesuffix("\n").removesuffix("\r").split("\t")
        if len(campi) != 6:
            raise ValueError(f"riga {numero}: numero di campi {len(campi)}, attesi 6.")
        nome, versione, architettura, licenza, srpm, fornitore = campi
        if not nome:
            raise ValueError(f"riga {numero}: nome del pacchetto vuoto.")
        if nome == "gpg-pubkey":
            ignorati += 1
        else:
            pacchetti.add(Pacchetto(nome, versione, architettura, licenza, srpm, fornitore or NESSUNO))
    if not pacchetti and not ignorati:
        raise ValueError("riga 1: ingresso vuoto.")
    return sorted(pacchetti), ignorati


def raggruppa_sorgenti(pacchetti):
    per_srpm = defaultdict(list)
    for pacchetto in pacchetti:
        per_srpm[pacchetto.srpm].append(pacchetto)
    for srpm, gruppo in sorted(per_srpm.items()):
        yield (
            srpm,
            "; ".join(sorted({p.fornitore for p in gruppo})),
            "; ".join(sorted({p.licenza for p in gruppo})),
            "; ".join(sorted({p.nome for p in gruppo})),
        )


def testo_csv(intestazione, righe):
    testo = io.StringIO(newline="")
    scrittore = csv.writer(testo, lineterminator="\n")
    scrittore_con_cr = csv.writer(testo, lineterminator="\n", quoting=csv.QUOTE_ALL)
    for riga in chain((intestazione,), righe):
        celle = ["'" + cella if cella.startswith(("=", "+", "-", "@")) else cella for cella in riga]
        # Con il solo LF come terminatore, csv.writer non quota automaticamente i CR interni.
        if any("\r" in cella for cella in celle):
            scrittore_con_cr.writerow(celle)
        else:
            scrittore.writerow(celle)
    return testo.getvalue()


def testo_markdown(testo):
    return (testo.replace("\r\n", " ").replace("\r", " ").replace("\n", " ")
            .replace("\\", "\\\\").replace("|", r"\|"))


def riepilogo(pacchetti, ignorati, numero_srpm):
    fornitori = Counter(p.fornitore for p in pacchetti)
    non_fedora = sorted(
        testo_markdown(f"- {p.nome} {p.versione} ({p.fornitore})")
        for p in pacchetti if p.fornitore != "Fedora Project"
    )
    incompleti = sorted(
        testo_markdown(f"- {p.nome} {p.versione} (SRPM: {p.srpm}, licenza: {p.licenza})")
        for p in pacchetti if p.srpm == NESSUNO or p.licenza in ("", NESSUNO)
    )
    numero_gpl_mpl = sum(bool(LICENZE_GPL_MPL.search(p.licenza)) for p in pacchetti)

    return "\n".join([
        "# Elenco di pacchetti e sorgenti", "",
        f"- Pacchetti: {len(pacchetti)}",
        f"- Pacchetti ignorati (gpg-pubkey): {ignorati}",
        f"- SRPM: {numero_srpm}", "",
        "## Per fornitore", "",
        "| Fornitore | Pacchetti |", "| --- | --- |",
        *(f"| {testo_markdown(nome)} | {fornitori[nome]} |" for nome in sorted(fornitori)), "",
        "## Da controllare a mano", "",
        "### Pacchetti non di Fedora Project", "",
        *(non_fedora or ["- Nessuno."]), "",
        "### Pacchetti senza SRPM o senza licenza", "",
        *(incompleti or ["- Nessuno."]), "",
        "## Licenze della famiglia GPL o MPL", "",
        f"{numero_gpl_mpl} pacchetti nominano GPL, LGPL, AGPL o MPL. "
        "Il conteggio è una ricerca nel testo e non un parere legale.", "",
    ])


def scrivi_atomico(destinazione, testo):
    file = tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", newline="\n", dir=destinazione.parent, delete=False
    )
    temporaneo = Path(file.name)
    try:
        with file:
            file.write(testo)
        os.replace(temporaneo, destinazione)
    finally:
        temporaneo.unlink(missing_ok=True)


def main():
    parser = Argomenti(
        description="Crea un elenco di pacchetti RPM, licenze e sorgenti.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=f"Prepara l'ingresso eseguendo questo comando:\n{COMANDO_RPM}",
    )
    parser.add_argument("ingresso", metavar="INGRESSO", help="file UTF-8 o - per leggere da stdin")
    parser.add_argument("--uscita", required=True, type=Path, metavar="CARTELLA",
                        help="cartella in cui scrivere i tre file")
    try:
        argomenti = parser.parse_args()
        if argomenti.ingresso == "-":
            sys.stdin.reconfigure(encoding="utf-8", errors="strict", newline="\n")
            pacchetti, ignorati = leggi_pacchetti(sys.stdin)
        else:
            with Path(argomenti.ingresso).open(encoding="utf-8", newline="\n") as ingresso:
                pacchetti, ignorati = leggi_pacchetti(ingresso)

        sorgenti = list(raggruppa_sorgenti(pacchetti))
        argomenti.uscita.mkdir(parents=True, exist_ok=True)
        scrivi_atomico(argomenti.uscita / "pacchetti.csv", testo_csv(Pacchetto._fields, pacchetti))
        scrivi_atomico(argomenti.uscita / "sorgenti.csv",
                       testo_csv(("srpm", "fornitore", "licenze", "pacchetti"), sorgenti))
        scrivi_atomico(argomenti.uscita / "riepilogo.md", riepilogo(pacchetti, ignorati, len(sorgenti)))
    except (OSError, UnicodeError) as errore:
        print(f"elenco-sorgenti.py: operazione sui file non riuscita ({errore}).", file=sys.stderr)
        return 1
    except ValueError as errore:
        print(f"elenco-sorgenti.py: {errore}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
