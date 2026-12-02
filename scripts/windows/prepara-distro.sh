#!/usr/bin/env bash
# Configura e verifica la distro WSL in cui si costruisce Tumas OS (Fedora 45).
# Di solito lo lancia scripts/windows/prepara-ambiente.ps1, come root.
#
# Uso: prepara-distro.sh configura   scrive /etc/wsl.conf e installa gli strumenti
#      prepara-distro.sh verifica    controlla systemd, Podman e loop device
#
# "configura" esce con 0 se la distro è pronta così com'è, e con 100 se
# /etc/wsl.conf è cambiato: in quel caso la distro va riavviata
# (wsl --terminate <distro>) prima di "verifica". Si può rilanciare quante volte
# si vuole.
set -euo pipefail

if [[ $EUID -ne 0 ]]; then
    echo "Va eseguito come root." >&2
    exit 1
fi

# La stessa immagine della prima fase del Containerfile: scaricarla qui non è
# tempo perso.
immagine_prova=registry.fedoraproject.org/fedora:45

configura() {
    # shellcheck source=/dev/null
    source /etc/os-release
    if [[ ${ID:-} != fedora ]]; then
        echo "La distro non è Fedora (${PRETTY_NAME:-sconosciuta}): questi script sono scritti per Fedora." >&2
        exit 1
    fi
    echo "Distro: $PRETTY_NAME"

    local nuovo
    nuovo="$(mktemp)"
    cat > "$nuovo" <<'EOF'
# Distro WSL dedicata alla costruzione di Tumas OS
# (scritto da scripts/windows/prepara-distro.sh di tumas-image).
# Opzioni: https://learn.microsoft.com/windows/wsl/wsl-config#wslconf
[boot]
systemd=true

[user]
# Si costruisce come root: bootc-image-builder vuole Podman con privilegi di root.
default=root

[interop]
# Niente programmi di Windows nel PATH: la costruzione usa solo strumenti Linux.
appendWindowsPath=false
EOF
    local riavvio=0
    if [[ -f /etc/wsl.conf && "$(< /etc/wsl.conf)" == "$(< "$nuovo")" ]]; then
        rm -f "$nuovo"
        echo "/etc/wsl.conf è già a posto."
    else
        install -m 644 "$nuovo" /etc/wsl.conf
        rm -f "$nuovo"
        echo "/etc/wsl.conf scritto: vale dal prossimo riavvio della distro."
        riavvio=1
    fi

    # podman e just per "just build" e bootc-image-builder, git per le copie dei
    # repository, jq per il Justfile; xorriso, mtools, cpio, gzip, squashfs-tools,
    # isomd5sum, util-linux (blkid) e diffutils (cmp) per ritoccare e controllare
    # la ISO (ritocca-iso.sh); gli altri per gli script.
    local pacchetti=(podman just git-core jq xorriso mtools cpio gzip squashfs-tools
                     isomd5sum util-linux diffutils tar gawk findutils which)
    if rpm -q "${pacchetti[@]}" > /dev/null 2>&1; then
        echo "Strumenti già installati."
    else
        echo "Installo gli strumenti:"
        dnf -y install "${pacchetti[@]}"
        dnf clean all > /dev/null
    fi

    if (( riavvio )); then
        exit 100
    fi
}

verifica() {
    local problemi=0

    controlla() {
        local descrizione="$1"
        shift
        if "$@"; then
            echo "  ok  $descrizione"
        else
            echo "  NO  $descrizione"
            problemi=$((problemi + 1))
        fi
    }
    systemd_avviato() { [[ $(cat /proc/1/comm) == systemd ]]; }
    path_senza_windows() { [[ ":$PATH:" != *:/mnt/* ]]; }
    strumenti_presenti() {
        local s mancanti=()
        for s in podman just git jq xorriso mtype mcopy mdir mdel cpio gzip unsquashfs \
                 implantisomd5 checkisomd5 blkid cmp tar awk find which; do
            command -v "$s" > /dev/null || mancanti+=("$s")
        done
        (( ${#mancanti[@]} == 0 )) || { echo "      mancano: ${mancanti[*]}"; return 1; }
    }
    podman_rootful() {
        local stato
        stato="$(podman info --format '{{.Store.GraphDriverName}} {{.Host.CgroupsVersion}}')" || return 1
        [[ $stato == "overlay v2" ]] || { echo "      podman info: $stato (atteso: overlay v2)"; return 1; }
    }
    contenitore_avviabile() {
        podman pull --quiet "$immagine_prova" > /dev/null && podman run --rm "$immagine_prova" true
    }
    # bootc-image-builder monta immagini di file system attraverso i loop device.
    loop_device() {
        podman run --rm --privileged "$immagine_prova" bash -c \
            'truncate -s 64M /tmp/prova.img && l=$(losetup -f --show /tmp/prova.img) && losetup -d "$l"'
    }

    echo "Controlli:"
    controlla "systemd avviato (wsl.conf letto)" systemd_avviato
    controlla "PATH senza programmi di Windows" path_senza_windows
    controlla "strumenti installati" strumenti_presenti
    controlla "Podman da root con overlay e cgroup v2" podman_rootful
    controlla "avvio di un contenitore ($immagine_prova)" contenitore_avviabile
    controlla "loop device in un contenitore privilegiato" loop_device

    echo "Versioni: $(podman --version), $(just --version), $(git --version)"
    if (( problemi )); then
        echo "Verifica non riuscita: $problemi controlli falliti." >&2
        exit 1
    fi
    echo "Distro pronta per costruire Tumas OS."
}

case "${1:-}" in
    configura) configura ;;
    verifica) verifica ;;
    *)
        echo "Uso: $0 configura|verifica" >&2
        exit 2
        ;;
esac
