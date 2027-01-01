# Guida al sistema installato

## Aggiornare e tornare indietro

- Per controllare se c'è un aggiornamento senza installarlo, usa
  `sudo bootc upgrade --check`.
- Per installare l'aggiornamento, usa `sudo bootc upgrade`. Quando il comando
  finisce, riavvia il computer.
- Per tornare all'immagine precedente, usa `tumas rollback` una volta sola
  e poi riavvia.
- Per vedere quale immagine stai usando, usa `bootc status`. La riga `Version`
  mostra la versione.

Le installazioni dalla ISO con il partizionamento automatico hanno `/boot` da
3 GiB per contenere i kernel dell'immagine in uso, di quella per il rollback e
di quella nuova durante un aggiornamento.

Provato il 07/12/2026 in QEMU.

`tumas update` aggiorna il sistema e `tumas rollback` torna alla versione
precedente. Entrambi passano da `tumasd`, chiedono la password di
amministratore tramite polkit e hanno effetto dal riavvio successivo.
`bootc` resta utilizzabile.

Senza pacchetti aggiunti, `tumas update` usa `bootc upgrade`, come
`sudo bootc upgrade`. Con librerie o pacchetti aggiunti usa
`rpm-ostree upgrade` e li conserva. In questo caso `sudo bootc upgrade` non
funziona: usa `tumas update`. Se i pacchetti di Fedora sono più avanti
dell'immagine, l'aggiornamento può fallire e il sistema resta com'è.

`tumas rollback` funziona anche quando la versione precedente ha librerie o
pacchetti aggiunti. In quel caso `sudo bootc rollback` non funziona.
`tumas rollback` scarta le modifiche in attesa del riavvio, per esempio un
tema di avvio appena scelto. Eseguilo una volta sola e riavvia. Ripeterlo
prima del riavvio può annullare il ritorno. Se hai scelto la versione
precedente dal menu di avvio e vuoi tenerla, esegui `sudo rpm-ostree rollback`
una volta sola.

## Cambiare il tema di avvio (schermata della passphrase del disco cifrato)

Per il desktop e lo sfondo del blocco schermo, il comando principale è
`tumas theme set PALETTE light|dark|auto` e si usa senza privilegi.
Scegli una palette tra `tumas-it`, `solarized`, `tumas-net`, `tumas-org` e
`tumas-contrasto` e una variante tra `light`, `dark` e `auto`. La palette
`tumas-contrasto` è riservata al desktop e al blocco schermo. Per avvio e
accesso sono disponibili le altre quattro palette. Per esempio, esegui
`tumas theme set solarized dark`. In modalità `auto`, Plasma passa alla
variante chiara all'alba e alla scura al tramonto. Lo sfondo del blocco schermo
segue i cambi fra giorno e notte. Durante questi cambi, uno sfondo del blocco
schermo scelto dall'utente resta invariato. Le varianti `light` e `dark`
spengono il cambio automatico. È disponibile anche il comando
`tumas-palette PALETTE light|dark|auto`.

Per coordinare lo sfondo della schermata di accesso e il tema di avvio,
usa `sudo tumas-palette boot PALETTE light|dark`. Per esempio, esegui
`sudo tumas-palette boot solarized dark` e riavvia. Le modifiche si vedono
dal riavvio successivo, anche nella schermata della passphrase del disco
cifrato.

I temi di avvio `tumas-it`, `tumas-it-chiaro`, `solarized`, `solarized-chiaro`,
`tumas-net`, `tumas-net-chiaro`, `tumas-org` e `tumas-org-scuro` sono già
nell'initramfs. Ogni palette disponibile per l'avvio ha un tema chiaro e uno
scuro. Il parametro del kernel
`plymouth.splash=ID` seleziona il tema senza rigenerare l'initramfs.
Senza il parametro si usa `tumas-it`.

Per ripristinare lo sfondo di accesso e il tema di avvio predefiniti,
esegui `sudo tumas-palette boot tumas-it dark` e riavvia.

L'immagine include `tumasd`, il servizio di sistema per gli aggiornamenti,
il ritorno alla versione precedente e il tema di avvio. Per cambiare il tema
di avvio, usa `tumas theme boot PALETTE light|dark`, che chiede la
password di amministratore. La modifica è attiva dal riavvio successivo.
Il comando `sudo tumas-palette boot PALETTE light|dark` resta disponibile.

## Avviso "fstab has been modified" sui sistemi installati prima della 0.1.11

Se compare questo avviso, esegui il comando una volta sola:

```sh
grep -qxE '[[:space:]]*# Updated by bootc-fstab-edit[.]service[[:space:]]*' /etc/fstab ||
  echo '# Updated by bootc-fstab-edit.service' | sudo tee -a /etc/fstab
```

Il comando aggiunge la riga `# Updated by bootc-fstab-edit.service` a
`/etc/fstab` solo se manca. Questa riga serve anche con bootc 1.17.4 o
successivo perché in Tumas OS la riga della radice è commentata.
Dopo il riavvio l'avviso sparisce.

## Verifica della firma degli aggiornamenti

Le immagini di Tumas OS sono firmate. Dalla 0.1.11 l'installatore imposta il
sistema in modo che `bootc upgrade` installi solo immagini firmate con la
chiave di Tumas OS e rifiuti le altre.

Per controllare, esegui `bootc status`: deve comparire
`signature: containerPolicy`.

Se il sistema è stato installato prima della 0.1.11, aggiornalo una volta con
`sudo bootc upgrade` e riavvia; poi attiva la verifica con:

```sh
sudo bootc switch --enforce-container-sigpolicy ghcr.io/tumasdevelopment/tumas-os:latest
```

Riavvia e controlla di nuovo con `bootc status`.

Non creare un file `/etc/containers/policy.json`: prevale sulla regola
dell'immagine e può fermare gli aggiornamenti.

Provato il 07/12/2026 e l'08/12/2026 in QEMU.

## Installare applicazioni

- `tumas install ID` installa un'applicazione Flatpak dal remoto di sistema
  Flathub. Per esempio, esegui `tumas install org.gnome.Calculator`.
- `tumas remove ID` disinstalla l'applicazione.
- `tumas list` elenca le applicazioni installate.
- `tumas search TESTO` cerca nel catalogo.

I comandi chiamano direttamente `flatpak`. Per installare e disinstallare
serve l'autenticazione di amministratore. Per un utente `wheel` in una
sessione locale e attiva, la password non serve.

## Librerie su richiesta

Le librerie non sono nell'immagine, salvo la parte di Java senza finestre che
serve a LibreOffice. Le altre si aggiungono su richiesta.

```bash
tumas libs [list]
tumas libs install compat java
tumas libs remove java
```

`tumas libs` e `tumas libs list` mostrano i gruppi disponibili e il loro
stato. Con `install` e `remove` puoi indicare uno o più nomi della tabella.
In `tumas libs install gtk2`, `gtk2` è il nome del gruppo. Il comando accetta
solo i gruppi elencati qui.

| Gruppo | A cosa serve | Su disco |
| --- | --- | --- |
| `compat` | AppImage e programmi Linux meno recenti | |
| `python` | Strumenti per installare programmi Python | |
| `java` | Java 25 | circa 2 MB |
| `dotnet` | .NET 10 per programmi Linux | circa 80 MB |
| `opencl` | Calcolo sulla scheda grafica con OpenCL | circa 270 MB |
| `gtk2` | Programmi GTK 2 | |
| `qt5` | Programmi Qt 5 | circa 180 MB |
| `windows` | Componenti aggiuntivi per programmi Windows | |

Il gruppo `compat` contiene anche il pacchetto `fuse`, che serve alle
AppImage del vecchio tipo. Se avevi già aggiunto `compat` prima di questa
modifica, lo vedrai «installato in parte». Esegui di nuovo
`tumas libs install compat` e riavvia.

La parte di Java senza finestre è già nel sistema perché serve a LibreOffice.
Il gruppo `java` aggiunge quella per i programmi con le finestre.

Per l'installazione serve una connessione a Internet. I pacchetti vengono dai
repository di Fedora. Installazione e rimozione richiedono l'autorizzazione di
un amministratore e diventano effettive dopo il riavvio. `tumas update`
conserva le librerie aggiunte.

## Codec

Tumas OS riproduce anche H.264. Il codec di Cisco si scarica al primo
collegamento a Internet. La [guida ai codec](CODEC.md) spiega come attivarlo,
disattivarlo e controllare il PC.

## Tumas Center

Tumas Center è l'applicazione grafica di Tumas OS. Si apre dal menu delle
applicazioni, alla voce «Tumas Center».

Ha quattro pagine.

- **Sistema** mostra immagine, versione, digest, aggiornamento disponibile e
  versione precedente.
- **Aspetto** permette di scegliere la palette, la variante chiara o scura
  e il tema di avvio.
- **Aggiornamenti** permette di aggiornare il sistema e tornare alla versione
  precedente.
- **Applicazioni** elenca le app Flatpak installate e permette di cercarle,
  installarle e rimuoverle.

Tumas Center usa il comando `tumas`. Le operazioni che lo richiedono passano
da `tumasd` e polkit chiede la password di amministratore quando serve.
Per i dettagli dei comandi, usa `tumas --help` e `tumas COMANDO --help`.

## Tumas Benvenuto

Tumas Benvenuto è la procedura guidata del primo accesso ed è installato come
`tumas-benvenuto`. La procedura parte da sola al primo accesso a Plasma dopo
Plasma Setup e mostra le pagine Aspetto, App consigliate e la pagina finale.

- **Aspetto** permette di scegliere la palette e la variante chiara, scura o
  automatica.
- **App consigliate** permette di installare le applicazioni Flatpak proposte.
- **Pagina finale** apre Tumas Center e chiude la procedura.

Quando premi «Inizia», la procedura salva il file
`~/.config/tumas/benvenuto-fatto` e si chiude. Se `XDG_CONFIG_HOME` è impostata,
usa `$XDG_CONFIG_HOME/tumas/benvenuto-fatto`. A ogni accesso a Plasma l'app
si avvia automaticamente ed esce subito se trova il file.
Nella sessione di Plasma Setup resta inattiva. Tumas Benvenuto si riapre dalla
voce di menu «Benvenuto in Tumas OS» del menu delle applicazioni.

Tumas Benvenuto gira senza privilegi e usa il comando `tumas`. Per Flatpak,
polkit chiede la password di amministratore quando serve.
Per i dettagli dei comandi, usa `tumas --help` e `tumas COMANDO --help`.

## Programmi Windows

L'immagine include Wine 11 di Fedora. Per avviare un programma da terminale,
usa `wine /percorso/programma.exe`. Nel gestore dei file, il doppio clic su
un file `.exe` o `.msi` apre «Esegui programma Windows» tramite
`tumas compat run`.

Per i documenti sono disponibili i font Carlito e Caladea.
Bottles, Steam e Heroic si installano solo da Flatpak con `tumas install`
e non sono preinstallati. Usa `tumas search` per trovare l'ID dell'app.

Per i componenti di Windows che mancano, usa `tumas compat add`. Da solo
elenca i componenti disponibili. `tumas compat add vcredist dotnet` installa
Visual C++ v14 Redistributable e .NET Desktop Runtime 10, nelle versioni x64
e x86. I componenti si scaricano da Microsoft, dopo aver mostrato le licenze
e chiesto conferma; `--accept-license` salta la domanda. Si lancia senza
privilegi e vale per il prefisso di Wine di chi lo lancia. Chiudi e riapri i
programmi Windows già aperti: non serve riavviare il PC. Tumas OS non
distribuisce questi componenti. Per altri componenti, come DirectX 9 o i
font, usa `winetricks`, che è nel gruppo `windows` di `tumas libs` e scarica
anche da siti di terze parti. `dotnet` di `tumas libs` serve ai programmi
Linux; `dotnet` di `tumas compat add` serve ai programmi Windows.

La compatibilità non è garantita per anti-cheat a livello di kernel,
Adobe Creative Cloud, Office recente, driver per Windows e alcuni sistemi
anticopia.

L'immagine include DXVK, `steam-devices` e `gamemode`. Per NTSYNC, il
modulo `ntsync` viene caricato all'avvio e `/dev/ntsync` ha i permessi `0666`.
Installa Steam e Heroic da Flatpak con `tumas install com.valvesoftware.Steam`
e `tumas install com.heroicgameslauncher.hgl`.

Per i programmi Windows a 64 bit l'immagine include DXVK per DirectX 9, 10
e 11 e VKD3D-Proton 3.2 per DirectX 12. Entrambi traducono DirectX in Vulkan.
A ogni avvio `tumas-direct3d.service` controlla la scheda grafica. Se supporta
Vulkan 1.3 con le estensioni richieste, il Wine di sistema usa DXVK e
VKD3D-Proton. Negli altri casi, comprese le macchine virtuali senza scheda
grafica vera, usa le DLL DirectX di Wine. I programmi a 32 bit usano sempre
le DLL DirectX di Wine perché Fedora non fornisce DXVK a 32 bit. Anche
DirectX 8 usa le DLL di Wine. `tumas compat status` indica se `DXVK` e
`VKD3D-Proton` sono attivi. Bottles, Steam e Heroic sono Flatpak e usano le
proprie copie, indipendenti da questa scelta. Se un programma dà problemi
grafici, puoi forzare la scelta scrivendo la sola parola `wine` o `dxvk` in
`/etc/tumas/direct3d`. La cartella `/etc/tumas` va creata. La scelta si
applica al riavvio del PC o subito con `sudo systemctl restart tumas-direct3d.service`.
Per tornare alla scelta automatica, cancella il file.

```bash
  # Forza le DLL DirectX di Wine e applica subito la scelta
sudo mkdir -p /etc/tumas
echo wine | sudo tee /etc/tumas/direct3d
sudo systemctl restart tumas-direct3d.service

  # Ripristina subito la scelta automatica
sudo rm /etc/tumas/direct3d
sudo systemctl restart tumas-direct3d.service
```

Usa `tumas compat list` per consultare la lista curata in
`/usr/share/tumas/compat/programmi.toml` con il collegamento a ProtonDB.
Sul sistema installato puoi fare queste verifiche.

- Esegui `ls -l /dev/ntsync` e controlla che mostri `crw-rw-rw-`.
- Esegui `lsmod` e verifica che compaia il modulo `ntsync`.
- Esegui `tumas compat status` per vedere lo stato di NTSYNC, DXVK e gamemode.
- Collega un controller e verifica che Steam lo riconosca.
- Esegui `gamemoded -s` per controllare lo stato di GameMode.

## Windows in macchina virtuale (WinBoat)

WinBoat (licenza MIT, ancora in sviluppo) avvia un sistema Windows completo
in una macchina virtuale gestita da Podman e mostra i programmi di Windows in
finestre separate. WinBoat usa la virtualizzazione al posto di Wine.
Windows, l'immagine ISO e la licenza non sono inclusi. Procurati un'immagine
ISO di Windows e una licenza propria.

- Attiva la virtualizzazione nel BIOS o nell'UEFI. Se Tumas OS è a sua volta
  in una macchina virtuale, attiva anche la virtualizzazione annidata.
  Verifica che `/dev/kvm` sia accessibile.
- Riserva alla macchina virtuale almeno 4 GB di RAM e 2 thread della CPU.
  Sul PC sono consigliati 16 GB di RAM. Servono almeno 32 GB di spazio libero.

Al primo avvio, apri WinBoat dal menu delle applicazioni e scegli Podman tra
le opzioni Podman e Docker. Il socket di Podman è già attivo nell'immagine.
Scegli l'ISO di Windows, assegna almeno 4 GB di RAM, 2 thread e 32 GB di disco,
quindi segui l'installazione. Al termine Windows si avvia e i programmi di
Windows sono elencati nella pagina Apps di WinBoat e si aprono in finestre separate.

Per controllare se il PC è pronto per WinBoat e sapere cosa manca, esegui il
comando seguente.

```bash
tumas compat vm
```

Con Podman il passaggio USB non è disponibile e le porte di rete sono casuali.

WinBoat fa parte dell'immagine e si aggiorna con essa tramite `tumas update`
o `bootc upgrade`. Una nuova versione di WinBoat arriva con una nuova
immagine di Tumas OS, perché la versione e l'impronta SHA256 del pacchetto
sono fissate durante la costruzione.

## Dual boot con Windows

Per preparare il PC e installare Tumas OS, segui la guida [Installare accanto a Windows](INSTALLARE-ACCANTO-A-WINDOWS.md).

Prima di installare Tumas OS, salva la chiave di ripristino BitLocker.
Windows può chiederla dopo modifiche all'avvio. Lascia Secure Boot attivo.
Apri un terminale di Windows come amministratore ed esegui `powercfg /h off`
per disattivare l'Avvio rapido. Con l'Avvio rapido attivo, le partizioni NTFS
si aprono solo in lettura.

- **Avvio di Windows.** La voce «Windows» nel menu di avvio è disponibile
  solo nelle installazioni nuove dalla 0.4.3, quando viene rilevato l'avvio
  EFI di Windows. Riavvia, scegli la voce e verifica che Windows si avvii
  con Secure Boot attivo. Nelle installazioni precedenti usa il menu di
  avvio del firmware.
- **Partizioni NTFS.** Con l'Avvio rapido disattivato, apri la partizione
  in Dolphin in lettura e scrittura. Verifica di poter creare un file di prova.
- **Partizioni BitLocker.** Apri la partizione in Dolphin e verifica che si
  sblocchi con la password. Smontala e ripeti la prova con la chiave di
  ripristino. Lo sblocco tramite TPM non è disponibile in Dolphin.
- **Orologio hardware.** All'avvio, se Tumas OS rileva Windows su un disco
  interno, imposta l'orologio in ora locale. Lo fa una volta sola e, finché
  non trova Windows, ricontrolla a ogni avvio. Esegui `timedatectl` e cerca la
  riga `RTC in local TZ: yes`. Per tornare a UTC, esegui
  `sudo timedatectl set-local-rtc 0`. La scelta resta valida ai prossimi avvii.
  Se Tumas OS era già installato con la 0.5.7 o una versione precedente e
  Windows è arrivato dopo, esegui una volta `sudo timedatectl set-local-rtc 1`.
  Senza rete, al primo avvio l'ora può essere sbagliata di una o due ore.
  Si corregge da sola appena il PC si collega.

## Copiare i file da Windows (Tumas Migra)

Con il dual boot puoi copiare i file personali dal profilo utente di Windows a
Tumas OS. Il comando `tumas migrate` non sovrascrive mai un file che esiste già:
puoi ripeterlo senza rischi.

Prima apri la partizione di Windows in Dolphin, oppure montala in sola lettura
da terminale con `udisksctl mount -b PERCORSO -o ro`, sostituendo `PERCORSO`
con il dispositivo. Se la partizione è BitLocker, sbloccala in Dolphin con la
password o la chiave di ripristino: finché è bloccata, `tumas migrate` non può
leggerla. Per copiare basta la lettura: non serve montare in scrittura.

`tumas migrate find` elenca le partizioni NTFS montate, i profili utente di
Windows e le cartelle con il numero di file e la dimensione. Per una partizione
non montata stampa il comando `udisksctl mount -b ... -o ro` da usare; per una
partizione BitLocker chiede di sbloccarla in Dolphin. Con `--json` stampa lo
stesso elenco in formato JSON.

Per vedere cosa verrebbe copiato, senza scrivere nulla:

```bash
tumas migrate copy --from /percorso/del/profilo --dry-run
```

Poi esegui la copia vera e propria, togliendo `--dry-run`:

```bash
tumas migrate copy --from /percorso/del/profilo
```

`--from` è la cartella del profilo stampata da `tumas migrate find`. Di serie il
comando copia tutte e sei le cartelle, se esistono nel profilo; con
`--folders` scegli quelle che vuoi, per esempio
`--folders documents,pictures`. I valori ammessi sono `desktop`,
`documents`, `pictures`, `music`, `videos` e `downloads`.

I file finiscono nelle cartelle utente di Tumas OS (Scrivania, Documenti,
Immagini, Musica, Video e Scaricati), anche nelle sottocartelle, e conservano
la data di modifica. Il comando non sovrascrive mai un file esistente: quelli
già presenti restano com'erano e sono contati in «Già presenti». I
collegamenti simbolici, i file speciali e i file di servizio di Windows
(`desktop.ini` e `thumbs.db`) sono saltati e contati in «Saltati». Prima di
scrivere controlla lo spazio libero e si ferma se non basta. Alla fine mostra
il riepilogo di file copiati, già presenti, saltati ed errori; se ci sono
errori di lettura esce con codice 1.

Cosa non viene copiato: le impostazioni di Windows e i programmi installati,
che non sono file personali. Se Windows ha spostato Documenti o Immagini in
OneDrive, `tumas migrate find` le elenca come OneDrive/Documenti e
OneDrive/Immagini, ma `tumas migrate copy` legge solo le sei cartelle normali
del profilo: i file che restano solo nel cloud non vengono copiati. Scaricali
prima da Windows oppure copiali a mano.

Se i file risultano in sola lettura o la partizione non si apre, disattiva
l'Avvio rapido di Windows: apri un terminale come amministratore, esegui
`powercfg /h off` e arresta Windows. Con l'Avvio rapido attivo le partizioni
NTFS si aprono solo in sola lettura.

## Reti Windows

Samba (`smb`, `nmb`) e krdp sono spenti di serie.
Il firewall usa la zona `FedoraWorkstation` di Fedora: la porta 445 è chiusa,
le porte da 1025 a 65535 sono aperte. La porta 3389 del Desktop remoto è tra
queste e risponde solo quando accendi il server RDP.

### Cartelle e stampanti di altri PC

In Dolphin apri la voce Rete oppure digita `smb://nome-pc` nella barra degli
indirizzi. Per aggiungere una stampante condivisa, apri Impostazioni di
sistema e scegli Stampanti. Il client Samba e il supporto per la stampa sono
già installati. Non serve attivare servizi né modificare il firewall.

### Condividere le proprie cartelle

La condivisione è spenta di serie. Le unità `smb` e `nmb` non sono abilitate
e la porta 445 è chiusa. Per attivare la condivisione esegui questi comandi,
sostituendo `NOMEUTENTE` con il tuo nome utente.

```bash
sudo systemctl enable --now smb
sudo firewall-cmd --permanent --add-service=samba
sudo firewall-cmd --reload
grep -q '^usershares:' /etc/group || getent group usershares | sudo tee -a /etc/group
sudo usermod -aG usershares NOMEUTENTE
```

La riga con `getent` copia in `/etc/group` il gruppo `usershares` fornito
dall'immagine prima di aggiungervi l'utente. Nella prova in macchina
virtuale i comandi hanno funzionato due volte di seguito.

Esci e rientra nella sessione. In Dolphin fai clic con il tasto destro sulla
cartella, apri Proprietà e scegli Condivisione. La prima volta Dolphin ti
chiede di impostare una password per Samba. Usala insieme al tuo nome
utente per accedere dagli altri PC. Se Dolphin mostra l'avviso «Questa
cartella necessita di permessi aggiuntivi», puoi accedere con il tuo utente
senza premere «Correggi i permessi».

SELinux nega a Samba l'accesso finché non imposti l'etichetta della cartella
condivisa. Esegui questo comando per ogni cartella condivisa, sostituendo
`CARTELLA` con il suo percorso relativo alla tua cartella personale.

```bash
chcon -R -t samba_share_t ~/CARTELLA
```

Le altre cartelle personali restano protette. I file copiati o creati nella
cartella condivisa prendono l'etichetta giusta. Se sposti file da un'altra
cartella, ripeti `chcon` per renderli accessibili.

Da un PC Windows la cartella condivisa può non comparire aprendo `\\nome-pc`.
Per aprirla scrivi il percorso completo `\\nome-pc\cartella`. Dipende dalle
regole SELinux di Fedora per Samba. Tumas OS non le allenta.

Per disattivare la condivisione e richiudere la porta esegui questi comandi.

```bash
sudo systemctl disable --now smb
sudo firewall-cmd --permanent --remove-service=samba
sudo firewall-cmd --reload
```

Per ripristinare l'etichetta normale di una cartella che non condividi più,
sostituisci `CARTELLA` come sopra ed esegui questo comando.

```bash
restorecon -R -F ~/CARTELLA
```

### Collegarsi a un PC Windows

In Remmina scegli il protocollo RDP e inserisci il nome o l'indirizzo del PC
Windows. Sul PC Windows deve essere attivo il Desktop remoto, disponibile
nelle edizioni Pro. Puoi salvare le password nel portafoglio tramite Secret
Service (`remmina-plugins-secret`).

### Farsi controllare da remoto

Apri Impostazioni di sistema e scegli Desktop remoto (krdp). Con «Aggiungi
nuovo…» crea un utente e una password dedicati, poi accendi «Abilita il
server RDP».

Da quel momento gli altri PC della rete possono raggiungere la porta 3389
senza comandi per il firewall. Accendi il server solo su reti fidate.

Per chiudere l'accesso spegni «Abilita il server RDP» nella stessa schermata
e lascia spento «Automaticamente all'accesso».

### Active Directory

I pacchetti `realmd`, `adcli`, `sssd-ad` e `oddjob-mkhomedir` sono già
nell'immagine. Sostituisci `DOMINIO` con il nome del dominio, cercalo con
`realm discover DOMINIO` e unisciti con
`sudo realm join -U amministratore DOMINIO`. Accedi con `utente@dominio`.
Per uscire dal dominio esegui `sudo realm leave`.

Dopo l'ingresso in un dominio, i nomi `.local` degli altri PC possono
smettere di funzionare anche se poi esci dal dominio. Succede perché
`realmd` cambia la configurazione dei nomi di Fedora.

L'operazione è manuale. La versione guidata è prevista nella PRO.

## Stampanti

Apri Impostazioni di sistema, scegli Stampanti e fai clic su «Aggiungi…»:
compare l'elenco delle stampanti trovate. Se la tua non c'è, puoi scrivere
l'indirizzo, per esempio `ipp://INDIRIZZO/ipp/print`.

Le stampanti recenti di rete o USB con IPP (IPP Everywhere, AirPrint) di solito
non hanno bisogno di un driver. Per molti modelli HP e per i modelli più vecchi
sono inclusi HPLIP e Gutenprint.

Il primo utente, che è amministratore, aggiunge e toglie una stampante senza
password.

Per le stampanti condivise da un PC Windows vedi la sezione «Reti Windows»,
sottosezione «Cartelle e stampanti di altri PC».

Non è stato provato con una stampante vera.

## Documenti e ufficio

Tumas OS include LibreOffice, già installato in italiano con l'integrazione
per KDE. LibreOffice si aggiorna con il sistema.

- **Writer** per i documenti di testo.
- **Calc** per i fogli di calcolo.
- **Impress** per le presentazioni.
- **Draw** per i disegni e la modifica dei PDF.
- **Math** per le formule matematiche.
- **Base** per le basi di dati.

I documenti di Word, Excel e PowerPoint si aprono rispettivamente con Writer,
Calc e Impress. I PDF si aprono con Okular. Per modificarli, fai clic con il
tasto destro sul file, scegli «Apri con» e seleziona Draw.

## Immagini, video e PDF

Tumas OS include Gwenview per le immagini, Haruna per i video, VLC per la
musica e come seconda app per i video («Apri con»), e Okular per i PDF, con
note ed evidenziazioni. Le quattro app sono già installate e si aggiornano
con il sistema.

Per cambiare l'app predefinita fai clic con il tasto destro sul file e scegli
«Proprietà», oppure apri la pagina «Applicazioni predefinite» nelle
Impostazioni di sistema. Per i formati video vedi la [guida ai codec](CODEC.md).

## Scanner

Tumas OS include Skanpage, l'applicazione per acquisire documenti e immagini.
Si apre dal menu delle applicazioni.

Gli scanner di rete moderni, che usano eSCL o WSD, e gli scanner USB con
IPP over USB di solito non hanno bisogno di un driver. Gli scanner più
vecchi possono richiedere un driver e potrebbero non funzionare.

**Riferito dall'utente** il 01/01/2027: lo scanner funziona. Modello, PC e
tipo di collegamento non sono noti.

## Controllo ortografico

I dizionari italiani per il controllo ortografico, la sillabazione e i
sinonimi sono già nel sistema. Non serve installare nulla.

I programmi che usano i dizionari di sistema, cioè hunspell per il controllo
ortografico, hyphen per la sillabazione e mythes per i sinonimi, trovano
l'italiano già disponibile.

## Firmware del PC

Tumas OS include fwupd, che usa il catalogo LVFS. Discover mostra gli
aggiornamenti del firmware insieme agli altri.

Dal terminale puoi usare questi comandi:

- `fwupdmgr get-devices` mostra i componenti riconosciuti;
- `fwupdmgr refresh` scarica il catalogo;
- `fwupdmgr get-updates` mostra gli aggiornamenti disponibili;
- `fwupdmgr update` li installa.

Non tutti i produttori pubblicano su LVFS. Se non compare nulla, segui le
istruzioni del produttore del PC.

Prima di aggiornare salva i dati importanti, collega l'alimentatore e non
spegnere il PC durante l'operazione. Se sul PC c'è anche Windows con BitLocker,
tieni a portata di mano la chiave di ripristino: un cambio di firmware può
farla chiedere.

`tumas update` aggiorna il sistema, non il firmware. `tumas rollback` non
riporta indietro il firmware.

I comandi di lettura sono stati provati in una macchina virtuale; nessun
aggiornamento di firmware è stato provato su un PC reale.

## Accessibilità

In Impostazioni di sistema, la pagina Accessibilità raccoglie lo zoom e la
lente d'ingrandimento (Meta+Ctrl e rotella), i tasti modificatori, i filtri
tastiera, la navigazione con mouse, il clic temporizzato, il lettore dello
schermo, la correzione del daltonismo e l'inversione dei colori.

Il lettore dello schermo è Orca, con la voce italiana di espeak-ng. Si accende
da «Abilita il lettore dello schermo» o con Meta+Alt+S.

Scegli **Tumas Alto Contrasto Chiaro** o **Tumas Alto Contrasto Scuro** in
Impostazioni di sistema → Aspetto → Tema globale. Per cambiare solo lo schema,
usa Impostazioni di sistema → Aspetto → Colori. Le due varianti sono disponibili
solo per il desktop. Per l'avvio si usano i temi delle palette di sistema.

La schermata di accesso ha la tastiera su schermo: si attiva con «Mostra
tastiera su schermo».

Orca si avvia e si ferma in una macchina virtuale, ma la qualità della voce non
è stata ascoltata e non c'è stata una prova con persone che usano un lettore
dello schermo ogni giorno.
