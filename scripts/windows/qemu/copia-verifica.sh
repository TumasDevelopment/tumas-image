#!/usr/bin/env bash
# Checks the guest scripts in ospite/ (no CR, valid bash syntax) and copies them to the folder
# that servi-verifica.sh serves to the QEMU guest. Local tool, not part of the repositories.
# Usage (as root in TumasOS-build):
#   copia-verifica.sh              all the scripts in ospite/
#   copia-verifica.sh <name.sh>... only these (file names inside ospite/)
# Running it again while the server runs updates what the guest downloads.
set -euo pipefail
qui=$(dirname "$(readlink -f "$0")")
src=$qui/ospite
dst=/root/verifica-ospite
mkdir -p "$dst"
(( $# > 0 )) || set -- "$src"/*.sh
for nome in "$@"; do
    f=$src/$(basename "$nome")
    [[ -f $f ]] || { echo "manca $f" >&2; exit 1; }
    cr=$(tr -cd '\r' < "$f" | wc -c)
    [[ $cr -eq 0 ]] || { echo "$f ha $cr CR: non copiato" >&2; exit 1; }
    bash -n "$f"
    install -m 0644 "$f" "$dst/"
    echo "copiato: $(basename "$f")"
done
ls -l "$dst"
