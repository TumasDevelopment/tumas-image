<#
.SYNOPSIS
    Controlla se il PC Windows è pronto per installare Tumas OS accanto a Windows.

.DESCRIPTION
    Verifica avvio, disco di sistema, controller, avvio rapido, BitLocker, spazio,
    RAM e processore. Il controllo è di sola lettura e si può avviare anche senza
    privilegi di amministratore. Richiede Windows PowerShell 5.1 su Windows.

.PARAMETER Simula
    Percorso di un file JSON con i dati da controllare al posto di quelli del PC.
    Le chiavi sono:
      firmware: "UEFI", "BIOS" o "sconosciuto".
      secure_boot: true, false o null.
      disco: gpt (true, false o null), dimensione_gb e partizioni (lista di
        oggetti con inizio_gb e fine_gb, con intervalli senza sovrapposizioni).
      controller: lista di nomi dei controller, oppure null se non verificabili.
      avvio_rapido: true, false o null.
      bitlocker: "attivo", "spento" o "sconosciuto".
      unita_sistema: libera_gb, lo spazio libero sull'unità di sistema.
      ram_gb: memoria totale.
      cpu: "x86_64", "arm64", "altro" o null.
    Usa null per i dati mancanti e [] per le liste vuote note.
    Un GB corrisponde a 1.073.741.824 byte, come in Gestione disco.

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File scripts\windows\controlla-pc.ps1

.EXAMPLE
    .\scripts\windows\controlla-pc.ps1 -Simula .\pc-prova.json
#>
[CmdletBinding()]
param(
    [ValidateNotNullOrEmpty()]
    [string]$Simula
)

function Get-DatiPc {
    $dati = @{
        firmware = $env:firmware_type
        disco = @{ gpt = $null; dimensione_gb = $null; partizioni = $null }
        unita_sistema = @{ libera_gb = $null }
    }

    if ($dati.firmware -notin 'UEFI', 'BIOS') {
        try {
            $tipo = (Get-ItemProperty -LiteralPath 'HKLM:\SYSTEM\CurrentControlSet\Control' -Name PEFirmwareType -ErrorAction Stop).PEFirmwareType
            $dati.firmware = switch ($tipo) {
                1 { 'BIOS' }
                2 { 'UEFI' }
            }
        } catch { $dati.firmware = $null }
    }

    if ($dati.firmware -eq 'UEFI') {
        try {
            $dati.secure_boot = Confirm-SecureBootUEFI -ErrorAction Stop
        } catch { $dati.secure_boot = $null }
    }

    $unita = $env:SystemDrive
    if ($unita -match '^[A-Za-z]:$') {
        try {
            $partizioneSistema = Get-Partition -DriveLetter $unita[0] -ErrorAction Stop
            $disco = Get-Disk -Number $partizioneSistema.DiskNumber -ErrorAction Stop
            if ($disco.PartitionStyle -in 'GPT', 'MBR', 'RAW') {
                $dati.disco.gpt = $disco.PartitionStyle -eq 'GPT'
            }
            if ($null -ne $disco.Size) {
                $dati.disco.dimensione_gb = $disco.Size / 1GB
            }
            $partizioni = @(Get-Partition -DiskNumber $disco.Number -ErrorAction Stop)
            if ($partizioni.Count -gt 0) {
                $dati.disco.partizioni = @(
                    foreach ($partizione in $partizioni) {
                        @{
                            inizio_gb = $partizione.Offset / 1GB
                            fine_gb = ($partizione.Offset + $partizione.Size) / 1GB
                        }
                    }
                )
            }
        } catch {
            # Conserva i dati del disco già disponibili.
        }

        try {
            $volume = Get-PSDrive -Name $unita[0] -PSProvider FileSystem -ErrorAction Stop
            if ($null -ne $volume.Free) {
                $dati.unita_sistema.libera_gb = $volume.Free / 1GB
            }
        } catch { $dati.unita_sistema.libera_gb = $null }

        if (Get-Command -Name Get-BitLockerVolume -ErrorAction SilentlyContinue) {
            try {
                $volume = Get-BitLockerVolume -MountPoint $unita -ErrorAction Stop
                # Anche con protezione sospesa il volume può essere ancora cifrato.
                if ($volume.ProtectionStatus -eq 'On' -or
                    $volume.VolumeStatus -in 'FullyEncrypted', 'EncryptionInProgress',
                        'EncryptionPaused', 'DecryptionInProgress', 'DecryptionPaused') {
                    $dati.bitlocker = 'attivo'
                } elseif ($volume.VolumeStatus -eq 'FullyDecrypted') {
                    $dati.bitlocker = 'spento'
                }
            } catch { $dati.bitlocker = $null }
        }
    }

    $dati.controller = @(
        foreach ($classe in 'Win32_SCSIController', 'Win32_IDEController') {
            try {
                foreach ($controller in (Get-CimInstance -ClassName $classe -ErrorAction Stop)) {
                    $controller.Name
                }
            } catch { $null }
        }
    )

    try {
        $avvioRapido = (Get-ItemProperty -LiteralPath 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Power' -Name HiberbootEnabled -ErrorAction Stop).HiberbootEnabled
        if ($avvioRapido -in 0, 1) {
            $dati.avvio_rapido = $avvioRapido -eq 1
        }
    } catch { $dati.avvio_rapido = $null }

    try {
        $memoria = (Get-CimInstance -ClassName Win32_ComputerSystem -ErrorAction Stop).TotalPhysicalMemory
        if ($null -ne $memoria) {
            $dati.ram_gb = $memoria / 1GB
        }
    } catch { $dati.ram_gb = $null }

    $architetturaWindows = @($env:PROCESSOR_ARCHITECTURE, $env:PROCESSOR_ARCHITEW6432)
    if ($architetturaWindows -contains 'ARM64') {
        $dati.cpu = 'arm64'
    } else {
        try {
            $processori = @(Get-CimInstance -ClassName Win32_Processor -ErrorAction Stop)
            if ($processori.Architecture -contains 12) {
                $dati.cpu = 'arm64'
            } elseif ($processori.Architecture -contains 9 -or
                      ($processori.Architecture -contains 0 -and $processori.DataWidth -contains 64)) {
                $dati.cpu = 'x86_64'
            } elseif ($null -ne $processori.Architecture) {
                $dati.cpu = 'altro'
            }
        } catch { $dati.cpu = $null }
    }

    return $dati
}

function Get-SpazioNonAllocatoGb($Disco) {
    if ($null -eq $Disco.dimensione_gb -or $null -eq $Disco.partizioni) {
        return $null
    }

    # Il complemento della somma comprende sia i buchi sia lo spazio in coda.
    $occupato = 0.0
    foreach ($partizione in $Disco.partizioni) {
        if ($null -eq $partizione.inizio_gb -or $null -eq $partizione.fine_gb) {
            return $null
        }
        $occupato += $partizione.fine_gb - $partizione.inizio_gb
    }
    return [Math]::Max(0.0, $Disco.dimensione_gb - $occupato)
}

function Get-EsitoSpazio($NonAllocato, $Libero) {
    if ($null -ne $NonAllocato -and $NonAllocato -ge 64) { return 'OK' }
    if ($null -eq $NonAllocato -or $null -eq $Libero) { return 'NON VERIFICABILE' }
    if ($Libero -ge 84) { return 'ATTENZIONE' }
    return 'NO'
}

function Get-EsitoFinale($Esiti) {
    if ($Esiti -contains 'NO') { return 'non pronto' }
    if ($Esiti -contains 'NON VERIFICABILE') { return 'controllo incompleto' }
    if ($Esiti -contains 'ATTENZIONE') { return 'pronto con avvisi' }
    return 'pronto'
}

function Get-Controllo($Nome, $Esito, $Dettaglio, $Consiglio) {
    return @{ Nome = $Nome; Esito = $Esito; Dettaglio = $Dettaglio; Consiglio = $Consiglio }
}

function Format-SpazioGb($Valore) {
    if ($null -eq $Valore) { return 'non verificabile' }
    return ('{0:0.##} GB' -f $Valore)
}

if ($PSBoundParameters.ContainsKey('Simula')) {
    try {
        $dati = Get-Content -LiteralPath $Simula -Raw -Encoding UTF8 -ErrorAction Stop |
            ConvertFrom-Json -ErrorAction Stop
    } catch {
        Write-Warning 'Impossibile leggere i dati di simulazione. Controlla il file JSON.'
        $dati = $null
    }
} else {
    $dati = Get-DatiPc
}

$consiglioAdmin = 'Non verificabile: riapri il terminale come amministratore'
$controlli = @(
    if ($dati.firmware -eq 'BIOS') {
        Get-Controllo 'Avvio' 'NO' 'Windows è avviato in modalità BIOS.' 'Verifica come avviare Windows in modalità UEFI prima di installare Tumas OS.'
    } elseif ($dati.firmware -ne 'UEFI') {
        Get-Controllo 'Avvio' 'NON VERIFICABILE' 'Modalità di avvio sconosciuta.' 'Controlla la modalità BIOS in Informazioni di sistema.'
    } elseif ($null -eq $dati.secure_boot) {
        Get-Controllo 'Avvio' 'NON VERIFICABILE' 'UEFI, stato di Secure Boot sconosciuto.' $consiglioAdmin
    } elseif ($dati.secure_boot) {
        Get-Controllo 'Avvio' 'OK' 'UEFI con Secure Boot attivo.' 'Mantieni le impostazioni di avvio attuali.'
    } else {
        Get-Controllo 'Avvio' 'ATTENZIONE' 'UEFI con Secure Boot disattivato.' 'Verifica le impostazioni di Secure Boot nel firmware.'
    }

    if ($null -eq $dati.disco.gpt) {
        Get-Controllo 'Disco di sistema' 'NON VERIFICABILE' 'Tipo di partizionamento sconosciuto.' $consiglioAdmin
    } elseif ($dati.disco.gpt) {
        Get-Controllo 'Disco di sistema' 'OK' 'Il disco di sistema usa GPT.' 'Mantieni il partizionamento GPT.'
    } else {
        Get-Controllo 'Disco di sistema' 'NO' 'Il disco di sistema non usa GPT.' 'Verifica le opzioni per passare a GPT dopo un backup, prima di installare Tumas OS.'
    }

    if ($dati.controller -match 'RST|VMD|RAID') {
        Get-Controllo 'Controller dei dischi' 'ATTENZIONE' "Rilevato un controller RST, VMD o RAID. L'installatore potrebbe non vedere il disco." 'Verifica che il disco sia visibile prima di procedere con l''installazione.'
    } elseif ($null -eq $dati.controller -or $dati.controller -contains $null) {
        Get-Controllo 'Controller dei dischi' 'NON VERIFICABILE' 'Elenco dei controller incompleto o sconosciuto.' $consiglioAdmin
    } else {
        Get-Controllo 'Controller dei dischi' 'OK' 'Nessun controller RST, VMD o RAID rilevato.' 'Verifica la presenza del disco quando avvii l''installatore.'
    }

    if ($null -eq $dati.avvio_rapido) {
        Get-Controllo 'Avvio rapido' 'NON VERIFICABILE' 'Stato sconosciuto.' $consiglioAdmin
    } elseif ($dati.avvio_rapido) {
        Get-Controllo 'Avvio rapido' 'ATTENZIONE' 'Avvio rapido attivo.' 'Esegui powercfg /h off da un terminale come amministratore.'
    } else {
        Get-Controllo 'Avvio rapido' 'OK' 'Avvio rapido disattivato.' 'Lascia disattivato l''avvio rapido.'
    }

    switch ($dati.bitlocker) {
        'attivo' {
            Get-Controllo 'BitLocker' 'ATTENZIONE' 'Cifratura attiva sull''unità di sistema.' 'Salva la chiave di ripristino di BitLocker prima di procedere.'
        }
        'spento' {
            Get-Controllo 'BitLocker' 'OK' 'Cifratura disattivata sull''unità di sistema.' 'Puoi lasciare invariata questa impostazione.'
        }
        default {
            Get-Controllo 'BitLocker' 'NON VERIFICABILE' 'Stato sconosciuto.' $consiglioAdmin
        }
    }

    $nonAllocato = Get-SpazioNonAllocatoGb $dati.disco
    $libero = $dati.unita_sistema.libera_gb
    $esitoSpazio = Get-EsitoSpazio $nonAllocato $libero
    $dettaglioSpazio = 'Non allocato sul disco: {0}. Libero sull''unità di sistema: {1}.' -f (Format-SpazioGb $nonAllocato), (Format-SpazioGb $libero)
    $consiglioSpazio = switch ($esitoSpazio) {
        'OK' { 'Usa lo spazio non allocato per Tumas OS.' }
        'ATTENZIONE' { 'Riduci il volume Windows con Gestione disco per ottenere almeno 64 GB non allocati.' }
        'NO' { 'Libera spazio prima di procedere. Servono almeno 64 GB non allocati.' }
        'NON VERIFICABILE' { $consiglioAdmin }
    }
    Get-Controllo 'Spazio' $esitoSpazio $dettaglioSpazio $consiglioSpazio

    if ($null -eq $dati.ram_gb) {
        Get-Controllo 'RAM' 'NON VERIFICABILE' 'Memoria totale sconosciuta.' $consiglioAdmin
    } else {
        $memoria = Format-SpazioGb $dati.ram_gb
        if ($dati.ram_gb -lt 4) {
            Get-Controllo 'RAM' 'NO' $memoria 'Servono almeno 4 GB di RAM.'
        } elseif ($dati.ram_gb -lt 8) {
            Get-Controllo 'RAM' 'ATTENZIONE' $memoria 'Per un uso più fluido sono consigliati almeno 8 GB di RAM.'
        } else {
            Get-Controllo 'RAM' 'OK' $memoria 'La RAM soddisfa il requisito consigliato di 8 GB.'
        }
    }

    switch ($dati.cpu) {
        'x86_64' {
            Get-Controllo 'Processore' 'OK' 'Processore x86 a 64 bit.' 'Puoi usare la ISO x86_64 di Tumas OS.'
        }
        'arm64' {
            Get-Controllo 'Processore' 'NO' 'Processore ARM64.' 'Serve un PC con processore x86 a 64 bit.'
        }
        'altro' {
            Get-Controllo 'Processore' 'NO' 'Architettura incompatibile.' 'Serve un PC con processore x86 a 64 bit.'
        }
        default {
            Get-Controllo 'Processore' 'NON VERIFICABILE' 'Architettura sconosciuta.' $consiglioAdmin
        }
    }
)

foreach ($controllo in $controlli) {
    Write-Output ('{0}: {1} - {2}' -f $controllo.Nome, $controllo.Esito, $controllo.Dettaglio)
    Write-Output ('  Consiglio: {0}' -f $controllo.Consiglio)
}

$esito = Get-EsitoFinale $controlli.Esito
Write-Output "Esito: $esito"
if ($esito -eq 'non pronto') { exit 1 }
exit 0
