param(
    [Parameter(Mandatory)][string]$Testo,   # text as it must appear in the guest (Italian layout)
    [string]$Coda = '<enter>',              # tokens appended untouched (e.g. '<enter><wait2>')
    [int]$Porta = 5972
)
# QEMU's VNC server turns keysyms into scancodes with a US keymap, the guest reads them with
# the Italian layout: letters, digits, space, '.' and ',' match, symbols must be swapped.
$mappa = @{
    '-' = '/'; '/' = '&'; '_' = '?'; '|' = '~'; '=' = ')'; '*' = '}'; '"' = '@'
    "'" = '-'; ':' = '>'; '(' = '*'; ')' = '('; '+' = ']'; '&' = '^'; '?' = '_'
}
$fuori = foreach ($c in $Testo.ToCharArray()) {
    $k = [string]$c
    if ($k -in @(';', '<', '>', '@', '#', '[', ']', '{', '}', '~', '`', '\', '^', '%', '$', '!')) {
        if ($k -in @('%', '$', '!')) { $k; continue }   # same key and shift on both layouts
        throw "Carattere non gestito per la tastiera italiana: $k"
    }
    if ($mappa.ContainsKey($k)) { $mappa[$k] } else { $k }
}
& (Join-Path $PSScriptRoot '..\vnc\vnc.ps1') -Porta $Porta digita ((-join $fuori) + $Coda)
