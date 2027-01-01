#!/bin/sh
# Condivide il marcatore con toolbox.sh, caricato dopo questo profilo.
if [ -n "${BASH_VERSION:-}${ZSH_VERSION:-}" ] &&
   [ -n "${PS1:-}" ] &&
   [ -e /run/ostree-booted ] &&
   [ ! -e /run/.toolboxenv ] &&
   [ -n "${XDG_CONFIG_HOME:-${HOME:-}}" ] &&
   [ ! -e "${XDG_CONFIG_HOME:-${HOME:-}/.config}/toolbox/host-welcome-shown" ]; then
    printf '%s\n' \
        'Benvenuto in Tumas OS.' \
        "Il sistema è un'immagine: si aggiorna tutto insieme e si può tornare indietro." \
        'Per installare le applicazioni usa Discover oppure «tumas install».' \
        'Per gli strumenti di sviluppo crea un contenitore con «toolbox create».' \
        'Questo messaggio compare una volta sola.' \
        '' || :

    if mkdir -p -- "${XDG_CONFIG_HOME:-${HOME:-}/.config}/toolbox" 2>/dev/null; then
        touch -- "${XDG_CONFIG_HOME:-${HOME:-}/.config}/toolbox/host-welcome-shown" 2>/dev/null || :
    fi
fi
