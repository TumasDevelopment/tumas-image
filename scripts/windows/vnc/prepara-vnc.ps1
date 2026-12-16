# Prepara la console VNC locale della VM di prova e i file delle password.
# Genera le password senza stamparle.
# Senza -Vmx cerca vm\TumasOS-prova*\TumasOS-prova*.vmx accanto ai repository.
# Se trova una VM la usa, se non ne trova prepara solo le password.
# Se trova piu' VM prepara le password, poi si ferma e chiede -Vmx.
param([string]$Vmx, [int]$Porta = 5971)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
if (-not $Vmx) {
    $radice = Split-Path (Split-Path (Split-Path (Split-Path $PSScriptRoot -Parent) -Parent) -Parent) -Parent
}

function New-Parola([int]$Lunghezza) {
    # Evita i caratteri simili (0 O 1 l I) per facilitare la digitazione.
    $alfabeto = 'ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789'
    $rng = New-Object System.Security.Cryptography.RNGCryptoServiceProvider
    $b = New-Object byte[] 1
    $sb = New-Object System.Text.StringBuilder
    $limite = 256 - (256 % $alfabeto.Length)
    while ($sb.Length -lt $Lunghezza) {
        $rng.GetBytes($b)
        if ($b[0] -lt $limite) { [void]$sb.Append($alfabeto[$b[0] % $alfabeto.Length]) }
    }
    $rng.Dispose()
    $sb.ToString()
}

$cartella = Join-Path $env:USERPROFILE '.tumasos'
if (-not (Test-Path -LiteralPath $cartella)) {
    New-Item -ItemType Directory -Path $cartella | Out-Null
}
# Solo l'utente corrente e SYSTEM possono leggere la cartella.
$utente = [System.Security.Principal.WindowsIdentity]::GetCurrent().User
$acl = New-Object System.Security.AccessControl.DirectorySecurity
$acl.SetAccessRuleProtection($true, $false)
$eredita = [System.Security.AccessControl.InheritanceFlags]'ContainerInherit, ObjectInherit'
$nessuna = [System.Security.AccessControl.PropagationFlags]::None
foreach ($sid in $utente, (New-Object System.Security.Principal.SecurityIdentifier 'S-1-5-18')) {
    $acl.AddAccessRule((New-Object System.Security.AccessControl.FileSystemAccessRule $sid, 'FullControl', $eredita, $nessuna, 'Allow'))
}
$acl.SetOwner($utente)
# Riapplica i permessi solo se serve. Set-Acl scrive anche la SACL, che richiede
# SeSecurityPrivilege. SetAccessControl scrive solo le sezioni modificate.
$attuale = Get-Acl -LiteralPath $cartella
$ammessi = @($utente.Value, 'S-1-5-18')
$estranei = @($attuale.Access | Where-Object {
    $ammessi -notcontains $_.IdentityReference.Translate([System.Security.Principal.SecurityIdentifier]).Value })
if (-not $attuale.AreAccessRulesProtected -or $estranei.Count -gt 0) {
    (Get-Item -LiteralPath $cartella).SetAccessControl($acl)
    'permessi della cartella riapplicati'
}

$senzaBom = New-Object System.Text.UTF8Encoding $false
foreach ($voce in @(@('vnc-password.txt', 8), @('vm-password.txt', 16))) {
    $file = Join-Path $cartella $voce[0]
    if (-not (Test-Path -LiteralPath $file)) {
        [System.IO.File]::WriteAllText($file, (New-Parola $voce[1]), $senzaBom)
        "creato $file"
    } else { "esiste gia' $file" }
}
$parolaVnc = [System.IO.File]::ReadAllText((Join-Path $cartella 'vnc-password.txt')).Trim()

# Con QEMU bastano i file delle password: la VM di VMware si configura solo se esiste.
if (-not $Vmx) {
    $cartellaVm = Join-Path $radice 'vm'
    $trovate = @(
        Get-ChildItem -LiteralPath $cartellaVm -Directory -Force -ErrorAction SilentlyContinue |
            Where-Object { $_.Name -like 'TumasOS-prova*' } |
            ForEach-Object {
                Get-ChildItem -LiteralPath $_.FullName -File -Force -ErrorAction SilentlyContinue |
                    Where-Object { $_.Name -like 'TumasOS-prova*.vmx' }
            }
    )
    if ($trovate.Count -eq 1) {
        $Vmx = $trovate[0].FullName
        "VM trovata: $Vmx"
    } elseif ($trovate.Count -eq 0) {
        "VM di VMware non trovata in ${cartellaVm}: preparati solo i file delle password"
    } else {
        $nomi = $trovate.Name -join ', '
        throw "Piu' VM di VMware trovate in ${cartellaVm}: $nomi. I file delle password sono pronti in %USERPROFILE%\.tumasos\. Passa -Vmx con il percorso del file .vmx."
    }
}
if ($Vmx -and (Test-Path -LiteralPath $Vmx)) {
    $righe = @([System.IO.File]::ReadAllLines($Vmx) | Where-Object { $_ -notmatch '^\s*RemoteDisplay\.vnc\.' })
    $righe += 'RemoteDisplay.vnc.enabled = "TRUE"'
    $righe += 'RemoteDisplay.vnc.ip = "127.0.0.1"'
    $righe += "RemoteDisplay.vnc.port = `"$Porta`""
    $righe += "RemoteDisplay.vnc.password = `"$parolaVnc`""
    [System.IO.File]::WriteAllLines($Vmx, [string[]]$righe, $senzaBom)
    "VNC su 127.0.0.1:$Porta aggiunto a $Vmx"
} elseif ($Vmx) {
    "VM di VMware non trovata ($Vmx): preparati solo i file delle password"
}
'--- permessi della cartella'
(Get-Acl -LiteralPath $cartella).Access | ForEach-Object { "$($_.IdentityReference) $($_.FileSystemRights) $($_.AccessControlType) ereditato=$($_.IsInherited)" }