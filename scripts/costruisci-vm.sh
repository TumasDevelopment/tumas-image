#!/usr/bin/env bash
# Costruisce Tumas OS per l'architettura del Mac (ARM64) e ne ricava un disco
# qcow2 da avviare in UTM. Serve la macchina Podman in modalità rootful.
#
# Uso: scripts/costruisci-vm.sh
# Risultato: output/qcow2/disk.qcow2
#
# Il disco contiene l'utente di prova "tumas" (amministratore). La password è
# generata a caso alla prima esecuzione e salvata in ~/.tumasos/vm-password.txt.
set -euo pipefail
cd "$(dirname "$0")/.."

# shellcheck source=/dev/null
source image-template.env
immagine="localhost/${IMAGE_NAME}:${DEFAULT_TAG}"

scripts/prepara-grafica.sh
# --pull=always: con --pull=newer una base che non si scarica viene
# sostituita in silenzio dalla copia locale. Meglio fermarsi con un errore.
podman build --pull=always \
    --build-arg VERSIONE_TUMAS="$VERSIONE_TUMAS" \
    --build-arg DATA_BUILD="$(date -u +%Y%m%d)" \
    --tag "$immagine" .

# Configurazione del disco con l'utente di prova. Resta fuori dal repository.
install -d -m 700 "$HOME/.tumasos"
password_file="$HOME/.tumasos/vm-password.txt"
if [[ ! -s "$password_file" ]]; then
    # "|| true": tr esce per SIGPIPE quando head ha letto abbastanza, e con
    # pipefail questo fermerebbe lo script.
    nuova_password="$(LC_ALL=C tr -dc 'A-HJ-NP-Za-km-z2-9' < /dev/urandom | head -c 16 || true)"
    (umask 077; printf '%s\n' "$nuova_password" > "$password_file")
fi
configurazione="$(mktemp "$HOME/.tumasos/disco-XXXXXX.toml")"
trap 'rm -f "$configurazione"' EXIT
cat disk_config/disk.toml > "$configurazione"
cat >> "$configurazione" << EOF

[[customizations.user]]
name = "tumas"
password = "$(cat "$password_file")"
groups = ["wheel"]
EOF

mkdir -p output
podman run \
    --rm \
    --privileged \
    --pull=newer \
    --security-opt label=type:unconfined_t \
    -v "$configurazione":/config.toml:ro \
    -v "$PWD/output":/output \
    -v /var/lib/containers/storage:/var/lib/containers/storage \
    "$BIB_IMAGE" \
    --type qcow2 \
    --rootfs btrfs \
    --use-librepo=True \
    "$immagine"

echo
echo "Disco pronto: $PWD/output/qcow2/disk.qcow2"
echo "Utente: tumas  ·  password in $password_file"
