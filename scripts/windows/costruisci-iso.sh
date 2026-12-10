#!/usr/bin/env bash
# Costruisce la ISO x86_64 di Tumas OS nella distro WSL di costruzione.
# Di solito lo lancia scripts/windows/costruisci-iso.ps1, come root.
# Per impostazione predefinita scarica da ghcr l'immagine pubblicata dalla CI
# per il commit scelto, con il tag <DEFAULT_TAG>-<commitbreve> (oggi latest-<commitbreve>).
#
# Uso: costruisci-iso.sh [--immagine-locale] <tumas-image> <tumas-artwork> <uscita> [rif. immagine] [rif. grafica] [rif. strumenti]
#   --immagine-locale: costruisce l'immagine in locale invece di scaricarla da ghcr
#   <tumas-image>, <tumas-artwork>: i repository di Windows visti da WSL (/mnt/d/...)
#   <uscita>: cartella in cui copiare la ISO, anche questa su Windows
#   riferimenti: ramo, tag o commit da costruire (predefinito: main)
#
# Si costruisce su copie Linux dei repository, in /root/TumasOS: sui file di
# Windows si perderebbero i permessi Unix e i fine riga. Si usano solo i commit
# salvati: le modifiche non salvate nei repository di Windows restano fuori.
# Dopo bootc-image-builder la ISO passa da scripts/windows/ritocca-iso.sh, che
# le dà etichetta, versione e grafica di Tumas OS.
set -euo pipefail

immagine_locale=0
if [[ ${1:-} == --immagine-locale ]]; then
    immagine_locale=1
    shift
fi

repo_immagine="${1:?indica il repository tumas-image}"
repo_grafica="${2:?indica il repository tumas-artwork}"
repo_strumenti="$(dirname "$repo_grafica")/tumas-strumenti"
uscita="${3:?indica la cartella di uscita}"
rif_immagine="${4:-main}"
rif_grafica="${5:-main}"
rif_strumenti="${6:-main}"
lavoro=/root/TumasOS

if [[ $EUID -ne 0 ]]; then
    echo "Va eseguito come root: bootc-image-builder vuole Podman con privilegi di root." >&2
    exit 1
fi
if ! command -v python3 > /dev/null; then
    echo "Manca python3 (scripts/windows/prepara-distro.sh configura)." >&2
    exit 1
fi
if [[ ! -d "$repo_strumenti" ]]; then
    echo "Non trovo $repo_strumenti. Clona tumas-strumenti accanto a tumas-artwork." >&2
    exit 1
fi

# Gli helper vengono dalla copia di avvio per funzionare anche con i commit precedenti.
radice_avvio="$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)"

mkdir -p "$uscita/log"
log="$uscita/log/costruzione-$(date +%Y%m%d-%H%M%S).log"
exec > >(tee -a "$log") 2>&1
echo "Log completo: $log"
[[ $log = /* ]] || log="$PWD/$log"
inizio=$SECONDS

fase() { printf '\n== %s (%d min dall'\''inizio)\n' "$1" $(( (SECONDS - inizio) / 60 )); }

# Porta la copia Linux di un repository sul ramo, tag o commit chiesto.
aggiorna_copia() {
    local sorgente="$1" copia="$2" rif="$3" commit
    # Il repository di Windows ha un altro proprietario: git vuole che sia dichiarato sicuro.
    git config --global --get-all safe.directory 2>/dev/null | grep -qxF "$sorgente" \
        || git config --global --add safe.directory "$sorgente"
    [[ -d "$copia/.git" ]] || git clone --quiet --no-checkout "$sorgente" "$copia"
    git -C "$copia" remote set-url origin "$sorgente"
    git -C "$copia" fetch --quiet --prune --prune-tags --force --tags origin \
        '+refs/heads/*:refs/remotes/origin/*'
    if ! commit="$(git -C "$copia" rev-parse --verify --quiet "origin/$rif^{commit}")" \
        && ! commit="$(git -C "$copia" rev-parse --verify --quiet "$rif^{commit}")"; then
        echo "In $sorgente non trovo il ramo, tag o commit \"$rif\"." >&2
        exit 1
    fi
    git -C "$copia" checkout --quiet --force --detach "$commit"
    git -C "$copia" clean -ffdxq
    echo "$(basename "$copia"): $rif -> $(git -C "$copia" log -1 --format='%h %s')"
}

fase "Copie Linux dei repository"
mkdir -p "$lavoro"
aggiorna_copia "$repo_immagine" "$lavoro/tumas-image" "$rif_immagine"
aggiorna_copia "$repo_grafica" "$lavoro/tumas-artwork" "$rif_grafica"
aggiorna_copia "$repo_strumenti" "$lavoro/tumas-strumenti" "$rif_strumenti"

cd "$lavoro/tumas-image"
# shellcheck source=/dev/null
source image-template.env
base="$(awk 'toupper($1) == "FROM" { ultima = $2 } END { print ultima }' Containerfile)"
commit="$(git rev-parse HEAD | cut -c1-7)"

if (( immagine_locale )); then
    fase "Grafica (scripts/prepara-grafica.sh)"
    scripts/prepara-grafica.sh "$lavoro/tumas-artwork"

    fase "Strumenti (scripts/prepara-strumenti.sh)"
    scripts/prepara-strumenti.sh "$lavoro/tumas-strumenti" HEAD

    fase "Immagine (just build)"
    just build
    immagine="localhost/${IMAGE_NAME}:${DEFAULT_TAG}"
    digest="$(podman image inspect --format '{{.Digest}}' "$immagine")"
    if [[ -z $digest ]]; then
        digest="$(podman image inspect --format '{{.Id}}' "$immagine")"
    fi
    origine="costruita in locale"
else
    fase "Immagine pubblicata dalla CI"
    riferimento="$(python3 -I "$radice_avvio/scripts/immagine-pubblicata.py" "$REPO_ORGANIZATION" "$IMAGE_NAME" "$DEFAULT_TAG" "$commit")"
    if ! podman pull --quiet "$riferimento"; then
        echo "Impossibile scaricare $riferimento. Aspetta che la CI pubblichi il tag o usa --immagine-locale." >&2
        exit 1
    fi
    if ! digest="$(podman image inspect --format '{{.Digest}}' "$riferimento")" || [[ -z $digest ]]; then
        echo "Impossibile ottenere il digest dell'immagine pubblicata $riferimento." >&2
        exit 1
    fi
    immagine="$riferimento@$digest"
    origine="pubblicata dalla CI"
fi

fase "ISO (bootc-image-builder)"
rm -rf output
mkdir -p output
# Stessi argomenti di "just build-iso" (_build-bib nel Justfile), ma senza -it,
# che senza un terminale dà solo avvisi, e con l'avanzamento dettagliato, che
# nel log si legge meglio delle barre.
podman run \
    --rm \
    --privileged \
    --pull=newer \
    --net=host \
    --security-opt label=type:unconfined_t \
    -v "$PWD/disk_config/iso.toml":/config.toml:ro \
    -v "$PWD/output":/output \
    -v /var/lib/containers/storage:/var/lib/containers/storage \
    "$BIB_IMAGE" \
    --type iso \
    --use-librepo=True \
    --rootfs=btrfs \
    --progress=verbose \
    "$immagine"

iso=output/bootiso/install.iso
if [[ ! -s $iso ]]; then
    echo "bootc-image-builder non ha prodotto $iso." >&2
    exit 1
fi

fase "Ritocco della ISO (scripts/windows/ritocca-iso.sh)"
# bootc-image-builder prende nome e versione da os-release (ID=fedora,
# VERSION_ID=45). Il ritocco mette l'etichetta Tumas-S-dvd-x86_64-<versione>,
# la versione di Tumas OS nel menu e nell'installatore e la grafica di Anaconda.
# Script e grafica vengono dal commit costruito: la grafica la genera
# tumas-artwork e build.sh la mette in /usr/share/tumas/installatore. Con un
# commit che non li ha, la ISO resta com'è e lo si scrive nel .txt.
rm -rf output/grafica-anaconda
mkdir -p output/grafica-anaconda
grafica_ok=0
contenitore="$(podman create "$immagine" /usr/bin/true)"
podman cp "$contenitore:/usr/share/tumas/installatore/." output/grafica-anaconda/ && grafica_ok=1
podman rm "$contenitore" > /dev/null
if (( grafica_ok )) && [[ -f scripts/windows/ritocca-iso.sh ]]; then
    if ! bash scripts/windows/ritocca-iso.sh "$iso" output/bootiso/tumas.iso \
        "$VERSIONE_TUMAS" output/grafica-anaconda; then
        echo "Il ritocco della ISO non è riuscito (vedi sopra). La ISO di bootc-image-builder è in $PWD/$iso." >&2
        exit 1
    fi
    iso=output/bootiso/tumas.iso
    ritocco="fatto (etichetta, menu e installatore con la versione ${VERSIONE_TUMAS}, grafica di Anaconda, somma MD5)"
else
    echo "ATTENZIONE: nel commit mancano la grafica dell'installatore o scripts/windows/ritocca-iso.sh." >&2
    echo "La ISO resta come la fa bootc-image-builder, con l'etichetta e la versione di Fedora." >&2
    ritocco="non fatto (commit senza grafica dell'installatore o senza scripts/windows/ritocca-iso.sh)"
fi

fase "Copia su Windows"
# L'etichetta vale per esempio "0.4.2.AAAAMMGG": versione e data della costruzione.
versione="$(podman image inspect --format '{{ index .Labels "org.opencontainers.image.version" }}' "$immagine")"
data="${versione##*.}"
[[ $data =~ ^[0-9]{8}$ ]] || data="$(date -u +%Y%m%d)"
nome="${IMAGE_NAME}-${VERSIONE_TUMAS}-${data}-${commit}-x86_64.iso"

somma="$(sha256sum "$iso" | cut -d' ' -f1)"
cp "$iso" "$uscita/$nome.parziale"
copiata="$(sha256sum "$uscita/$nome.parziale" | cut -d' ' -f1)"
if [[ $copiata != "$somma" ]]; then
    rm -f "$uscita/$nome.parziale"
    echo "La copia su Windows non corrisponde all'originale (SHA256 diverso)." >&2
    exit 1
fi
mv -f "$uscita/$nome.parziale" "$uscita/$nome"
printf '%s  %s\n' "$somma" "$nome" > "$uscita/$nome.sha256"
if ! avvisi="$(
    cd -- "$radice_avvio" && python3 -I scripts/avvisi-costruzione.py "$log"
)"; then
    avvisi="Avvisi noti: non verificati (analisi del log non riuscita)"
fi
{
    echo "ISO: $nome"
    echo "SHA256: $somma"
    echo "Dimensione: $(stat -c %s "$iso") byte"
    echo "Etichetta del volume: $(xorriso -indev "$iso" -pvd_info 2> /dev/null | sed -n 's/^Volume Id *: //p')"
    echo "Ritocco: $ritocco"
    echo "$avvisi"
    echo "Costruita: $(date -u '+%d/%m/%Y %H:%M') UTC"
    echo "tumas-image: $rif_immagine @ $(git log -1 --format='%H %s')"
    echo "Immagine: $(python3 -I "$radice_avvio/scripts/riferimento-immagine.py" "$immagine" "$digest") ($origine)"
    echo "tumas-artwork: $rif_grafica @ $(git -C "$lavoro/tumas-artwork" log -1 --format='%H %s')"
    echo "tumas-strumenti: $rif_strumenti @ $(git -C "$lavoro/tumas-strumenti" log -1 --format='%H %s')"
    digest_base="$(podman image inspect --format '{{.Digest}}' "$base" 2>/dev/null)" || digest_base='?'
    echo "Immagine base: $(python3 -I "$radice_avvio/scripts/riferimento-immagine.py" "$base" "$digest_base")"
    echo "bootc-image-builder: $(python3 -I "$radice_avvio/scripts/riferimento-immagine.py" "$BIB_IMAGE" "$(podman image inspect --format '{{.Digest}}' "$BIB_IMAGE")")"
} > "$uscita/$nome.txt"

# La ISO è al sicuro su Windows: libero lo spazio nella distro, comprese le
# immagini delle costruzioni precedenti rimaste senza nome.
rm -rf output
podman image prune --force > /dev/null

fase "Fatto"
echo "ISO: $uscita/$nome"
echo "SHA256: $somma"
