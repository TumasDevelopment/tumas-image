import sys


def riferimento_con_digest(riferimento, digest):
    if "@sha256:" in riferimento:
        return riferimento
    return f"{riferimento} @ {digest or '?'}"


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Uso: riferimento-immagine.py <riferimento> <digest>", file=sys.stderr)
        sys.exit(2)
    print(riferimento_con_digest(sys.argv[1], sys.argv[2]))
