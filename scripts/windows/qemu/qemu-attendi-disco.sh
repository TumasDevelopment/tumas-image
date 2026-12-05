#!/usr/bin/env bash
# Waits until the QEMU test disk stops growing (installation writes finished),
# or until QEMU exits, or a 20-minute limit. Prints one line at the end.
d=/root/qemu-prova/disco.qcow2
inizio=$(date +%s)
prima=-1
fermo=0
while true; do
    if ! pgrep -f '^qemu-system-x86_64 ' > /dev/null; then
        echo "QEMU non e' piu' attivo alle $(date +%H:%M:%S)"; exit 1
    fi
    ora=$(du -k "$d" | cut -f1)
    if [[ $ora -eq $prima ]]; then fermo=$((fermo + 5)); else fermo=0; fi
    prima=$ora
    if [[ $ora -gt 3000000 && $fermo -ge 45 ]]; then
        echo "disco fermo a $((ora / 1024)) MiB da 45 s alle $(date +%H:%M:%S)"; exit 0
    fi
    if (( $(date +%s) - inizio > 1200 )); then
        echo "limite di 20 minuti: disco a $((ora / 1024)) MiB alle $(date +%H:%M:%S)"; exit 2
    fi
    sleep 5
done
