#!/usr/bin/env bash
# Serve gli script di ospite/ su 127.0.0.1:8765. Con la rete utente di QEMU
# l'ospite li scarica da 10.0.2.2:8765. Il server si ferma dopo 3 ore.
# Uso (come root in TumasOS-build): servi-verifica.sh. Si lancia in background
# e si ferma con ferma-verifica.sh.
# Nell'ospite, digita questi comandi con digita-it.ps1. Usa il token
# <parola-vm> solo quando compare la richiesta della password:
#   curl -so v.sh 10.0.2.2:8765/verifica-installazione.sh    sudo -k    sudo bash v.sh
# La verifica scrive sulla porta seriale. Leggi /root/qemu-prova/seriale.log (vedi qemu-avvia.sh).
set -euo pipefail
qui=$(dirname "$(readlink -f "$0")")
bash "$qui/copia-verifica.sh"
echo "servo /root/verifica-ospite su 127.0.0.1:8765"
exec timeout 3h python3 -I -m http.server 8765 --bind 127.0.0.1 --directory /root/verifica-ospite
