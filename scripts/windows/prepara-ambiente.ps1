<#
.SYNOPSIS
    Prepara questo PC Windows per costruire la ISO di Tumas OS e provarla in VMware.

.DESCRIPTION
    1. Controlla WSL: serve la versione 2.4.4 o successiva.
    2. Se manca, installa la distro di costruzione: Fedora 45 dal catalogo di WSL,
       con il nome e nella cartella indicati. Toglie la richiesta di creare un
       utente al primo avvio: si lavora come root, perché bootc-image-builder
       vuole Podman con privilegi di root.
    3. La configura con scripts/windows/prepara-distro.sh: systemd, root come
       utente predefinito, niente programmi di Windows nel PATH, Podman, just,
       git e pochi altri strumenti.
    4. La riavvia, solo se la configurazione è cambiata, e controlla systemd,
       Podman e i loop device.
    5. Controlla VMware Workstation, la sua rete NAT e il permesso di accendere
       le VM (gruppo __vmware__), che servono per provare la ISO.
    Si può rilanciare: rifà la configurazione e i controlli, senza reinstallare.
    Non chiede i diritti di amministratore, se WSL è già installato.

.PARAMETER Distro
    Nome della distro WSL. Predefinito: TumasOS-build.

.PARAMETER Posizione
    Cartella del disco virtuale della distro, usata solo quando la si installa.
    Predefinita: "wsl\<Distro>" accanto ai repository (per esempio
    D:\TumasOS\wsl\TumasOS-build). Il disco cresce con le costruzioni: meglio
    un disco con qualche decina di GB liberi.

.PARAMETER Immagine
    Distro del catalogo di WSL da installare (elenco: wsl --list --online).
    Predefinita: FedoraLinux-45.

.EXAMPLE
    .\scripts\windows\prepara-ambiente.ps1
#>
[CmdletBinding()]
param(
    [string]$Distro = 'TumasOS-build',
    [string]$Posizione,
    [string]$Immagine = 'FedoraLinux-45'
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'comune.ps1')

$repoImmagine = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$cartella = Split-Path $repoImmagine -Parent
if (-not $Posizione) { $Posizione = Join-Path $cartella "wsl\$Distro" }
$Posizione = [System.IO.Path]::GetFullPath($Posizione)
$script = Get-ScriptWsl (Join-Path $PSScriptRoot 'prepara-distro.sh')

# --- 1. WSL ---------------------------------------------------------------
Write-Host '== WSL'
if (-not (Get-Command wsl.exe -ErrorAction SilentlyContinue)) {
    throw 'WSL non è installato. Installalo da un PowerShell di amministratore con "wsl --install --no-distribution", riavvia il PC e rilancia questo script.'
}
# La prima riga di "wsl --version" contiene la versione di WSL, in ogni lingua.
$righe = & wsl.exe --version
$versione = $null
if ($LASTEXITCODE -eq 0) {
    foreach ($riga in $righe) {
        if (($riga -replace "`0", '') -match '(\d+)\.(\d+)\.(\d+)') {
            $versione = [version]"$($Matches[1]).$($Matches[2]).$($Matches[3])"
            break
        }
    }
}
if (-not $versione -or $versione -lt [version]'2.4.4') {
    throw 'Serve WSL 2.4.4 o successivo. Aggiornalo con "wsl --update" (se WSL manca del tutto: "wsl --install --no-distribution" da amministratore) e rilancia.'
}
Write-Host "WSL $versione"

# --- 2. Distro --------------------------------------------------------------
Write-Host ''
Write-Host "== Distro $Distro"
if (Test-DistroWsl $Distro) {
    Write-Host 'Già installata: la configuro di nuovo e la verifico.'
} else {
    if ((Test-Path -LiteralPath $Posizione) -and
        (Get-ChildItem -LiteralPath $Posizione -Force | Select-Object -First 1)) {
        throw "La cartella $Posizione esiste già e non è vuota: indicane un'altra con -Posizione."
    }
    Write-Host "Installo $Immagine come $Distro in $Posizione."
    & wsl.exe --install $Immagine --name $Distro --location $Posizione --no-launch
    if ($LASTEXITCODE -ne 0) {
        throw "Installazione della distro non riuscita (codice $LASTEXITCODE)."
    }
}

$chiave = Get-ChildItem 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Lxss' |
    Where-Object { $_.GetValue('DistributionName') -eq $Distro } |
    Select-Object -First 1
if (-not $chiave) { throw "Non trovo la distro $Distro nel registro di WSL." }
if ($chiave.GetValue('Version') -ne 2) {
    throw "La distro $Distro usa WSL 1: serve WSL 2 (wsl --set-version $Distro 2)."
}
# Niente richiesta di creare un utente al primo avvio: si lavora come root.
Set-ItemProperty -LiteralPath $chiave.PSPath -Name RunOOBE -Value 0 -Type DWord

$disco = [System.IO.Path]::GetPathRoot([string]$chiave.GetValue('BasePath'))
if ($disco -match '^[A-Za-z]:\\$') {
    $liberoGB = [math]::Floor((New-Object System.IO.DriveInfo $disco).AvailableFreeSpace / 1GB)
    Write-Host "Spazio libero su ${disco}: $liberoGB GB"
    if ($liberoGB -lt 60) {
        Write-Warning "Su $disco restano $liberoGB GB: la distro tiene immagini e file temporanei della costruzione, che occupano qualche decina di GB."
    }
}

# --- 3. Configurazione ------------------------------------------------------
Write-Host ''
Write-Host '== Configurazione (prepara-distro.sh configura)'
& wsl.exe --distribution $Distro --user root -- bash $script configura
switch ($LASTEXITCODE) {
    0 { }
    100 {
        # wsl.conf è cambiato: vale solo dopo un riavvio della distro.
        Write-Host "Riavvio la distro per applicare /etc/wsl.conf."
        & wsl.exe --terminate $Distro
        if ($LASTEXITCODE -ne 0) { throw "Non riesco a fermare la distro $Distro (codice $LASTEXITCODE)." }
    }
    default { throw "Configurazione della distro non riuscita (codice $LASTEXITCODE)." }
}

# --- 4. Verifica ------------------------------------------------------------
Write-Host ''
Write-Host '== Verifica (prepara-distro.sh verifica)'
& wsl.exe --distribution $Distro --user root -- bash $script verifica
if ($LASTEXITCODE -ne 0) { throw 'La verifica della distro ha trovato problemi: vedi sopra.' }

# --- 5. VMware Workstation --------------------------------------------------
Write-Host ''
Write-Host '== VMware Workstation'
$vmware = Get-CartellaVmware
if (-not $vmware) {
    Write-Warning 'VMware Workstation non è installato. Serve solo per provare la ISO (crea-vm-vmware.ps1); è gratuito anche per uso commerciale e si scarica dal sito di Broadcom.'
} else {
    $versioneVmware = Get-VersioneVmware $vmware
    Write-Host "VMware Workstation $versioneVmware in $vmware"
    if ($versioneVmware -lt [version]'17.0') {
        Write-Warning 'Per la VM di prova serve VMware Workstation 17 o successivo.'
    }
    # Senza questi servizi la VM di prova non ha rete (NAT su VMnet8).
    foreach ($nome in 'VMware NAT Service', 'VMnetDHCP') {
        $servizio = Get-Service -Name $nome -ErrorAction SilentlyContinue
        if (-not $servizio) {
            Write-Warning "Manca il servizio $nome di VMware: la rete NAT delle VM non funzionerà. Ripristinala da VMware Workstation, in Modifica > Editor di rete virtuale."
        } elseif ($servizio.Status -ne 'Running') {
            Write-Warning "Il servizio $nome di VMware è fermo ($($servizio.Status)): la rete NAT delle VM non funzionerà finché non riparte."
        }
    }
    switch (Get-AccessoVmware) {
        'gruppo'         { Write-Host 'Il tuo utente è nel gruppo __vmware__: può accendere le VM.' }
        'amministratore' { Write-Host 'Questa finestra è da amministratore. Per accendere le VM da una finestra normale serve il gruppo __vmware__: rilancia lo script senza diritti di amministratore per controllarlo.' }
        'no'             { Write-Warning (Get-AiutoAccessoVmware) }
    }
}

Write-Host ''
Write-Host 'Ambiente pronto. Per costruire la ISO:'
Write-Host '  .\scripts\windows\costruisci-iso.ps1'
