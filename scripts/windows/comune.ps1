# Funzioni comuni agli script di Tumas OS per Windows.
# Si carica con:  . (Join-Path $PSScriptRoot 'comune.ps1')
#
# Nota: wsl.exe va chiamato direttamente nello script, senza pipe né
# assegnazioni, così il suo output arriva alla console con gli accenti giusti.

# wsl.exe scrive i suoi messaggi in UTF-16 se non gli si chiede UTF-8.
$env:WSL_UTF8 = '1'

# Converte un percorso di Windows (D:\TumasOS\...) nel percorso visto da WSL (/mnt/d/TumasOS/...).
function ConvertTo-PercorsoWsl {
    param([Parameter(Mandatory)][string]$Percorso)
    $pieno = [System.IO.Path]::GetFullPath($Percorso).TrimEnd('\')
    if ($pieno -notmatch '^([A-Za-z]):(\\.*)?$') {
        throw "Il percorso deve stare su un disco locale (per esempio D:\TumasOS): $pieno"
    }
    $resto = if ($Matches[2]) { $Matches[2] -replace '\\', '/' } else { '' }
    "/mnt/$($Matches[1].ToLower())$resto"
}

# Nomi delle distro WSL installate (elenco vuoto se WSL manca).
function Get-DistroWsl {
    if (-not (Get-Command wsl.exe -ErrorAction SilentlyContinue)) { return @() }
    $elenco = & wsl.exe --list --quiet
    if ($LASTEXITCODE -ne 0) { return @() }
    @($elenco | ForEach-Object { ($_ -replace "`0", '').Trim() } | Where-Object { $_ })
}

function Test-DistroWsl {
    param([Parameter(Mandatory)][string]$Nome)
    @(Get-DistroWsl) -contains $Nome
}

# Cartella di installazione di VMware Workstation, o $null se non è installato.
# Le versioni recenti (come la 26) la registrano nella vista a 64 bit del
# registro, quelle più vecchie in WOW6432Node.
function Get-CartellaVmware {
    foreach ($chiave in 'HKLM:\SOFTWARE\VMware, Inc.\VMware Workstation',
                        'HKLM:\SOFTWARE\WOW6432Node\VMware, Inc.\VMware Workstation') {
        if (-not (Test-Path -LiteralPath $chiave)) { continue }
        $cartella = (Get-Item -LiteralPath $chiave).GetValue('InstallPath')
        if ($cartella -and (Test-Path -LiteralPath (Join-Path $cartella 'vmrun.exe'))) {
            return $cartella.TrimEnd('\')
        }
    }
    $null
}

# Versione di VMware Workstation (per esempio 26.0.1) dalla sua cartella.
function Get-VersioneVmware {
    param([Parameter(Mandatory)][string]$Cartella)
    $testo = (Get-Item -LiteralPath (Join-Path $Cartella 'vmware.exe')).VersionInfo.ProductVersion
    if ($testo -notmatch '^(\d+)\.(\d+)(?:\.(\d+))?') {
        throw "Non riesco a leggere la versione di VMware Workstation ($testo)."
    }
    $patch = if ($Matches[3]) { $Matches[3] } else { '0' }
    [version]"$($Matches[1]).$($Matches[2]).$patch"
}

# Controlla che uno script bash del repository abbia fine riga LF e ne
# restituisce il percorso visto da WSL.
function Get-ScriptWsl {
    param([Parameter(Mandatory)][string]$Percorso)
    if (-not (Test-Path -LiteralPath $Percorso -PathType Leaf)) {
        throw "Non trovo $Percorso."
    }
    if ([System.IO.File]::ReadAllBytes($Percorso) -contains 13) {
        throw "$Percorso ha fine riga CRLF e bash non lo eseguirebbe. Ripristinalo con: git checkout -- `"$Percorso`" (il file .gitattributes impone LF)."
    }
    ConvertTo-PercorsoWsl $Percorso
}

# VMware Workstation accende le VM solo agli utenti del gruppo locale
# __vmware__ ("VMware User Group") o a chi lo esegue come amministratore.
# Restituisce 'amministratore', 'gruppo', 'no' oppure 'senza-gruppo' (il
# gruppo non esiste: versioni che non fanno questo controllo).
function Get-AccessoVmware {
    $identita = [System.Security.Principal.WindowsIdentity]::GetCurrent()
    $principale = New-Object System.Security.Principal.WindowsPrincipal $identita
    if ($principale.IsInRole([System.Security.Principal.WindowsBuiltInRole]::Administrator)) {
        return 'amministratore'
    }
    try {
        $gruppo = (New-Object System.Security.Principal.NTAccount '__vmware__').Translate([System.Security.Principal.SecurityIdentifier])
    } catch {
        return 'senza-gruppo'
    }
    # Conta il token attuale: chi è stato appena aggiunto deve uscire e rientrare.
    if (@($identita.Groups | ForEach-Object { $_.Value }) -contains $gruppo.Value) { 'gruppo' } else { 'no' }
}

# Spiega come ottenere il permesso di accendere le VM.
function Get-AiutoAccessoVmware {
    $utente = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
    "VMware Workstation accende le VM solo ai membri del gruppo __vmware__ o a chi lo esegue come amministratore, e il tuo utente non è nel gruppo. " +
    "Soluzione stabile: da PowerShell come amministratore esegui  Add-LocalGroupMember -Group '__vmware__' -Member '$utente'  poi esci da Windows e rientra. " +
    "In alternativa apri VMware Workstation con 'Esegui come amministratore'."
}
