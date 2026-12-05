#!/bin/bash
# Verifica una nuova installazione da ISO di Tumas OS. Si lancia come root
# nell'ospite (vedi servi-verifica.sh).
# Scrive sulla seriale: immagine, limiti di avvio dei due servizi Tumas, dati
# e sessione di Plasma Setup, avatar, lingua, nome host, unità di sistema e
# utente in errore, grub-boot-success ed errori del journal.
# Scritto per la ISO 23889e0 (secondo giro di correzioni).
# La verifica è in una funzione, così bash la legge per intero prima di eseguirla.
main() {
U=${SUDO_USER:-provatumas}
uid=$(id -u "$U")
ic=/var/lib/AccountsService/icons
d=/usr/share/tumas/plasma-setup/wallpapers/Default
s() { echo; echo "=== $*"; }
echo "TUMAS-VERIFICA inizio $(date '+%F %T')"
s avvii; journalctl --list-boots --no-pager | tail -n 3
s immagine; bootc status 2>&1 | head -n 12
s limiti; systemctl show -p Id -p StartLimitIntervalUSec -p StartLimitBurst tumas-avatar.service tumas-lingua-accesso.service
s unita-tumas; systemctl is-active tumas-avatar.path tumas-lingua-accesso.path; systemctl show -p Id -p Result -p ActiveState tumas-avatar.service tumas-lingua-accesso.service
s dati-plasma-setup; ls -l "$d" "$d/contents"; readlink -f "$d/contents/images" "$d/contents/images_dark"; ls -l "$d/contents/images/"
s script-ambiente; cat /etc/xdg/plasma-workspace/env/tumas-plasma-setup.sh
s plasma-setup; ls -l /etc/plasma-setup-done 2>&1; systemctl show -p Result -p ActiveState plasma-setup.service
s sessione-plasma-setup; journalctl -b _UID="$(id -u plasma-setup 2>/dev/null || echo 967)" --no-pager 2>/dev/null | grep -i -E 'wallpaper|jxl|5120x2880|images_dark' | tail -n 10
s avatar; ls -lZ "$ic"; cat "/var/lib/AccountsService/users/$U" 2>&1
ls -l /var/lib/tumas/avatar/ 2>&1
for f in /var/lib/tumas/avatar/*; do [ -e "$f" ] && echo "$f: [$(cat "$f")]"; done
cmp -s "$ic/$U" "/usr/share/plasma/avatars/Tumas Logo.png" && echo "icona = Tumas Logo.png"
s lingua; cat /etc/locale.conf
s nome-host; hostnamectl --static; journalctl -b -u systemd-hostnamed --no-pager | grep -i 'default-hostname' | tail -n 3
s unita-fallite-sistema; systemctl --failed --no-legend --no-pager
s unita-fallite-utente; runuser -u "$U" -- env XDG_RUNTIME_DIR="/run/user/$uid" systemctl --user --failed --no-legend --no-pager
s grub-boot-success; runuser -u "$U" -- env XDG_RUNTIME_DIR="/run/user/$uid" systemctl --user status grub-boot-success.timer --no-pager 2>&1 | sed -n '1,6p'
s errori-journal; journalctl -b -p err --no-pager | tail -n 40
echo "TUMAS-VERIFICA fine"
}
exec > /dev/ttyS0 2>&1
main < /dev/null
