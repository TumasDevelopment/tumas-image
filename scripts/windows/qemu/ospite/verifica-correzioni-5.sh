#!/bin/bash
# Verifica delle correzioni del quinto giro (rami codex/portafogli-lingua di
# tumas-image e codex/contrasto-ue-avatar di tumas-artwork): lingua del
# sistema dall'installatore, cataloghi italiani del portafogli senza
# "KWallet", colori di Konsole di Solarized e avatar. La lingua
# dell'installatore si guarda a vista. Si lancia come utente nella sessione
# grafica (vedi servi-verifica.sh):
#   curl -so c.sh 10.0.2.2:8765/verifica-correzioni-5.sh    sudo -k    sudo true
#   bash c.sh | sudo tee /dev/ttyS0
# La verifica è in una funzione, così bash la legge per intero prima di
# eseguirla.
main() {
s() { echo; echo "=== $*"; }
echo "TUMAS-CORREZIONI-5 inizio $(date '+%F %T')"
s lingua; localectl status; cat /etc/locale.conf; echo "LANG=$LANG"
s riga-di-avvio; tr ' ' '\n' < /proc/cmdline | grep -E '^(vconsole|rd\.vconsole|LANG)' || echo "(nessun argomento vconsole)"
s log-kickstart; sudo -n sh -c 'grep -h -E "^lang|^keyboard|^timezone" /run/install/ks.cfg /root/anaconda-ks.cfg 2>/dev/null' || echo "(kickstart non leggibile)"
s cataloghi-portafogli
python3 -I - << 'EOF'
import gettext, pathlib
cartella = pathlib.Path("/usr/share/locale/it/LC_MESSAGES")
for dominio in ("kcm_krdpserver", "krdpserver", "kcm_users", "kcmkwallet", "krfb",
                "kwallet6-query", "kwalletd6", "kwalletmanager"):
    percorso = cartella / f"{dominio}.mo"
    if not percorso.exists():
        print(f"{dominio}: assente")
        continue
    with percorso.open("rb") as file:
        catalogo = gettext.GNUTranslations(file)._catalog
    testi = [v for k, v in catalogo.items() if k]
    brutti = [v for v in testi if "KWallet" in v or "di KDE" in v]
    esempi = [v for k, v in catalogo.items()
              if isinstance(k, str) and "KWallet" in k][:2]
    print(f"{dominio}: {len(testi)} traduzioni, {len(brutti)} con KWallet o 'di KDE'")
    for testo in brutti[:3] + esempi:
        print(f"    {testo[:100]!r}")
EOF
s gettext; LANGUAGE=it gettext -d kwalletd6 "KDE Wallet Service" 2>/dev/null; echo
s konsole-solarized
for f in /usr/share/konsole/Solarized*.colorscheme; do
    echo "--- $(basename "$f")"
    grep -A1 -E '^\[(Background|Color[0-7](Intense)?)\]$' "$f" | grep -E '^\[|^Color=' | paste - - | head -n 17
done
s avatar; ls -1 /usr/share/plasma/avatars/
ls -l /etc/skel/.face ~/.face 2>/dev/null
echo "TUMAS-CORREZIONI-5 fine"
}
main < /dev/null 2>&1
