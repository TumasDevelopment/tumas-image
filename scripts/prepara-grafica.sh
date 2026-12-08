#!/usr/bin/env bash
# Copia in ./artwork la grafica di tumas-artwork, dove la cerca il Containerfile.
# Prende solo i file salvati nel repository (l'ultimo commit), non le modifiche
# in corso. In GitHub Actions lo stesso lavoro lo fa il workflow.
#
# Uso: scripts/prepara-grafica.sh [cartella di tumas-artwork]
set -euo pipefail
cd "$(dirname "$0")/.."

sorgente="${1:-../tumas-artwork}"
rm -rf artwork
mkdir artwork
git -C "$sorgente" archive --format=tar HEAD | tar -x -C artwork
echo "Grafica copiata da $sorgente (commit $(git -C "$sorgente" rev-parse HEAD | cut -c1-7))"
