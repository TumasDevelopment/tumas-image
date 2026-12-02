#!/usr/bin/env bash
# Costruisce la ISO x86_64 di Tumas OS nella distro WSL di costruzione.
# Di solito lo lancia scripts/windows/costruisci-iso.ps1, come root.
#
# Uso: costruisci-iso.sh <tumas-image> <tumas-artwork> <uscita> [rif. immagine] [rif. grafica]
#   <tumas-image>, <tumas-artwork>: i repository di Windows visti da WSL (/mnt/d/...)
#   <uscita>: cartella in cui copiare la ISO, anche questa su Windows
#   riferimenti: ramo, tag o commit da costruire (predefinito: main)
#
# Si costruisce su copie Linux dei repository, in /root/TumasOS: sui file di
# Windows si perderebbero i permessi Unix e i fine riga. Si usano solo i commit
# salvati: le modifiche non salvate nei repository di Windows restano fuori.
set -euo pipefail

repo_immagine="${1:?indica il repository tumas-image}"
repo_grafica="${2:?indica il repository tumas-artwork}"
uscita="${3:?indica la cartella di uscita}"
rif_immagine="${4:-main}"
rif_grafica="${5:-main}"
lavoro=/root/TumasOS

if [[ $EUID -ne 0 ]]; then
    echo "Va eseguito come root: bootc-image-builder vuole Podman con privilegi di root." >&2
    exit 1
fi

mkdir -p "$uscita/log"
log="$uscita/log/costruzione-$(date +%Y%m%d-%H%M%S).log"
exec > >(tee -a "$log") 2>&1
echo "Log completo: $log"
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

cd "$lavoro/tumas-image"
# shellcheck source=/dev/null
source image-template.env
immagine="localhost/${IMAGE_NAME}:${DEFAULT_TAG}"
base="$(awk 'toupper($1) == "FROM" { ultima = $2 } END { print ultima }' Containerfile)"

fase "Grafica (scripts/prepara-grafica.sh)"
scripts/prepara-grafica.sh "$lavoro/tumas-artwork"

fase "Immagine (just build)"
just build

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

fase "Copia su Windows"
# L'etichetta vale per esempio "0.1.20261202": versione e data della costruzione.
versione="$(podman image inspect --format '{{ index .Labels "org.opencontainers.image.version" }}' "$immagine")"
data="${versione##*.}"
[[ $data =~ ^[0-9]{8}$ ]] || data="$(date -u +%Y%m%d)"
nome="${IMAGE_NAME}-${VERSIONE_TUMAS}-${data}-$(git rev-parse --short HEAD)-x86_64.iso"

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
{
    echo "ISO: $nome"
    echo "SHA256: $somma"
    echo "Dimensione: $(stat -c %s "$iso") byte"
    echo "Costruita: $(date -u '+%d/%m/%Y %H:%M') UTC"
    echo "tumas-image: $rif_immagine @ $(git log -1 --format='%H %s')"
    echo "tumas-artwork: $rif_grafica @ $(git -C "$lavoro/tumas-artwork" log -1 --format='%H %s')"
    echo "Immagine base: $base @ $(podman image inspect --format '{{.Digest}}' "$base" 2>/dev/null || echo '?')"
    echo "bootc-image-builder: $BIB_IMAGE @ $(podman image inspect --format '{{.Digest}}' "$BIB_IMAGE")"
} > "$uscita/$nome.txt"

# La ISO è al sicuro su Windows: libero lo spazio nella distro, comprese le
# immagini delle costruzioni precedenti rimaste senza nome.
rm -rf output
podman image prune --force > /dev/null

fase "Fatto"
echo "ISO: $uscita/$nome"
echo "SHA256: $somma"
