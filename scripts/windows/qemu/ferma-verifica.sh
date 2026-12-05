#!/usr/bin/env bash
# Stops the server started by servi-verifica.sh and removes the folder it serves.
# Local tool, not part of the repositories. Usage (as root in TumasOS-build): ferma-verifica.sh
pkill -f 'http.server 8765 --bind 127.0.0.1' && echo "server fermato" || echo "server non attivo"
rm -rf -- /root/verifica-ospite && echo "cartella tolta"
