# Installare accanto a Windows

## Prima di iniziare

- Copia i file importanti su un disco esterno.
- Salva la chiave di ripristino BitLocker, se BitLocker è attivo. Windows può
  chiederla dopo modifiche all'avvio.
- Se usi un portatile, collegalo alla corrente.
- Lascia Secure Boot attivo.
- Scarica la ISO di Tumas OS e procurati una chiavetta USB da almeno 8 GB.
  La scrittura della ISO cancellerà il contenuto della chiavetta.

## Controllare il PC

Se hai il pacchetto per i tester, apri PowerShell come amministratore, vai
nella cartella del pacchetto estratto ed esegui:

```powershell
powershell -ExecutionPolicy Bypass -File strumenti\controlla-pc.ps1
```

Se hai il repository, apri PowerShell come amministratore ed esegui il comando
dalla cartella del repository:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\windows\controlla-pc.ps1
```

`-ExecutionPolicy Bypass` vale solo per quell'esecuzione: non cambia le
impostazioni di PowerShell.

Lo script legge le informazioni del PC senza cambiare nulla. Per leggerne
l'aiuto, usa `Get-Help .\strumenti\controlla-pc.ps1 -Full` dal pacchetto o
`Get-Help .\scripts\windows\controlla-pc.ps1 -Full` dal repository.

Leggi l'esito di ogni controllo.

- `OK` indica che il controllo è passato.
- `ATTENZIONE` indica una condizione da verificare o correggere.
- `NO` indica un problema da risolvere prima di installare.
- `NON VERIFICABILE` indica che mancano dati per dare un esito.

Per lo spazio, lo script dà `OK` se trova almeno 64 GB non allocati.

Leggi il riepilogo nell'ultima riga.

- `pronto` significa che tutti i controlli sono passati.
- `pronto con avvisi` significa che c'è almeno un avviso e gli altri controlli
  sono passati. Leggi i consigli prima di procedere.
- `non pronto` significa che almeno un controllo ha dato `NO`. Fermati e
  risolvi il problema.
- `controllo incompleto` significa che almeno un controllo è
  `NON VERIFICABILE` e nessuno ha dato `NO`. Verifica i dati mancanti.

Senza i privilegi di amministratore, Secure Boot e BitLocker risultano
`NON VERIFICABILE`. Riapri PowerShell come amministratore e ripeti il controllo.

Con un controller RST, VMD o RAID, l'installatore potrebbe non vedere il disco.
Non cambiare la modalità del controller nel BIOS senza aver prima preparato
Windows. Windows potrebbe non avviarsi più.

## Preparare Windows

1. Apri PowerShell come amministratore ed esegui `powercfg /h off` per
   disattivare l'ibernazione e l'Avvio rapido.
2. In Gestione disco, riduci il volume `C:` di almeno 64 GB. Lascia quello
   spazio come **Non allocato**. Non creare una nuova partizione.
3. Se Windows non permette di ridurre il volume abbastanza, fermati. Non
   usare programmi di terzi senza una copia dei file.
4. Riavvia Windows una volta e controlla che parta.

## Preparare la chiavetta

1. Calcola lo SHA256 della ISO in PowerShell. Sostituisci `Tumas-OS.iso`
   con il percorso del file che hai scaricato.

   ```powershell
   Get-FileHash -Algorithm SHA256 -LiteralPath 'Tumas-OS.iso'
   ```

2. Confronta il valore con quello nel file `.sha256` pubblicato accanto
   alla ISO. Se i valori sono diversi, fermati.
3. Scrivi la ISO con Fedora Media Writer o con Rufus in modalità DD.
   Controlla di aver selezionato la chiavetta giusta prima di scrivere.

## Installare

1. Avvia il PC dalla chiavetta usando il menu di avvio del firmware.
2. Nella destinazione di installazione, scegli solo il disco con lo spazio
   libero e lascia la configurazione Automatica. La cifratura di Tumas OS
   è facoltativa.

**Se l'installatore dice che lo spazio non basta e propone di recuperare spazio,
fermati ed esci. Da quella finestra puoi cancellare le partizioni di Windows.**
L'installatore non deve mostrare partizioni di Windows da eliminare.

## Dopo l'installazione

- Per avviare Windows, riavvia e scegli la voce «Windows» nel menu di avvio
  di Tumas OS, se è presente. Se Windows chiede la chiave di ripristino
  BitLocker, inseriscila.
- L'installazione sostituisce `EFI/Boot/bootx64.efi`, la copia di riserva
  dell'avvio nella partizione EFI, con quella di Fedora. Il file di avvio
  di Windows, `EFI/Microsoft/Boot/bootmgfw.efi`, non cambia.
- Controlla l'ora in entrambi i sistemi. Se Tumas OS rileva Windows al primo
  avvio, imposta l'orologio hardware in ora locale. Verificalo con
  `timedatectl` seguendo la [guida al dual boot](GUIDA-SISTEMA-INSTALLATO.md#dual-boot-con-windows).
  Con la ISO 0.5.7, al primo riavvio dopo il primo aggiornamento l'ora può
  essere sbagliata di un'ora per meno di un minuto, finché non si sincronizza
  da Internet.
- Apri la partizione di Windows in Dolphin per accedere ai file. Se è cifrata
  con BitLocker, sbloccala con la password o la chiave di ripristino.
  Per copiare i file personali, segui la
  [guida a Tumas Migra](GUIDA-SISTEMA-INSTALLATO.md#copiare-i-file-da-windows-tumas-migra).

## Se qualcosa va storto

- Se Windows non compare nel menu di Tumas OS, avvialo dal menu di avvio del
  firmware.
- Se l'installatore non vede il disco, fermati e controlla se lo script ha
  rilevato un controller RST, VMD o RAID. Segui l'avvertenza in
  [Controllare il PC](#controllare-il-pc).
- Se il PC parte sempre con Windows, cambia l'ordine di avvio nel firmware
  per mettere Tumas OS prima di Windows.

La rimozione di Tumas OS non è ancora descritta.

## Cosa è stato provato

L'11/12/2026, in QEMU con Secure Boot e UEFI, la ISO 0.1.11 è stata
installata in modalità Automatica e senza cifratura nello spazio libero
di un disco che imitava quello di Windows. Il disco aveva quattro partizioni
esistenti (EFI, MSR, dati e ripristino).

Le quattro partizioni hanno mantenuto gli stessi settori. I primi 200 MB
della partizione dati, i primi 200 MB della partizione di ripristino e i file
di prova hanno mantenuto le rispettive impronte SHA256. La partizione EFI è
stata riusata e il file di avvio di Windows è rimasto identico.

Il 01/01/2027, in QEMU con UEFI e Secure Boot, la ISO 0.5.7 è stata
installata in modalità Automatica con cifratura. La prova ha usato 64 GB
di spazio libero su un disco che imitava quello di Windows, con partizioni
EFI, MSR, dati e ripristino. L'installatore non ha proposto di cancellare
partizioni.

Sulle partizioni MSR, dati e ripristino non è stato scritto nulla, né durante
l'installazione né durante l'aggiornamento successivo. La partizione EFI è
stata riusata e la cartella `EFI/Microsoft` è rimasta identica.

La voce «Windows» nel menu di avvio ha aperto l'avviatore simulato, prima e
dopo l'aggiornamento. Dopo l'aggiornamento l'ora era giusta, con l'orologio
hardware in ora locale.

**NON sono stati provati** un Windows vero, un PC reale, BitLocker e i
controller RST o VMD.
