#!/usr/bin/env bash
set -euo pipefail

errore() { printf 'ritocca-iso-immagine.sh: %s\n' "$*" >&2; exit 1; }

[[ $# -eq 4 ]] || errore "uso: $0 <immagine> <iso> <iso-nuova> <versione>"
immagine=$1
iso=$2
nuova=$3
versione=$4

[[ -n $immagine && $immagine != -* ]] || errore "indica un'immagine Podman valida."
[[ -n $iso ]] || errore "indica la ISO originale."
[[ -n $nuova && $nuova != */ ]] || errore "indica il file della ISO nuova."
[[ $versione =~ ^[0-9A-Za-z.]+$ ]] || errore "versione non valida: $versione."
[[ $iso != -* ]] || iso=./$iso
[[ $nuova != -* ]] || nuova=./$nuova
[[ -f $iso && -s $iso ]] || errore "ISO originale mancante o vuota: $iso."
for programma in podman bash; do
    command -v "$programma" >/dev/null || errore "manca il programma $programma."
done

podman image exists "$immagine" || {
    if [[ $? -eq 1 ]]; then
        errore "immagine $immagine mancante. Prepara la ISO e l'immagine con just build-iso."
    fi
    errore "impossibile verificare l'immagine $immagine con Podman."
}

uscita=$(dirname -- "$nuova")
mkdir -p -- "$uscita" || errore "impossibile creare la cartella di uscita: $uscita."
[[ ! $iso -ef $nuova ]] || errore "la ISO nuova coincide con la ISO originale: $nuova."
[[ ! -e $nuova || -f $nuova ]] || errore "la destinazione non è un file: $nuova."
grafica=
contenitore=
pulisci() {
    local esito=$?
    if [[ -n $contenitore ]] && ! podman rm "$contenitore" >/dev/null; then
        printf 'Impossibile rimuovere il contenitore %s.\n' "$contenitore" >&2
        esito=1
    fi
    if [[ -n $grafica ]] && ! rm -rf -- "$grafica"; then
        printf 'Impossibile rimuovere la cartella temporanea %s.\n' "$grafica" >&2
        esito=1
    fi
    exit "$esito"
}
trap pulisci EXIT
trap 'exit 129' HUP
trap 'exit 130' INT
trap 'exit 143' TERM

grafica=$(mktemp -d -- "$uscita/.grafica-anaconda.XXXXXX") \
    || errore "impossibile creare la cartella temporanea in $uscita."
contenitore=$(podman create "$immagine" /usr/bin/true) \
    || errore "podman create non è riuscito per $immagine."
[[ -n $contenitore ]] || errore "podman create non ha restituito un contenitore per $immagine."
podman cp "$contenitore:/usr/share/tumas/installatore/." "$grafica/" \
    || errore "podman cp non ha estratto la grafica da /usr/share/tumas/installatore."
podman rm "$contenitore" >/dev/null || errore "impossibile rimuovere il contenitore $contenitore."
contenitore=

for file in sidebar-bg.png sidebar-logo.png topbar-bg.png anaconda_header.png fedora.css; do
    [[ -f $grafica/$file && -s $grafica/$file ]] || errore "file grafico mancante o vuoto: $file."
done

bash "$(dirname -- "${BASH_SOURCE[0]}")/windows/ritocca-iso.sh" "$iso" "$nuova" "$versione" "$grafica" \
    || errore "ritocco della ISO non riuscito: $iso."
[[ -f $nuova && -s $nuova ]] || errore "ISO nuova mancante o vuota: $nuova."
