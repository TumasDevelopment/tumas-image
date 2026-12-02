<#
.SYNOPSIS
    Crea in VMware Workstation una macchina virtuale per provare la ISO di Tumas OS.

.DESCRIPTION
    La VM imita un PC x86_64 recente: firmware UEFI con Secure Boot, disco SATA
    vuoto, lettore SATA con la ISO, rete NAT (vmxnet3), USB 3, audio e
    accelerazione 3D. Il file .vmx è scritto per intero da questo script, quindi
    si può leggere e confrontare.

    Il disco è SATA e non NVMe: con VMware Workstation sopra Hyper-V il
    controller NVMe virtuale perde gli interrupt durante l'installazione
    ("I/O timeout, completion polled" ogni 30 secondi) e l'installatore resta
    quasi fermo.

    Prima di usarla, la ISO viene verificata con il suo file .sha256, se c'è.
    Con -Avvia la VM si accende in VMware Workstation e parte l'installatore
    (Anaconda): si sceglie il disco e si installa. Nome utente e password li
    chiede Plasma Setup al primo avvio del sistema installato.

.PARAMETER Iso
    ISO da provare. Predefinita: la più recente nella cartella "output" accanto ai
    repository, cioè quella prodotta da costruisci-iso.ps1.

.PARAMETER Nome
    Nome della VM, della sua cartella e dei suoi file. Predefinito: TumasOS-prova.

.PARAMETER Cartella
    Cartella che contiene le VM. Predefinita: "vm" accanto ai repository (per
    esempio D:\TumasOS\vm).

.PARAMETER Cpu
    Processori virtuali. Predefiniti: 4.

.PARAMETER MemoriaMB
    Memoria in MB, multiplo di 4. Predefinita: 8192.

.PARAMETER DiscoGB
    Dimensione del disco in GB. Il file cresce solo con l'uso. Predefinita: 64.

.PARAMETER SenzaSecureBoot
    Firmware UEFI senza Secure Boot, per capire se un problema di avvio dipende
    dalle firme.

.PARAMETER Sostituisci
    Se la VM esiste già, la cancella e la rifà da capo: il suo disco si perde.
    La VM deve essere spenta.

.PARAMETER Avvia
    Dopo averla creata, apre la VM in VMware Workstation e la accende
    (vmware.exe -x). VMware accende le VM solo ai membri del gruppo locale
    __vmware__ o a chi lo esegue come amministratore: se manca il permesso,
    lo script lo dice e spiega come aggiungerlo.

.EXAMPLE
    .\scripts\windows\crea-vm-vmware.ps1 -Avvia

.EXAMPLE
    .\scripts\windows\crea-vm-vmware.ps1 -Iso D:\TumasOS\output\tumas-os-0.1-20261202-4e2061c-x86_64.iso -Sostituisci -Avvia
#>
[CmdletBinding()]
param(
    [string]$Iso,
    [ValidatePattern('^[A-Za-z0-9][A-Za-z0-9._-]*$')]
    [string]$Nome = 'TumasOS-prova',
    [string]$Cartella,
    [ValidateRange(1, 64)]
    [int]$Cpu = 4,
    [ValidateRange(2048, 131072)]
    [int]$MemoriaMB = 8192,
    [ValidateRange(32, 2048)]
    [int]$DiscoGB = 64,
    [switch]$SenzaSecureBoot,
    [switch]$Sostituisci,
    [switch]$Avvia
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'comune.ps1')

if ($MemoriaMB % 4) { throw 'La memoria deve essere un multiplo di 4 MB.' }

$repoImmagine = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$radice = Split-Path $repoImmagine -Parent
if (-not $Cartella) { $Cartella = Join-Path $radice 'vm' }
$Cartella = [System.IO.Path]::GetFullPath($Cartella)

# --- VMware Workstation -----------------------------------------------------
$vmware = Get-CartellaVmware
if (-not $vmware) { throw 'Non trovo VMware Workstation: installalo (è gratuito) e rilancia.' }
$versioneVmware = Get-VersioneVmware $vmware
# La versione più recente dell'hardware virtuale che questo Workstation conosce.
$hardware = if ($versioneVmware -ge [version]'25.0') { 22 }
            elseif ($versioneVmware -ge [version]'17.5') { 21 }
            elseif ($versioneVmware -ge [version]'17.0') { 20 }
            else { throw "Serve VMware Workstation 17 o successivo (trovato $versioneVmware)." }
$vmrun = Join-Path $vmware 'vmrun.exe'
$vdiskmanager = Join-Path $vmware 'vmware-vdiskmanager.exe'

# --- Cartella della VM ------------------------------------------------------
# Questi controlli vengono prima della verifica della ISO, che richiede
# qualche secondo. La VM precedente si cancella solo dopo, se la ISO è buona.
$dir = Join-Path $Cartella $Nome
$vmx = Join-Path $dir "$Nome.vmx"
$daSostituire = Test-Path -LiteralPath $dir
if ($daSostituire) {
    if (-not $Sostituisci) {
        throw "La VM $dir esiste già. Per rifarla da capo usa -Sostituisci (il suo disco si perde)."
    }
    if (-not (Test-Path -LiteralPath $vmx)) {
        throw "$dir esiste ma non contiene $Nome.vmx: non la cancello. Scegli un altro -Nome o un'altra -Cartella."
    }
    $accese = & $vmrun -T ws list
    if ($LASTEXITCODE -ne 0) { throw "vmrun list non è riuscito (codice $LASTEXITCODE)." }
    if (@($accese | Where-Object { $_.Trim() -ieq $vmx }).Count) {
        throw "La VM $Nome è accesa: spegnila prima di sostituirla (vmrun -T ws stop `"$vmx`" soft)."
    }
    # Doppio controllo: accanto a una VM in uso VMware crea file di blocco (.lck).
    if (@(Get-ChildItem -LiteralPath $dir -Filter '*.lck' -Force -ErrorAction SilentlyContinue).Count) {
        throw "La VM $Nome sembra in uso: in $dir ci sono file di blocco .lck di VMware. Spegnila in Workstation prima di sostituirla. Se è già spenta e Workstation è chiuso, i .lck sono rimasti da un arresto anomalo: cancellali e rilancia."
    }
}

# --- ISO --------------------------------------------------------------------
if (-not $Iso) {
    $uscita = Join-Path $radice 'output'
    $ultima = $null
    if (Test-Path -LiteralPath $uscita) {
        $ultima = Get-ChildItem -LiteralPath $uscita -Filter '*.iso' -File |
            Where-Object { $_.Extension -eq '.iso' } |
            Sort-Object LastWriteTime -Descending | Select-Object -First 1
    }
    if (-not $ultima) {
        throw "Non trovo ISO in $uscita. Costruiscila con .\scripts\windows\costruisci-iso.ps1, oppure indica -Iso."
    }
    $Iso = $ultima.FullName
}
if (-not (Test-Path -LiteralPath $Iso -PathType Leaf)) { throw "Non trovo la ISO $Iso." }
$Iso = (Resolve-Path -LiteralPath $Iso).ProviderPath
$fileSomma = "$Iso.sha256"
if (Test-Path -LiteralPath $fileSomma) {
    Write-Host "Verifico lo SHA256 di $(Split-Path $Iso -Leaf)..."
    $attesa = ((Get-Content -LiteralPath $fileSomma -TotalCount 1) -split '\s+')[0].ToLowerInvariant()
    $calcolata = (Get-FileHash -LiteralPath $Iso -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($attesa -ne $calcolata) {
        throw "La ISO non corrisponde a $(Split-Path $fileSomma -Leaf): è rovinata o è stata cambiata. Rifai la costruzione."
    }
    Write-Host 'SHA256 corretto.'
} else {
    Write-Warning "Manca $(Split-Path $fileSomma -Leaf): non posso verificare la ISO."
}

# --- Nuova cartella della VM -----------------------------------------------
if ($daSostituire) {
    Write-Host "Cancello la VM precedente in $dir."
    Remove-Item -LiteralPath $dir -Recurse -Force
}
New-Item -ItemType Directory -Path $dir -Force | Out-Null

# --- Disco SATA -------------------------------------------------------------
# vmware-vdiskmanager non ha un tipo "sata": per i dischi SATA e NVMe si usa
# lsilogic, come fa VMware stesso. Tipo 0: un solo file, che cresce con l'uso.
$disco = "$Nome.vmdk"
& $vdiskmanager -c -s "${DiscoGB}GB" -a lsilogic -t 0 (Join-Path $dir $disco)
if ($LASTEXITCODE -ne 0) { throw "vmware-vdiskmanager non è riuscito a creare il disco (codice $LASTEXITCODE)." }

# --- File .vmx --------------------------------------------------------------
$secureBoot = if ($SenzaSecureBoot) { 'FALSE' } else { 'TRUE' }
$quando = Get-Date -Format 'dd/MM/yyyy HH:mm'
$righe = @(
    '.encoding = "UTF-8"'
    'config.version = "8"'
    "virtualHW.version = `"$hardware`""
    'virtualHW.productCompatibility = "hosted"'
    "displayName = `"$Nome`""
    # Nel .vmx "|0A" è un a capo.
    "annotation = `"Prova di Tumas OS, creata da crea-vm-vmware.ps1 il $quando.|0AISO: $(Split-Path $Iso -Leaf)`""
    'guestOS = "fedora-64"'
    # Firmware UEFI con Secure Boot, come sui PC recenti.
    'firmware = "efi"'
    "uefi.secureBoot.enabled = `"$secureBoot`""
    "nvram = `"$Nome.nvram`""
    "numvcpus = `"$Cpu`""
    "cpuid.coresPerSocket = `"$Cpu`""
    "memsize = `"$MemoriaMB`""
    # Bus PCI Express per rete e USB 3, come nelle VM create da Workstation.
    'pciBridge0.present = "TRUE"'
    foreach ($n in 4..7) {
        "pciBridge$n.present = `"TRUE`""
        "pciBridge$n.virtualDev = `"pcieRootPort`""
        "pciBridge$n.functions = `"8`""
    }
    'vmci0.present = "TRUE"'
    'hpet0.present = "TRUE"'
    # Grafica con accelerazione 3D (driver vmwgfx di Linux).
    'svga.present = "TRUE"'
    'mks.enable3d = "TRUE"'
    # Disco SATA vuoto e lettore SATA con la ISO, sullo stesso controller.
    'sata0.present = "TRUE"'
    'sata0:0.present = "TRUE"'
    "sata0:0.fileName = `"$disco`""
    'sata0:1.present = "TRUE"'
    'sata0:1.deviceType = "cdrom-image"'
    "sata0:1.fileName = `"$Iso`""
    'sata0:1.startConnected = "TRUE"'
    # Rete NAT di VMware (VMnet8).
    'ethernet0.present = "TRUE"'
    'ethernet0.connectionType = "nat"'
    'ethernet0.virtualDev = "vmxnet3"'
    'ethernet0.addressType = "generated"'
    'ethernet0.startConnected = "TRUE"'
    # USB 3 e audio HD.
    'usb.present = "TRUE"'
    'usb_xhci.present = "TRUE"'
    'sound.present = "TRUE"'
    'sound.virtualDev = "hdaudio"'
    'sound.fileName = "-1"'
    'sound.autodetect = "TRUE"'
    'floppy0.present = "FALSE"'
    # Nella VM gira open-vm-tools, che si aggiorna con il sistema.
    'tools.upgrade.policy = "manual"'
)
[System.IO.File]::WriteAllLines($vmx, [string[]]$righe, (New-Object System.Text.UTF8Encoding $false))

$firmware = if ($SenzaSecureBoot) { 'UEFI senza Secure Boot' } else { 'UEFI con Secure Boot' }
Write-Host ''
Write-Host "VM creata: $vmx"
Write-Host "  hardware virtuale $hardware, $firmware, $Cpu vCPU, $MemoriaMB MB, disco SATA da $DiscoGB GB, rete NAT"
Write-Host "  ISO: $Iso"

$vmwareExe = Join-Path $vmware 'vmware.exe'
if ($Avvia) {
    if ((Get-AccessoVmware) -eq 'no') { Write-Warning (Get-AiutoAccessoVmware) }
    # vmware.exe -x apre la VM in Workstation e la accende. Non si usa vmrun:
    # passa dal servizio di autorizzazione di VMware e, quando fallisce, dice
    # solo "Unknown error".
    try {
        Start-Process -FilePath $vmwareExe -ArgumentList '-x', "`"$vmx`""
    } catch {
        # Succede anche quando Workstation è impostato per partire come
        # amministratore e alla richiesta di Windows (UAC) si risponde No.
        throw "VMware Workstation non si è aperto ($($_.Exception.Message.Trim().TrimEnd('.'))). Se Windows chiede il permesso di amministratore, rispondi Sì; oppure apri la VM da Workstation: $vmx"
    }
    Write-Host "VMware Workstation si apre e accende la VM: parte l'installatore."
} else {
    Write-Host 'Per accenderla: aprila in VMware Workstation (File > Apri), oppure'
    Write-Host "  & `"$vmwareExe`" -x `"$vmx`""
}
Write-Host ''
Write-Host "Nell'installatore scegli il disco e installa. Nome utente e password li chiede Plasma Setup al primo avvio."
