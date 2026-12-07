"""Chiede la firma cosign di Tumas OS per gli aggiornamenti del sistema.

Modifica la policy dei container (di solito /usr/share/containers/policy.json):
- le immagini di ghcr.io/tumasdevelopment/tumas-os devono avere una firma
  sigstore valida della chiave pubblica di Tumas OS ("sigstoreSigned");
- la regola generale ("default") diventa "reject". bootc rifiuta
  "--enforce-container-sigpolicy" se la regola generale è
  "insecureAcceptAnything";
- per non cambiare il comportamento di podman, skopeo e toolbox, ogni trasporto
  noto riceve come regola propria ("") la vecchia regola generale, se non ne ha
  già una.

Uso: tumas-firma-immagine.py <policy.json> <chiave pubblica>
"""

import base64
import binascii
import copy
import json
import os
from pathlib import Path
import sys
import tempfile


REPOSITORY = "ghcr.io/tumasdevelopment/tumas-os"
TRASPORTI = (
    "docker",
    "docker-archive",
    "docker-daemon",
    "oci",
    "oci-archive",
    "dir",
    "containers-storage",
    "tarball",
    "sif",
    "ostree",
)
RIFIUTA = [{"type": "reject"}]
INIZIO_CHIAVE = "-----BEGIN PUBLIC KEY-----"
FINE_CHIAVE = "-----END PUBLIC KEY-----"


class ErrorePolicy(Exception):
    pass


def controlla_chiave(percorso):
    if not percorso.is_absolute():
        raise ErrorePolicy(f"la chiave deve avere un percorso assoluto: {percorso}")
    try:
        righe = percorso.read_text(encoding="ascii").strip().splitlines()
    except (OSError, UnicodeDecodeError) as errore:
        raise ErrorePolicy(f"chiave pubblica illeggibile: {percorso}: {errore}") from errore
    if len(righe) < 3 or righe[0] != INIZIO_CHIAVE or righe[-1] != FINE_CHIAVE:
        raise ErrorePolicy(f"non è una chiave pubblica PEM: {percorso}")
    if any("PRIVATE" in riga for riga in righe):
        raise ErrorePolicy(f"il file contiene una chiave privata: {percorso}")
    try:
        base64.b64decode("".join(righe[1:-1]), validate=True)
    except (binascii.Error, ValueError) as errore:
        raise ErrorePolicy(f"chiave pubblica PEM non valida: {percorso}: {errore}") from errore


def regola_tumas(chiave):
    return [{
        "type": "sigstoreSigned",
        "keyPath": str(chiave),
        "signedIdentity": {"type": "matchRepository"},
    }]


def aggiorna_policy(policy, chiave):
    if not isinstance(policy, dict):
        raise ErrorePolicy("la policy non è un oggetto JSON")
    generale = policy.get("default")
    if not isinstance(generale, list) or not generale:
        raise ErrorePolicy("la policy non ha una regola generale (default)")
    trasporti = policy.setdefault("transports", {})
    if not isinstance(trasporti, dict):
        raise ErrorePolicy("la voce transports non è un oggetto")
    for nome in TRASPORTI:
        ambiti = trasporti.setdefault(nome, {})
        if not isinstance(ambiti, dict):
            raise ErrorePolicy(f"il trasporto {nome} non è un oggetto")
        if "" not in ambiti and generale != RIFIUTA:
            ambiti[""] = copy.deepcopy(generale)
    # Un ambito con tag o digest dello stesso repository prevarrebbe sulla regola
    # di Tumas OS: meglio fermare la costruzione che lasciarlo passare.
    specifici = sorted(
        ambito for ambito in trasporti["docker"]
        if ambito.startswith((REPOSITORY + ":", REPOSITORY + "@"))
    )
    if specifici:
        raise ErrorePolicy(
            "regole più specifiche prevalgono su quella di Tumas OS: " + ", ".join(specifici)
        )
    trasporti["docker"][REPOSITORY] = regola_tumas(chiave)
    policy["default"] = copy.deepcopy(RIFIUTA)
    return policy


def scrivi(percorso, policy):
    testo = json.dumps(policy, indent=4, ensure_ascii=False) + "\n"
    modo = percorso.stat().st_mode & 0o7777
    descrittore, temporaneo = tempfile.mkstemp(prefix=".policy-", dir=percorso.parent)
    try:
        with os.fdopen(descrittore, "w", encoding="utf-8") as file:
            file.write(testo)
        os.chmod(temporaneo, modo)
        os.replace(temporaneo, percorso)
    except BaseException:
        Path(temporaneo).unlink(missing_ok=True)
        raise


def main(argomenti):
    if len(argomenti) != 2:
        print("Uso: tumas-firma-immagine.py <policy.json> <chiave pubblica>", file=sys.stderr)
        return 2
    percorso, chiave = Path(argomenti[0]), Path(argomenti[1])
    try:
        controlla_chiave(chiave)
        try:
            policy = json.loads(percorso.read_text(encoding="utf-8"))
        except (OSError, ValueError) as errore:
            raise ErrorePolicy(f"policy illeggibile: {percorso}: {errore}") from errore
        scrivi(percorso, aggiorna_policy(policy, chiave))
    except ErrorePolicy as errore:
        print(f"tumas-firma-immagine: {errore}", file=sys.stderr)
        return 1
    print(f"Firma richiesta per {REPOSITORY} con la chiave {chiave}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
