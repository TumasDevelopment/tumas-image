#!/bin/bash
# Verifica i temi delle palette, la tastiera e le icone di Plasma in una nuova
# installazione da ISO. Si lancia come root nell'ospite (vedi servi-verifica.sh):
#   curl -so t.sh 10.0.2.2:8765/verifica-temi.sh    sudo -k    sudo bash t.sh
# Scrive sulla seriale. Scritto per la ISO 4fb0099 (terzo giro di correzioni).
# La verifica è in una funzione, così bash la legge per intero prima di eseguirla.
main() {
U=${SUDO_USER:-provatumas}
h=$(getent passwd "$U" | cut -d: -f6)
s() { echo; echo "=== $*"; }
echo "TUMAS-TEMI inizio $(date '+%F %T')"
s riga-di-avvio; tr ' ' '\n' < /proc/cmdline | grep -E '^(vconsole|rd\.vconsole|locale|LANG)' || echo "(nessuna opzione di tastiera)"
s localectl; localectl
s vconsole; cat /etc/vconsole.conf 2>&1
s tastiera-x11; cat /etc/X11/xorg.conf.d/00-keyboard.conf 2>&1
s tastiera-utente; cat "$h/.config/kxkbrc" 2>&1
s look-and-feel; ls /usr/share/plasma/look-and-feel
for d in /usr/share/plasma/look-and-feel/org.tumas.*; do
    [ -d "$d" ] || continue
    echo "-- $(basename "$d")"; grep -E '^(Name|Id)=' "$d/metadata.desktop" 2>/dev/null
    jq -r '.KPlugin.Name // empty' "$d/metadata.json" 2>/dev/null
    grep -h -E '^(ColorScheme|Image|Theme)=' "$d/contents/defaults" 2>/dev/null
    ls "$d/contents/splash" 2>/dev/null | head -n 3
done
s plymouth; ls /usr/share/plymouth/themes; plymouth-set-default-theme; plymouth-set-default-theme -l
s icone-plasma; find /usr/share/icons/tumas \( -name 'plasma.*' -o -name 'plasmashell.*' \) | wc -l
find /usr/share/icons/tumas \( -name 'plasma.*' -o -name 'plasmashell.*' \) | sort | head -n 6
s konsole; ls /usr/share/konsole/*.colorscheme
s schemi-colore; ls /usr/share/color-schemes | grep -i -E 'tumas|solarized'
s kcm-portafogli-segnalazioni; ls /usr/share/applications | grep -i -E 'kcm.*(wallet|feedback|userfeedback)|kwallet|feedback'
for f in /usr/share/applications/*.desktop; do grep -q -i -E 'X-KDE-Keywords=.*(wallet|feedback)|^Name=.*(Wallet|Feedback)' "$f" && echo "$f: $(grep -m1 '^Exec=' "$f")"; done
s plugin-kcm; find /usr/lib64/qt6/plugins/plasma/kcms -name '*.so' 2>/dev/null | grep -i -E 'wallet|feedback'
echo "TUMAS-TEMI fine"
}
exec > /dev/ttyS0 2>&1
main < /dev/null
