import re
import sys


def riferimento_pubblicato(organizzazione, nome, tag, commit):
    tag = tag.lower()
    commit = commit.lower()
    if not re.fullmatch(r"[a-z0-9][a-z0-9._-]*", tag):
        raise ValueError("Tag non valido: attesa una lettera o cifra iniziale, seguita da lettere, cifre o ._-.")
    if not re.fullmatch(r"[0-9a-f]{7,40}", commit):
        raise ValueError("Commit non valido: attese da 7 a 40 cifre esadecimali.")
    return f"ghcr.io/{organizzazione}/{nome}:{tag}-{commit}".lower()


if __name__ == "__main__":
    if len(sys.argv) != 5:
        print("Uso: immagine-pubblicata.py <organizzazione> <nome> <tag> <commit>", file=sys.stderr)
        sys.exit(2)
    try:
        print(riferimento_pubblicato(*sys.argv[1:]))
    except ValueError as errore:
        print(errore, file=sys.stderr)
        sys.exit(2)
