# Da correggere

Ultimo aggiornamento: 03/12/2026

Cose rimaste aperte dopo il lavoro su Windows, da sistemare con correzioni
successive. Il resto del lavoro è descritto in [RIASSUNTO.md](RIASSUNTO.md).

Per ogni voce: cosa succede, perché e cosa fare.

## Non riuscito nella prova della ISO 0.1

La prova è descritta in [RIASSUNTO.md](RIASSUNTO.md), sezione "Prove". Le
voci sono in ordine di importanza.

### Schermata di accesso in inglese

- **Cosa succede**: la schermata di accesso (Plasma Login Manager,
  `plasmalogin.service`) è in inglese, anche dopo un riavvio, mentre il
  sistema e l'utente sono in italiano.
- **Perché**:
  - il greeter gira come utente `plasmalogin` e prende la lingua da
    `/var/lib/plasmalogin/.config/plasma-localerc`;
  - il file nasce al primo avvio del greeter, 5 secondi dopo la fine di
    Plasma Setup, con `LANG=C.UTF-8`. Con ogni probabilità è la lingua che
    il servizio aveva all'accensione del PC: Plasma Setup aveva scritto
    `it_IT.UTF-8` in `/etc/locale.conf` quattro minuti prima;
  - da quel momento il file blocca la lingua.
- **Verificato**: con `LANG=it_IT.UTF-8` in quel file, scritto come utente
  `plasmalogin`, il greeter riparte in italiano.
- **Cosa fare**:
  1. Nell'immagine, aggiungere un servizio `Type=oneshot` che parte prima di
     `plasmalogin.service`. A ogni avvio copia in quel file, come utente
     `plasmalogin`, la `LANG` di `/etc/locale.conf` (per esempio con
     `kwriteconfig6`). Corregge il greeter dal riavvio successivo.
  2. Per il primo greeter, subito dopo Plasma Setup, provare una di queste
     strade:
     - un drop-in per l'unità utente `plasma-login.service` con
       `EnvironmentFile=-/etc/locale.conf`;
     - far ripartire il greeter alla fine di Plasma Setup.
  3. Segnalarlo a KDE: Plasma Setup dovrebbe passare la lingua scelta anche
     alla schermata di accesso.

### Tutti i PC si chiamano `tumas`

- **Cosa succede**: la pagina del nome host di Plasma Setup propone
  `tumas`. Se l'utente lo lascia, il PC resta senza nome statico:
  `hostnamectl` non lo mostra e `/etc/hostname` è vuoto. Il PC usa quindi il
  nome predefinito `tumas`, e due PC Tumas OS nella stessa rete hanno lo
  stesso nome.
- **Perché**:
  - `os-release` ha `DEFAULT_HOSTNAME="tumas"`;
  - la pagina propone `<utente>-pc` solo se il nome attuale è `localhost` o
    `localhost.localdomain`. Negli altri casi mostra il nome attuale;
  - il ritocco di `build.sh` su questa pagina, `tumas` al posto di `plasma`,
    vale solo nel caso `localhost`, quindi non si usa mai.
- **Cosa fare**:
  1. In `build.sh`, aggiungere `tumas` a quella condizione in
     `org.kde.plasmasetup.hostname/contents/ui/main.qml`, con un controllo
     `grep` come per gli altri ritocchi.
  2. Verificare che Plasma Setup scriva davvero il nome statico.

### "Welcome to Plasma Desktop" nella prima pagina di Plasma Setup

- **Cosa succede**: la prima pagina di Plasma Setup dice "Welcome to
  **Plasma Desktop**", con sotto "Powered by Tumas OS".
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

### Interruttore "Dark Theme" in Plasma Setup

- **Cosa succede**: nella pagina "Prima di iniziare…" l'interruttore "Dark
  Theme" è spento, anche se il tema Tumas è scuro.
- **Perché**: la libreria della pagina (`libplasmasetup_prepareutil.so`) legge
  `ColorScheme` in `kdeglobals`. Dalle sue stringhe risulta che:
  - conosce solo `BreezeDark` e `BreezeLight`;
  - per cambiare tema applica il look-and-feel di Fedora
    `org.fedoraproject.fedoradark.desktop`, che nell'immagine non c'è più.

  Non è stato provato cosa succede accendendolo.
- **Cosa fare**:
  1. Con un ritocco in `build.sh` e un controllo `grep`, nascondere la scheda
     `id: darkThemeCard` in `org.kde.plasmasetup.prepare/contents/ui/main.qml`.
  2. Quando ci saranno temi chiari (Solarized chiaro), valutare una versione
     dell'interruttore che scelga tra gli schemi Tumas.

### Fuso orario chiesto due volte, orologio hardware in ora locale

- **Cosa succede**:
  - l'installatore parte con America/New_York e un avviso. La pagina "Time
    & Date" va aperta e confermata, e poi Plasma Setup chiede di nuovo il
    fuso orario;
  - Anaconda scrive `/etc/adjtime` con `LOCAL`, e `timedatectl` avvisa che
    l'orologio hardware è in ora locale. Nella prova in QEMU, il cui
    orologio è in UTC, al primo avvio l'ora era indietro di un'ora finché NTP
    non l'ha corretta.
- **Perché**: il kickstart non dice nulla sul fuso orario, quindi Anaconda lo
  chiede e tiene l'orologio hardware in ora locale.
- **Cosa fare**:
  1. Nel kickstart di `disk_config/iso.toml`, aggiungere
     `timezone Europe/Rome --utc`. L'installatore non chiede più il fuso,
     l'orologio hardware resta in UTC e il fuso si può sempre cambiare in
     Plasma Setup.
  2. Provare che Plasma Setup non rimetta l'ora locale.

  Sui PC che hanno anche Windows l'orologio hardware è in ora locale, ma
  l'installatore oggi usa tutto il disco.

### Prova della ISO 0.1 in VMware

- **Cosa succede**: la ISO 0.1 è stata provata solo in QEMU. In VMware è
  stata provata solo la ISO di `main`.
- **Perché**: VMware chiedeva l'UAC a ogni accensione e durante la prova
  notturna nessuno poteva approvarlo (vedi "Gruppo `__vmware__`" più sotto).
- **Cosa fare**:
  1. Lanciare `crea-vm-vmware.ps1 -Iso <ISO 0.1> -Sostituisci -Avvia`.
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

- **Cosa succede**: la riga di avvio del sistema installato contiene
  `vconsole.keymap=` senza valore.
- **Perché**: da capire. Probabilmente lo aggiunge l'installatore, che senza
  il modulo Localization non ha una tastiera.
- **Cosa fare**:
  1. Capire se toglie la tastiera italiana alla console e all'initrd. Conta
     per la passphrase di un disco cifrato, che si digita all'avvio.
  2. Se serve, mettere `keyboard --vckeymap=it --xlayouts=it` nel kickstart,
     oppure togliere l'argomento nel `%post`. Vedi anche "Lingua e tastiera
     dell'installatore".

### Errori nel journal al primo avvio

- **Cosa succede**: `systemctl --failed` non elenca unità di sistema, ma il
  journal mostra tre errori:
  - tmpfiles dice che `/home`, `/srv` e `/root` "already exists and is not a
    directory";
  - "fchmod() of / failed: Read-only file system";
  - l'unità utente `grub-boot-success.service` fallisce.
- **Perché**:
  - i primi due sono probabilmente normali su ostree con composefs:
    `/home`, `/srv` e `/root` sono collegamenti verso `/var`, e la radice è
    in sola lettura;
  - per `grub-boot-success.service` è da capire. Forse non può scrivere
    `grubenv`.
- **Cosa fare**:
  1. Controllare se succede lo stesso su Fedora Kinoite 45 senza modifiche.
     Se sì, lasciare.
  2. Prima di mascherare `grub-boot-success`, capire a cosa serve su bootc:
     nasconde il menu GRUB dopo un avvio riuscito.

### Traduzioni di Plasma Setup

- **Cosa succede**: anche scegliendo l'italiano, parte dei testi di Plasma
  Setup resta in inglese. Inoltre la ricerca della lingua trova "Ital" ma non
  "Italiano".
- **Perché**: le traduzioni sono incomplete e la ricerca usa solo i nomi
  inglesi. Sono limiti di Plasma Setup stesso.
- **Cosa fare**: niente nell'immagine. Eventualmente contribuire le
  traduzioni a KDE.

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
  con QEMU e OVMF nella distro `TumasOS-build`, che ha `/dev/kvm`. La ISO
  0.1 è stata provata così, ma gli script usati non sono nel repository.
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
