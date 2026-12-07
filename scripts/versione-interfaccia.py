import sys


def versione_interfaccia(versione):
    if versione.count(".") < 2:
        return versione
    prefisso, ultima_parte = versione.rsplit(".", 1)
    return f"{prefisso}_{ultima_parte}"


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Uso: versione-interfaccia.py <versione>", file=sys.stderr)
        sys.exit(2)
    print(versione_interfaccia(sys.argv[1]))
