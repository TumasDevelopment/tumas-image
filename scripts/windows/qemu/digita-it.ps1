param(
    [Parameter(Mandatory)][string]$Testo,   # testo come deve apparire nell'ospite (tastiera italiana)
    [string]$Coda = '<enter>',              # token aggiunti in coda senza modifiche (es. '<enter><wait2>')
    [int]$Porta = 5972
)
# Il server VNC di QEMU converte i simboli dei tasti in codici secondo la
# tastiera statunitense. L'ospite li legge con la tastiera italiana.
# Lettere, cifre, spazio, '.' e ',' coincidono. Gli altri simboli vanno rimappati.
$mappa = @{
    '-' = '/'; '/' = '&'; '_' = '?'; '|' = '~'; '=' = ')'; '*' = '}'; '"' = '@'
    "'" = '-'; ':' = '>'; '(' = '*'; ')' = '('; '+' = ']'; '&' = '^'; '?' = '_'
}
$fuori = foreach ($c in $Testo.ToCharArray()) {
    $k = [string]$c
    if ($k -in @(';', '<', '>', '@', '#', '[', ']', '{', '}', '~', '`', '\', '^', '%', '$', '!')) {
        if ($k -in @('%', '$', '!')) { $k; continue }   # stesso tasto con Maiusc su entrambe le tastiere
        throw "Carattere non gestito per la tastiera italiana: $k"
    }
    if ($mappa.ContainsKey($k)) { $mappa[$k] } else { $k }
}
& (Join-Path $PSScriptRoot '..\vnc\vnc.ps1') -Porta $Porta digita ((-join $fuori) + $Coda)
