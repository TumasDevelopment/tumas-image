# Prepares the local VNC console of the test VM and the password files.
# Passwords are generated here and never printed.
# -Vmx: predefinito vm\TumasOS-prova\TumasOS-prova.vmx accanto ai repository, come crea-vm-vmware.ps1.
param([string]$Vmx, [int]$Porta = 5971)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
if (-not $Vmx) {
    $radice = Split-Path (Split-Path (Split-Path (Split-Path $PSScriptRoot -Parent) -Parent) -Parent) -Parent
    $Vmx = Join-Path $radice 'vm\TumasOS-prova\TumasOS-prova.vmx'
}
if (-not (Test-Path -LiteralPath $Vmx)) { throw "VM non trovata: $Vmx" }

function New-Parola([int]$Lunghezza) {
    # No look-alike characters (0 O 1 l I), so a person can retype it.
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
# Only this user and SYSTEM may read the folder.
$utente = [System.Security.Principal.WindowsIdentity]::GetCurrent().User
$acl = New-Object System.Security.AccessControl.DirectorySecurity
$acl.SetAccessRuleProtection($true, $false)
$eredita = [System.Security.AccessControl.InheritanceFlags]'ContainerInherit, ObjectInherit'
$nessuna = [System.Security.AccessControl.PropagationFlags]::None
foreach ($sid in $utente, (New-Object System.Security.Principal.SecurityIdentifier 'S-1-5-18')) {
    $acl.AddAccessRule((New-Object System.Security.AccessControl.FileSystemAccessRule $sid, 'FullControl', $eredita, $nessuna, 'Allow'))
}
$acl.SetOwner($utente)
# Reapply only when needed. Set-Acl also writes the SACL, which requires
# SeSecurityPrivilege; SetAccessControl writes only the changed sections.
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

$righe = @([System.IO.File]::ReadAllLines($Vmx) | Where-Object { $_ -notmatch '^\s*RemoteDisplay\.vnc\.' })
$righe += 'RemoteDisplay.vnc.enabled = "TRUE"'
$righe += 'RemoteDisplay.vnc.ip = "127.0.0.1"'
$righe += "RemoteDisplay.vnc.port = `"$Porta`""
$righe += "RemoteDisplay.vnc.password = `"$parolaVnc`""
[System.IO.File]::WriteAllLines($Vmx, [string[]]$righe, $senzaBom)
"VNC su 127.0.0.1:$Porta aggiunto a $Vmx"
'--- permessi della cartella'
(Get-Acl -LiteralPath $cartella).Access | ForEach-Object { "$($_.IdentityReference) $($_.FileSystemRights) $($_.AccessControlType) ereditato=$($_.IsInherited)" }