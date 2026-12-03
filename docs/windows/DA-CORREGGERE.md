# Da correggere

Ultimo aggiornamento: 04/12/2026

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

## Corretto nel ramo `windows/correzioni-2`

Il secondo giro di correzioni è del 03/12/2026: commit `881904f` e `23889e0`
in tumas-image, `af610fc` nel ramo `grafica/correzioni-1` di tumas-artwork.
`23889e0` raccoglie le correzioni venute dalla revisione del codice e da
quella di sicurezza. La ISO di `23889e0` è stata provata in QEMU con
un'installazione da zero, finita il 04/12/2026 (vedi
[RIASSUNTO.md](RIASSUNTO.md), sezione "Prove").

### Unità utente `grub-boot-success` fallita dopo ogni accesso

- **Perché falliva**: su bootc `/boot` è montato in sola lettura, e
  `grub2-set-bootflag boot_success` falliva con "Creating tmpfile failed:
  Read-only file system". Il timer parte nella sessione di ogni utente
  normale.
- **Correzione**: due drop-in in `/usr/lib/systemd/user/`,
  `grub-boot-success.timer.d/50-tumas.conf` e
  `grub-boot-success.service.d/50-tumas.conf`, con
  `ConditionPathExists=!/run/ostree-booted`. Si può fare perché su bootc il
  `grub.cfg` è quello statico di bootupd (`/usr/lib/bootupd/grub2-static/`),
  che non legge `boot_success`: lo usano solo gli script di
  `grub2-mkconfig`.
- **Verificato**: `/boot/grub2/grub.cfg` senza `boot_success`; il timer viene
  saltato a ogni accesso; 0 unità utente fallite.

### Konsole con lo schema colori Breeze

- **Correzione**: `genera.py` di tumas-artwork crea uno schema di Konsole per
  ogni palette e variante (6 file `.colorscheme`). `build.sh` li copia in
  `/usr/share/konsole/`, scrive il profilo `Tumas.profile` (schema
  `TumasITScuro`) e lo rende predefinito con `DefaultProfile=` in
  `/etc/xdg/konsolerc`.
- **Verificato**: Konsole si apre col profilo "Tumas" e i colori di Tumas IT.

### Avatar con le iniziali per i nuovi utenti

- **Correzione**:
  - `/etc/skel/.face` ("Tumas Logo.png") e `.face.icon`;
  - nella pagina account di Plasma Setup l'avatar mostra il logo Tumas
    (`source:` dell'AvatarButton, cambiato da `build.sh`);
  - il servizio `tumas-avatar` (all'avvio, prima del greeter, e con
    un'unità path su `/etc/passwd`) copia il logo in
    `/var/lib/AccountsService/icons/<utente>` e lo registra con
    `SetIconFile`, una sola volta per ogni utente umano senza immagine. Il
    greeter guarda solo quella cartella.
- **Verificato**: avatar Tumas nella pagina account, nel greeter, in Kickoff
  e nella schermata di blocco; i nuovi account prendono il logo.
  Un'immagine scelta nelle Impostazioni resta anche dopo il riavvio.

### Sfondo di Plasma Setup a tinta unita

- **Correzione**: Plasma Setup cerca nomi fissi in JPEG XL
  (`wallpapers/Default/contents/images/5120x2880.jxl` e `1440x2960.jxl`,
  oppure `images_dark/`). `genera.py` ora crea anche questi formati,
  `genera-png.sh` li converte con `cjxl` (pacchetto `libjxl-utils`) e
  `build.sh` crea `/usr/share/wallpapers/Default` verso `TumasIT`.
- **Variante scura**: Plasma Setup prende `images_dark/` solo se lo schema
  colori si chiama esattamente `BreezeDark`. Per la sola sessione
  dell'utente `plasma-setup`, lo script
  `/etc/xdg/plasma-workspace/env/tumas-plasma-setup.sh` mette davanti a
  `XDG_DATA_DIRS` la cartella `/usr/share/tumas/plasma-setup`, dove
  `Default` ha le immagini scure anche in `images/`. Gli altri utenti non
  vedono differenze.
- **Verificato**: sfondo scuro di Tumas IT nella prima pagina di Plasma
  Setup; nessun doppione nella scelta dello sfondo del desktop.

### Guida di KDE e "Informazioni su KDE" nei menu

- **Correzione**: `NoDisplay=true` in `org.kde.khelpcenter.desktop` (F1
  continua a funzionare); nel kdeglobals di sistema
  `[KDE Action Restrictions]` con `action/help_about_kde=false` e
  `action/help_donate=false`.
- **Verificato**: il menu Aiuto di Konsole non ha più "Informazioni su KDE"
  e "Dona"; khelpcenter ha `NoDisplay=true`.
- **Resta**: "Segnala un bug", che serve. Le restrizioni non valgono per le
  applicazioni Flatpak, e le app Kirigami possono avere una propria pagina
  "Informazioni su KDE".

### Icone col logo KDE

- **Correzione**: tema di icone `tumas` (`Inherits=breeze-dark,hicolor`), in
  cui `start-here*`, `kde`, `kde-symbolic` e `distributor-logo` sono
  collegamenti al logo Tumas. È il tema predefinito nel look-and-feel e in
  kdeglobals.
- **Verificato**: 90 collegamenti, nessuno rotto; quelle icone arrivano dal
  tema `tumas`.
- **Resta**: le icone `plasma` e `plasmashell` (logo di Plasma) vengono
  ancora da breeze-dark.

### Correzioni dalle revisioni del codice

- `StartLimitIntervalSec=0` in `tumas-avatar.service` e
  `tumas-lingua-accesso.service`. Prima, 6 cambi di `/etc/passwd` in pochi
  secondi mandavano in errore l'unità path fino al riavvio (provato in QEMU
  con 6 cambi di nome in 0,2 secondi). `/etc/locale.conf` aveva lo stesso
  rischio, molto più raro.
- `tumas-avatar` più robusto: copia atomica, `busctl --timeout=10`, segno con
  l'UID, salta gli account che hanno già un'immagine, fino a 3 giri se
  `/etc/passwd` cambia mentre lavora.
- In `build.sh` la modifica della pagina account di Plasma Setup controlla,
  come le altre, che il testo da cambiare ci sia esattamente una volta;
  quella di khelpcenter vuole un solo gruppo nel file. Se no, la costruzione
  si ferma.
- **Verificato**: 17 casi con un `busctl` finto, una prova col vero
  AccountsService nella VM e l'installazione da zero.

## Ancora da correggere

Le voci sono in ordine di importanza.

### "Welcome to Plasma Desktop" nella prima pagina di Plasma Setup

- **Cosa succede**: la prima pagina di Plasma Setup dice "Welcome to
  **Plasma Desktop**", con sotto "Powered by Tumas OS". Nelle prove del
  03/12, anche con la ISO di `23889e0`, è ancora così.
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

- **Cosa succede**: la ISO 0.1 e quelle dei due giri di correzioni sono
  state provate solo in QEMU. In VMware è stata provata solo la ISO di
  `main`.
- **Perché**: VMware chiede l'UAC a ogni accensione (vedi "Gruppo
  `__vmware__`" più sotto) e durante le prove notturne nessuno poteva
  approvarlo.
- **Stato**: sul PC di prova la VM è già creata con la ISO di `c4f0e08`
  (primo giro), con `crea-vm-vmware.ps1 -Sostituisci`. Per il secondo giro
  va ricreata con la ISO di `23889e0`.
- **Cosa fare**:
  1. Lanciare `crea-vm-vmware.ps1 -Iso <ISO> -Sostituisci -Avvia` con la ISO
     più recente.
  2. Ripetere le verifiche di RIASSUNTO.md, più quelle proprie di VMware:
     open-vm-tools, risoluzione dello schermo e Secure Boot con le chiavi di
     VMware.

### "Portafogli di KDE" e "Segnalazioni degli utenti" nelle Impostazioni

- **Cosa succede**: nelle Impostazioni di sistema compaiono le pagine
  "Portafogli di KDE" (KWallet) e "Segnalazioni degli utenti" (la telemetria
  di KDE). Il nome riporta a KDE.
- **Cosa fare**: decidere se nasconderle o lasciarle (KWallet custodisce le
  password salvate). Da verificare se basta una restrizione kiosk (gruppo
  `[KDE Control Module Restrictions]`) e quale livello di telemetria è
  attivo di serie.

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

### Logo dello sfondo sotto la scritta di benvenuto di Plasma Setup

- **Cosa succede**: nella prima pagina di Plasma Setup il logo T al centro
  dello sfondo scuro finisce sotto la scritta "Welcome to Plasma Desktop" e
  il pulsante "Begin Setup".
- **Cosa fare**: è una scelta estetica, da decidere. Per esempio una
  variante dello sfondo senza logo solo per Plasma Setup, nella cartella
  `/usr/share/tumas/plasma-setup` che vede solo quella sessione.

### Colori ANSI doppi negli schemi di Konsole

- **Cosa succede**: negli schemi di Konsole generati dalle palette alcuni
  colori ANSI coincidono. In Tumas Development giallo e magenta sono uguali
  (`#FFB020` nello scuro, `#9A5B00` nel chiaro); in Tumas Foundation chiaro
  anche (`#8A4E1B`).
- **Perché**: il giallo viene dal ruolo `avviso` e il magenta da
  `secondario`, e in quelle palette i due ruoli hanno lo stesso colore.
- **Cosa fare**, insieme al lavoro sulle palette: almeno un controllo in
  `genera.py` che segnali i colori ANSI uguali; meglio una tabella ANSI
  facoltativa nel TOML della palette.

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
    Permission denied`. Agli avvii successivi non ricompare;
  - `plasmalogin-helper` avvisa che la lingua è `C` con codifica
    `ANSI_X3.4-1968`. È un avviso di Qt.

  L'unità utente `grub-boot-success.service`, che falliva due minuti dopo
  ogni accesso, è corretta nel ramo `windows/correzioni-2`.
- **Perché**:
  - udev: probabilmente nell'initramfs mancano i gruppi di sistema, che su
    ostree stanno in `/usr/lib/group` (nss-altfiles). Da verificare, ma è
    innocuo;
  - tmpfiles e fchmod: è normale su ostree con composefs. `/home`, `/srv` e
    `/root` sono collegamenti verso `/var`, e la radice è in sola lettura;
  - hostnamed: probabilmente è SELinux. Il nome statico viene scritto lo
    stesso.
- **Cosa fare**: controllare se succede lo stesso su Fedora Kinoite 45 senza
  modifiche. Se sì, lasciare stare udev, tmpfiles, hostnamed e l'avviso di
  Qt.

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

- **"Informazioni su KDE"**: nelle applicazioni KDE la voce è nascosta (ramo
  `windows/correzioni-2`), ma le applicazioni Flatpak e alcune app Kirigami
  possono avere una propria pagina con Konqi, compilata nelle librerie.
- **Icone e cursori Breeze**: le icone col logo KDE sono sostituite dal tema
  `tumas`, tranne `plasma` e `plasmashell` (logo di Plasma). I cursori
  restano quelli di Breeze.
- **Cosa fare**: se si decide di togliere anche il logo di Plasma,
  aggiungere quelle icone al tema `tumas`. Per le pagine compilate
  servirebbe modificare le librerie: meglio lasciarle.

### Avviso di bootc-image-builder sul buildstamp

- **Cosa succede**: nella fase dracut dell'installatore bootc-image-builder
  chiede `install: ["./buildstamp"]`, e dracut-install fallisce senza fermare
  la costruzione.
- **Cosa fare**: niente di urgente. Ora il ritocco della ISO mette comunque
  un `.buildstamp` Tumas in `images/product.img`. Da riguardare con le
  prossime versioni di bootc-image-builder.

### Prova senza VMware: QEMU nella distro

- **Cosa succede**: se VMware non si può accendere, la ISO si può provare
  con QEMU e OVMF nella distro `TumasOS-build`, che ha `/dev/kvm`. Le ISO
  0.1 e quelle dei due giri di correzioni sono state provate così, ma gli
  script usati non sono nel repository.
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
