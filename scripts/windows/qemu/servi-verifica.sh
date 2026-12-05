#!/usr/bin/env bash
# Serves the guest scripts of ospite/ on 127.0.0.1:8765: with QEMU user networking the guest
# reaches them as 10.0.2.2:8765. Stops by itself after 3 hours. Local tool, not part of the
# repositories.
# Usage (as root in TumasOS-build): servi-verifica.sh. It blocks, so run it in background;
# stop it with ferma-verifica.sh.
# In the guest, typed with digita-it.ps1 (the password only with the <parola-vm> token, after
# the prompt is on screen):
#   curl -so v.sh 10.0.2.2:8765/verifica-installazione.sh    sudo -k    sudo bash v.sh
# The check writes to the serial port: read /root/qemu-prova/seriale.log (see qemu-avvia.sh).
set -euo pipefail
qui=$(dirname "$(readlink -f "$0")")
bash "$qui/copia-verifica.sh"
echo "servo /root/verifica-ospite su 127.0.0.1:8765"
exec timeout 3h python3 -I -m http.server 8765 --bind 127.0.0.1 --directory /root/verifica-ospite
