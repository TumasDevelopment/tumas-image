# Console VNC della VM di prova di Tumas OS (solo su 127.0.0.1).
#   vnc.ps1 info
#   vnc.ps1 foto  <file.png>
#   vnc.ps1 digita '<testo con token>'      (vedi Vnc.cs per i token, es. <enter> <tab> <wait3> <parola-vm>)
#   vnc.ps1 clic  <x> <y> [pulsante]
param(
    [Parameter(Mandatory, Position = 0)][ValidateSet('info', 'foto', 'digita', 'clic')][string]$Azione,
    [Parameter(Position = 1)][string]$Arg1,
    [Parameter(Position = 2)][string]$Arg2,
    [Parameter(Position = 3)][string]$Arg3,
    [int]$Porta = 5971,
    [int]$Pausa = 40
)
$ErrorActionPreference = 'Stop'
if (-not ('Vnc' -as [type])) {
    Add-Type -ReferencedAssemblies System.Drawing -TypeDefinition ([System.IO.File]::ReadAllText((Join-Path $PSScriptRoot 'Vnc.cs')))
}
$parola = [System.IO.File]::ReadAllText((Join-Path $env:USERPROFILE '.tumasos\vnc-password.txt')).Trim()
$v = New-Object Vnc '127.0.0.1', $Porta, $parola
try {
    switch ($Azione) {
        'info'   { "$($v.Versione), '$($v.Nome)', $($v.W)x$($v.H)" }
        'foto'   {
            $b = $v.Foto()
            $b.Save($Arg1, [System.Drawing.Imaging.ImageFormat]::Png)
            $b.Dispose()
            "$($v.W)x$($v.H) -> $Arg1"
        }
        'digita' { $v.Digita($Arg1, $Pausa); 'ok' }
        'clic'   { $p = if ($Arg3) { [int]$Arg3 } else { 1 }; $v.Clic([int]$Arg1, [int]$Arg2, $p); 'ok' }
    }
} finally { $v.Dispose() }
