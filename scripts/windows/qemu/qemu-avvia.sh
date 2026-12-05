#!/usr/bin/env bash
# Prova una ISO di Tumas OS con QEMU + OVMF (Secure Boot) nella distro WSL
# di costruzione, quando non si può accendere la VM in VMware (UAC).
# Uso (come root in TumasOS-build):
#   qemu-avvia.sh prepara <ISO>  copia la ISO, la verifica con <ISO>.sha256 e prepara disco da 64 GiB e variabili EFI
#   qemu-avvia.sh avvia          accende la VM, da lanciare in background. VNC su 127.0.0.1:5972
#   qemu-avvia.sh stato          controlla se QEMU è attivo e VNC è in ascolto
#   qemu-avvia.sh togli          rimuove la cartella di prova (solo a QEMU spento)
# Per spegnere la VM: qemu-spegni.sh. Per installare i pacchetti: qemu-prepara.sh.
set -euo pipefail
d=/root/qemu-prova
ovmf=/usr/share/edk2/ovmf

qemu_attivo() { pgrep -f '^qemu-system-x86_64 ' > /dev/null; }

# File della password VNC (mai stampata): lo legge direttamente QEMU. Lo crea
# scripts/windows/vnc/prepara-vnc.ps1 in %USERPROFILE%\.tumasos\vnc-password.txt;
# TUMAS_PAROLA_VNC indica un altro percorso, visto da WSL.
parola_vnc=
trova_parola_vnc() {
    local profilo
    parola_vnc=${TUMAS_PAROLA_VNC:-}
    if [[ -z $parola_vnc ]]; then
        profilo=$(cd /mnt/c && /mnt/c/Windows/System32/cmd.exe /d /c 'echo %USERPROFILE%' 2> /dev/null | tr -d '\r') || true
        [[ $profilo =~ ^[A-Za-z]:\\ ]] || { echo "profilo di Windows non trovato: imposta TUMAS_PAROLA_VNC" >&2; exit 1; }
        parola_vnc="$(wslpath -u "$profilo")/.tumasos/vnc-password.txt"
    fi
    [[ -r $parola_vnc ]] || { echo "manca il file della password VNC: prima scripts/windows/vnc/prepara-vnc.ps1" >&2; exit 1; }
}

prepara() {
    local iso=${1:-} sha_atteso
    [[ -n $iso && -f $iso ]] || { echo "Uso: $0 prepara <ISO, per esempio /mnt/d/TumasOS/output/tumas-os-...-x86_64.iso>" >&2; exit 2; }
    [[ -f $iso.sha256 ]] || { echo "manca $iso.sha256" >&2; exit 1; }
    trova_parola_vnc
    [[ ! -e $d ]] || { echo "$d esiste già: per una prova nuova prima '$0 togli'" >&2; exit 1; }
    read -r sha_atteso _ < "$iso.sha256"
    [[ $sha_atteso =~ ^[0-9a-f]{64}$ ]] || { echo "somma non valida in $iso.sha256" >&2; exit 1; }
    mkdir -p "$d"
    cp "$iso" "$d/tumas.iso.part"
    echo "$sha_atteso  $d/tumas.iso.part" | sha256sum -c --quiet
    mv "$d/tumas.iso.part" "$d/tumas.iso"
    echo "ISO copiata e verificata"
    qemu-img create -q -f qcow2 "$d/disco.qcow2" 64G
    cp "$ovmf/OVMF_VARS.secboot.fd" "$d/vars.fd"
    ls -la "$d"
}

avvia() {
    [[ -f $d/tumas.iso && -f $d/disco.qcow2 && -f $d/vars.fd ]] || { echo "prima: $0 prepara <ISO>" >&2; exit 1; }
    ! qemu_attivo || { echo "QEMU è già acceso" >&2; exit 1; }
    trova_parola_vnc
    # Prova prima il disco, poi il CD. Con il disco vuoto parte
    # l'installatore, dopo l'installazione parte il sistema.
    exec qemu-system-x86_64 \
        -name tumas-prova \
        -machine q35,smm=on,accel=kvm \
        -global driver=cfi.pflash01,property=secure,value=on \
        -global ICH9-LPC.disable_s3=1 \
        -cpu host -smp 4 -m 6144 \
        -drive if=pflash,format=raw,unit=0,readonly=on,file="$ovmf/OVMF_CODE.secboot.fd" \
        -drive if=pflash,format=raw,unit=1,file="$d/vars.fd" \
        -drive if=none,id=disco,format=qcow2,file="$d/disco.qcow2" \
        -device ide-hd,drive=disco,bus=ide.0,bootindex=0 \
        -drive if=none,id=cd0,media=cdrom,readonly=on,file="$d/tumas.iso" \
        -device ide-cd,drive=cd0,bus=ide.1,bootindex=1 \
        -netdev user,id=rete0 -device virtio-net-pci,netdev=rete0 \
        -device qemu-xhci -device usb-tablet \
        -device VGA,vgamem_mb=64 \
        -object secret,id=vncpw,file="$parola_vnc" \
        -vnc 127.0.0.1:72,password-secret=vncpw \
        -monitor unix:"$d/monitor.sock",server=on,wait=off \
        -serial file:"$d/seriale.log" \
        -display none
}

stato() {
    pgrep -a -f '^qemu-system-x86_64 ' || echo "QEMU non attivo"
    ss -ltnp 2>/dev/null | grep -E ':5972\b' || echo "nessun ascolto su 5972"
    [[ -e $d ]] && ls -la "$d" || echo "$d assente"
}

togli() {
    ! qemu_attivo || { echo "QEMU è acceso: prima qemu-spegni.sh" >&2; exit 1; }
    rm -rf -- "$d"
    echo "tolta: $d"
}

case "${1:-}" in
    prepara) prepara "${2:-}" ;;
    avvia) avvia ;;
    stato) stato ;;
    togli) togli ;;
    *) echo "Uso: $0 prepara <ISO> | avvia | stato | togli" >&2; exit 2 ;;
esac
