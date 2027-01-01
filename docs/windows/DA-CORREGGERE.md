# Da correggere

Ultimo aggiornamento: 01/01/2027

Cose rimaste aperte dopo il lavoro su Windows, da sistemare con correzioni
successive. Il resto del lavoro è descritto in [RIASSUNTO.md](RIASSUNTO.md).

Per ogni voce: cosa succede, perché e cosa fare.
Le prove a mano dei giri da 0.2.1 a 0.5.7 già riuscite in macchina virtuale
sono elencate nel giro 0.5.7, nelle due sezioni «Prove riuscite in QEMU».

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
- **Resta**: sui PC con Windows ci pensa `tumas-orologio-windows`. Il
  31/12/2026 in QEMU sono emersi tre difetti, corretti con T-132. Il controllo
  si faceva una volta sola anche senza Windows, l'RTC restava in UTC fino al
  riavvio successivo e venivano rilevati anche i dischi USB. Resta la prova
  su un PC vero con Windows.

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
- **Resta**: le icone `plasma` e `plasmashell` (logo di Plasma), corrette
  nel ramo `windows/correzioni-3`.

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

## Corretto nel ramo `windows/correzioni-3`

Il terzo giro di correzioni è del 05/12/2026: commit `4fb0099` in tumas-image
(dal ramo `windows/strumenti-prova`) e ramo `grafica/temi-sistema` di
tumas-artwork (`9dbe791`, `38b21be`). La ISO di `4fb0099` è stata provata in
QEMU con un'installazione da zero il 05/12/2026. I controlli sono nello script
`scripts/windows/qemu/ospite/verifica-temi.sh`.

Dopo le decisioni del 05/12 sono venuti il commit `1f74188` in tumas-image
(Konsole che segue lo schema colori, pagine KDE nascoste) e `b2b296d` in
tumas-artwork (Solarized con il logo di Tumas Foundation). Anche la ISO di
`1f74188` è stata provata in QEMU con un'installazione da zero il
05/12/2026; i controlli di Konsole sono in
`scripts/windows/qemu/ospite/verifica-konsole.sh`.

### Temi delle altre palette

- **Era così**: c'era solo il tema globale di Tumas IT. Le palette di Tumas
  Development, Tumas Foundation e Solarized non avevano look-and-feel, splash
  né tema Plymouth.
- **Correzione**: tumas-artwork ha `[sistema]` anche in `tumas-net.toml`,
  `tumas-org.toml` e nella nuova `solarized.toml`. In `build.sh` l'array
  `TEMI_GLOBALI` crea un look-and-feel per palette (`org.tumas.solarized`,
  `org.tumas.tumasdevelopment`, `org.tumas.tumasfoundation`), copiato da
  quello di Tumas IT con schema, sfondo, splash e metadati propri. La
  costruzione si ferma se una cartella di `generata/sistema` non ha una riga
  nell'array. Anche i temi Plymouth delle altre palette sono installati, ma
  solo Tumas IT è nell'initramfs.
- **Verificato**: 4 look-and-feel `org.tumas.*`, ognuno con il suo schema
  colori (SolarizedScuro, TumasDevelopmentScuro, TumasFoundationChiaro,
  TumasITScuro), `Theme=tumas` e uno splash. Temi Plymouth solarized,
  tumas-net e tumas-org presenti, con tumas-it predefinito. Tumas Foundation
  (chiaro) e Solarized applicati dalle Impostazioni danno pannello e colori
  giusti.

### Colori ANSI doppi negli schemi di Konsole

- **Era così**: in Tumas Development giallo e magenta erano uguali
  (`#FFB020` nello scuro, `#9A5B00` nel chiaro), e anche in Tumas Foundation
  chiaro (`#8A4E1B`).
- **Correzione**: `genera.py` legge le tabelle facoltative
  `[<variante>.ansi]` e `[<variante>.ansi_intensi]` delle palette e si ferma
  con un errore se due colori ANSI normali coincidono. Le palette di Tumas
  Development e Tumas Foundation hanno le tabelle che tolgono i doppioni;
  Solarized ha la tabella ufficiale completa.
- **Verificato**: 19 test di tumas-artwork; 8 schemi di Konsole e 8 schemi
  colore nella ISO.

### Icone `plasma` e `plasmashell`

- **Correzione**: il tema di icone `tumas` ha anche `plasma` e `plasmashell`,
  collegate al logo Tumas.
- **Verificato**: 20 file in `/usr/share/icons/tumas` (10 dimensioni per 2
  nomi).

### Tastiera del sistema dal kickstart

- **Correzione**: nel kickstart di `disk_config/iso.toml` c'è
  `keyboard --vckeymap=it --xlayouts=it`.
- **Verificato**: subito dopo l'installazione `localectl` dice VC Keymap `it`
  e X11 Layout `it` (pc105); `/etc/vconsole.conf` ha `KEYMAP=it` e
  `/etc/X11/xorg.conf.d/00-keyboard.conf` ha `it`.
- **Non è bastato** per Plasma Setup e per `vconsole.keymap=`: vedi le voci
  più sotto.

### Strumenti di prova nel repository

- Gli script di prova con QEMU e la console VNC sono ora in
  `scripts/windows/qemu/` e `scripts/windows/vnc/`, senza percorsi personali
  (ramo `windows/strumenti-prova`).

### Konsole segue lo schema colori del sistema

- **Era così**: il profilo "Tumas" di Konsole aveva lo schema fisso
  TumasITScuro, qualunque tema globale si scegliesse.
- **Correzione**: lo script `/usr/libexec/tumas-konsole-colori` legge
  `[General] ColorScheme` da `~/.config/kdeglobals` e lo mette nella copia
  dell'utente del profilo, `~/.local/share/konsole/Tumas.profile`, se esiste
  uno schema di Konsole con lo stesso nome. Se no usa Breeze o BlackOnWhite,
  secondo lo sfondo delle finestre. Del profilo cambia solo lo schema. Lo
  lanciano le unità utente `tumas-konsole-colori.service` (a ogni accesso) e
  `tumas-konsole-colori.path` (quando kdeglobals cambia), abilitate per tutti
  con `systemctl --global enable` in `build.sh`. Vale per le finestre di
  Konsole aperte dopo il cambio.
- **Verificato** nella ISO di `1f74188`: unità abilitate e attive; al primo
  accesso, con il tema predefinito, nessuna copia del profilo; con
  `plasma-apply-lookandfeel` Solarized → SolarizedScuro, Tumas Development →
  TumasDevelopmentScuro, Tumas Foundation → TumasFoundationChiaro, Tumas IT →
  TumasITScuro, Breeze → BlackOnWhite, Breeze scuro → Breeze, Breeze
  Twilight → BlackOnWhite. Una nuova finestra di Konsole dopo Solarized ha i
  colori di Solarized.
- **Test**: `tests/test_tumas_konsole_colori.py` (ramo
  `codex/test-konsole-colori`), con una correzione dello script: i valori
  dello sfondo sono letti in base dieci (`08` non è un numero ottale) e
  oltre 255 sono rifiutati. La ISO di `1f74188` ha ancora lo script senza
  questa correzione.

### Pagine "Portafogli di KDE" e "Segnalazioni degli utenti" nascoste

- **Era così**: nelle Impostazioni di sistema c'erano le pagine "Portafogli
  di KDE" (KWallet) e "Segnalazioni degli utenti" (la telemetria di KDE), e
  KWalletManager era nel menu.
- **Correzione**: `build.sh` aggiunge al kdeglobals di sistema
  (`/usr/share/kde-settings/kde-profile/default/xdg/kdeglobals`) il gruppo
  `[KDE Control Module Restrictions]` con `kcm_feedback=false` e
  `kcm_kwallet5=false`, e mette `NoDisplay=true` in
  `org.kde.kwalletmanager.desktop`.
- **Verificato** nella ISO di `1f74188`: la ricerca di "portafogli" e
  "segnala" nelle Impostazioni non trova nulla (quella di "tastiera" sì);
  KWalletManager non è nel menu; `ksecretd`, che custodisce le password, è
  attivo. `kcmshell6 --list` elenca ancora i due moduli, ed è normale.

### Solarized con il logo di Tumas Foundation

- **Correzione**: in tumas-artwork `palettes/solarized.toml` usa
  `logos/tumas-foundation/tumas-foundation-icona.png` (commit `b2b296d`), che
  finisce in sfondi, splash e tema Plymouth di Solarized.
- **Verificato**: 19 test di tumas-artwork; nella ISO di `1f74188` lo splash
  di Solarized (`ksplashqml --test --window`) mostra il logo di Tumas
  Foundation.

## Corretto con `windows/correzioni-4` (unito in `main`)

Il quarto giro di correzioni è del 05/12/2026: commit `4abf5ee` e `ab85ac4`
in tumas-image, con la grafica di `main` di tumas-artwork (`64ab430`). La
ISO di `4abf5ee` è stata provata in QEMU con un'installazione da zero il
05/12/2026; i controlli sono in
`scripts/windows/qemu/ospite/verifica-correzioni-4.sh`. `ab85ac4` non è
nella ISO: tocca solo un caso che in pratica non capita (vedi sotto).

### Variante della tastiera in Plasma Setup

- **Prima**: scelto "Italian" a sinistra, a destra era già selezionata una
  variante sbagliata ("Ladin (German keyboard)" o "Italian (no dead keys)").
- **Correzione**: `build.sh` cambia la pagina della tastiera di Plasma Setup
  (funzione `tumasScegliVariante`): quando l'elenco delle varianti si
  riempie, seleziona la variante del sistema o, se non c'è, quella vuota,
  cioè la variante semplice.
- **Verificato**: nella ISO di `4abf5ee` è già selezionata "Italian".

### `vconsole.keymap=` vuoto nella riga di avvio

- **Prima**: la riga di avvio del sistema installato aveva `vconsole.keymap=`
  senza valore, anche con `keyboard --vckeymap=it` nel kickstart.
- **Correzione**: il `%post` di `disk_config/iso.toml` mette
  `vconsole.keymap=it` nelle voci `/boot/loader/entries/*.conf` e stampa le
  righe `options` nel log del kickstart.
- **Verificato**: nella ISO di `4abf5ee` `/proc/cmdline`, la voce
  `ostree-1.conf` e `/var/log/anaconda/ks-script-*.log` hanno
  `vconsole.keymap=it`.
- **Verificato con disco cifrato** (ISO di `e38aed4`, QEMU, 06/12/2026):
  installazione con LUKS e una passphrase con simboli che cambiano tra
  tastiera americana e italiana. Allo sblocco all'avvio la passphrase,
  digitata con la tastiera italiana, è accettata. `/etc/vconsole.conf` ha
  `KEYMAP="it"`.

### Lo sfondo segue il tema globale

- **Prima**: cambiando tema globale cambiavano colori, pannello, splash e
  Konsole, ma lo sfondo restava quello di Tumas IT. Plasma 6 mette lo sfondo
  di un look-and-feel solo se questo ha anche una disposizione del desktop.
- **Correzione**: nuovo script `/usr/libexec/tumas-sfondo-tema` con le unità
  utente `tumas-sfondo-tema.service` (a ogni accesso) e `.path` (quando
  cambia `~/.config/kdeglobals`), abilitate per tutti in `build.sh`. Quando
  `[KDE] LookAndFeelPackage` cambia, mette `[Wallpaper] Image` del tema con
  `plasma-apply-wallpaperimage`. L'ultimo tema visto è in
  `~/.local/state/tumas/sfondo-tema`; la prima volta lo annota soltanto, così
  uno sfondo scelto dall'utente resta finché non cambia tema.
- **Test**: `tests/test_tumas_sfondo_tema.py`, 21 test (ramo
  `codex/test-sfondo-tema`). Hanno trovato un difetto: `$(...)` toglieva gli
  a capo finali del valore letto, e un nome come "tema<a capo>" passava il
  controllo come "tema". Corretto in `ab85ac4` con la funzione `valore`.
- **Verificato**: nella ISO di `4abf5ee`, 7 cambi di tema su 7: Solarized,
  Tumas Development, Tumas Foundation e Tumas IT mettono il loro sfondo;
  Breeze e Breeze scuro lasciano quello di Tumas IT. A vista lo sfondo cambia
  davvero.
- **Nota**: al primo accesso il file di stato contiene un tema vuoto, perché
  in `~/.config/kdeglobals` la chiave non c'è ancora (il tema Tumas IT viene
  dalle impostazioni di sistema). Per l'utente non cambia niente.

## Corretto con il quinto giro (`codex/portafogli-lingua`)

Ramo `codex/portafogli-lingua` di tumas-image (commit `e580f3e`) con la
grafica del ramo `codex/contrasto-ue-avatar` di tumas-artwork (`6f3e01a`).
Uniti in `main` il 05/12/2026 (tumas-image `9faa647`, tumas-artwork `12fcdfa`).
La ISO di `e580f3e` è stata provata in QEMU il 05/12/2026 con
`scripts/windows/qemu/ospite/verifica-correzioni-5.sh`.

### Lingua e tastiera dell'installatore

- **Era così**: nella ISO di `4abf5ee` l'installatore era in inglese con la
  tastiera americana.
- **Correzione**: `disk_config/iso.toml` attiva il modulo Localization con
  `lang it_IT.UTF-8` e la tastiera italiana.
- **Verificato**: installatore in italiano con tastiera `it` e fuso
  Europa/Roma; Plasma Setup propone già Italiano (Italia) e la tastiera
  "Italiana"; nel sistema `LANG=it_IT.UTF-8`, VC Keymap e X11 Layout `it`,
  `vconsole.keymap=it` nella riga di avvio.

### "KWallet" e "Portafogli di KDE" nelle traduzioni

- **Era così**: i cataloghi italiani di `kwalletd6`, `kwallet6-query`,
  `kcm_users`, `kcmkwallet`, `krfb`, `krdpserver`, `kcm_krdpserver` e
  `kwalletmanager` dicevano "KWallet" o "Portafogli di KDE", anche nelle
  finestre che chiedono la password.
- **Correzione**: `build_files/tumas-portafogli-mo.py` riscrive le traduzioni
  di quegli 8 file `.mo` durante la build (sezione 8 di `build.sh`) e la
  sezione 10 controlla che non resti "KWallet".
- **Verificato**: nella costruzione 25 traduzioni cambiate, controllo 8/8.
  Nel sistema installato nessuna traduzione contiene "KWallet"; restano solo
  "di KDE" che non riguardano il portafogli ("Condivisione desktop di KDE",
  "gli sviluppatori di KDE"). "KDE Wallet Service" diventa "Servizio
  portafogli".

### Cataloghi con le voci fuori ordine

- Un catalogo con le voci fuori ordine fermava la costruzione. Nel ramo
  `codex/ordine-mo` lo script riordina le voci per chiave quando riscrive
  il catalogo. I duplicati restano un errore. Da provare con la prossima ISO.

### Contrasto secondo la normativa europea

- **Correzione** (tumas-artwork): `scripts/contrasto.py` segue l'European
  Accessibility Act → EN 301 549 V3.2.1 → WCAG 2.1 AA e controlla anche i
  colori di Konsole; Solarized ha 30 colori corretti solo in luminosità.
- **Verificato**: gli schemi `SolarizedScuro` e `SolarizedChiaro` installati
  hanno i colori nuovi.

### Nomi degli avatar uguali tra i temi

- **Correzione** (tumas-artwork): il tema predefinito tiene i nomi "Tumas …",
  gli altri usano il nome del tema; la generazione si ferma se due temi danno
  lo stesso nome.
- **Verificato**: nel sistema ci sono i 6 avatar "Tumas …" e `.face`.

## Corretto con il sesto giro

`main` di tumas-image `e38aed4` con la grafica di `main` di tumas-artwork
`4d3a680`. La ISO è stata provata in QEMU il 06/12/2026, con disco cifrato,
usando `scripts/windows/qemu/ospite/verifica-correzioni-6.sh`.

### Sfondo di Plasma Setup senza logo

- **Era così**: il logo T al centro dello sfondo finiva sotto la scritta di
  benvenuto e il pulsante di Plasma Setup.
- **Correzione**: una variante dello sfondo senza logo, solo per la sessione
  di Plasma Setup.
- **Verificato**: a vista, nella prima pagina di Plasma Setup lo sfondo non
  ha il logo.

### Gruppi di sistema nell'initramfs (errori udev nel journal)

- **Era così**. All'inizio di ogni avvio udev segnalava `Failed to resolve group`
  per `sgx`, `audio`, `video`, `lp`, `disk` e `kvm`. Le righe avevano ancora
  il nome host `tumas` perché provenivano dall'initramfs.
- **Correzione**. Dracut include nell'initramfs `/usr/lib/group`, il file dei
  gruppi di sistema usato da nss-altfiles su ostree. La costruzione si ferma
  se il file manca dall'immagine generata.
- **Provato: NON basta**. Nella ISO di `e38aed4` `usr/lib/group` è
  nell'initramfs, ma `journalctl -b -p err` ha ancora 52 righe
  `Failed to resolve group` di systemd-udevd (gruppi `input`, `video`,
  `render`, `sgx`, `audio`, `lp`, `disk`, `kvm`). Nell'initramfs ci sono
  `libnss_altfiles.so.2` e `libnss_files.so.2`, ma manca `etc/nsswitch.conf`.
  Senza quel file glibc legge solo `/etc/group`, che lì ha 9 righe, e non
  arriva mai a `/usr/lib/group`. Nel sistema installato `nsswitch.conf` ha
  `group: files altfiles systemd`.
- **Seconda correzione**. Nell'immagine base `/etc/nsswitch.conf` è un
  collegamento a `/etc/authselect/nsswitch.conf` (`authselect-libs`).
  Dracut copiava solo il collegamento, che restava appeso nell'initramfs.
  La costruzione del 06/12 si è fermata al controllo di `altfiles`.
  Ora dracut copia anche il file vero. La costruzione legge
  `etc/authselect/nsswitch.conf` dall'initramfs e si ferma se il file
  manca o se la riga `group:` non contiene `altfiles`.
- **Verificato**. Nella prova in QEMU del 07/12/2026 con la ISO di `c808d33`
  e disco cifrato, `journalctl -b -p err` mostra 0 righe
  `Failed to resolve group` (erano 52 con la ISO di `e38aed4`).

### Tema globale e tema di avvio Solarized Chiaro

- **Era così**. Solarized offriva solo la variante scura per il tema globale e
  il tema di avvio.
- **Correzione**. tumas-artwork `4d3a680` genera `generata/sistema/solarized-chiaro`.
  Con la riga `solarized-chiaro|org.tumas.solarizedchiaro.desktop|Solarized Chiaro|SolarizedChiaro|Solarized`,
  `build.sh` crea il look-and-feel `org.tumas.solarizedchiaro.desktop` con schema
  `SolarizedChiaro` e sfondo `Solarized` e installa il tema Plymouth
  `solarized-chiaro` fuori dall'initramfs.
- **Verificato**: nella ISO di `e38aed4` sono installati il look-and-feel
  `org.tumas.solarizedchiaro.desktop`, lo schema `SolarizedChiaro.colors` e il
  tema Plymouth `solarized-chiaro`, che compare in
  `plymouth-set-default-theme --list`. `plasma-apply-lookandfeel -a
  org.tumas.solarizedchiaro.desktop` applica il tema chiaro.
- **Verificato**: nella prova della ISO 0.1.8,
  `sudo plymouth-set-default-theme -R solarized-chiaro` scrive
  `Theme=solarized-chiaro` in `/etc/plymouth/plymouthd.conf`, ma su bootc
  il comando fallisce perché dracut non può scrivere in `/boot/efi/...`.
  Su bootc si rigenera l'initramfs con `sudo rpm-ostree initramfs --enable`.
  Il comando è riuscito e al riavvio è comparsa la richiesta della
  passphrase in italiano con il tema Solarized Chiaro.

## Corretto con il giro 0.1.8

`main` di tumas-image `c3d1476` con la grafica di `main` di tumas-artwork
`877317b`. La ISO `tumas-os-0.1.8-20261207-c3d1476-x86_64.iso`, costruita
il 07/12/2026, è stata provata lo stesso giorno in QEMU con installazione
da zero e disco cifrato (LUKS). I controlli di `build.sh` sono passati.
GRUB e l'installatore mostrano "Install Tumas OS 0.1.8" e il `.buildstamp`
contiene `version = 0.1.8`. Plasma Setup ha creato l'utente, l'accesso è
riuscito e Konsole mostra "Tumas OS 0.1.8 Alpha". Restavano aperti il campo
della passphrase scuro sul tema chiaro e l'intestazione di Anaconda, che
mostrava "0.1". Le due correzioni sono arrivate con la 0.1.9.

### La ISO della CI viene ritoccata

- **Era così**. La CI si fermava alla ISO prodotta da bootc-image-builder,
  con l'etichetta, la versione e la grafica di Fedora.
- **Correzione**. In `.github/workflows/build-disk.yml`, `Build disk images`
  costruisce la ISO con bootc-image-builder. Il passo successivo,
  `Ritocca la ISO con la grafica di Tumas`, precede
  `Upload disk images and Checksum to Job Artifacts` ed esegue lo stesso
  ritocco della costruzione locale quando vale
  `matrix.disk-type == 'anaconda-iso' && inputs.platform != 'arm64'`.
  Il passo gira per `amd64` e per le pull request, dove `inputs.platform` è
  vuoto. Le build `qcow2` e quelle con `platform: arm64` saltano il passo.

  Il passo installa `xorriso`, `mtools`, `cpio`, `squashfs-tools` e
  `isomd5sum`. Usa la stessa immagine della costruzione,
  `${IMAGE_REGISTRY}/${IMAGE_NAME}:${DEFAULT_TAG}` (oggi `latest`), e la
  scarica se manca nello storage Podman di root. Legge `VERSIONE_TUMAS` da
  `image-template.env` e si ferma se la versione è vuota.

  Usa `${{ steps.build.outputs.output-directory }}` come `OUTPUT_DIR` e
  passa immagine, `${OUTPUT_DIR}/bootiso/install.iso`,
  `${OUTPUT_DIR}/bootiso/tumas.iso` e versione a
  `scripts/ritocca-iso-immagine.sh`. Lo script estrae dall'immagine la
  grafica in `/usr/share/tumas/installatore` e chiama
  `scripts/windows/ritocca-iso.sh`.

  Se il ritocco riesce, `tumas.iso` prende il posto di `install.iso`. Il
  passo assegna il file all'utente del runner e gli dà i permessi di lettura
  e scrittura. Se esiste `${ISO}.sha256`, rigenera la somma con `sha256sum`.
  Se il ritocco fallisce, fallisce il workflow.

  Il workflow si avvia con `workflow_dispatch` e con `pull_request` verso
  `main` sui percorsi `disk_config/disk.toml`, `disk_config/iso.toml` e
  `.github/workflows/build-disk.yml`. Il passo non aggiunge segreti e i
  caricamenti restano invariati.
- **Da verificare**. La prova sarà la prossima ISO costruita dalla CI.
- Aggiornamento del 22/12/2026. Il workflow è stato tolto e la prova prevista non si farà. Il ritocco resta nella costruzione locale con `scripts/windows/costruisci-iso.ps1`. Le ISO si distribuiscono solo da tumas.net.

### Passphrase in italiano all'avvio

- **Era così**: con il disco cifrato, Plymouth mostrava il testo fisso in
  inglese fornito da `systemd-cryptsetup`. Il tema `two-step` non aveva un
  testo proprio per la richiesta.
- **Correzione**: i temi di avvio usano il plugin `script`, che disegna la
  richiesta in italiano. `build.sh` installa `plymouth-plugin-script`,
  controlla `ModuleName=script` in `tumas-it.plymouth` e verifica che
  `tumas-it.script` sia nel tema. Controlla anche che `script.so` e
  `tumas-it.script` siano nell'initramfs.
- **Verificato**: con `tumas-it` compare «Inserisci la passphrase per
  sbloccare il disco» e lo sblocco con la tastiera italiana riesce.
  `sudo plymouth-set-default-theme -R solarized-chiaro` fallisce su bootc
  perché dracut non può scrivere in `/boot/efi/...`. Il comando scrive
  comunque `Theme=solarized-chiaro` in `/etc/plymouth/plymouthd.conf`.
  `sudo rpm-ostree initramfs --enable` riesce e, dopo il riavvio, la
  richiesta compare in italiano con il tema Solarized Chiaro. Lo sblocco e
  l'accesso riescono.

## Corretto con il giro 0.1.9

`main` di tumas-image `96f841f` con la grafica di `main` di tumas-artwork
`6349f9b`. La ISO `tumas-os-0.1.9-20261207-96f841f-x86_64.iso`, costruita
il 07/12/2026, è stata provata lo stesso giorno in QEMU con installazione
da zero e disco cifrato.

### Campo della passphrase scuro sul tema chiaro

- **Era così**. Con Solarized Chiaro il campo della passphrase restava
  grigio scuro. La voce è di importanza bassa.
- **Perché**. Il campo e i pallini usavano `entry.png` e `bullet.png` del
  tema `spinner`, che `build.sh` copiava in tutti i temi.
- **Correzione**. In tumas-artwork il task `plymouth-entry-bullet` ha
  introdotto `plymouth/entry.png` (305×34) e `plymouth/bullet.png` (10×10)
  con i colori della variante. In tumas-image il task T-017 ha modificato
  `build.sh` per copiarli da `spinner` solo se mancavano.
- **Verificato**. Con `tumas-it` il campo era viola scuro con bordo e
  pallini ciano. Dopo `plymouth-set-default-theme solarized-chiaro`,
  `rpm-ostree initramfs --enable` e il riavvio, il campo era chiaro con
  bordo e pallini blu. Lo sblocco del disco è riuscito con entrambi i temi.

### Versione tagliata nell'intestazione di Anaconda

- **Era così**. L'intestazione di Anaconda mostrava "0.1" invece di
  "0.1.8". GRUB e il `.buildstamp` riportavano "0.1.8".
- **Perché**. `trim_product_version_for_ui` in `pyanaconda/core/product.py`
  teneva solo le prime due parti della versione letta dal `.buildstamp`
  quando conteneva almeno due punti. Ad esempio, `8.0.1` diventava `8.0`.
- **Correzione**. Con T-019, nel solo `.buildstamp` l'ultimo punto è stato
  sostituito da un trattino basso.
- **Verificato**. La 0.1.9 mostrava `INSTALLAZIONE TUMAS OS 0.1_9` e la
  0.1.10 mostrava `INSTALLAZIONE TUMAS OS 0.1_10`. GRUB, l'etichetta del
  volume e `os-release` hanno conservato i punti.

### bootc-image-builder: la `latest` del 07/12/2026 rompe la costruzione

- **Era così**. Il 07/12/2026 alle 13:01 UTC è uscita una nuova `latest`
  di bootc-image-builder. Con questa versione due costruzioni della 0.1.9
  si sono fermate in `org.osbuild.rpm` con l'errore
  `error reading from file sha256:ca45de83…`.
- **Perché**. `BIB_IMAGE` puntava a `:latest`, quindi `podman run --pull=newer`
  poteva scaricare una versione diversa tra due costruzioni. Con il digest
  delle ISO 0.1.0–0.1.8,
  `sha256:851523884a476a8131415c07084bd73d8d7d9ed084e3d3faf210feda59b64332`,
  la prova diagnostica in WSL sulla stessa immagine ha superato la fase RPM.
- **Correzione**. Con T-020, `BIB_IMAGE` è stato fissato a quel digest in
  `image-template.env` e in `.github/workflows/build-disk.yml`.
  `tests/test_bib_fisso.py` impedisce il ritorno a `latest` e controlla che
  i due riferimenti coincidano.
- **Verificato**. Con il digest fissato si sono costruite le ISO 0.1.9 e 0.1.10.
- **Aggiornamento del digest**. Riprovare `latest` solo dopo una pubblicazione
  corretta. Per aggiornare bootc-image-builder, cambiare il digest in entrambi
  i file, verificare che una ISO si costruisca e aggiornare il test.
- Aggiornamento del 22/12/2026. Il digest è ora fissato solo in `image-template.env`. Per aggiornarlo basta modificare quel file, verificare che si costruisca una ISO e aggiornare il test.

## Corretto con il giro 0.1.11

### L'immagine è pubblicata su ghcr e `bootc upgrade` funziona

- **Era così**. Il sistema installato segue `ghcr.io/...:latest` perché il
  `%post` del kickstart esegue `bootc switch`. Senza un pacchetto pubblico,
  `bootc upgrade` falliva.
- **Correzione**. Dal 07/12/2026 la variabile del repository
  `PUBBLICA_IMMAGINE` vale `true`. Il pacchetto `tumas-os` su ghcr è pubblico.
- **Verificato**. Il pull anonimo è riuscito senza credenziali. Il 07/12/2026,
  in una VM installata dalla ISO 0.1.10, sono riusciti
  `sudo bootc upgrade --check`, `sudo bootc upgrade` con riavvio e
  `sudo bootc rollback` con riavvio. `bootc status` mostra la versione e
  l'immagine in uso.

### Le etichette OCI si perdono nel rechunk

L'immagine `latest` su ghcr ha solo le etichette `containers.bootc`,
`ostree.commit` e `ostree.final-diffid`. Sui sistemi aggiornati
`bootc status` non mostra la riga «Version» perché il rechunk con
`rpm-ostree compose build-chunked-oci` perde le etichette OCI.

La ricetta `ostree-rechunk` rilegge le etichette dall'immagine prima del
rechunk e le ripristina ricostruendo solo i metadati, senza scrivere i valori
a mano. `build.yml` non è stato modificato.

La ISO 0.1.11 è stata costruita dall'immagine pubblicata dalla CI.
`bootc status` mostra la versione `0.1.11.20261209`. L'immagine pubblicata
e quella installata hanno la stessa configurazione, quindi le etichette
OCI sono conservate.

### La ISO si costruisce dall'immagine pubblicata dalla CI

- **Era così**. La ISO 0.1.10 conteneva l'immagine costruita sul PC. Il primo
  `bootc upgrade` scaricava circa 3,1 GB anche a parità di commit.
- **Correzione**. Per impostazione predefinita lo script scarica da ghcr, con
  pull anonimo, l'immagine pubblicata per il commit scelto. Il tag unico è
  `<DEFAULT_TAG>-<commitbreve>` (oggi `latest-<commitbreve>`). È il tag che
  la CI carica per primo, prima di spostare gli altri. Lo script ha smesso di
  usare il tag con la data perché la CI e la costruzione della ISO possono
  cadere in giorni diversi.
  Se il tag manca, lo script si ferma e propone di aspettare la CI o usare
  `--immagine-locale`. La ISO usa il digest dell'immagine scaricata. Il
  `.iso.txt` riporta l'origine e il digest dell'immagine usata.
- **Workflow della CI**. `.github/workflows/build-disk.yml` usa già
  `ghcr.io/...:latest` e non è stato modificato.
- **Verificato**. Il 09/12/2026 è stata costruita sul PC la ISO
  `tumas-os-0.1.11-20261209-0322b9d-x86_64.iso` da `main` di tumas-image
  (`0322b9d`), con la grafica di `main` di tumas-artwork (`6349f9b`) e
  l'immagine della CI `ghcr.io/tumasdevelopment/tumas-os:latest-0322b9d`
  (`sha256:ea56368b...`). In QEMU l'installazione è arrivata fino a
  `Completato` in Plasma Setup, con disco cifrato e passphrase in italiano.
  L'accesso è riuscito, con zero unità fallite sia di sistema sia utente.

  Subito dopo l'installazione, `bootc status` mostra la stessa versione
  `0.1.11.20261209` con digest `sha256:e9624640...`. Il confronto dei
  manifest mostra la stessa configurazione (`sha256:7a99e80b1171...`) e 128
  layer in entrambe le immagini. Di questi, 28 (circa 1,4 GB) hanno un
  digest diverso perché bootc-image-builder li ricomprime in gzip nel
  passaggio dallo storage di Podman alla cartella `container/` della ISO.

  `bootc upgrade --check` rileva questi 28 layer e `bootc upgrade` riesce
  in 25 secondi con la firma verificata. Con la ISO 0.1.10 il primo
  aggiornamento scaricava circa 3,1 GB. Dopo il riavvio il sistema parte
  da `sha256:ea56368b...`, con `sha256:e9624640...` come rollback, e
  `bootc upgrade --check` risponde `No changes`. La differenza di digest
  è innocua e si accetta. La ricompressione avviene in bootc-image-builder,
  al di fuori degli script di Tumas.

### Avviso "fstab has been modified" a ogni comando bootc

A ogni comando bootc compariva l'avviso `mount: (hint) your fstab has been
modified, but systemd still uses the old version`.
`bootc-fstab-edit.service` riscriveva `/etc/fstab` a ogni avvio.
In bootc 1.17.1 il generatore avvia il fixup quando trova il marcatore di
Anaconda e manca quello di bootc, anche se la riga della radice è già
commentata. [Issue bootc 2592](https://github.com/bootc-dev/bootc/issues/2592)

Nelle nuove installazioni il kickstart commenta la riga della radice e
inserisce subito sopra, una sola volta, `# Updated by bootc-fstab-edit.service`.

Sui sistemi già installati basta aggiungere la stessa riga a mano. Il comando
la aggiunge solo se manca, senza richiedere un servizio nell'immagine.

```sh
grep -qxE '[[:space:]]*# Updated by bootc-fstab-edit[.]service[[:space:]]*' /etc/fstab ||
  echo '# Updated by bootc-fstab-edit.service' | sudo tee -a /etc/fstab
```

Il fix upstream incluso in bootc 1.17.4 rende superfluo questo passaggio
quando `/etc/fstab` ha una riga della radice attiva con l'opzione `ro`.
Per la radice commentata di Tumas OS il marcatore serve anche in 1.17.4.
[Sorgente di bootc 1.17.4](https://github.com/bootc-dev/bootc/blob/v1.17.4/crates/lib/src/generator.rs#L38-L64)

Con la ISO 0.1.11, `/etc/fstab` contiene il marcatore
`# Updated by bootc-fstab-edit.service` subito sopra la riga commentata
della radice. `bootc-fstab-edit.service` non è partito (`ConditionResult=no`)
e i comandi bootc non mostrano più l'avviso `fstab has been modified`.

### La verifica della firma è attiva dall'installazione

- **Era così**. Il sistema installato seguiva l'immagine su ghcr senza
  verificare la firma finché non si eseguiva a mano
  `bootc switch --enforce-container-sigpolicy`.
- **Correzione**. Il kickstart esegue `bootc switch` con
  `--enforce-container-sigpolicy`, come descritto nel [README.md](../../README.md).
- **Verificato**. Con la ISO 0.1.11 il file di origine contiene
  `ostree-image-signed:docker://...` e `bootc status` mostra
  `ghcr.io/tumasdevelopment/tumas-os:latest` con `signature: containerPolicy`
  fin dall'installazione.

### Commit breve sempre di 7 caratteri nella CI e nello script della ISO

Il tag unico dell'immagine pubblicata contiene il commit breve. Quando 7
caratteri sono ambigui, `git rev-parse --short` può allungare l'abbreviazione.
La lunghezza dipende da quanti oggetti contiene la copia del repository
(ridotta in CI, completa sul PC). Se le lunghezze differiscono, lo script
della ISO cerca un tag che non esiste e si ferma.

La generazione dei tag, la pubblicazione su GHCR, la scelta dell'immagine
pubblicata e il nome della ISO usano ora `git rev-parse HEAD | cut -c1-7`.
Il commit breve ha sempre 7 caratteri esadecimali. Nei casi normali i nomi
dei tag e dei file restano identici.

Anche le etichette OCI della ricetta `build` del `Justfile` e il messaggio
finale di `scripts/prepara-grafica.sh` usano la stessa espressione; nei casi
normali restano identici.

Prova riuscita con la ISO 0.1.11 del 09/12/2026
(`tumas-os-0.1.11-20261209-0322b9d-x86_64.iso`) e l'immagine
`ghcr.io/tumasdevelopment/tumas-os:latest-0322b9d`, entrambe con il commit
breve `0322b9d` di 7 caratteri.

## Giro 0.2.1 (Fase 2, Layout Tumas)

Il giro apre la Fase 2 (Identità visiva). Le modifiche sono in `main`.

### Layout Tumas

Per i nuovi utenti, la barra è in basso, fluttuante e centrata, con sole
icone. Da sinistra a destra ci sono il menu Start con il logo della palette,
le applicazioni, un separatore, l'area di notifica e l'orologio. Il pager e
«Mostra desktop» sono assenti. I pannelli degli utenti esistenti restano
come sono.

### Ancoraggio delle finestre

Trascinando una finestra al bordo superiore la si massimizza. Ai bordi
laterali la finestra si affianca occupando metà schermo, agli angoli
occupa un quarto dello schermo. Il pannello resta traslucido.

### Verifica a mano nella VM installata

- Accedere con un nuovo utente e controllare la posizione della barra,
  l'ordine degli elementi, il logo della palette e l'assenza del pager e di
  «Mostra desktop».
- Su un'installazione aggiornata, accedere con un utente già presente e
  controllare che il suo pannello sia rimasto come prima.
- Trascinare una finestra in alto, ai bordi laterali e ai quattro angoli.
  Controllare che si massimizzi, occupi metà schermo o un quarto dello
  schermo rispettivamente e che il pannello resti traslucido.

## Giro 0.2.2 (Fase 2, Tumas Palette, prima parte)

In una VM installata, verificare i tre temi globali preparati in questo giro
(Tumas IT Chiaro, Tumas Development Chiaro e Tumas Foundation Scuro), il
cambio automatico giorno e notte, il comando `tumas-palette` e i colori delle
app GTK.

### Temi globali

Aprire Impostazioni > Aspetto > Tema globale. Controllare che i tre temi
siano presenti e applicarli uno alla volta.

### Cambio automatico giorno e notte

Controllare che il cambio automatico sia spento di serie. Attivarlo da
Impostazioni > Aspetto > Tema globale e verificare che usi le varianti
chiara e scura già abbinate per Tumas IT.

- Eseguire `tumas-palette solarized auto` e controllare che
  `kreadconfig6 --file kdeglobals --group KDE --key AutomaticLookAndFeel`
  risponda `true`.
- Disattivare l'ora automatica con `sudo timedatectl set-ntp false`.
  Spostare l'orologio della VM a mezzogiorno e poi alle 23. Controllare
  che il tema passi alla variante chiara e poi alla scura senza uscire
  dalla sessione.
- Riattivare l'ora automatica con `sudo timedatectl set-ntp true`.
  Ripetere la prova con `tumas theme set solarized auto`.

### Comando per la palette

Il comando principale è `tumas theme`; `tumas-palette` resta disponibile.
Usare `tumas theme` per cambiare palette e variante e controllare che
entrambe le scelte vengano applicate.

### Colori delle app GTK

Aprire un'app GTK dopo il cambio e verificare che usi i colori della
palette selezionata.

### Schemi ad alto contrasto

Nella VM installata, aprire Impostazioni > Colori e verificare che gli
schemi `TumasAltoContrastoScuro` e `TumasAltoContrastoChiaro` compaiano
nell'elenco. Selezionarli uno alla volta e verificare che ciascuno venga
applicato.

## Giro 0.2.3 (Fase 2, avvio e accesso coordinati)

In una VM installata, verificare che il tema di avvio, lo sfondo della
schermata di accesso e quello del blocco schermo seguano la palette scelta.
La versione dell'immagine è 0.2.3.

### Tema di avvio

- Avviare la VM senza `plymouth.splash` e verificare che il tema sia `tumas-it`.
- Al riavvio, premere `e` nel menu di GRUB e aggiungere
  `plymouth.splash=solarized` alla riga del kernel. Avviare con `Ctrl+X` e
  verificare che compaia Solarized senza rigenerare l'initramfs.

Il parametro corretto è `plymouth.splash`. Il parametro `plymouth.theme`
non esiste.

### Blocco schermo

Eseguire `tumas-palette solarized light`, bloccare lo schermo e controllare
che lo sfondo segua la variante chiara. Ripetere con
`tumas-palette solarized dark`. Poi eseguire `tumas-palette solarized auto`
e verificare che lo sfondo segua la variante scelta e, in modalità `auto`,
anche i cambi all'alba e al tramonto. Uno sfondo personale del blocco schermo
non cambia.

### Schermata di accesso e tema di avvio

Eseguire `sudo tumas-palette boot solarized dark` e riavviare. Controllare
che il tema di avvio e lo sfondo della schermata di accesso siano Solarized.
Per verificare il ripristino, eseguire `sudo tumas-palette boot tumas-it dark`
e riavviare. Controllare che entrambi tornino a Tumas IT.

## Giro 0.3 (Fase 3, strumenti Tumas)

Eseguire a mano le prove in una VM installata con l'immagine della Fase 3.
Per i passi dettagliati, vedere `docs/DA-PROVARE.md` nel repository
`tumas-strumenti`.
La versione dell'immagine è 0.3.5.

- Eseguire `tumas version`, `tumas status` e `tumas status --json`.
- Eseguire `tumas theme list`, poi usare `tumas theme set` e controllare
  che la scelta si applichi al desktop e al blocco schermo.
- Eseguire `tumas theme boot` e verificare che chieda la password di
  amministratore e che il tema cambi dal riavvio successivo.
- Eseguire `tumas update` e `tumas rollback`, verificare la richiesta di
  autenticazione di polkit e controllare l'effetto dal riavvio successivo.
  Verificare che `bootc` resti utilizzabile.
- Provare `tumas install` e `tumas remove` in una sessione locale e attiva
  con un utente `wheel` e con un utente fuori dal gruppo `wheel`. Verificare
  che la password di amministratore venga chiesta solo al secondo.
- Eseguire `tumas list` e `tumas search` e controllare che mostrino le app
  installate e i risultati della ricerca nel catalogo.
- Verificare che `tumas-palette` resti disponibile.

### Tumas Center

Le pagine sono otto: Sistema, Questo PC, Aspetto, Aggiornamenti,
Applicazioni, Programmi Windows, Librerie e codec, Migra da Windows.

- Aprire «Tumas Center» dal menu delle applicazioni e controllare il titolo
  della finestra.
- In **Sistema**, controllare immagine, versione, digest, aggiornamento
  disponibile e versione precedente.
- In **Aspetto**, provare palette, variante e tema di avvio.
- In **Aggiornamenti**, provare l'aggiornamento e il ritorno alla versione
  precedente. Verificare la conferma, la richiesta della password di
  amministratore e l'effetto dal riavvio successivo.
- In **Applicazioni**, controllare l'elenco delle app Flatpak installate e
  provare ricerca, installazione e rimozione.
- Avviare con `TUMAS_COMANDO=/percorso/inesistente tumas-center` e verificare
  che l'app mostri un errore chiaro e resti utilizzabile.

Per i passi completi, vedere `docs/DA-PROVARE.md` nel repository
`tumas-strumenti`, sezione «Tumas Center».

### Tumas Benvenuto

- Al primo accesso a Plasma dopo Plasma Setup, verificare che la procedura
  parta da sola con il titolo «Benvenuto in Tumas OS».
- Nella sessione di Plasma Setup, verificare che la procedura resti chiusa
  sia all'avvio sia quando si seleziona la voce di menu.
- Provare le pagine Aspetto, App consigliate e la pagina finale. Completare
  con «Inizia» e verificare che esista `~/.config/tumas/benvenuto-fatto` e che
  la procedura resti chiusa al successivo accesso.
- Riaprire Tumas Benvenuto dalla voce di menu «Benvenuto in Tumas OS» del menu
  delle applicazioni.

Per i passi completi, vedere `docs/DA-PROVARE.md` nel repository
`tumas-strumenti`, sezione «Tumas Benvenuto».

## Giro 0.4.1 (Fase 4, Wine e programmi Windows)

La versione dell'immagine è 0.4.1.

Tumas Compat include Wine 11 di Fedora e i font Carlito e Caladea per i
documenti. Bottles, Steam e Heroic si installano solo da Flatpak con
`tumas install` e non sono preinstallati.

Prove da fare in una VM installata con l'immagine di questo giro.

- Eseguire `wine --version` e verificare che risponda con una versione 11.x.
- Verificare che esista `/usr/lib64/wine-wow64/wine/i386-windows` e che
  `rpm -qa --qf '%{NAME}.%{ARCH}\n'` non elenchi pacchetti `.i686`.
- Eseguire `fc-list` e verificare che trovi Carlito e Caladea.
- Fare doppio clic su un file `.exe` e su un file `.msi` e verificare che
  entrambi avviino «Esegui programma Windows» (`tumas compat run`).
- Installare Bottles da Flatpak con `tumas install com.usebottles.bottles`
  e verificare che si avvii.

Dopo la costruzione, misurare sul sistema di build le dimensioni delle
immagini prima e dopo l'aggiunta di Wine. Usare
`podman image inspect --format '{{.Size}}'` con il riferimento di ciascuna
immagine e confrontare i valori in byte. La misura del 10/12/2026 in WSL con podman
ha rilevato 7,78 GB per la Fase 3 e 10,05 GB con Wine, circa 2,3 GB in più
sull'immagine non compressa.

La compatibilità non è garantita per anti-cheat a livello di kernel,
Adobe Creative Cloud, Office recente, driver per Windows e alcuni sistemi
anticopia.

## Giro 0.4.2 (Fase 4, giochi e NTSYNC)

La versione dell'immagine è 0.4.2.

L'immagine include DXVK, `steam-devices` e `gamemode`. Per NTSYNC, il
modulo `ntsync` viene caricato all'avvio e `/dev/ntsync` ha i permessi `0666`.
Steam e Heroic si installano da Flatpak con
`tumas install com.valvesoftware.Steam` e
`tumas install com.heroicgameslauncher.hgl`.
`tumas compat status` mostra lo stato di NTSYNC, DXVK e gamemode.
`tumas compat list` mostra la lista curata in
`/usr/share/tumas/compat/programmi.toml` con il collegamento a ProtonDB.

Prove da fare sul sistema installato con l'immagine di questo giro.

- Eseguire `ls -l /dev/ntsync` e verificare che mostri `crw-rw-rw-`.
- Eseguire `lsmod` e verificare che compaia il modulo `ntsync`.
- Eseguire `tumas compat status` e verificare che mostri NTSYNC, DXVK e gamemode.
- Collegare un controller e verificare che Steam lo riconosca.
- Eseguire `gamemoded -s` per controllare lo stato di GameMode.

## Giro 0.4.3 (Fase 4, dual boot)

La versione dell'immagine è 0.4.3.

Prove da fare su un PC o una VM con Windows e una nuova installazione di
Tumas OS. Prima di iniziare, salva la chiave di ripristino BitLocker e lascia
Secure Boot attivo. I passaggi sono nella
[guida al sistema installato](../GUIDA-SISTEMA-INSTALLATO.md#dual-boot-con-windows).

- Verificare che la voce «Windows» compaia nel menu di avvio e che Windows
  si avvii con Secure Boot attivo.
- Verificare che il menu resti visibile per qualche secondo.
- Dopo il primo avvio di Tumas OS, verificare con `timedatectl` che l'orologio
  hardware sia in ora locale. Riavviare subito in Windows e verificare che
  l'ora sia giusta anche lì.
- Con l'Avvio rapido disattivato, aprire una partizione NTFS in Dolphin e
  verificare di poter leggere e scrivere un file di prova.
- Sbloccare una partizione BitLocker in Dolphin con la password, poi smontarla
  e ripetere la prova con la chiave di ripristino. Lo sblocco tramite TPM
  non è disponibile in Dolphin.
- Ripetere la prova NTFS con l'Avvio rapido acceso e spento. Con l'Avvio rapido
  acceso, verificare che la partizione sia in sola lettura. Spegnerlo con
  `powercfg /h off` da amministratore, arrestare Windows e verificare che la
  scrittura sia di nuovo disponibile.

## Giro 0.4.4 (Fase 4, reti Windows)

La versione dell'immagine è 0.4.4.

L'immagine include il client Samba e il supporto per la stampa condivisa,
Remmina con i plugin RDP, VNC e Secret Service, e i pacchetti per Active
Directory (`realmd`, `adcli`, `sssd-ad`, `oddjob-mkhomedir`). Samba (`smb`,
`nmb`) e krdp sono spenti di serie. Il firewall usa la zona
`FedoraWorkstation` di Fedora: la porta 445 è chiusa, le porte da 1025 a
65535 sono aperte. La porta 3389 del Desktop remoto è tra queste e risponde
solo quando accendi il server RDP.

Seguire i passaggi della
[guida al sistema installato](../GUIDA-SISTEMA-INSTALLATO.md#reti-windows)
per queste prove a mano.

- Aprire una cartella condivisa di un PC Windows in Dolphin dalla voce Rete
  o con `smb://nome-pc`, poi leggere e scrivere un file di prova.
- Aggiungere una stampante condivisa da un PC Windows e stampare una pagina
  di prova.
- Condividere una cartella con i comandi della guida e verificare che un PC
  Windows la veda. Poi richiudere la condivisione e verificare che la cartella
  non sia più raggiungibile.
- Collegarsi a un PC Windows con Remmina (RDP) e verificare che la password
  si salvi nel portafoglio.
- Farsi controllare da un PC Windows con il Desktop remoto di Plasma (krdp)
  dopo avere acceso il server RDP. Poi spegnere il server RDP e verificare
  che il PC non sia più raggiungibile via RDP.
- Se c'è un dominio di prova, eseguire `realm discover DOMINIO` e verificare
  che trovi il dominio.

## Giro 0.4.5 (Fase 4, Tumas Migra)

La versione dell'immagine è 0.4.5.

L'immagine include `udisks2`, `xdg-user-dirs`, `ntfs-3g` e il modulo `ntfs3`
del kernel. Il comando `tumas migrate` di tumas-strumenti elenca i profili
utente di Windows e copia le cartelle personali senza sovrascrivere i file
esistenti.

Seguire i passaggi della
[guida al sistema installato](../GUIDA-SISTEMA-INSTALLATO.md#copiare-i-file-da-windows-tumas-migra)
per queste prove a mano.

- Aprire la partizione di Windows in Dolphin e verificare che
  `tumas migrate find` elenchi il profilo e le cartelle con il numero di file
  e la dimensione.
- Smontare la partizione e verificare che `tumas migrate find` suggerisca
  `udisksctl mount -b PERCORSO -o ro`. Con una partizione BitLocker, verificare
  che chieda di sbloccarla in Dolphin e che dopo lo sblocco il profilo compaia.
- Eseguire `tumas migrate copy --from CARTELLA --dry-run` e verificare che non
  scriva nulla, che i conteggi corrispondano e che la Scrivania non cambi.
- Eseguire la copia senza `--dry-run` e verificare che i file arrivino in
  Scrivania, Documenti, Immagini, Musica, Video e Scaricati, sottocartelle
  comprese, con la data di modifica conservata.
- Rieseguire la copia e verificare che i file esistenti restino intatti («Già
  presenti») e che i collegamenti simbolici e i file speciali siano saltati
  («Saltati»).
- Verificare che `desktop.ini` e `thumbs.db` non vengano copiati e che con
  `--folders documents` venga copiata solo Documenti.
- Con l'Avvio rapido di Windows attivo, verificare che la partizione sia in
  sola lettura; disattivarlo con `powercfg /h off` da amministratore e
  verificare che la copia funzioni.

## Giro 0.4.6 (Fase 4, Windows in macchina virtuale)

La versione dell'immagine è 0.4.6.

L'immagine include WinBoat 0.9.2, con il pacchetto fissato tramite impronta
SHA256, e `podman-compose`. Windows e la licenza non sono inclusi.

Seguire la
[guida al sistema installato](../GUIDA-SISTEMA-INSTALLATO.md#windows-in-macchina-virtuale-winboat)
per queste prove a mano.

- Aprire WinBoat dal menu delle applicazioni e verificare che si apra e
  rilevi Podman e la virtualizzazione (KVM).
- Al primo avvio scegliere Podman tra le opzioni Podman e Docker e verificare
  che la scelta resti dopo il riavvio.
- Installare Windows con un'immagine ISO e una licenza proprie. Assegnare
  almeno 4 GB di RAM, 2 thread e 32 GB di disco e verificare che Windows si avvii.
- Aprire un programma Windows e verificare che compaia in una finestra.
  Eseguire `tumas compat vm` e verificare che controlli se il PC è pronto
  per WinBoat e indichi cosa manca.
- Verificare che con Podman il passaggio USB non sia disponibile e che le
  porte di rete siano casuali. Verificare che l'aggiornamento di WinBoat
  arrivi con l'immagine di Tumas OS.

## Giro 0.5.1 (Fase 5, accanto a Windows)

La versione dell'immagine è 0.5.1.

Prove a mano su un PC reale con Windows.

- Lanciare `controlla-pc.ps1` da amministratore e senza privilegi di
  amministratore, controllando le voci Secure Boot e BitLocker.
- Seguire la [guida Installare accanto a Windows](../INSTALLARE-ACCANTO-A-WINDOWS.md)
  dall'inizio alla fine su un PC di prova con una copia dei file già fatta.
- Verificare che dopo l'installazione Windows si avvii dal menu di Tumas OS
  e dal menu del firmware con Secure Boot attivo.
- Verificare se Windows chiede la chiave di ripristino BitLocker.
- Ripetere la prova di installazione con la cifratura di Tumas OS attiva.
- Provare `tumas hardware` sul sistema installato (comando del pacchetto
  `tumas-strumenti`).

## Giro 0.5.2 (Fase 5, Wine a 32 bit e OneDrive)

La versione dell'immagine è 0.5.2.

Prove a mano su un PC reale o in una macchina virtuale.

- Installare e avviare un vero programma Windows a 32 bit (`.exe`) e un vero
  installatore `.msi` con SELinux attivo. Il comando `getenforce` deve
  restituire `Enforcing`.
- Verificare che non compaia la finestra che chiede di scaricare Wine Mono.
- Su un PC con OneDrive, eseguire
  `tumas migrate copy --from CARTELLA --onedrive --dry-run` e poi la copia
  vera, seguendo le prove di `docs/DA-PROVARE.md` del pacchetto
  `tumas-strumenti`.
- Controllare come appaiono da Tumas OS, sul disco NTFS di Windows, i file di
  OneDrive che sono solo nel cloud.
- Seguire la guida [`docs/MACCHINA-VIRTUALE.md`](../MACCHINA-VIRTUALE.md) su
  un Mac con Apple Silicon e UTM, se disponibile.
- Aggiornare con `sudo bootc upgrade` dalla 0.5.1 alla 0.5.2 e provare il
  ritorno con `sudo bootc rollback`.

## Giro 0.5.3 (Fase 5, codec)

La versione dell'immagine è 0.5.3.
Quando gli aggiornamenti di Fedora sono più recenti dell'immagine Kinoite, lo stadio `center` compila Tumas Center e Tumas Benvenuto con librerie Qt/KDE più recenti di quelle dell'immagine finale e i controlli `ldd` falliscono. Ora lo stadio `center` registra i pacchetti cambiati e `build.sh` li riallinea prima dei controlli `ldd`.

Prove a mano su un PC reale o in una macchina virtuale.

- Eseguire `bash scripts/inventario-codec.sh` su un PC reale con grafica Intel
  e su uno con grafica AMD e confrontare il risultato con
  [`docs/CODEC.md`](../CODEC.md).
- Riprodurre con le applicazioni dell'immagine un file MP3, uno AAC, uno Opus,
  un video VP9 e un video AV1.
- Aprire un video H.264 e annotare cosa succede e quale messaggio compare.
- In Firefox, riprodurre un video su un sito che usa VP9 o AV1.
- Controllare con `vainfo` se l'accelerazione video funziona.
- Aggiornare con `sudo bootc upgrade` dalla 0.5.2 alla 0.5.3 e provare il
  ritorno con `sudo bootc rollback`.

### Schermata di accesso nera con KDE Frameworks a metà

**Cosa succede.** Il 14/12/2026, dopo `bootc switch` o `bootc upgrade` dalla
0.1.11 o dalla 0.5.2 a `latest-5a230f3` (0.5.3), due PC reali (Ryzen 3 4350GE
e Intel i7-9750H) e QEMU restano su uno schermo nero con il solo puntatore o
cursore di testo. Nel journal `plasma-login-greeter` e `plasma-login-wallpaper`
escono con `symbol lookup error` in `libKF6KIOWidgets.so.6` per il simbolo
`_ZNK7KFormat14formatByteSizeEdiNS_17BinaryUnitDialectENS_15BinarySizeUnitsE6QFlagsINS_20ByteSizeFormatOptionEE`.
Lo stesso errore colpisce `plasmashell`, `dolphin`, `konsole` e `powerdevil`.

**Perché.** Con T-083 (commit `5a230f3`), i pacchetti `-devel` dello stadio
`center` aggiornano solo una parte dei `kf6-*`. Nella 0.5.3, 25 pacchetti
`kf6-*` sono alla 6.33.0 e 55 alla 6.32.0, fra cui `kf6-kcoreaddons`.
`kf6-kio-widgets` 6.33 richiede un simbolo presente solo in `kf6-kcoreaddons`
6.33 e la dipendenza RPM è solo sul soname. La 0.5.2 funziona con tutti gli
80 pacchetti alla 6.32.0. Nei repository di Fedora 45 la 6.33.0 è disponibile
per tutti i `kf6-*` installati e `dnf5 upgrade` dell'intera famiglia aggiorna
56 pacchetti senza conflitti.

**Correzione.** Con T-086, `build.sh` aggiorna tutti i pacchetti installati
di ogni famiglia presente nell'elenco di allineamento (`kf6-`, `qt6-`).
Verifica che i `kf6-*` installati abbiano una sola versione, escluso
`kf6-kirigami-addons`. Controlla con `ldd -r` le librerie e i programmi di
base del desktop e ferma la costruzione su `undefined symbol` o `not found`.

**Prova.** Da una 0.5.2 installata, passare all'immagine nuova con
`sudo bootc switch` (o `sudo bootc upgrade`) e riavviare. La schermata di
accesso deve comparire. Nell'immagine nuova, `rpm -qa` deve mostrare una sola
versione per i `kf6-*`, escluso `kf6-kirigami-addons`, e il controllo `ldd -r`
deve dare zero righe con `undefined symbol` o `not found`.

## Giro 0.5.4 (Fase 5, correzione KDE Frameworks)

La versione dell'immagine è 0.5.4.

La correzione della schermata di accesso nera è descritta nella voce «Schermata di accesso nera con KDE Frameworks a metà» del giro 0.5.3.

**`/boot` da 3 GiB.** Il 15/12/2026 la ISO ufficiale 0.5.4 è stata
provata in QEMU con l'installazione cifrata e il partizionamento automatico:
`/boot` è di 3 GiB e ne sono usati 259 MB. Il sistema è regolare.

## Giro 0.5.5 (Fase 5, H.264, scanner e italiano)

La versione dell'immagine è 0.5.5.

Prove a mano su un PC reale o in una macchina virtuale.

- **H.264**: il codec H.264 di Cisco (OpenH264) non è nell'immagine. Al primo
  collegamento a Internet lo scarica da solo dal repository
  `fedora-cisco-openh264`, dopo il controllo della firma dei pacchetti. Si
  comanda con `tumas codec status`, `tumas codec enable`,
  `tumas codec disable` e `tumas codec license`. Resta da provare: un video
  H.264 in un programma dell'immagine e in Firefox dopo il primo
  scaricamento, con il browser riaperto, poi la disattivazione e la
  riattivazione.
- **Scanner e italiano**: l'immagine include Skanpage per acquisire documenti
  e i dizionari italiani di hunspell, hyphen e mythes. Resta da provare:
  un'acquisizione con uno scanner di rete e una con uno USB, e il controllo
  ortografico italiano in un programma che usa i dizionari di sistema.
- **Controllo finale della ISO**: `scripts/windows/ritocca-iso.sh` estrae
  `platform.py` da `images/product.img` con il nome scritto da GNU cpio,
  senza il prefisso `./`, quindi il controllo finale non si ferma più.
  Resta da provare: una ISO 0.5.5 costruita per intero, che deve arrivare
  in fondo.
- **Inventario dei codec**: `scripts/inventario-codec.sh` distingue il
  decodificatore H.264 vero dal segnaposto `noopenh264`, controlla anche
  MPEG-2 e i pacchetti `openh264` e `gstreamer1-plugin-openh264`. Resta da
  provare: eseguirlo su un PC con grafica Intel e su uno con grafica AMD e
  confrontare il risultato con [`docs/CODEC.md`](../CODEC.md).
- **Palette in inglese**: `tumas-palette` accetta solo argomenti in inglese,
  come `tumas theme`: `list`, `light`, `dark`, `auto` e `boot`. Le parole
  italiane di prima non funzionano più. I messaggi sono in italiano o in
  inglese secondo la lingua del sistema. Resta da provare:
  `tumas-palette solarized dark` e `sudo tumas-palette boot solarized dark`
  con riavvio.
- **Base sempre aggiornata**: la costruzione dell'immagine si ferma se la
  base di Fedora non si scarica, invece di usare la copia locale. Resta da
  provare: una costruzione senza rete, che deve fermarsi con un errore.

## Giro 0.5.6 (Fase 5, accesso, guida dei tester e rapporto)

La versione dell'immagine è 0.5.6.

Prove a mano su un PC reale o in una macchina virtuale.

- **Schermata di accesso**: lo sfondo segue la palette scelta con
  `tumas-palette`. Il predefinito sta in
  `/etc/plasmalogin.conf.d/10-tumas-it.conf` e lo sostituisce
  `50-tumas-palette.conf`. Uno sfondo scelto dalle Impostazioni di Plasma
  vince sempre. Resta da provare: lo sfondo dietro Plasma Setup al primo
  avvio, con la ISO 0.5.6.
- **Konsole**: conserva i colori del tema a ogni accesso
  (`tumas-konsole-colori`). Resta da provare: più accessi di seguito su un PC
  reale dopo un cambio di palette.
- **Guida dei tester**: `docs/GUIDA-TESTER.md` elenca le prove e
  `docs/PROBLEMI-NOTI.md` i problemi noti. Resta da provare: una prova
  completa seguita da un tester con la sola guida.
- **Rapporto per le segnalazioni**: `tumas report` salva in un file i dati
  utili per una segnalazione. Resta da provare: il comando su un PC reale,
  rileggendo il file prima di condividerlo.
- **Pubblicazione su ghcr**: il controllo delle etichette nella CI
  (`.github/workflows/build.yml`) viene ripetuto se il registro non risponde
  subito con i valori nuovi. Resta da provare: una pubblicazione in cui il
  primo controllo non riesce.

## Giro 0.5.7 (Fase 5, app complete, Benvenuto corretto e guide)

La versione dell'immagine è 0.5.7.

Prove a mano su un PC reale o in una macchina virtuale.

- **LibreOffice completo**: LibreOffice è nell'immagine con l'integrazione KDE, l'interfaccia e la guida in italiano. Resta da provare: un documento di Writer, un foglio di Calc, una presentazione di Impress e un database di Base in italiano.
- **App multimediali**: Haruna per i video, VLC per la musica, Gwenview per le immagini e Okular per i PDF sono nell'immagine. Resta da provare: un video, un file audio, un'immagine e un PDF aperti con le app predefinite; Haruna su un PC reale.
- **Benvenuto**: la pagina «App consigliate» non propone più LibreOffice e VLC, che sono già nell'immagine; restano GIMP, Thunderbird, Kdenlive, ONLYOFFICE e Flatseal. Resta da provare: la pagina delle app consigliate in un sistema installato dalla ISO.
- **Librerie su richiesta**: `tumas libs list` mostra `java` senza dimensione, `opencl` circa 270 MB e `qt5` circa 180 MB. Resta da provare: `tumas libs list` in un sistema aggiornato.
- **Guide**: `docs/GUIDA-SISTEMA-INSTALLATO.md` ha le sezioni «Firmware del PC», «Stampanti» e «Accessibilità»; `docs/PROBLEMI-NOTI.md` cita Haruna, VLC e lo spazio delle librerie. Resta da provare: le guide su un PC reale.
- **Immagine settimanale**: `build.yml` ricostruisce l'immagine ogni lunedì alle 03:17 UTC; `build-disk.yml` è stato tolto. Resta da provare: una costruzione settimanale automatica.
- **Pagine di Tumas Center**: nuove pagine Questo PC, Programmi Windows,
  Librerie e codec, Migra da Windows. Programmi Windows mostra anche dual boot
  e macchina virtuale e installa Bottles, Steam e Heroic dopo una conferma;
  può aggiungere a Wine i componenti di Microsoft, solo dopo l'accettazione
  esplicita della licenza (dal terminale `tumas compat add`).
  Resta da provare su un PC reale: il confronto fra Questo PC e l'hardware
  vero, una migrazione da un disco di Windows vero, il dual boot,
  l'installazione di un'app dalla pagina e un programma che richiede quei
  componenti.
- **Alto Contrasto**: `tumas theme set tumas-contrasto light|dark|auto`, e lo
  stesso con `tumas-palette`; vale solo per il desktop, non per avvio e
  accesso. Resta da provare: leggibilità su uno schermo reale e con le app
  Flatpak.
- **Blocco schermo in automatico**: lo sfondo segue il cambio fra giorno e
  notte, salvo sfondo personale. Resta da provare: il passaggio all'ora
  prevista su un PC acceso.
- **Menu di avvio**: colori di Tumas nel menu GRUB. Li ricevono le
  installazioni nuove; un sistema già installato non li riceve con
  l'aggiornamento. Resta da provare: su un PC reale con Windows nel menu.
- **Reti Windows**: guida corretta per condividere cartelle con Samba e testi
  corretti sulla porta 3389 del Desktop remoto. Resta da provare: con un PC
  Windows vero, nei due sensi.
- **Operazioni lunghe**: aggiornamenti e installazioni nel Center non si
  interrompono più dopo 120 secondi. Resta da provare: un aggiornamento con
  una connessione lenta.
- **Servizio `tumasd`**: la richiesta che lo avvia non va più persa.
  Resta da provare: l'uso per più giorni.
- **DirectX nel Wine di sistema**: `tumas-direct3d.service` sceglie all'avvio
  se usare DXVK per DirectX 9, 10 e 11 e VKD3D-Proton 3.2 per DirectX 12
  oppure le DLL di Wine. Resta da provare: su un PC reale con scheda grafica
  vera, un programma DirectX 11 e uno DirectX 12 a 64 bit.

### Prove riuscite in QEMU il 30/12/2026

Sono prove in macchina virtuale e non sostituiscono quelle su PC reale.

- `tumas update` completato in 2 minuti e 2 secondi con Secure Boot attivo,
  sistema regolare dopo il riavvio;
- Bottles installato, una bottiglia creata e il Blocco note aperto;
- NTSYNC usato da Wine 11.23;
- Steam avviato fino alla schermata di accesso;
- WinBoat con Podman fino al controllo dei requisiti, senza installare
  Windows;
- Samba, solo in locale sulla stessa macchina;
- Desktop remoto con Remmina, solo in locale: password giusta accettata,
  sbagliata rifiutata;
- codec H.264 disattivato e riattivato dal Center;
- gruppi di librerie `compat` e `qt5` installati, poi `compat` rimosso;
- pagina Questo PC e rapporto senza dati personali;
- Migra da Windows con un disco NTFS di prova: 6 file copiati uguali agli
  originali; con OneDrive 1 file copiato e 6 già presenti;
- ONLYOFFICE 10.0.5 installato da Benvenuto;
- temi Alto Contrasto applicati dal comando;
- menu GRUB colorato su installazione nuova, in BIOS e in UEFI con
  Secure Boot;
- 3275 avvii di `tumasd` senza richieste perse; prima della correzione 5 su
  696.

Non fanno parte di queste prove: le voci DirectX nel Wine di sistema,
Blocco schermo in automatico, `tumas-contrasto` in `tumas-palette` e le
sezioni dual boot, macchina virtuale, installazione app e componenti di
Microsoft della pagina Programmi Windows.

### Prove riuscite in QEMU dal 31/12/2026 al 01/01/2027

Sono prove in macchina virtuale e non sostituiscono quelle su PC reale.
Le prove sono state fatte con l'immagine 0.5.7, senza scheda grafica vera.

- **ISO 0.5.7**: installazione con disco cifrato e Secure Boot, Anaconda e
  Plasma Setup in italiano, Benvenuto e tutte le otto pagine di Tumas
  Center aperte. È stata richiesta la firma dell'immagine.
- **0.2.1**: barra di un utente nuovo e pannello di un utente esistente
  rimasto uguale dopo l'aggiornamento. Finestre ancorate in alto, ai lati
  e ai quattro angoli. La trasparenza del pannello non è stata misurata.
  Il logo del menu resta quello di Tumas IT con tutte le palette.
- **0.2.2**: cambio automatico giorno e notte, 12 controlli su 12, con
  `tumas-palette` e con `tumas theme set`. Provati i temi Alto Contrasto.
  I colori delle app GTK non seguivano la palette: corretto e provato con
  finestre GTK 3 e GTK 4. Una finestra GTK 4 già aperta cambia solo quando
  si riapre. Una app Flatpak con libadwaita segue il tema scuro e il colore
  di accento. Gli sfondi della palette non vengono applicati. Non provate:
  app GTK con XWayland.
- **0.2.3**: tema di avvio Tumas IT senza `plymouth.splash`. Dal menu di
  GRUB è stato scritto `plymouth.splash=solarized`. Avvio e accesso con
  Solarized e poi di nuovo con Tumas IT. Blocco schermo Solarized chiaro
  e scuro.
- **0.3**: `tumas install` e `tumas remove` senza password per un
  amministratore e con la password di un amministratore per gli altri
  utenti. `tumas list` e `tumas search` anche senza rete. `tumas update` e
  `tumas theme boot` con richiesta di password. `tumas rollback` con
  riavvio anche quando la versione precedente ha pacchetti aggiunti
  (prima falliva: corretto). Tumas Center senza rete.
- **0.4.1 e 0.5.2**: doppio clic su un `.exe` e su un `.msi` in Dolphin,
  con e senza Bottles. Notepad++ a 32 bit installato e usato, 7-Zip a
  32 bit installato da `.msi` e usato, con SELinux attivo e senza la
  finestra di Wine Mono. Componenti Visual C++ e .NET Desktop aggiunti
  a Wine da terminale e da Tumas Center.
- **0.4.2**: permessi di `/dev/ntsync` e modulo `ntsync`,
  `tumas compat status`, `tumas compat list` e `gamemoded -s`.
  Il controller e i giochi non fanno parte di queste prove. L'esito
  riferito dall'utente è nel paragrafo dopo l'elenco.
- **0.4.3**: lettura e scrittura su NTFS in Dolphin. Volumi BitLocker di
  prova aperti in Dolphin con la password e con la chiave di ripristino.
  Orologio dopo l'installazione accanto a un disco con le partizioni
  di Windows simulate. Installazione con cifratura dalla ISO 0.5.7 accanto
  al disco simulato, con le partizioni di Windows intatte. La voce «Windows»
  nel menu di avvio ha aperto l'avviatore simulato. Mancano un Windows vero
  nel menu di avvio e un disco BitLocker vero.
- **0.4.4**: cartella condivisa da Tumas OS letta e scritta da un altro
  computer Linux, password sbagliata rifiutata e porta chiusa dopo la fine
  della condivisione. Remmina salva la password nel portafoglio. Dominio
  di prova su Samba: `realm discover`, `realm join`, accesso di un utente
  del dominio e `realm leave`. Mancano un PC Windows vero, una stampante
  condivisa e un dominio Active Directory vero.
- **0.4.5**: Tumas Migra da un disco NTFS e da un volume BitLocker di
  prova: ricerca, simulazione, copia, seconda copia senza doppioni,
  `--folders` e `--onedrive`. Con un volume BitLocker già aperto il
  consiglio era sbagliato: corretto. Manca un disco di Windows vero.
- **0.4.6**: `tumas compat vm` indica che cosa manca alla macchina.
  Manca l'installazione di Windows in WinBoat.
- **0.5.3 e 0.5.5**: H.264, VP9 e AV1 in Haruna. MP3, AAC e Opus in VLC.
  Otto file audio e video in Firefox da una pagina locale, non da un sito.
  Controllo ortografico italiano in Firefox e Writer e inventario dei
  codec. Manca l'accelerazione video di una scheda vera.
- **0.5.6 e 0.5.7**: `tumas report` senza nome utente e nome del PC.
  Documenti aperti in Writer, Calc e Impress in italiano e conversioni
  fra i formati di LibreOffice e di Office. In Base è stata aperta solo
  la creazione guidata, senza creare un database. Immagini in Gwenview
  e PDF in Okular. Gruppi di librerie `compat` e `java` aggiunti e tolti
  con riavvio. Un'AppImage del vecchio tipo non partiva con il gruppo
  `compat`: corretto.

**Riferito dall'utente** il 01/01/2027: DirectX, i giochi, il controller,
le stampanti e gli scanner funzionano. PC, modelli, versione di DirectX e
titoli dei giochi non sono noti.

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

### Prova in VMware

- **Verificato**: il 15/12/2026 una macchina VMware con la 0.5.4 è stata
  avviata fino alla schermata di accesso. Il disco era convertito da QEMU ed
  era arrivato con un aggiornamento dalla 0.1.10. Secure Boot, la grafica
  SVGA3D e VMware Tools erano attivi.
- **Riferito dall'utente**: il 31/12/2026 la ISO ha funzionato in VMware e
  su un mini PC. Versione, scheda grafica e funzioni provate non sono note.
- **Resta da provare a mano**: le singole funzioni del desktop in VMware
  con la ISO più recente, lanciando
  `crea-vm-vmware.ps1 -Iso ISO -Sostituisci -Avvia`.

### Errori nel journal

- **Cosa succede**: `systemctl --failed` non elenca unità di sistema, ma nel
  journal ci sono questi errori:
  - TDX non è supportato dall'host di prova. Il messaggio dipende dall'host,
    non da Tumas;
  - tmpfiles dice che `/home`, `/srv` e `/root` "already exists and is not a
    directory";
  - "fchmod() of / failed: Read-only file system";
  - al primo avvio, quando Plasma Setup imposta il nome host:
    `systemd-hostnamed: Failed to remove "/run/systemd/default-hostname":
    Permission denied`. Agli avvii successivi non ricompare;
  - `plasmalogin-helper` avvisa che la lingua è `C` con codifica
    `ANSI_X3.4-1968`. È un avviso di Qt.

- **Perché**:
  - tmpfiles e fchmod: è normale su ostree con composefs. `/home`, `/srv` e
    `/root` sono collegamenti verso `/var`, e la radice è in sola lettura;
  - hostnamed: probabilmente è SELinux. Il nome statico viene scritto lo
    stesso.
- **Confronto con Fedora Kinoite 45 senza modifiche (T-004, 10/12/2026)**:
  dischi qcow2 costruiti con bootc-image-builder da
  `quay.io/fedora-ostree-desktops/kinoite:45` e da Tumas OS (immagine locale
  della Fase 3), senza utente, avviati in QEMU per 6 minuti con il journal
  sulla seriale, fino a Plasma Setup:
  - tmpfiles su `/home`, `/srv` e `/root`, `fchmod() of /` e la lingua `C` di
    `plasmalogin-helper` compaiono **identici anche in Kinoite**: non dipendono
    da Tumas e non vanno corretti qui;
  - i soli errori presenti solo in Tumas dipendono dalla prova: Discover non
    trova l'immagine locale `localhost/tumas-os:prova-fase3` e Flatpak non ha
    rete. Su un sistema installato da ghcr non ci sono;
  - l'errore di hostnamed non è comparso in nessuna delle due: nella prova
    nessuno ha completato Plasma Setup, quindi il nome host non è stato
    impostato. Il confronto per questo caso resta da fare.
- **Cosa fare**: niente per tmpfiles, fchmod e la lingua di
  `plasmalogin-helper`. Il caso di hostnamed tocca SELinux e resta
  all'utente: confrontarlo completando Plasma Setup in tutte e due.

### Traduzioni e interfaccia di Plasma Setup

- **Aggiornamento**: con la ISO 0.5.7 Plasma Setup è in italiano: lingua,
  tastiera, utente, nome del PC e fuso orario. Le righe qui sotto
  descrivono le prove del 03/12/2026.
- **Cosa succede**:
  - scelto l'italiano, sono tradotti solo i titoli delle pagine.
    Descrizioni, pulsanti ("Back", "Next", "Restart", "Shut Down") e testi
    della pagina finale restano in inglese;
  - nella pagina della lingua, nella prova del 03/12 la ricerca "Ital" ha
    dato una lista vuota (nella prova precedente trovava "Ital" ma non
    "Italiano"). L'italiano si trova scorrendo l'elenco: "Italiano (Italia)"
    viene dopo "Íslenska";
  - nella pagina "Data e ora", a 1280x800, il pulsante "+" dello zoom della
    mappa è coperto dal menu del fuso orario.
- **Perché**: le traduzioni sono incomplete, e gli altri sono limiti di
  Plasma Setup stesso.
- **Cosa fare**:
  - la variante della tastiera è corretta nel ramo `windows/correzioni-4`;
    si può comunque segnalare il difetto a KDE;
  - per il resto, niente nell'immagine. Eventualmente contribuire le
    traduzioni a KDE e segnalare gli altri difetti.

## Appunti per il futuro

### Resti di KDE che non si tolgono con un file

- **"Informazioni su KDE"**: nelle applicazioni KDE la voce è nascosta (ramo
  `windows/correzioni-2`), ma le applicazioni Flatpak e alcune app Kirigami
  possono avere una propria pagina con Konqi, compilata nelle librerie.
- **Icone e cursori Breeze**: le icone col logo KDE, comprese `plasma` e
  `plasmashell`, sono sostituite dal tema `tumas`. I cursori restano quelli
  di Breeze.
- **KWallet e telemetria**: le pagine delle Impostazioni sono nascoste (ramo
  `windows/correzioni-3`). Nella prova della ISO di `4abf5ee` all'accesso
  non compare nessuna finestra di KWallet: il portafogli si crea e si apre
  da solo con la password dell'utente. Le traduzioni italiane di
  `kwalletd6`, `kwallet6-query`, `kcm_users`, `krfb` e `krdpserver`
  contenevano ancora "Portafogli di KDE" o "KWallet": corretto con il quinto
  giro (vedi sopra). Resta da capire quale livello di telemetria di KDE è
  attivo di serie.
- **Cosa fare**: per le pagine compilate servirebbe modificare le librerie:
  meglio lasciarle.

### Avviso di bootc-image-builder sul buildstamp

- **Cosa succede**. L'avviso `dracut-install: ERROR: installing './buildstamp'`
  compare ancora nella fase dracut senza fermare la costruzione.
  `scripts/windows/costruisci-iso.sh` lo riconosce nel log con
  `scripts/avvisi-costruzione.py` e lo riporta nel `.iso.txt` come
  `Avvisi noti: ...`, distinto dagli errori di costruzione. Se l'analisi del
  log fallisce, scrive `Avvisi noti: non verificati (...)`.
- **Perché**. L'avviso nasce a monte, in bootc-image-builder, che non è stato
  cambiato. `scripts/windows/ritocca-iso.sh` scrive `.buildstamp` in
  `images/product.img` con la versione per l'interfaccia di Anaconda
  (`0.1_11` per la 0.1.11). Il trattino basso si usa solo in `.buildstamp`.
  Lo script estrae `images/product.img` dalla ISO nuova e lo controlla con
  `scripts/controlla-buildstamp.py`. Se `.buildstamp` manca o la versione è
  diversa, il ritocco si ferma.
- **Cosa fare**. Rivedere l'avviso con le prossime versioni di
  bootc-image-builder. Nella prova della ISO 0.1.11 del 09/12/2026, l'avviso
  buildstamp di dracut è comparso una volta ed è stato segnalato come
  avviso noto e innocuo. L'intestazione di Anaconda mostrava `0.1_11`.

### Prova senza VMware: QEMU nella distro

- **Cosa succede**: se VMware non si può accendere, la ISO si può provare
  con QEMU e OVMF nella distro `TumasOS-build`, che ha `/dev/kvm`. Le ISO
  0.1 e quelle dei tre giri di correzioni sono state provate così. Dal ramo
  `windows/strumenti-prova` gli script sono in `scripts/windows/qemu/` (con
  le verifiche da lanciare nell'ospite in `ospite/`) e la console VNC in
  `scripts/windows/vnc/`. Come funzionano:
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
- **Aggiornamento del 09/12/2026**. L'utente del PC di prova è stato
  aggiunto al gruppo `__vmware__`. L'appartenenza vale dal successivo
  accesso a Windows.
