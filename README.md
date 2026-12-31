# tumas-image

La ricetta di **Tumas OS**: un'immagine [bootc](https://github.com/bootc-dev/bootc)
basata su Fedora Kinoite 45 (KDE Plasma), costruita a partire dal modello
[ublue-os/image-template](https://github.com/ublue-os/image-template).

Per chi ha già installato Tumas OS: [Guida al sistema installato](docs/GUIDA-SISTEMA-INSTALLATO.md).

## Versione

La versione di Tumas OS e il nome della ISO seguono `tumas-docs/PIANO.md`,
sezione 9 «Roadmap», che descrive le fasi da 0 a 8.

- `0.N` indica la fase N del piano. Per esempio, `0.1` indica la Fase 1
  (Prototipo) e `0.2` indica la Fase 2 (Identità visiva). `1.0` indica la
  Fase 7 (rilascio).
- `0.N.M` indica il giro M di lavoro nella fase N. Ogni giro di correzioni
  ha la sua ISO. Per esempio, `0.1.11` indica la Fase 1, giro 11.

Aumenta il numero di versione a ogni nuovo giro, nello stesso giro dei task.

## Cosa cambia rispetto a Fedora Kinoite

- **Identità**: "Tumas OS 0.5.7 Alpha" in `os-release`, nel menu di avvio e in
  "Informazioni sul sistema". `ID` e `VERSION_ID` restano `fedora` e `45` perché
  li usano dnf, bootc-image-builder e altri strumenti.
- **Marchi**: `generic-logos` al posto di `fedora-logos`.
- **Grafica** (da `tumas-artwork`):
  - schemi colore delle 3 palette, chiari e scuri;
  - sfondi 4K;
  - icona `tumas-os`;
  - loghi in `/usr/share/tumas/logos`.
- **Aspetto predefinito**:
  - look-and-feel "Tumas IT" (`org.tumas.tumasit.desktop`);
  - schema colori `TumasITScuro` e sfondo `TumasIT`;
  - logo Tumas IT sul menu Start;
  - temi chiari e scuri per ogni palette (Tumas IT, Solarized, Tumas Development
    e Tumas Foundation). Il comando principale è `tumas theme set` e
    `tumas-palette` resta disponibile;
  - avvio, accesso e blocco schermo seguono la palette. Per cambiare il tema
    di avvio usa `tumas theme boot`, che chiede la password di amministratore.
    `sudo tumas-palette boot` resta disponibile per cambiare il tema di avvio
    e lo sfondo dell'accesso;
  - **Tumas Alto Contrasto Chiaro** e **Tumas Alto Contrasto Scuro** si scelgono in
    Impostazioni di sistema → Aspetto → Tema globale. Per applicare solo lo schema
    `TumasAltoContrastoChiaro` o `TumasAltoContrastoScuro`, usa Impostazioni di
    sistema → Aspetto → Colori. Si può anche usare
    `tumas theme set tumas-contrasto light|dark|auto`. Le due varianti valgono
    solo per il desktop, non per avvio e accesso;
  - **Layout Tumas** (per i nuovi utenti): barra in basso, fluttuante e centrata, con sole icone.
- **Font**: Public Sans per l'interfaccia, JetBrains Mono per il terminale.
- **Aggiornamenti firmati**: `bootc` accetta l'immagine
  `ghcr.io/tumasdevelopment/tumas-os` solo con una firma cosign valida della
  chiave `cosign.pub`, installata in `/usr/share/pki/containers/tumas-os.pub`.
  - La regola sta in `/usr/share/containers/policy.json` (la scrive
    `build_files/tumas-firma-immagine.py`). La regola generale diventa
    `reject`, perché bootc rifiuta la verifica se è `insecureAcceptAnything`;
    ogni trasporto noto conserva come regola propria la vecchia regola
    generale, quindi podman e skopeo scaricano le altre immagini come prima.
  - Un `/etc/containers/policy.json` prevale su quello in `/usr/share`: chi
    vuole regole diverse parte da una copia di
    `/usr/share/containers/policy.json`, altrimenti gli aggiornamenti si
    fermano.
  - `/etc/containers/registries.d/tumas-os.yaml` dice dove sono le firme nel
    registro.
  - L'installatore imposta l'origine con `--enforce-container-sigpolicy`. I
    sistemi installati prima di questa modifica passano alla verifica, dopo
    il primo aggiornamento che porta la policy, con:
    `sudo bootc switch --enforce-container-sigpolicy ghcr.io/tumasdevelopment/tumas-os:latest`.
    `bootc status` mostra allora `signature: containerPolicy`.
  - La CI carica prima solo il tag `latest-<commit>`, lo firma, verifica la
    firma con `cosign.pub` e solo dopo sposta gli altri tag (`latest`
    compreso), controllando che abbiano tutti il digest firmato.
  - Nessuna protezione contro il ritorno a immagini vecchie: una firma resta
    valida per sempre, quindi chi controlla il registro può riproporre
    un'immagine firmata più vecchia. È una scelta accettata per ora (vedi
    `tumas-docs/in-sospeso`).
- **Strumenti Tumas**: l'immagine include il comando `tumas` (`/usr/bin/tumas`)
  e il servizio `tumasd` (`/usr/libexec/tumasd`) da `tumas-strumenti`.
  Per le informazioni sul sistema usa `tumas version` e `tumas status`. Per i
  temi usa `tumas theme list`, `tumas theme set` e `tumas theme boot`.
  Per gli aggiornamenti usa `tumas update` e `tumas rollback`. Per le app
  Flatpak usa `tumas install`, `tumas remove`, `tumas list` e `tumas search`.
  Per le librerie aggiuntive usa `tumas libs`.
  L'applicazione grafica Tumas Center è installata come `tumas-center` e si
  apre dal menu delle applicazioni. Ha le pagine Sistema, Questo PC,
  Aspetto, Aggiornamenti, Applicazioni, Programmi Windows, Librerie e codec
  e Migra da Windows. Usa il comando `tumas` e, quando serve,
  polkit chiede la password di amministratore.
  Tumas Benvenuto è installato come `tumas-benvenuto`. Parte da solo al primo
  accesso a Plasma dopo Plasma Setup. Nella sessione di Plasma Setup resta
  inattivo. Ha le pagine Aspetto, App consigliate e la pagina finale.
  Quando premi «Inizia», salva `~/.config/tumas/benvenuto-fatto`.
  Tumas Benvenuto si riapre dalla voce di menu «Benvenuto in Tumas OS» del menu
  delle applicazioni.
  Per i dettagli, vedi il README del repository `tumas-strumenti`.
- **Tumas Compat**: l'immagine include Wine 11 di Fedora con `wine-core`,
  `wine-common`, `wine-mono` e Gecko, senza `wine-desktop`. Il doppio clic
  sui file `.exe` e `.msi` usa `tumas compat run`.
  I font Carlito e Caladea sono disponibili per i documenti.
  Bottles, Steam e Heroic si installano solo da Flatpak con `tumas install`
  e non sono preinstallati. La compatibilità non è garantita per anti-cheat
  a livello di kernel, Adobe Creative Cloud, Office recente, driver per
  Windows e alcuni sistemi anticopia.
  L'immagine include DXVK, `steam-devices` e `gamemode`. Per NTSYNC, il
  modulo `ntsync` viene caricato all'avvio e `/dev/ntsync` ha i permessi `0666`.
  Gli ID Flatpak da usare con `tumas install` sono `com.valvesoftware.Steam`
  per Steam e `com.heroicgameslauncher.hgl` per Heroic.
  `tumas compat status` mostra lo stato di NTSYNC, DXVK e gamemode.
  Per i programmi a 64 bit, DXVK traduce DirectX 9, 10 e 11 in Vulkan e
  VKD3D-Proton 3.2 fa lo stesso per DirectX 12.
  A ogni avvio `tumas-direct3d.service` li attiva nel Wine di sistema se la
  scheda grafica supporta Vulkan 1.3 con le estensioni richieste, mentre i
  programmi a 32 bit usano sempre le DLL di Wine.
  Puoi forzare la scelta con `/etc/tumas/direct3d`.
  `tumas compat list` mostra la lista curata in
  `/usr/share/tumas/compat/programmi.toml` con il collegamento a ProtonDB.
  `tumas compat add` installa i componenti di Windows che mancano, come
  Visual C++ v14 Redistributable e .NET Desktop Runtime 10: si scaricano da
  Microsoft e non sono nell'immagine.
- **Reti Windows**: il client Samba e il supporto per la stampa condivisa
  permettono di aprire le cartelle dei PC Windows da Dolphin e di usare le
  loro stampanti condivise. Remmina si collega ai PC Windows con RDP.
  L'immagine include `realmd`, `adcli`, `sssd-ad` e `oddjob-mkhomedir` per
  Active Directory. Samba (`smb`, `nmb`) e krdp sono spenti di serie.
  Il firewall usa la zona `FedoraWorkstation` di Fedora: la porta 445 è
  chiusa, le porte da 1025 a 65535 sono aperte. La porta 3389 del Desktop
  remoto è tra queste e risponde solo quando accendi il server RDP.
  La [guida al sistema installato](docs/GUIDA-SISTEMA-INSTALLATO.md#reti-windows)
  spiega come attivare e disattivare i servizi e come richiudere le porte.
- **Tumas Migra**: il comando `tumas migrate find` elenca i profili utente di
  Windows e le cartelle personali; `tumas migrate copy --from CARTELLA --dry-run`
  mostra cosa verrebbe copiato e `tumas migrate copy --from CARTELLA` copia
  Scrivania, Documenti, Immagini, Musica, Video e Scaricati nelle cartelle di
  Tumas OS. Non sovrascrive mai un file esistente e salta i collegamenti e i
  file di servizio di Windows. La
  [guida al sistema installato](docs/GUIDA-SISTEMA-INSTALLATO.md#copiare-i-file-da-windows-tumas-migra)
  spiega come aprire la partizione di Windows e come scegliere le cartelle.
- **Windows in macchina virtuale**: WinBoat (licenza MIT) avvia un sistema
  Windows completo in una macchina virtuale gestita da Podman e mostra i
  programmi in finestre separate. Windows e la licenza non sono inclusi.
  Servono almeno 4 GB di RAM per la macchina virtuale, 2 thread della CPU e
  32 GB di spazio libero. Con Podman il passaggio USB non è disponibile e le
  porte di rete sono casuali. `tumas compat vm` controlla se il PC è pronto
  per WinBoat e indica cosa manca.
  Vedi la [guida al sistema installato](docs/GUIDA-SISTEMA-INSTALLATO.md#windows-in-macchina-virtuale-winboat).

### Cambiare la chiave di firma

La chiave pubblica sta nell'immagine: se cambia di colpo, i sistemi
installati rifiutano tutti gli aggiornamenti firmati con la chiave nuova.
Il cambio va fatto in tre passi, con almeno un rilascio in mezzo:

1. Un'immagine, firmata ancora con la chiave vecchia, accetta tutte e due le
   chiavi: la regola usa `keyPaths` con i due file al posto di `keyPath`.
2. Quando i sistemi hanno quell'immagine, il segreto `SIGNING_SECRET` passa
   alla chiave nuova e `cosign.pub` diventa la chiave nuova.
3. Un rilascio dopo, la regola torna a `keyPath` con la sola chiave nuova.

Se la chiave privata è compromessa i passi restano gli stessi, ma la chiave
vecchia resta accettata fino al passo 3: va fatto il prima possibile.

I sistemi fermi a un'immagine che conosce solo la chiave vecchia si
aggiornano a mano, una volta:

1. si copia `/usr/share/containers/policy.json` in
   `/etc/containers/policy.json` e, nella regola di
   `ghcr.io/tumasdevelopment/tumas-os`, si mette la chiave nuova (salvata in
   `/etc/pki/containers/`) in `keyPath`, o insieme alla vecchia in `keyPaths`;
2. `sudo bootc upgrade`;
3. si cancellano `/etc/containers/policy.json` e la chiave copiata, poi si
   riavvia: da lì vale di nuovo la regola dell'immagine.

Provato l'08/12/2026 in QEMU, su un sistema installato dalla ISO 0.1.10, con
chiavi usa e getta e un registro locale: `keyPaths` con due chiavi accetta
le immagini firmate con l'una o con l'altra e rifiuta una terza chiave; la
regola con la sola chiave nuova rifiuta la vecchia; il passaggio a mano con
`/etc/containers/policy.json` funziona e, tolto il file, torna a valere la
regola dell'immagine.

## Dual boot con Windows

Per preparare il PC e installare Tumas OS, segui la guida [Installare accanto a Windows](docs/INSTALLARE-ACCANTO-A-WINDOWS.md).
Per provare Tumas OS in una macchina virtuale, senza modificare il PC, segui la guida [Provare Tumas OS in una macchina virtuale o emulata](docs/MACCHINA-VIRTUALE.md).
Per provare Tumas OS prima di installarlo e conoscere i problemi già noti, segui la [Guida per i tester](docs/GUIDA-TESTER.md) e leggi i [Problemi noti](docs/PROBLEMI-NOTI.md). Per segnalare un problema, compila il [modulo di segnalazione](docs/MODULO-SEGNALAZIONE.md). Le segnalazioni si fanno su Tumas Link.

Prima di installare Tumas OS, salva la chiave di ripristino BitLocker.
Windows può chiederla dopo modifiche all'avvio. Lascia Secure Boot attivo.
Da un terminale di Windows aperto come amministratore, esegui `powercfg /h off`
per disattivare l'Avvio rapido. Con l'Avvio rapido attivo, le partizioni NTFS
si aprono solo in lettura.

La voce «Windows» nel menu di avvio è disponibile solo nelle installazioni
nuove dalla 0.4.3, quando viene rilevato l'avvio EFI di Windows. Nelle
installazioni precedenti, usa il menu di avvio del firmware.

In Dolphin puoi aprire le partizioni NTFS in lettura e scrittura con l'Avvio
rapido disattivato. Per sbloccare una partizione BitLocker, usa la password o
la chiave di ripristino. Lo sblocco tramite TPM non è disponibile in Dolphin.

All'avvio, se Tumas OS rileva Windows su un disco interno, imposta l'orologio
hardware in ora locale. Lo fa una volta sola. Finché non trova Windows,
ricontrolla a ogni avvio. Esegui `timedatectl` e cerca la riga `RTC in local TZ: yes`.
Per tornare a UTC, esegui `sudo timedatectl set-local-rtc 0`. La scelta resta.

## File principali

| File | Contenuto |
|---|---|
| `Containerfile` | Cinque fasi (grafica generata dalle palette, strumenti, Tumas Center, contesto, sistema) |
| `build_files/build.sh` | Tutte le modifiche al sistema |
| `system_files/` | File copiati così come sono nel sistema (per esempio `/etc/xdg/kcm-about-distrorc`) |
| `tests/` | Test degli script di `system_files/` e di `build_files/` (compreso `build.sh`) con la libreria standard di Python 3.11 o successivo (non entrano nell'immagine). Dalla radice del repository, eseguire `python3 -B -m unittest discover -s tests`. |
| `tests/mutazioni/` | Prove a mutazioni. Dalla radice del repository, eseguire `python3 -I -B tests/mutazioni/mutazioni-avatar.py .` e `python3 -I -B tests/mutazioni/mutazioni-lingua-setup.py .`. |
| `image-template.env` | Nome dell'immagine e parametri della costruzione |
| `disk_config/` | Configurazione di dischi e ISO per bootc-image-builder |
| `scripts/prepara-grafica.sh` | Copia `../tumas-artwork` in `./artwork` (solo i file salvati nel repository) |
| `scripts/costruisci-vm.sh` | Costruzione ARM sul Mac e disco qcow2 da 25 GiB per UTM |
| `scripts/crea-vm-utm.applescript` | Crea in UTM la macchina virtuale con quel disco |
| `scripts/pacchetto-tester.py` | Raccoglie guide in HTML, `LEGGIMI`, strumenti e licenza per i tester in una cartella e in uno ZIP |
| `scripts/windows/` | ISO x86_64 costruita su Windows (in WSL), VM di prova in VMware Workstation e strumenti di prova QEMU e VNC |
| `docs/INSTALLARE-ACCANTO-A-WINDOWS.md` | Guida per installare Tumas OS accanto a Windows |
| `docs/MACCHINA-VIRTUALE.md` | Guida per provare la ISO x86_64 in una macchina virtuale o emulata |
| `docs/GUIDA-TESTER.md` | Guida per chi prova la versione di prova di Tumas OS |
| `docs/PROBLEMI-NOTI.md` | Problemi noti della versione 0.5.7 e cose non ancora provate |
| `docs/MODULO-SEGNALAZIONE.md` | Modulo da copiare e compilare per segnalare un problema |
| `docs/windows/` | Riassunto del lavoro su Windows (`RIASSUNTO.md`) e cose rimaste da correggere (`DA-CORREGGERE.md`) |
| `docs/arm/` | Appunti sulla variante ARM64 provata sul Mac (`APPUNTI-MAC.md`), sospesa fino alla 1.0 x86_64 |
| `.gitattributes` | Fine riga LF per tutti i file di testo: gli script bash devono arrivare in WSL senza CRLF |
| `cosign.pub` | Chiave pubblica per verificare le immagini firmate |

Crea il pacchetto per i tester con `python3 scripts/pacchetto-tester.py --versione VERSIONE --uscita output/tester`.

## Provare Tumas OS sul Mac

Servono Podman con la macchina in modalità rootful e `tumas-artwork` nella
cartella accanto (`~/TumasOS/tumas-artwork`).

```bash
scripts/costruisci-vm.sh
```

Il risultato è `output/qcow2/disk.qcow2`, da avviare in UTM (virtualizzazione
ARM64). Il disco contiene l'utente di prova `tumas`, amministratore; la sua
password è in `~/.tumasos/vm-password.txt`.

## Costruire la ISO su Windows e provarla in VMware

Su Windows si costruisce la ISO x86_64, cioè l'installatore Anaconda.

**Requisiti:**
- WSL 2.4.4 o successivo;
- VMware Workstation 17 o successivo, gratuito;
- `tumas-image` e `tumas-artwork` nella stessa cartella, per esempio `D:\TumasOS`.

È stato provato su Windows 11 con WSL 3.0.5 e VMware Workstation 26.0.1.

Da PowerShell, nella cartella di `tumas-image`:

```powershell
.\scripts\windows\prepara-ambiente.ps1        # una volta
.\scripts\windows\costruisci-iso.ps1
.\scripts\windows\crea-vm-vmware.ps1 -Avvia
```

- **`prepara-ambiente.ps1`**:
  - installa Fedora 45 in WSL come distro dedicata, `TumasOS-build`;
  - la configura (systemd, Podman da root, just) e la verifica;
  - controlla VMware Workstation;
  - si può rilanciare.
- **`costruisci-iso.ps1`**:
  - costruisce `main`; con `-Ramo` un altro ramo di `tumas-image`, con `-RamoGrafica` uno di `tumas-artwork`;
  - prende solo i commit salvati, non le modifiche in corso;
  - ritocca la ISO di bootc-image-builder con `ritocca-iso.sh`: etichetta `Tumas-S-dvd-x86_64-<versione>`, versione di Tumas OS nel menu di avvio e nell'installatore, grafica di Anaconda;
  - mette la ISO in `output\`, accanto ai repository, con la somma SHA256 e un `.txt` che dice da quali commit viene;
  - la prima volta scarica qualche GB e dura circa un quarto d'ora.
- **`crea-vm-vmware.ps1`**:
  - crea in `vm\` una VM simile a un PC recente: UEFI con Secure Boot, disco SATA, rete NAT;
  - il disco è SATA perché, con VMware sopra Hyper-V, il controller NVMe virtuale perde gli interrupt e l'installazione resta quasi ferma;
  - con `-Avvia` la accende: l'installatore chiede solo il disco, nome utente e password li chiede Plasma Setup al primo avvio.
- **`controlla-pc.ps1`** verifica avvio, disco, controller, avvio rapido, BitLocker, spazio, RAM e processore prima di installare Tumas OS accanto a Windows.
  - Da Windows, lancia `powershell -ExecutionPolicy Bypass -File scripts\windows\controlla-pc.ps1`.

### Strumenti di prova

- `scripts/windows/qemu/` prova la ISO con QEMU e OVMF (Secure Boot) quando non si può accendere la VM in VMware. Lancia gli script `.sh` come root nella distro WSL `TumasOS-build`.
- `scripts/windows/vnc/` offre una console VNC da PowerShell, accessibile solo su `127.0.0.1`, per vedere la VM, catturare schermate, digitare e cliccare.
- Per la prima prova, lancia `qemu-prepara.sh` una volta in WSL e poi `prepara-vnc.ps1` una volta in PowerShell. Se esiste la VM di `crea-vm-vmware.ps1`, quest'ultimo ci aggiunge anche la console VNC (porta 5971).
- In WSL lancia `qemu-avvia.sh prepara <ISO>` e poi `qemu-avvia.sh avvia` in background. Da PowerShell usa `vnc.ps1 -Porta 5972 foto <file.png>` per catturare una schermata. Spegni la VM da WSL con `qemu-spegni.sh`.
- Per verificare il sistema installato, lancia `servi-verifica.sh` in background in WSL. Rende disponibili gli script di `scripts/windows/qemu/ospite/` da scaricare ed eseguire nell'ospite.
- `prepara-vnc.ps1` crea i file con le password di VNC e della VM in `%USERPROFILE%\.tumasos\` e non le stampa.

Spazio su disco:
- la distro occupa circa 20 GB dopo la prima costruzione, e cresce con le successive;
- ogni ISO occupa circa 4,5 GB;
- il disco della VM cresce con l'uso, fino a 64 GB.

VMware accende le VM solo a due tipi di utente:
- i membri del gruppo locale `__vmware__`;
- chi esegue Workstation come amministratore.

`prepara-ambiente.ps1` controlla il gruppo e spiega come aggiungersi. Dopo l'aggiunta bisogna uscire da Windows e rientrare.

Opzioni e dettagli di ogni script: `Get-Help .\scripts\windows\<script>.ps1 -Detailed`.

Se il criterio di esecuzione di PowerShell blocca gli script, lanciali così: `powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\windows\<script>.ps1`.

## GitHub Actions

- **`build.yml`**:
  - costruisce l'immagine x86_64 a ogni modifica su `main` e in ogni pull request;
  - la costruzione settimanale parte il lunedì alle 03:17 UTC per prendere gli
    aggiornamenti di Fedora anche quando il repository non cambia. GitHub sospende
    le esecuzioni pianificate dopo 60 giorni senza attività nel repository. Si
    riattivano dalla pagina Actions;
  - su `main` pubblica l'immagine su GHCR, con rechunk e firma, se la variabile
    del repository `PUBBLICA_IMMAGINE` vale `true`;
  - nelle pull request **non pubblica nulla**.
- Le ISO si costruiscono in locale con `scripts/windows/costruisci-iso.ps1`,
  fuori da GitHub Actions. Si distribuiscono solo da tumas.net, senza passare da GHCR.

**Segreti del repository:**

| Nome | Contenuto |
|---|---|
| `ARTWORK_DEPLOY_KEY` | Chiave SSH in sola lettura per `tumas-artwork` (copia in `~/.tumasos/artwork-deploy-key`) |
| `SIGNING_SECRET` | Chiave privata cosign (copia in `~/.tumasos/cosign.key`) |

Le chiavi private non vanno mai nel repository. Della chiave cosign va tenuta
una copia di sicurezza, per esempio in un gestore di password: se si perde,
gli utenti dovranno fidarsi di una chiave nuova.

## Licenza

Apache-2.0, come il modello di partenza (vedi `LICENSE`). La grafica è GPL-3.0 e
i loghi sono marchi di Tumas: le condizioni sono descritte in `tumas-artwork`.
