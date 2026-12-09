#!/usr/bin/env bash
# Copia in ./strumenti i file del riferimento Git scelto per il Containerfile.
set -euo pipefail
cd "$(dirname "$0")/.."

sorgente="${1:-../tumas-strumenti}"
ramo="${2:-main}"
rm -rf strumenti
mkdir strumenti
git -C "$sorgente" archive --format=tar "$ramo" | tar -x -C strumenti
commit=$(git -C "$sorgente" rev-parse "$ramo^{commit}" | cut -c1-7)
echo "Strumenti copiati da $sorgente (riferimento $ramo, commit $commit)"
