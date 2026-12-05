#!/usr/bin/env bash
# Ferma il server avviato da servi-verifica.sh e rimuove la cartella che serve.
# Uso (come root in TumasOS-build): ferma-verifica.sh
pkill -f 'http.server 8765 --bind 127.0.0.1' && echo "server fermato" || echo "server non attivo"
rm -rf -- /root/verifica-ospite && echo "cartella tolta"
