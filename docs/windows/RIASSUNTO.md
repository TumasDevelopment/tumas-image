# Tumas OS su Windows: riassunto del lavoro

Documento storico, fermo al 05/12/2026 e alla versione 0.1. Per lo stato
attuale vedere `DA-CORREGGERE.md` e `../PROBLEMI-NOTI.md`.

Ultimo aggiornamento: 05/12/2026

Questo file riassume il lavoro fatto su un PC Windows per costruire la ISO
x86_64 di Tumas OS e provarla in VMware Workstation. Quello che resta da
sistemare è in [DA-CORREGGERE.md](DA-CORREGGERE.md).

## In breve

- La ISO x86_64, cioè l'installatore Anaconda, si costruisce su Windows in
  una distro WSL dedicata, con gli script di `scripts/windows/`.
- La prova si fa in una VM di VMware Workstation creata da
  `crea-vm-vmware.ps1`. Per ora le ISO dei rami di lavoro, compresi i due
  giri di correzioni, sono state provate solo in QEMU (vedi "Prove").
- I rami di lavoro (`windows/iso-vmware`, `windows/correzioni-1`, `-2` e
  `-3` di tumas-image; `grafica/sistema-tumas-it`, `grafica/correzioni-1` e
  `grafica/temi-sistema` di tumas-artwork) sono uniti in `main` dal
  05/12/2026. Il quarto giro di correzioni, dal ramo `windows/correzioni-4`
  di tumas-image (commit `4abf5ee` e `ab85ac4`, con i test nel ramo
  `codex/test-sfondo-tema`), è stato unito in `main` il 05/12/2026 (`572b077`).
  Il quinto giro, dal ramo `codex/portafogli-lingua` (traduzioni del
  portafogli e installatore in italiano), è stato provato in QEMU e unito in
  `main` il 05/12/2026 (`9faa647`).

## PC e ambiente

| Voce | Valore |
| --- | --- |
| PC di prova | Windows 11 Pro (build 26300), Intel i7-14700, 32 GB di RAM |
| WSL | 3.0.5, distro `TumasOS-build`: Fedora 45 con systemd, utente root, Podman 6.2, just 1.59 |
| VMware | Workstation 26.0.1 (hardware virtuale 22), sopra Hyper-V |
| Spazio | la distro occupa circa 20 GB dopo la prima costruzione; ogni ISO tra 4,7 e 4,9 GB; il disco della VM cresce fino a 64 GB |

## Script di `scripts/windows/`

| Script | Cosa fa |
| --- | --- |
| `prepara-ambiente.ps1` | Installa e configura la distro `TumasOS-build`, controlla VMware e il gruppo `__vmware__`. Si può rilanciare |
| `prepara-distro.sh` | Dentro la distro: `configura` scrive `/etc/wsl.conf` e installa i pacchetti, `verifica` fa 6 controlli |
| `costruisci-iso.ps1` e `costruisci-iso.sh` | Copiano in `/root/TumasOS` i commit chiesti, lanciano `just build` e bootc-image-builder, ritoccano la ISO e la copiano su Windows con la somma SHA256 e un `.txt` di provenienza |
| `ritocca-iso.sh` | Mette l'etichetta `Tumas-S-dvd-x86_64-<versione>`, la versione di Tumas OS nel menu e nell'installatore, la grafica di Anaconda (`images/product.img`), rifà la partizione EFI e la somma MD5, poi controlla il risultato |
| `crea-vm-vmware.ps1` | Crea la VM di prova: UEFI con Secure Boot, disco SATA, rete NAT. Opzioni `-Sostituisci` e `-Avvia` |
| `comune.ps1` | Funzioni in comune tra gli script PowerShell |

Uso, da PowerShell nella cartella di tumas-image:

```powershell
.\scripts\windows\prepara-ambiente.ps1    # una volta
.\scripts\windows\costruisci-iso.ps1 -Ramo windows/correzioni-2 -RamoGrafica grafica/correzioni-1
.\scripts\windows\crea-vm-vmware.ps1 -Iso <ISO> -Sostituisci -Avvia
```

Senza `-Ramo` e `-RamoGrafica` si costruisce `main`. La ISO del solo primo
giro di correzioni si costruisce con `-Ramo windows/correzioni-1
-RamoGrafica grafica/sistema-tumas-it`, la ISO 0.1 senza correzioni con
`-Ramo windows/iso-vmware` e la stessa grafica. `windows/correzioni-2` va
costruito con la grafica di `grafica/correzioni-1`: con quella precedente
la costruzione si ferma, perché mancano gli schemi colore di Konsole e gli
sfondi in JPEG XL.

Si costruiscono solo i commit, presi dal clone su Windows. Le modifiche non
salvate restano fuori, mentre un ramo non ancora pubblicato si costruisce
lo stesso.

## Cosa cambia nell'immagine con questi rami

- **Utente**: Anaconda non chiede più nome utente e password. Al primo avvio
  non esiste nessun utente, quindi Plasma Setup mostra la sua pagina
  dell'account.
- **Niente mascotte KDE**:
  - avatar Tumas al posto di Konqi e Katie;
  - immagine finale di Plasma Setup Tumas;
  - nel nome host proposto da Plasma Setup, `tumas` al posto di `plasma`.
    Con `windows/correzioni-1` la pagina propone `<utente>-pc`;
  - tolti Welcome Center (con la pagina Tumas) e segnalatore di crash
    (drkonqi);
  - la costruzione si ferma se in `/usr` resta un file di Konqi o Katie.
- **Niente Fedora e KDE nella grafica**:
  - tolti look-and-feel e sfondi Fedora e KDE;
  - schermata di accesso, blocco schermo e temi di Plasma ripiegano sullo
    sfondo TumasIT;
  - splash di Plasma Tumas, anche al posto di quello di Breeze;
  - avvio con il tema Plymouth `tumas-it`;
  - installatore con la grafica Tumas (barra laterale, logo, intestazione).
- **ISO**: etichetta `Tumas-S-dvd-x86_64-0.1` e voci del menu "Install Tumas
  OS 0.1", al posto di `Fedora-S-dvd-x86_64-45` e "45".
- **`systemd-remount-fs`**: il `%post` del kickstart commenta la riga `/` che
  Anaconda scrive in `/etc/fstab`. La radice è composefs e il servizio
  falliva.
- **Più temi**: `genera-sistema.py` di tumas-artwork crea la grafica di
  sistema per ogni palette che ha la tabella `[sistema]`: dal ramo
  `grafica/temi-sistema` tumas-it, tumas.net, tumas.org e Solarized.
- **Con `windows/correzioni-1`**:
  - la schermata di accesso è nella lingua scelta in Plasma Setup. La copia
    da `/etc/locale.conf` il servizio `tumas-lingua-accesso`;
  - Plasma Setup propone come nome host `<utente>-pc`;
  - Plasma Setup non mostra più l'interruttore "Dark Theme", che conosce
    solo Breeze;
  - il fuso orario predefinito è Europe/Rome, con l'orologio hardware in
    UTC.
- **Con `windows/correzioni-2`** e la grafica di `grafica/correzioni-1`:
  - Konsole usa i colori della palette, con il profilo "Tumas";
  - i nuovi utenti hanno l'avatar Tumas: nella pagina dell'account di
    Plasma Setup, nella schermata di accesso, nel menu e nella schermata di
    blocco. Lo assegna il servizio `tumas-avatar`; un'immagine scelta poi
    nelle Impostazioni resta;
  - Plasma Setup ha lo sfondo scuro di Tumas IT;
  - il menu delle applicazioni non mostra più la guida di KDE (F1 continua
    a funzionare), e i menu "Aiuto" dei programmi di sistema non hanno più
    "Informazioni su KDE" e "Dona";
  - le icone col logo KDE, come `start-here-kde` e `kde`, mostrano il logo
    Tumas, con il tema di icone `tumas`, che eredita da breeze-dark;
  - il timer utente `grub-boot-success` non parte più su bootc, dove
    falliva.
- **Con `windows/correzioni-3`** e la grafica di `grafica/temi-sistema`:
  - un tema globale per palette (Tumas IT, Tumas Development, Tumas
    Foundation, Solarized), con schema colori, splash e tema Plymouth;
    Solarized usa il logo di Tumas Foundation;
  - Konsole segue lo schema colori scelto nelle Impostazioni o con il tema
    globale (servizio utente `tumas-konsole-colori`);
  - le pagine "Portafogli di KDE" e "Segnalazioni degli utenti" non sono più
    nelle Impostazioni, e KWalletManager non è nel menu;
  - schemi di Konsole senza colori ANSI doppi, icone `plasma` e
    `plasmashell` col logo Tumas, tastiera italiana dal kickstart.
- **Con `windows/correzioni-4`**:
  - Plasma Setup propone la variante della tastiera semplice ("Italian");
  - la riga di avvio ha `vconsole.keymap=it` invece del valore vuoto;
  - lo sfondo segue il tema globale (servizio utente `tumas-sfondo-tema`).

## Prove

### ISO di `main` (02/12/2026)

- Costruzione in 13 minuti, download compresi.
- Installazione con disco NVMe: quasi ferma. Il controller NVMe virtuale di
  VMware sopra Hyper-V perde gli interrupt.
- Installazione con disco SATA: 2 minuti e mezzo, nessun errore.
- Sistema installato, verificato:
  - Secure Boot attivo;
  - "Tumas OS 0.1 Alpha" in `os-release`;
  - `bootc status` segue `ghcr.io/tumasdevelopment/tumas-os:latest`;
  - Flatpak con `fedora` e `flathub`;
  - open-vm-tools attivo;
  - desktop con sfondo, schema colori e logo Tumas.
- Problemi trovati, corretti nei rami di lavoro: `systemd-remount-fs`
  fallito, Konqi in Plasma Setup e negli avatar, logo Fedora
  nell'installatore, "45" nell'etichetta e nel menu, sfondo Fedora nella
  schermata di accesso.

### ISO 0.1 dei rami di lavoro (02-03/12/2026)

- Costruzione in 11 minuti. Il ritocco ha superato tutti i suoi controlli:
  El Torito, partizione EFI, `product.img`, etichetta, `checkisomd5`.
- **Provata in QEMU, non in VMware.** VMware chiede l'UAC a ogni
  accensione, perché il gruppo `__vmware__` è vuoto, e durante la prova
  notturna nessuno poteva approvarlo. La prova si è fatta nella distro WSL:
  - QEMU 11.1 con OVMF e Secure Boot (chiavi Microsoft);
  - 4 vCPU, 6 GB, disco IDE.

  La prova in VMware resta da fare (vedi [DA-CORREGGERE.md](DA-CORREGGERE.md)).
- Verificato:
  - con Secure Boot attivo, il menu mostra "Install Tumas OS 0.1" e "Test
    this media & install Tumas OS 0.1";
  - l'installatore parte dalla nuova etichetta e ha la grafica Tumas:
    barra laterale, logo T, intestazione "TUMAS OS 0.1 INSTALLATION";
  - l'installatore non ha le pagine dell'utente e di root, e l'installazione
    dura circa 4 minuti;
  - all'avvio parte il tema Plymouth `tumas-it`;
  - Plasma Setup chiede lingua, tastiera, account (nome, nome utente e
    password; l'utente è amministratore) e nome host. Alla fine mostra
    l'immagine Tumas;
  - dopo l'accesso: sfondo TumasIT, logo T nel menu, menu e pannello in
    italiano, schermata di blocco con lo sfondo TumasIT;
  - `systemd-remount-fs` è attivo (exited, SUCCESS) e
    `systemctl --failed` non elenca unità;
  - la riga di avvio contiene `rhgb quiet`, e la voce EFI si chiama "Tumas
    OS";
  - `hostnamectl` mostra "Tumas OS 0.1 Alpha", e il sistema segue
    `ghcr.io/tumasdevelopment/tumas-os:latest`;
  - dopo Plasma Setup la lingua di sistema è `it_IT.UTF-8`, con tastiera
    italiana;
  - riavvio e spegnimento funzionano.
- Problemi trovati, descritti in DA-CORREGGERE. I primi quattro sono
  corretti in `windows/correzioni-1`, i dettagli grafici quasi tutti in
  `windows/correzioni-2` (vedi le prove seguenti):
  - la schermata di accesso in inglese;
  - l'interruttore "Dark Theme";
  - il nome host;
  - fuso orario e orologio;
  - la scritta "Welcome to Plasma Desktop", ancora da correggere;
  - alcuni dettagli grafici di Breeze.

### ISO 0.1 con le prime correzioni (03/12/2026)

- ISO `tumas-os-0.1-20261203-c4f0e08-x86_64.iso`, dal ramo
  `windows/correzioni-1`. Costruzione in 11 minuti, senza errori nuovi nel
  log.
- Provata in QEMU come la precedente, con due avvii: installazione e
  Plasma Setup, poi un riavvio.
- Verificato:
  - l'installatore parte con il fuso Europe/Rome, senza avviso;
  - Plasma Setup chiede lingua, tastiera, account, nome host, data e ora,
    poi passa a "Completato!". La pagina "Dark Theme" non c'è più;
  - la pagina del nome host propone `<utente>-pc`. Il nome viene scritto
    come nome statico anche con "Next", senza Invio, e resta dopo il
    riavvio;
  - la schermata di accesso è in italiano subito dopo Plasma Setup e dopo il
    riavvio;
  - l'orologio hardware è in UTC (`/etc/adjtime` e `timedatectl`), anche
    dopo il riavvio;
  - `systemctl --failed` non elenca unità di sistema;
  - la console di Ctrl+Alt+F3 ha la tastiera italiana.
- Trovato: l'unità utente `grub-boot-success.service` fallisce due minuti
  dopo ogni accesso, perché su bootc `/boot` è in sola lettura. Non dipende
  dalle correzioni, ed è corretto in `windows/correzioni-2`.

### ISO 0.1 col secondo giro di correzioni (03-04/12/2026)

- Prima ISO: `tumas-os-0.1-20261203-881904f-x86_64.iso`, dal commit
  `881904f` di `windows/correzioni-2`, con la grafica di
  `grafica/correzioni-1`. Provata in QEMU come le precedenti:
  installazione, Plasma Setup, controlli e un riavvio.
  - Konsole, avatar, guida e menu "Aiuto", icone e `grub-boot-success`
    erano come previsto.
  - Plasma Setup però aveva lo sfondo Tumas IT chiaro: prende quello scuro
    solo se lo schema colori si chiama `BreezeDark`.
  - Un'immagine scelta nelle Impostazioni resta, anche dopo il riavvio: la
    mostrano il menu, la schermata di blocco e quella di accesso.
  - Sei cambi del nome in 0,2 secondi mandavano in errore
    `tumas-avatar.path` fino al riavvio.
- Due revisioni del codice, una generale e una di sicurezza, non hanno
  trovato problemi gravi. Le loro correzioni, con quelle dei due problemi
  qui sopra, sono nel commit `23889e0`. Prima della nuova ISO sono state
  provate:
  - `tumas-avatar` in 17 casi, con un `busctl` finto in un container;
  - i frammenti nuovi di `build.sh` in un container dell'immagine;
  - `tumas-avatar` e lo script dello sfondo di Plasma Setup nella VM della
    prova precedente, col vero AccountsService: un utente nuovo e 8 cambi
    del nome in 4 secondi, senza errori.
- ISO `tumas-os-0.1-20261203-23889e0-x86_64.iso`, installata da zero in
  QEMU. Verificato:
  - Plasma Setup ha lo sfondo scuro di Tumas IT e l'avatar Tumas nella
    pagina dell'account;
  - propone il nome host `<utente>-pc` e il fuso Europe/Rome, e alla fine
    mostra "Completato!" con l'immagine Tumas;
  - la schermata di accesso è in italiano, con l'avatar Tumas;
  - Konsole ha i colori Tumas;
  - l'avatar è in `/var/lib/AccountsService/icons/<utente>` ed è
    registrato in AccountsService;
  - `tumas-avatar` e `tumas-lingua-accesso` non hanno più il limite di
    avvii (`StartLimitIntervalUSec=0`);
  - il timer `grub-boot-success` resta fermo;
  - la lingua di sistema è `it_IT.UTF-8`;
  - nessuna unità fallita, né di sistema né dell'utente. Nel journal ci
    sono solo errori già noti (vedi DA-CORREGGERE).
- Il resto è in DA-CORREGGERE, sezione "Ancora da correggere".

### ISO 0.1 col terzo giro di correzioni (05/12/2026)

- ISO di `4fb0099` (`windows/correzioni-3`, grafica di
  `grafica/temi-sistema`), installata da zero in QEMU: i quattro temi
  globali con il loro schema, pannello e splash; tastiera italiana subito
  dopo l'installazione; icone `plasma`; schemi di Konsole senza doppioni.
  Controlli in `scripts/windows/qemu/ospite/verifica-temi.sh`.
- ISO di `1f74188`, installata da zero in QEMU. Verificato con
  `scripts/windows/qemu/ospite/verifica-konsole.sh`:
  - Konsole prende lo schema di ogni tema globale Tumas e, per Breeze, uno
    schema scuro o chiaro; al primo accesso non crea copie del profilo;
  - nelle Impostazioni non si trovano più le pagine di KWallet e della
    telemetria; `ksecretd` è attivo;
  - lo splash di Solarized ha il logo di Tumas Foundation.

### ISO 0.1 col quarto giro di correzioni (05/12/2026)

- ISO di `4abf5ee` (`windows/correzioni-4`, grafica di `main`), installata
  da zero in QEMU. Verificato con
  `scripts/windows/qemu/ospite/verifica-correzioni-4.sh`:
  - in Plasma Setup è già selezionata la variante "Italian";
  - `vconsole.keymap=it` nella riga di avvio, nella voce di avvio e nel log
    del kickstart;
  - lo sfondo cambia con il tema globale in 7 casi su 7;
  - all'accesso nessuna finestra di KWallet.
- Restano aperti, tra l'altro, la tastiera nell'initramfs e i testi
  "Portafogli di KDE" nelle traduzioni: vedi DA-CORREGGERE.

## Decisioni

- Si costruisce in una distro WSL dedicata, da root, su copie dei repository
  in ext4. Sui file di Windows si perdono permessi Unix e fine riga.
- Le credenziali di GitHub restano su Windows: la distro copia i repository
  dalle cartelle di Windows.
- `.gitattributes` impone LF a tutti i file di testo. Gli script `.ps1` sono
  in UTF-8 con BOM, perché PowerShell 5.1 legga gli accenti.
- `os-release` tiene `ID=fedora` e `VERSION_ID=45`, perché li usano dnf,
  bootc-image-builder e altri strumenti. bootc-image-builder ne ricava
  etichetta e versione della ISO, per questo la ISO viene ritoccata dopo.
- La VM usa un disco SATA (vedi le prove).
- L'installatore resta interattivo: si sceglie solo il disco.
- La lingua della schermata di accesso la copia un servizio di Tumas OS
  (`tumas-lingua-accesso`), senza modificare Plasma Login Manager. L'unità
  `.path` serve al primo greeter, che parte subito dopo Plasma Setup, senza
  riavvio.
- La pagina `org.kde.plasmasetup.prepare` di Plasma Setup si salta tutta:
  conteneva solo l'interruttore "Dark Theme", che conosce solo Breeze e non
  gli schemi Tumas.
- Il fuso orario predefinito è Europe/Rome, con l'orologio hardware in UTC
  come di norma su Linux. Si può cambiare in Plasma Setup.
- Il timer utente `grub-boot-success` si ferma sui sistemi bootc con un
  drop-in (`ConditionPathExists=!/run/ostree-booted`). Su bootc `/boot` è
  in sola lettura, e il `grub.cfg` statico di bootupd non legge
  `boot_success`.
- L'avatar dei nuovi utenti lo assegna il servizio `tumas-avatar`, una sola
  volta per utente, tramite AccountsService. Serve un servizio perché
  AccountsService non copia le immagini che stanno sotto `/usr/share`, e la
  schermata di accesso legge solo `/var/lib/AccountsService/icons/`.
  Un'immagine scelta dall'utente non viene toccata.
- I resti di KDE si tolgono con configurazione, temi e restrizioni kiosk,
  senza modificare o ricompilare i programmi: così non ci sono modifiche da
  mantenere a ogni aggiornamento.
- Lo sfondo scuro di Plasma Setup vale solo per l'utente `plasma-setup`.
  Uno script in `/etc/xdg/plasma-workspace/env/` mette davanti alle
  cartelle dei dati `/usr/share/tumas/plasma-setup`, dove lo sfondo
  "Default" è scuro in tutte e due le varianti. Plasma Setup sceglie la
  variante scura solo con lo schema `BreezeDark`; così gli altri utenti non
  vedono differenze.

## Trappole di Windows

- PowerShell 5.1 rovina le virgolette passate a `wsl.exe`: gli script Linux
  si lanciano da file, con `wsl -d TumasOS-build -u root -- bash <file>`.
- L'output di `wsl.exe` in una pipe di PowerShell perde gli accenti.
- VMware accende le VM solo ai membri del gruppo locale `__vmware__` o a chi
  lo esegue come amministratore. Sul PC di prova il gruppo era vuoto e ogni
  accensione chiedeva l'UAC.
- `vmrun -T ws list` senza elevazione non vede le VM accese come
  amministratore. Per questo `crea-vm-vmware.ps1 -Sostituisci` controlla anche
  i file `.lck`.
- Dopo la prima accensione, nel vmx VMware scrive `RemoteDisplay.vnc.key`,
  la password VNC offuscata ma reversibile. Il VNC serve solo per le prove
  automatiche e va tolto alla fine.
- Il controller NVMe virtuale di VMware, sopra Hyper-V, perde gli interrupt
  con l'installatore di Fedora 45: "I/O timeout, completion polled" ogni 30
  secondi circa. Con SATA non succede.
