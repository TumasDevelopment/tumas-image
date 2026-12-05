#!/usr/bin/env bash
# Controlla gli script in ospite/ (fine riga senza CR e sintassi bash valida)
# e li copia nella cartella che servi-verifica.sh rende accessibile all'ospite.
# Uso (come root in TumasOS-build):
#   copia-verifica.sh              copia tutti gli script in ospite/
#   copia-verifica.sh <name.sh>... copia solo i file indicati in ospite/
# Si può rilanciare a server attivo per aggiornare i file scaricati dall'ospite.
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
