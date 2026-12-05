#!/bin/bash
# Shows the 16 ANSI colours of the terminal, to check the Konsole colour scheme in a screenshot.
# In the guest, from Konsole (see servi-verifica.sh):   curl -s 10.0.2.2:8765/colori.sh | bash
nomi=(nero rosso verde giallo blu magenta ciano bianco)
echo "Profilo Konsole: ${KONSOLE_PROFILE_NAME:-?}"
for i in 0 1 2 3 4 5 6 7; do
    printf '\e[3%dm %-8s\e[0m \e[1;9%dm %-8s intenso\e[0m  \e[4%dm      \e[0m \e[10%dm      \e[0m\n' \
        "$i" "${nomi[$i]}" "$i" "${nomi[$i]}" "$i" "$i"
done
printf 'testo normale  \e[1mgrassetto\e[0m  \e[2mdebole\e[0m\n'
