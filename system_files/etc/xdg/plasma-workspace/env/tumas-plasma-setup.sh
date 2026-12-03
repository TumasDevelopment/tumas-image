# Tumas OS: sfondo scuro anche in Plasma Setup, al primo avvio.
#
# Plasma Setup mostra il pacchetto di sfondi "Default" (file 5120x2880.jxl e
# 1440x2960.jxl) e prende contents/images_dark/ solo se lo schema colori si
# chiama esattamente "BreezeDark". Con lo schema TumasITScuro prenderebbe
# contents/images/, la variante chiara. Per la sola sessione dell'utente
# plasma-setup questo script mette davanti alle cartelle dei dati
# /usr/share/tumas/plasma-setup, dove "Default" ha la variante scura in tutte e
# due le cartelle (la prepara build_files/build.sh). Gli altri utenti non vedono
# differenze.
#
# startplasma legge gli script *.sh di questa cartella con /bin/sh, in ordine
# di nome, prima di avviare la sessione: questo viene dopo env.sh, che imposta
# XDG_DATA_DIRS se è vuoto.
if [ "$(id -un 2>/dev/null)" = plasma-setup ]; then
    XDG_DATA_DIRS="/usr/share/tumas/plasma-setup:${XDG_DATA_DIRS:-/usr/local/share:/usr/share}"
    export XDG_DATA_DIRS
fi
