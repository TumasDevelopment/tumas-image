<#
.SYNOPSIS
    Costruisce la ISO x86_64 di Tumas OS su Windows, nella distro WSL di costruzione.

.DESCRIPTION
    Esegue scripts/windows/costruisci-iso.sh come root nella distro creata da
    prepara-ambiente.ps1. Lo script Linux:
      1. aggiorna le copie Linux di tumas-image e tumas-artwork (in /root/TumasOS)
         dai repository di Windows, sul ramo chiesto;
      2. scarica da ghcr l'immagine pubblicata dalla CI per il commit scelto,
         identificata dal tag <DEFAULT_TAG>-<commitbreve>.
         Con -ImmagineLocale genera la grafica e costruisce l'immagine con "just build";
      3. crea la ISO con bootc-image-builder e disk_config/iso.toml;
      4. la ritocca con scripts/windows/ritocca-iso.sh: etichetta
         Tumas-S-dvd-x86_64-<versione>, versione di Tumas OS nel menu di avvio e
         nell'installatore, grafica di Anaconda;
      5. copia la ISO nella cartella di uscita, con la somma SHA256 e un file .txt
         che riporta commit, origine e digest dell'immagine usata.
    Si costruiscono solo i commit salvati: le modifiche non salvate restano fuori.
    La prima volta scarica qualche GB di immagini (kinoite:45 e
    bootc-image-builder). Su un PC desktop recente con una connessione veloce
    la costruzione dura circa un quarto d'ora, download compreso.

.PARAMETER Ramo
    Ramo, tag o commit di tumas-image da costruire. Predefinito: main.

.PARAMETER RamoGrafica
    Ramo, tag o commit di tumas-artwork. Predefinito: main.

.PARAMETER Uscita
    Cartella in cui copiare la ISO. Predefinita: "output" accanto ai repository
    (per esempio D:\TumasOS\output).

.PARAMETER Distro
    Distro WSL di costruzione. Predefinita: TumasOS-build.

.PARAMETER ImmagineLocale
    Genera la grafica e costruisce l'immagine in locale con "just build".

.EXAMPLE
    .\scripts\windows\costruisci-iso.ps1

.EXAMPLE
    .\scripts\windows\costruisci-iso.ps1 -Ramo proposta/fase-2 -RamoGrafica proposta/fase-2

.EXAMPLE
    .\scripts\windows\costruisci-iso.ps1 -ImmagineLocale
#>
[CmdletBinding()]
param(
    [string]$Ramo = 'main',
    [string]$RamoGrafica = 'main',
    [string]$Uscita,
    [string]$Distro = 'TumasOS-build',
    [switch]$ImmagineLocale
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'comune.ps1')

$repoImmagine = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$cartella = Split-Path $repoImmagine -Parent
$repoGrafica = Join-Path $cartella 'tumas-artwork'
if (-not $Uscita) { $Uscita = Join-Path $cartella 'output' }

if (-not (Test-Path -LiteralPath (Join-Path $repoGrafica '.git'))) {
    throw "Non trovo tumas-artwork in $repoGrafica. Va clonato accanto a tumas-image."
}
if (-not (Test-DistroWsl $Distro)) {
    throw "La distro WSL '$Distro' non esiste. Preparala con .\scripts\windows\prepara-ambiente.ps1."
}
New-Item -ItemType Directory -Force -Path $Uscita | Out-Null
$Uscita = (Resolve-Path -LiteralPath $Uscita).Path

$script = Get-ScriptWsl (Join-Path $PSScriptRoot 'costruisci-iso.sh')
$inizio = Get-Date
Write-Host "Costruisco Tumas OS (tumas-image: $Ramo, tumas-artwork: $RamoGrafica) nella distro $Distro."

$opzioniBash = @()
if ($ImmagineLocale) { $opzioniBash = @('--immagine-locale') }
& wsl.exe --distribution $Distro --user root -- bash $script @opzioniBash `
    (ConvertTo-PercorsoWsl $repoImmagine) (ConvertTo-PercorsoWsl $repoGrafica) `
    (ConvertTo-PercorsoWsl $Uscita) $Ramo $RamoGrafica
if ($LASTEXITCODE -ne 0) {
    throw "Costruzione non riuscita (codice $LASTEXITCODE). Il log è in $(Join-Path $Uscita 'log')."
}

# Seconda verifica, da Windows: la ISO copiata deve avere la somma scritta da WSL.
$iso = Get-ChildItem -LiteralPath $Uscita -Filter '*.iso' |
    Where-Object { $_.LastWriteTime -ge $inizio } |
    Sort-Object LastWriteTime -Descending | Select-Object -First 1
if (-not $iso) { throw "Non trovo in $Uscita la ISO appena costruita." }
$attesa = ((Get-Content -LiteralPath "$($iso.FullName).sha256" -TotalCount 1) -split '\s+')[0]
$calcolata = (Get-FileHash -LiteralPath $iso.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
if ($attesa -ne $calcolata) {
    throw "La somma SHA256 di $($iso.Name) non corrisponde: copia rovinata, rilancia la costruzione."
}

$minuti = [int]((Get-Date) - $inizio).TotalMinutes
Write-Host ""
Write-Host "ISO pronta e verificata in $minuti minuti:"
Write-Host "  $($iso.FullName)"
Write-Host "  $([math]::Round($iso.Length / 1GB, 2)) GB, SHA256 $calcolata"
Write-Host "Per provarla in VMware: .\scripts\windows\crea-vm-vmware.ps1 -Iso `"$($iso.FullName)`""
