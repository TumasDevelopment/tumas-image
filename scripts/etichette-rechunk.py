import json
import sys


PREFISSO_OCI = "org.opencontainers.image."


def etichette_oci(etichette):
    return sorted(
        (chiave, valore) for chiave, valore in etichette.items()
        if chiave.startswith(PREFISSO_OCI) or chiave == "containers.bootc"
    )


def sfuggi(testo):
    return testo.replace('\\', '\\\\').replace('"', '\\"').replace('$', '\\$')


def containerfile(percorso, immagine):
    with open(percorso, encoding="utf-8") as file_json:
        dati = json.load(file_json)
    if isinstance(dati, list):
        dati = dati[0] if dati else {}
    if not isinstance(dati, dict):
        raise ValueError("JSON di podman inspect non valido")
    configurazione = dati.get("Config") or {}
    if not isinstance(configurazione, dict):
        raise ValueError("Config di podman inspect non valida")
    etichette = configurazione.get("Labels", dati.get("Labels"))
    if not isinstance(etichette, dict) or not etichette:
        raise ValueError("Etichette dell'immagine assenti o vuote")
    for chiave, valore in etichette.items():
        if not isinstance(valore, str):
            raise ValueError("Il valore dell'etichetta deve essere una stringa")
        if any(carattere in chiave or carattere in valore for carattere in "\r\n"):
            raise ValueError("Una chiave o un valore delle etichette contiene un a capo")
    coppie = etichette_oci(etichette)
    if not any(chiave.startswith(PREFISSO_OCI) for chiave, _ in coppie):
        raise ValueError("Nessuna etichetta OCI nell'immagine")
    righe = [f"FROM {immagine}"]
    righe.extend(f'LABEL "{sfuggi(chiave)}"="{sfuggi(valore)}"' for chiave, valore in coppie)
    return "\n".join(righe)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Uso: etichette-rechunk.py <file-json> <immagine>", file=sys.stderr)
        sys.exit(2)
    try:
        print(containerfile(sys.argv[1], sys.argv[2]))
    except (OSError, ValueError) as errore:
        print(errore, file=sys.stderr)
        sys.exit(1)
