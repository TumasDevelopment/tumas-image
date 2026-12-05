#!/usr/bin/env bash
# Prepara QEMU + OVMF (Secure Boot) nella distro WSL di costruzione per le
# prove quando non si può accendere la VM in VMware.
set -euo pipefail
pacchetti=(qemu-system-x86-core qemu-img edk2-ovmf)
if ! rpm -q "${pacchetti[@]}" > /dev/null 2>&1; then
    dnf -y install "${pacchetti[@]}" 2>&1 | tail -n 4
fi
rpm -q "${pacchetti[@]}"
echo '--- firmware'
ls -la /usr/share/edk2/ovmf/ | grep -iE 'secboot|4M' || true
echo '--- device'
qemu-system-x86_64 -device help 2>/dev/null | grep -E '"(usb-tablet|qemu-xhci|e1000e|virtio-net-pci|VGA|ide-hd|ide-cd)"' || true
echo '--- kvm'
ls -la /dev/kvm
echo '--- ISO nella distro'
ls -la /root/TumasOS/tumas-image/output/bootiso/ 2>/dev/null || echo 'nessuna'
echo '--- memoria e disco'
free -g | head -2
df -h /root | tail -1
