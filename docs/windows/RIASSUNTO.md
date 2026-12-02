# Tumas OS su Windows: riassunto del lavoro

Ultimo aggiornamento: 03/12/2026

Questo file riassume il lavoro fatto su un PC Windows per costruire la ISO
x86_64 di Tumas OS e provarla in VMware Workstation. Quello che resta da
sistemare è in [DA-CORREGGERE.md](DA-CORREGGERE.md).

## In breve

- La ISO x86_64, cioè l'installatore Anaconda, si costruisce su Windows in
  una distro WSL dedicata, con gli script di `scripts/windows/`.
- La prova si fa in una VM di VMware Workstation creata da
  `crea-vm-vmware.ps1`. Per ora la ISO 0.1 è stata provata solo in QEMU
  (vedi "Prove").
- Il lavoro sta su due rami, **non ancora uniti a `main`**:
  - `windows/iso-vmware` di tumas-image;
  - `grafica/sistema-tumas-it` di tumas-artwork.
- I due rami vanno uniti insieme, prima tumas-artwork: la CI di tumas-image
  prende la grafica da `main` di tumas-artwork.

## PC e ambiente

| Voce | Valore |
| --- | --- |
| PC di prova | Windows 11 Pro (build 26300), Intel i7-14700, 32 GB di RAM |
| WSL | 3.0.5, distro `TumasOS-build`: Fedora 45 con systemd, utente root, Podman 6.2, just 1.59 |
| VMware | Workstation 26.0.1 (hardware virtuale 22), sopra Hyper-V |
| Spazio | la distro occupa circa 20 GB dopo la prima costruzione; ogni ISO circa 4,4 GB; il disco della VM cresce fino a 64 GB |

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
.\scripts\windows\costruisci-iso.ps1 -Ramo windows/iso-vmware -RamoGrafica grafica/sistema-tumas-it
.\scripts\windows\crea-vm-vmware.ps1 -Iso <ISO> -Sostituisci -Avvia
```

Senza `-Ramo` e `-RamoGrafica` si costruisce `main`. Si costruiscono solo i
commit: le modifiche non salvate restano fuori.

## Cosa cambia nell'immagine con questi rami

- **Utente**: Anaconda non chiede più nome utente e password. Al primo avvio
  non esiste nessun utente, quindi Plasma Setup mostra la sua pagina
  dell'account.
- **Niente mascotte KDE**:
  - avatar Tumas al posto di Konqi e Katie;
  - immagine finale di Plasma Setup Tumas;
  - nel nome host proposto da Plasma Setup, `tumas` al posto di `plasma`.
    Per ora la pagina propone solo `tumas` (vedi DA-CORREGGERE);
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
  sistema per ogni palette che ha la tabella `[sistema]`. Per ora c'è solo
  tumas-it; tumas.org, tumas.net e Solarized scuro e chiaro si aggiungeranno
  allo stesso modo.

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
- Restano da sistemare, e sono descritti in DA-CORREGGERE:
  - la schermata di accesso in inglese;
  - la scritta "Welcome to Plasma Desktop";
  - l'interruttore "Dark Theme";
  - il nome host;
  - fuso orario e orologio;
  - alcuni dettagli grafici di Breeze.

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
