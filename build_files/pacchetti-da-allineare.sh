#!/bin/bash
set -euo pipefail

if [[ $# -ne 2 ]]; then
    echo "Uso: $0 ELENCO_PRIMA ELENCO_DOPO" >&2
    exit 2
fi

prima=$1
dopo=$2
[[ "$prima" == /* ]] || prima=./$prima
[[ "$dopo" == /* ]] || dopo=./$dopo

# Conserva tutte le versioni di ciascun nome, anche se installato per più architetture.
awk '
    NF == 0 { next }
    !confronta {
        nomi[$1] = 1
        versioni[$1, $2] = 1
        next
    }
    $1 in nomi && !(($1, $2) in versioni) { print $1 "-" $2 }
' "$prima" confronta=1 "$dopo" | LC_ALL=C sort
