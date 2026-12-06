#!/bin/bash
# Verifica del sesto giro (tumas-image main e38aed4, tumas-artwork main
# 4d3a680): sfondo senza logo di Plasma Setup, gruppi di sistema
# nell'initramfs, tema globale e tema di avvio Solarized Chiaro, disco cifrato
# con la tastiera italiana. Lo sfondo e la richiesta della passphrase si
# guardano a vista. Si lancia come utente nella sessione grafica (vedi
# servi-verifica.sh):
#   curl -so c.sh 10.0.2.2:8765/verifica-correzioni-6.sh    sudo -k    sudo true
#   bash c.sh | sudo tee /dev/ttyS0
# La verifica è in una funzione, così bash la legge per intero prima di
# eseguirla.
main() {
s() { echo; echo "=== $*"; }
echo "TUMAS-CORREZIONI-6 inizio $(date '+%F %T')"
s immagine; rpm-ostree status --booted 2>/dev/null | head -n 8
s sfondo-plasma-setup
d=/usr/share/tumas/plasma-setup/wallpapers/Default
find "$d" -printf '%y %s %p\n' | sort -k3
s journal-gruppi
n=$(journalctl -b --no-pager 2>/dev/null | grep -c 'Failed to resolve group')
echo "righe 'Failed to resolve group' in questo avvio: $n"
s journal-errori; journalctl -b -p err --no-pager -o short-monotonic 2>/dev/null | tail -n 40
s initramfs
k=$(uname -r)
sudo -n lsinitrd "/usr/lib/modules/$k/initramfs.img" 2>/dev/null | grep -E 'usr/lib/group$|etc/vconsole.conf$' || echo "(lsinitrd non riuscito)"
echo "--- vconsole.conf nell'initramfs"
sudo -n lsinitrd -f etc/vconsole.conf "/usr/lib/modules/$k/initramfs.img" 2>/dev/null || echo "(assente)"
echo "--- /etc/vconsole.conf"; cat /etc/vconsole.conf
s disco-cifrato
lsblk -o NAME,TYPE,FSTYPE,MOUNTPOINTS
echo "--- crypttab"; sudo -n cat /etc/crypttab 2>/dev/null || echo "(non leggibile)"
echo "--- riga di avvio"; tr ' ' '\n' < /proc/cmdline | grep -E '^(rd\.luks|vconsole|rd\.vconsole)' || echo "(nessun argomento luks/vconsole)"
s solarized-chiaro
ls -d /usr/share/plasma/look-and-feel/org.tumas.solarized*.desktop
lnf=/usr/share/plasma/look-and-feel/org.tumas.solarizedchiaro.desktop
grep -E '^(ColorScheme|Image|Theme)=' "$lnf/contents/defaults" 2>/dev/null || echo "(defaults assente)"
grep -E '"(Id|Name)"' "$lnf/metadata.json" 2>/dev/null
ls -l /usr/share/color-schemes/Solarized*.colors
ls /usr/share/plymouth/themes/ | grep -i solarized
ls /usr/share/plymouth/themes/solarized-chiaro/ 2>/dev/null | head -n 5
grep -E '^ImageDir=' /usr/share/plymouth/themes/solarized-chiaro/solarized-chiaro.plymouth 2>/dev/null
s tema-attuale; plasma-apply-lookandfeel --list 2>/dev/null | grep -i tumas
echo "TUMAS-CORREZIONI-6 fine"
}
main < /dev/null 2>&1
