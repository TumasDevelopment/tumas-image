#!/usr/bin/env python3

import re
import sys


ERRORE_BUILDSTAMP = "dracut-install: ERROR: installing './buildstamp'"
FALLIMENTO_BUILDSTAMP = re.compile(
    r"dracut\[E\]: FAILED:\s+(?:\S*/)?dracut-install"
    r"\s+(?:\S+\s+)*\./buildstamp(?:\s|$)"
)


def conta_avvisi(log):
    occorrenze = 0
    errore_contato = False
    for riga in log:
        riga = riga.strip()
        if riga == ERRORE_BUILDSTAMP:
            occorrenze += 1
            errore_contato = True
        elif riga.startswith("dracut[E]: FAILED:"):
            # Il riepilogo di dracut può ripetere l'errore di dracut-install.
            if not errore_contato and FALLIMENTO_BUILDSTAMP.match(riga):
                occorrenze += 1
            errore_contato = False
        elif riga.startswith("dracut[I]: Executing:"):
            errore_contato = False
    return occorrenze


def main(argomenti):
    if len(argomenti) != 1:
        print("Uso: python3 -I scripts/avvisi-costruzione.py LOG", file=sys.stderr)
        return 2

    percorso = argomenti[0]
    try:
        with open(percorso, encoding="utf-8", errors="replace") as log:
            occorrenze = conta_avvisi(log)
    except OSError as errore:
        print(f"Impossibile leggere il log {percorso}: {errore.strerror}", file=sys.stderr)
        return 1

    if occorrenze:
        unita = "occorrenza" if occorrenze == 1 else "occorrenze"
        print(f"Avvisi noti: buildstamp di dracut ({occorrenze} {unita}; "
              "innocuo: la versione la mette il ritocco in images/product.img)")
    else:
        print("Avvisi noti: nessuno")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
