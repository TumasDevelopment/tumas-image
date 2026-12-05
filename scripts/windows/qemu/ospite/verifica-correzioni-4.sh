#!/bin/bash
# Verifica delle correzioni del ramo windows/correzioni-4: vconsole.keymap nella
# riga di avvio e sfondo che segue il tema globale (tumas-sfondo-tema). La
# variante della tastiera di Plasma Setup si guarda a vista durante il primo
# avvio. Si lancia come utente, non come root, nella sessione grafica (vedi
# servi-verifica.sh):
#   curl -so c.sh 10.0.2.2:8765/verifica-correzioni-4.sh    sudo -k    sudo true
#   bash c.sh | sudo tee /dev/ttyS0
# Applica uno dopo l'altro i temi globali Tumas e Breeze, e alla fine rimette
# Tumas IT. La verifica è in una funzione, così bash la legge per intero prima
# di eseguirla.
main() {
s() { echo; echo "=== $*"; }
stato=${XDG_STATE_HOME:-$HOME/.local/state}/tumas/sfondo-tema
sfondo() {
    echo "tema:   $(kreadconfig6 --file kdeglobals --group KDE --key LookAndFeelPackage)"
    if [ -f "$stato" ]; then
        echo "stato:  $(cat "$stato")"
    else
        echo "stato:  (nessun file)"
    fi
    grep -h '^Image=' ~/.config/plasma-org.kde.plasma.desktop-appletsrc | sort -u
}
echo "TUMAS-CORREZIONI-4 inizio $(date '+%F %T')"
s riga-di-avvio; tr ' ' '\n' < /proc/cmdline | grep -E '^(vconsole|rd\.vconsole|LANG)' || echo "(nessun argomento vconsole)"
s voci-di-avvio; grep -H '^options' /boot/loader/entries/*.conf
s localectl; localectl status
s vconsole.conf; cat /etc/vconsole.conf
s log-kickstart; sudo -n sh -c 'grep -H -E "options|Tumas OS" /var/log/anaconda/ks-script-*.log' || echo "(log del kickstart non leggibile)"
s vconsole-setup; sudo -n journalctl -b -o short-monotonic --no-pager -u systemd-vconsole-setup.service | tail -n 8
sudo -n journalctl -b -o cat --no-pager | grep -i -E 'keymap|loadkeys' | head -n 10
s unita-sfondo; systemctl --user is-enabled tumas-sfondo-tema.path tumas-sfondo-tema.service
systemctl --user is-active tumas-sfondo-tema.path
s iniziale; sfondo
for lf in $(plasma-apply-lookandfeel -l | grep -E '^org\.tumas\.') \
    org.kde.breeze.desktop org.kde.breezedark.desktop org.tumas.tumasit.desktop; do
    s "applico $lf"; plasma-apply-lookandfeel -a "$lf" | tail -n 2
    sleep 8; sfondo
done
s journal-sfondo; journalctl --user -u tumas-sfondo-tema.service --no-pager | tail -n 30
s kwallet; busctl --user list | grep -i -E 'kwallet|secret' || echo "(niente KWallet sul bus)"
ls -la ~/.local/share/kwalletd/ 2>/dev/null || echo "(nessun portafogli in ~/.local/share/kwalletd)"
echo "TUMAS-CORREZIONI-4 fine"
}
main < /dev/null 2>&1
