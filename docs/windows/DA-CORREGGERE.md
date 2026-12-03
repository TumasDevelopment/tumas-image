# Da correggere

Ultimo aggiornamento: 03/12/2026

Cose rimaste aperte dopo il lavoro su Windows, da sistemare con correzioni
successive. Il resto del lavoro è descritto in [RIASSUNTO.md](RIASSUNTO.md).

Per ogni voce: cosa succede, perché e cosa fare.

## Corretto nel ramo `windows/correzioni-1`

Il primo giro di correzioni è del 03/12/2026, commit `c4f0e08`. La ISO
costruita da quel commit è stata provata in QEMU con due avvii (vedi
[RIASSUNTO.md](RIASSUNTO.md), sezione "Prove").

### Schermata di accesso in inglese

- **Era così**: il greeter di Plasma Login Manager restava in inglese. Prende
  la lingua da `/var/lib/plasmalogin/.config/plasma-localerc`, che nasce una
  volta sola con `LANG=C.UTF-8`.
- **Correzione**: `/usr/libexec/tumas-lingua-accesso` copia in quel file
  l'ultima `LANG=` di `/etc/locale.conf`, come utente `plasmalogin`. Lo
  lanciano due unità:
  - `tumas-lingua-accesso.service`, a ogni avvio, prima di
    `plasmalogin.service`;
  - `tumas-lingua-accesso.path`, quando `/etc/locale.conf` cambia. Così è
    giusto anche il primo greeter, subito dopo Plasma Setup.
- **Verificato**:
  - il greeter è in italiano subito dopo Plasma Setup e dopo il riavvio;
  - al primo avvio il journal mostra tre copie: `C.UTF-8` all'accensione,
    poi `en_US.UTF-8` e `it_IT.UTF-8`, a ogni cambio di `/etc/locale.conf`
    durante Plasma Setup;
  - l'etichetta SELinux del file resta `xdm_var_lib_t`.
- **Resta**: segnalare a KDE che Plasma Setup dovrebbe passare la lingua
  scelta anche alla schermata di accesso.

### Tutti i PC si chiamavano `tumas`

- **Correzione**: in `build.sh` la pagina del nome host di Plasma Setup usa
  `HostnameUtil.hostnameIsDefault()`, che è vero anche con il nome
  predefinito `tumas`. Ora la pagina propone `<utente>-pc`.
- **Verificato**:
  - con l'utente `provatumas` la pagina propone `provatumas-pc`;
  - non serve premere Invio: anche con "Next" hostnamed lo scrive come nome
    statico;
  - dopo il riavvio `hostnamectl` e `/etc/hostname` dicono `provatumas-pc`.

### Interruttore "Dark Theme" in Plasma Setup

- **Correzione**: `build.sh` aggiunge `available: false` alla pagina
  `org.kde.plasmasetup.prepare`, che conteneva solo quell'interruttore. Un
  controllo verifica che la riga sia una sola.
- **Verificato**: dopo "Data e ora" Plasma Setup passa direttamente a
  "Completato!".
- **Resta**: quando ci saranno temi chiari (Solarized chiaro), valutare una
  pagina che scelga tra gli schemi Tumas.

### Fuso orario chiesto due volte, orologio hardware in ora locale

- **Correzione**: nel kickstart di `disk_config/iso.toml` c'è ora
  `timezone Europe/Rome --utc`. Il kickstart è validato con `ksvalidator`
  (versione F45).
- **Verificato**:
  - l'installatore parte con Europe/Rome e senza avviso;
  - Plasma Setup propone Europe/Rome;
  - `/etc/adjtime` dice `UTC` e `timedatectl` dice "RTC in local TZ: no",
    anche dopo Plasma Setup e dopo il riavvio.
- **Resta**: sui PC che hanno anche Windows l'orologio hardware è in ora
  locale. Oggi l'installatore usa tutto il disco, quindi il caso non si
  presenta.

## Ancora da correggere

Le voci sono in ordine di importanza.

### "Welcome to Plasma Desktop" nella prima pagina di Plasma Setup

- **Cosa succede**: la prima pagina di Plasma Setup dice "Welcome to
  **Plasma Desktop**", con sotto "Powered by Tumas OS". Nella prova del
  03/12 è ancora così.
- **Perché**: il titolo è scritto nel programma (`/usr/libexec/plasma-setup`),
  non in un file che si possa sostituire. Il nome Tumas OS compare solo in
  "Powered by", che viene da `os-release`.
- **Cosa fare**:
  - **strada consigliata, a monte**: proporre a KDE di usare il nome di
    `os-release` anche nel titolo;
  - **in alternativa**: un pacchetto plasma-setup ricompilato con una patch,
    da rifare a ogni aggiornamento;
  - **da escludere**: una traduzione `.mo` modificata. La pagina compare
    prima della scelta della lingua, quindi resta in inglese.

### Prova delle ISO 0.1 in VMware

- **Cosa succede**: la ISO 0.1 e quella con le correzioni sono state provate
  solo in QEMU. In VMware è stata provata solo la ISO di `main`.
- **Perché**: VMware chiede l'UAC a ogni accensione (vedi "Gruppo
  `__vmware__`" più sotto) e durante le prove notturne nessuno poteva
  approvarlo.
- **Stato**: sul PC di prova la VM è già creata con la ISO di `c4f0e08`,
  con `crea-vm-vmware.ps1 -Sostituisci`. Manca solo l'accensione.
- **Cosa fare**:
  1. Accenderla, oppure lanciare `crea-vm-vmware.ps1 -Iso <ISO> -Sostituisci
     -Avvia`.
  2. Ripetere le verifiche di RIASSUNTO.md, più quelle proprie di VMware:
     open-vm-tools, risoluzione dello schermo e Secure Boot con le chiavi di
     VMware.

### Dettagli grafici ancora di Breeze

- **Cosa succede**:
  - Konsole usa lo schema colori Breeze;
  - l'avatar con le iniziali, quello di un utente senza immagine, è verde;
  - lo sfondo di Plasma Setup è a tinta unita, non lo sfondo TumasIT;
  - nel menu, la categoria "Aiuto" potrebbe contenere la guida di KDE: da
    verificare.
- **Cosa fare**:
  - generare con `genera-sistema.py` uno schema colori di Konsole per ogni
    palette e renderlo predefinito;
  - dare ai nuovi utenti l'avatar Tumas come immagine predefinita (da
    provare, per esempio con `/etc/skel/.face.icon`);
  - per lo sfondo e la guida, verificare se si possono cambiare senza
    modificare i programmi.

### `vconsole.keymap=` vuoto nella riga di avvio

- **Cosa succede**:
  - la riga di avvio del sistema installato contiene `vconsole.keymap=`
    senza valore;
  - nella prova del 03/12, dopo Plasma Setup, `localectl` dice `VC Keymap:
    it` e `/etc/vconsole.conf` ha `KEYMAP=it`;
  - la console testuale di Ctrl+Alt+F3 usa la tastiera italiana. Il login lì
    risulta su `pts/2`, quindi è una console in spazio utente, non quella
    del kernel.
- **Perché**: da capire. Probabilmente l'argomento lo aggiunge
  l'installatore, che senza il modulo Localization non ha una tastiera.
- **Cosa fare**:
  1. Verificare la tastiera nell'initramfs, che usa la mappa del kernel.
     Conta per la passphrase di un disco cifrato e per la shell di
     emergenza. Per esempio: installare con il disco cifrato e una
     passphrase con simboli che cambiano tra tastiera americana e italiana.
  2. Se serve, mettere `keyboard --vckeymap=it --xlayouts=it` nel kickstart,
     oppure togliere l'argomento nel `%post`. Vedi anche "Traduzioni e
     interfaccia di Plasma Setup" e "Lingua e tastiera dell'installatore".

### Errori nel journal

- **Cosa succede**: `systemctl --failed` non elenca unità di sistema, ma nel
  journal ci sono questi errori:
  - all'inizio di ogni avvio, udev non trova i gruppi `sgx`, `audio`,
    `video`, `lp`, `disk` e `kvm`. Le righe hanno ancora il nome host
    `tumas`, quindi vengono dall'initramfs;
  - tmpfiles dice che `/home`, `/srv` e `/root` "already exists and is not a
    directory";
  - "fchmod() of / failed: Read-only file system";
  - al primo avvio, quando Plasma Setup imposta il nome host:
    `systemd-hostnamed: Failed to remove "/run/systemd/default-hostname":
    Permission denied`;
  - `plasmalogin-helper` avvisa che la lingua è `C` con codifica
    `ANSI_X3.4-1968`. È un avviso di Qt;
  - l'unità utente `grub-boot-success.service` fallisce due minuti dopo ogni
    accesso.
- **Perché**:
  - udev: probabilmente nell'initramfs mancano i gruppi di sistema, che su
    ostree stanno in `/usr/lib/group` (nss-altfiles). Da verificare, ma è
    innocuo;
  - tmpfiles e fchmod: è normale su ostree con composefs. `/home`, `/srv` e
    `/root` sono collegamenti verso `/var`, e la radice è in sola lettura;
  - hostnamed: probabilmente è SELinux. Il nome statico viene scritto lo
    stesso;
  - `grub-boot-success`: **causa verificata il 03/12**. Su bootc `/boot` è
    montato in sola lettura (`ro`), e `grub2-set-bootflag boot_success`
    fallisce con "Creating tmpfile failed: Read-only file system". Il timer
    utente `grub-boot-success.timer` parte nella sessione di ogni utente
    normale: `ConditionUser=!@system` esclude solo gli utenti di sistema.
- **Cosa fare**:
  1. Controllare se succede lo stesso su Fedora Kinoite 45 senza modifiche.
     Se sì, lasciare stare udev, tmpfiles, hostnamed e l'avviso di Qt.
  2. Per `grub-boot-success`, capire prima se su bootc GRUB usa
     `boot_success`. Su Fedora serve a nascondere il menu dopo un avvio
     riuscito. Se non lo usa, spegnere l'unità per tutti gli utenti
     nell'immagine, per esempio:
     - con un drop-in che aggiunge `ConditionPathExists=!/run/ostree-booted`;
     - oppure con `systemctl --global mask grub-boot-success.timer` in
       `build.sh`.

### Traduzioni e interfaccia di Plasma Setup

- **Cosa succede**:
  - scelto l'italiano, sono tradotti solo i titoli delle pagine.
    Descrizioni, pulsanti ("Back", "Next", "Restart", "Shut Down") e testi
    della pagina finale restano in inglese;
  - nella pagina della lingua, nella prova del 03/12 la ricerca "Ital" ha
    dato una lista vuota (nella prova precedente trovava "Ital" ma non
    "Italiano"). L'italiano si trova scorrendo l'elenco: "Italiano (Italia)"
    viene dopo "Íslenska";
  - nella pagina della tastiera, scelto "Italian" a sinistra, l'elenco
    delle varianti a destra si apre con "Ladin (German keyboard)" già
    selezionata. La variante "Italian" semplice è in fondo all'elenco e va
    scelta a mano;
  - nella pagina "Data e ora", a 1280x800, il pulsante "+" dello zoom della
    mappa è coperto dal menu del fuso orario.
- **Perché**: le traduzioni sono incomplete, e gli altri sono limiti di
  Plasma Setup stesso.
- **Cosa fare**:
  - provare `keyboard --vckeymap=it --xlayouts=it` nel kickstart: forse
    Plasma Setup parte con la tastiera italiana già scelta (vedi anche
    `vconsole.keymap=`);
  - per il resto, niente nell'immagine. Eventualmente contribuire le
    traduzioni a KDE e segnalare gli altri difetti.

## Appunti per il futuro

### Pubblicare l'immagine su ghcr, perché `bootc upgrade` funzioni

- **Cosa succede**: il sistema installato segue
  `ghcr.io/tumasdevelopment/tumas-os:latest`, perché il `%post` del kickstart
  fa `bootc switch`. L'immagine però non è pubblicata, quindi
  `bootc upgrade` fallisce.
- **Perché**: i repository sono privati e `build.yml` pubblica solo se la
  variabile del repository `PUBBLICA_IMMAGINE` vale `true`.
- **Cosa fare**:
  1. Decidere se il pacchetto su ghcr sarà pubblico o privato. Se è
     pubblico, i PC non hanno bisogno di credenziali. Se è privato, ogni PC
     ha bisogno di un token in sola lettura in `/etc/ostree/auth.json`.
  2. Impostare `PUBBLICA_IMMAGINE=true`.
  3. In una VM installata dalla ISO, provare `sudo bootc upgrade --check`.

### La ISO della CI non viene ritoccata

- **Cosa succede**: `build-disk.yml`, oggi disattivato, crea la ISO con il
  solo bootc-image-builder. Quella ISO avrebbe ancora l'etichetta
  `Fedora-S-dvd-x86_64-45`, il "45" nel menu e la grafica di Fedora
  nell'installatore.
- **Perché**: il ritocco (`scripts/windows/ritocca-iso.sh`) è agganciato solo
  alla costruzione su Windows.
- **Cosa fare**: quando si riattiva `build-disk.yml`, lanciare
  `ritocca-iso.sh` dopo bootc-image-builder. Sul runner servono xorriso,
  mtools, cpio, squashfs-tools e isomd5sum. In alternativa si sposta il
  ritocco in una ricetta del Justfile, fuori da `scripts/windows/`.

### Lingua e tastiera dell'installatore

- **Cosa succede**: l'installatore è in inglese con la tastiera americana,
  perché in `disk_config/iso.toml` il modulo Localization non è attivo.
  Lingua e tastiera del sistema le chiede poi Plasma Setup al primo avvio.
- **Cosa fare**: decidere se attivare il modulo Localization nell'installatore
  o lasciare tutto a Plasma Setup.

### Resti di KDE che non si tolgono con un file

- **"Informazioni su KDE"**: la finestra che le applicazioni KDE aprono dal
  menu Aiuto mostra Konqi. L'immagine è compilata nelle librerie KDE
  Frameworks.
- **Icone e cursori Breeze**: le icone `start-here-kde` e `kde` mostrano il
  logo KDE.
- **Cosa fare**: per le icone, un tema che eredita da Breeze e sostituisce
  solo quelle icone con il logo Tumas. Per "Informazioni su KDE" servirebbe
  una modifica alle librerie: meglio lasciarla.

### Avviso di bootc-image-builder sul buildstamp

- **Cosa succede**: nella fase dracut dell'installatore bootc-image-builder
  chiede `install: ["./buildstamp"]`, e dracut-install fallisce senza fermare
  la costruzione.
- **Cosa fare**: niente di urgente. Ora il ritocco della ISO mette comunque
  un `.buildstamp` Tumas in `images/product.img`. Da riguardare con le
  prossime versioni di bootc-image-builder.

### Prova senza VMware: QEMU nella distro

- **Cosa succede**: se VMware non si può accendere, la ISO si può provare
  con QEMU e OVMF nella distro `TumasOS-build`, che ha `/dev/kvm`. Le due
  ISO 0.1 sono state provate così, ma gli script usati non sono nel
  repository.
- **Cosa fare**: se serve di nuovo, aggiungere a `scripts/windows/` uno
  script di prova con QEMU:
  - pacchetti `qemu-system-x86-core`, `qemu-img` ed `edk2-ovmf`;
  - macchina q35 con SMM, `OVMF_CODE.secboot.fd` e una copia di
    `OVMF_VARS.secboot.fd` (chiavi Microsoft);
  - disco qcow2;
  - VNC solo su 127.0.0.1, con la password letta da un file.

  Il VNC di QEMU usa la mappa di tastiera americana: con l'ospite in
  italiano, i simboli vanno tradotti.

### Gruppo `__vmware__` sul PC Windows

- **Cosa succede**: VMware accende le VM solo ai membri del gruppo locale
  `__vmware__` o da amministratore. Sul PC di prova il gruppo è vuoto e ogni
  accensione chiede l'UAC.
- **Cosa fare**: una volta, da amministratore,
  `Add-LocalGroupMember -Group '__vmware__' -Member "$env:USERDOMAIN\$env:USERNAME"`,
  poi uscire da Windows e rientrare. Riguarda il PC, non il repository.
