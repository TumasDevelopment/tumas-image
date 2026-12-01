-- Crea in UTM una macchina virtuale ARM64 con il disco di Tumas OS.
-- Uso: osascript scripts/crea-vm-utm.applescript /percorso/assoluto/disk.qcow2
-- UTM copia il disco dentro la macchina virtuale: il file originale resta dov'è.
-- La prima volta macOS chiede il permesso di controllare UTM.

on run argv
	if (count of argv) is not 1 then error "Indica il percorso assoluto del disco qcow2."
	set disco to POSIX file (item 1 of argv)
	-- L'importazione del disco (diversi GB) può superare i 2 minuti predefiniti.
	with timeout of 900 seconds
		tell application "UTM"
			set vm to make new virtual machine with properties {backend:qemu, configuration:{name:"Tumas OS (ARM, prova)", notes:"Tumas OS 0.1 Alpha costruita da tumas-image con scripts/costruisci-vm.sh. Utente: tumas (password in ~/.tumasos/vm-password.txt).", architecture:"aarch64", memory:6144, cpu cores:4, hypervisor:true, uefi:true, drives:{{source:disco}}, displays:{{hardware:"virtio-gpu-gl-pci"}}}}
			return id of vm
		end tell
	end timeout
end run
