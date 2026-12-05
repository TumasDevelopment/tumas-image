#!/usr/bin/env bash
# Chiede alla VM di prova di spegnersi (pulsante ACPI) tramite il socket del monitor QEMU.
# Uso: qemu-spegni.sh [system_powerdown|quit]   (quit = spegnimento forzato)
set -euo pipefail
sock=/root/qemu-prova/monitor.sock
cmd=${1:-system_powerdown}
[[ $cmd == system_powerdown || $cmd == quit ]] || { echo "comando non ammesso: $cmd" >&2; exit 2; }
pgrep -f '^qemu-system-x86_64 ' >/dev/null || { echo "QEMU non attivo"; exit 0; }
[[ -S $sock ]] || { echo "socket del monitor assente" >&2; exit 1; }
if command -v socat >/dev/null; then
    printf '%s\n' "$cmd" | socat - UNIX-CONNECT:"$sock"
elif command -v python3 >/dev/null; then
    python3 -I -c '
import socket, sys, time
s = socket.socket(socket.AF_UNIX)
s.connect(sys.argv[1])
time.sleep(0.3)
s.sendall((sys.argv[2] + "\n").encode())
time.sleep(0.5)
s.settimeout(1)
try:
    print(s.recv(4096).decode(errors="replace"))
except OSError:
    pass
' "$sock" "$cmd"
elif command -v nc >/dev/null; then
    printf '%s\n' "$cmd" | nc -U -q1 "$sock"
else
    echo "manca uno strumento per il socket (socat, python3 o nc)" >&2
    exit 1
fi
echo "inviato: $cmd"
