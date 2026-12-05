#!/bin/bash
# Verifica che Konsole segua lo schema colori del sistema (tumas-konsole-colori)
# e che le pagine "Portafogli" e "Segnalazioni" siano nascoste. Si lancia come
# utente, non come root, nella sessione grafica (vedi servi-verifica.sh):
#   curl -so k.sh 10.0.2.2:8765/verifica-konsole.sh    sudo -k    sudo true
#   bash k.sh | sudo tee /dev/ttyS0
# Applica uno dopo l'altro tutti i temi globali Tumas e Breeze: alla fine il tema
# attivo è Breeze Twilight, da rimettere a mano. Scritto per la ISO 1f74188.
# La verifica è in una funzione, così bash la legge per intero prima di eseguirla.
main() {
s() { echo; echo "=== $*"; }
profilo=${XDG_DATA_HOME:-$HOME/.local/share}/konsole/Tumas.profile
schemi() {
    echo "kdeglobals: $(kreadconfig6 --file kdeglobals --group General --key ColorScheme)"
    if [ -f "$profilo" ]; then
        echo "profilo:    $(kreadconfig6 --file "$profilo" --group Appearance --key ColorScheme)"
    else
        echo "profilo:    (nessuna copia dell'utente)"
    fi
}
echo "TUMAS-KONSOLE inizio $(date '+%F %T')"
s unita; systemctl --user is-enabled tumas-konsole-colori.path tumas-konsole-colori.service
systemctl --user is-active tumas-konsole-colori.path
systemctl --user status tumas-konsole-colori.service --no-pager | head -n 12
s iniziale; schemi
s look-and-feel; plasma-apply-lookandfeel -l
for lf in $(plasma-apply-lookandfeel -l | grep -E '^org\.tumas\.') \
    org.kde.breeze.desktop org.kde.breezedark.desktop org.kde.breezetwilight.desktop; do
    s "applico $lf"; plasma-apply-lookandfeel -a "$lf" | tail -n 2
    sleep 6; schemi
done
s profilo-completo; cat "$profilo"
s journal-servizio; journalctl --user -u tumas-konsole-colori.service --no-pager | tail -n 25
s restrizioni; grep -A3 'Control Module' /usr/share/kde-settings/kde-profile/default/xdg/kdeglobals
s kcm-elenco; kcmshell6 --list | grep -i -E 'wallet|feedback' || echo "(nessun modulo wallet o feedback)"
s kwalletmanager; grep -E '^(NoDisplay|Name)=' /usr/share/applications/org.kde.kwalletmanager.desktop
s kwallet; busctl --user list | grep -i -E 'kwallet|secret' || echo "(niente KWallet sul bus)"
echo "TUMAS-KONSOLE fine"
}
main < /dev/null 2>&1
