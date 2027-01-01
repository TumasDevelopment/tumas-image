# Guida per i tester

## Prima di iniziare

Tumas OS è in versione di prova: non è un sistema finito.

- Fai una copia dei tuoi dati prima di cominciare.
- Usa un PC di prova o una macchina virtuale. Non usare l'unico PC con cui
  lavori.
- L'installazione accanto a un Windows vero non è ancora stata provata:
  falla solo su un PC di prova, con una copia dei dati e la chiave di
  ripristino BitLocker salvata altrove.
- Serve un PC x86_64, con processore Intel o AMD, che avvia in modalità UEFI.
- Le schede NVIDIA usano il driver libero. Il driver proprietario non c'è.

Per provare Tumas OS senza toccare il PC, segui la guida
[Provare Tumas OS in una macchina virtuale o emulata](MACCHINA-VIRTUALE.md).
Per installarlo accanto a Windows, segui la guida
[Installare accanto a Windows](INSTALLARE-ACCANTO-A-WINDOWS.md).

## Controllare la ISO

La ISO si scarica da https://iso.tumas.net con il nome utente e la password
personali che hai ricevuto da chi ti ha invitato. Non darli ad altre persone.

Accanto alla ISO c'è un file con estensione `.sha256` che contiene l'impronta
del file.

- Su Linux esegui `sha256sum -c NOME.iso.sha256`.
- Su Windows esegui `Get-FileHash NOME.iso -Algorithm SHA256` e confronta a
  occhio il valore con quello scritto nel file `.sha256`.

Se l'impronta non coincide, non usare la ISO: riscaricala.

## Cosa provare

### Installazione

- [ ] Installazione con la cifratura del disco attiva.
- [ ] Installazione senza la cifratura del disco.
- [ ] Nella passphrase del disco cifrato, la tastiera italiana scrive i
      caratteri giusti.
- [ ] Installazione accanto a Windows, con Windows che parte ancora dopo.
- [ ] `controlla-pc.ps1` dà un esito che corrisponde al PC.

### Primo avvio

- [ ] Plasma Setup arriva alla fine.
- [ ] L'accesso con nome utente e password riesce.
- [ ] Il desktop compare.
- [ ] Tumas Benvenuto si apre al primo accesso.

### Uso quotidiano

- [ ] Il Wi-Fi si collega a una rete.
- [ ] Il Bluetooth trova e collega un dispositivo.
- [ ] L'audio esce dalle casse o dalle cuffie.
- [ ] Il microfono registra la voce.
- [ ] La webcam mostra l'immagine.
- [ ] La sospensione ferma il PC e la ripresa lo riaccende.
- [ ] La luminosità dello schermo si regola.
- [ ] Un secondo schermo viene riconosciuto e mostra il desktop.
- [ ] La stampante stampa una pagina di prova.
- [ ] Skanpage acquisisce un documento dallo scanner.
- [ ] LibreOffice apre un documento, lo modifica e lo salva.
- [ ] Un PDF si apre con Okular con il doppio clic.
- [ ] Un'immagine si apre con Gwenview.
- [ ] Un video si apre con Haruna.
- [ ] Lo stesso video si apre con VLC tramite «Apri con».
- [ ] Un file MP3 si apre con VLC.

### Video

- [ ] Dopo il primo collegamento a Internet e il riavvio del browser, un video
      H.264 si riproduce nel browser.
- [ ] `tumas codec status` mostra lo stato del codec.

### Programmi

- [ ] Un programma si installa da Discover e si avvia.
- [ ] Un file `.exe` semplice si apre con il doppio clic.
- [ ] `tumas compat add vcredist` mostra le licenze, chiede conferma e termina
      senza errori.
- [ ] `tumas libs install gtk2` installa il gruppo e, dopo il riavvio,
      `tumas libs` lo mostra come installato.

### Aggiornamento

- [ ] `tumas update` installa l'aggiornamento.
- [ ] Dopo il riavvio, `tumas version` mostra la versione nuova.
- [ ] `tumas rollback` riporta alla versione precedente.
- [ ] Con una libreria aggiunta, `tumas update` riesce e la libreria c'è ancora
      dopo il riavvio.

## Come segnalare un problema

Per segnalare un problema, compila il
[modulo di segnalazione](MODULO-SEGNALAZIONE.md): una copia per ogni
problema.

Le segnalazioni si fanno su [Tumas Link](https://link.tumas.net). Iscriviti
con il nome «Tester Tumas OS Alpha [nome.cognome]»: al posto di nome e
cognome scrivi i tuoi, in minuscolo e separati da un punto. Manda lì il
modulo compilato con gli allegati.

Scrivi alla persona che ti ha dato la ISO, se non riesci ad accedere a
Tumas Link.

Prima di segnalare, controlla i [Problemi noti](PROBLEMI-NOTI.md).

Includi sempre:

- la versione, che leggi con `tumas version`;
- il modello del PC e la scheda grafica;
- cosa stavi facendo;
- cosa ti aspettavi;
- cosa è successo;
- se succede sempre;
- una foto dello schermo.

## Raccogliere le informazioni tecniche

Prima di tutto, da utente normale e senza `sudo`, esegui:

```bash
tumas report
```

Il comando prepara il file `tumas-report-AAAAMMGG-HHMMSS.txt` nella cartella
Home e stampa il percorso. Il file va allegato alla segnalazione. Il comando
non cambia il sistema e non invia nulla: funziona anche senza rete.

Il file contiene la versione, lo stato dell'immagine, l'hardware, il codec
H.264, lo spazio su disco, i servizi falliti, gli arresti anomali e gli
errori dell'avvio attuale e di quello precedente.

Per un altro percorso usa `tumas report --output FILE`; un file già esistente
non viene sovrascritto.

Apri e rileggi il file prima di mandarlo. I nomi del PC e dell'utente,
gli indirizzi e i nomi delle reti vengono sostituiti in automatico con
segnaposto come `<user>`, `<host>`, `<ip>`, `<mac>`, `<email>` e `<network>`,
ma qualcosa può sfuggire: togli quello che non vuoi condividere.
Non mandare mai password o passphrase.

Se `tumas report` non c'è (versione vecchia) o non riesce, usa questi comandi
di sola lettura:

```bash
tumas status
systemctl --failed
journalctl -b -p err --no-pager
```

Per un blocco avvenuto al riavvio precedente:

```bash
journalctl -b -1 -p err --no-pager
```

L'uscita di questi comandi NON è oscurata: può contenere il nome del PC,
il nome utente e i nomi delle reti. Rileggila prima di mandarla e togli
quello che non vuoi condividere. Non mandare mai password o passphrase.

## Se il sistema non parte

Dopo un aggiornamento nel menu di avvio restano due versioni di Tumas OS.
Scegli la voce precedente e avvia il sistema. Quando il sistema è partito,
esegui `sudo rpm-ostree rollback` una volta sola per tenere la versione
precedente. Poi riavvia senza toccare il menu di avvio e controlla con
`tumas status` la versione in uso.

Se dopo l'accesso lo schermo resta bloccato o nero, passa a una console di
testo con `Ctrl+Alt+F3`, accedi con nome utente e password, raccogli le
informazioni della sezione «Raccogliere le informazioni tecniche» e torna al
desktop con `Ctrl+Alt+F1` o `Ctrl+Alt+F2`.

## Smettere di provare

Prima di smettere, copia su un disco esterno i file che ti servono, per
esempio con Dolphin.

La rimozione di Tumas OS installato accanto a Windows non è ancora
descritta. Non cancellare partizioni: chiedi prima a chi ti ha dato la ISO.
