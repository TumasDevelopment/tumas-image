# Tumas OS su Mac (ARM64): appunti

Ultimo aggiornamento: 07/12/2026

## Stato

**Sospesa.** Il 07/12/2026 l'utente ha deciso che la variante ARM64 riprende
solo dopo la 1.0 x86_64: quella versione verrà convertita per ARM64. La
variante ARM64 dovrà essere identica a `main` x86_64. Cambierà solo
l'architettura.

Il 07/12/2026 dal Mac sono stati rimossi:

- la macchina Podman;
- la VM di UTM;
- il disco qcow2;
- la cartella `~/TumasOS`.

Podman e UTM restano installati. Questi appunti conservano quello che
servirà per ripartire.

Il ramo `proposta/fase-2` (01-02/12/2026) è superato da `main` e non va usato
come base. Il resoconto di quel lavoro è in `tumas-docs`
(`RESOCONTO-NOTTE.md` e `resoconto-notte/`). La voce aperta è
`tumas-docs/in-sospeso/variante-arm.md`.

## Ambiente usato

| Voce | Valore |
| --- | --- |
| Mac | Apple M5, 16 GB di RAM |
| Podman | 6.2.1, macchina rootful con libkrun, 4 CPU e 8 GB |
| UTM | 5.0.9, VM aarch64 con 6 GB, 4 core, UEFI e scheda `virtio-gpu-gl-pci` |
| Registro locale | container `registry:2` chiamato `registro-tumas`, sulla porta 5050 |

Con 16 GB **non si tengono accese insieme la VM e la build**.

Il registro usa la porta 5050 perché la 5000 è occupata da Ricevitore AirPlay.

## Costruire e provare

Le procedure sono queste:

- **Disco per UTM:** `scripts/costruisci-vm.sh`. Il disco esce in
  `output/qcow2/disk.qcow2`. La password dell'utente di prova `tumas` viene
  generata alla prima esecuzione in `~/.tumasos/vm-password.txt`.
- **VM in UTM:** `scripts/crea-vm-utm.applescript`.
- **Immagine soltanto**, in circa 7 minuti, senza creare il disco:

  ```bash
  scripts/prepara-grafica.sh
  source image-template.env
  podman build --pull=never \
      --build-arg VERSIONE_TUMAS="$VERSIONE_TUMAS" \
      --build-arg DATA_BUILD="$(date -u +%Y%m%d)" \
      --tag localhost/tumas-os:proposta .
  ```

- **Aggiornare una VM già installata** senza rifare il disco: si passa dal
  registro locale.

  ```bash
  # sul Mac
  podman push --tls-verify=false localhost/tumas-os:proposta localhost:5050/tumas-os:proposta
  # nella VM (il Mac è 192.168.64.1)
  sudo bootc switch 192.168.64.1:5050/tumas-os:proposta
  ```

  Con `bootc upgrade` e `bootc rollback` aggiornamento e ritorno indietro
  hanno funzionato.

## Problemi trovati e soluzioni

- **Errore di build "listing extended attributes ... cannot allocate memory"**
  su `COPY artwork/palettes`. È temporaneo: basta rilanciare. Se si ripete:
  `podman machine stop && podman machine start`, poi ricontrollare che il
  registro sia acceso.
- **Rete Condivisa di UTM senza IPv4**: sul Mac `bootpd` non partiva
  (`runs = 0`). Ci sono tre soluzioni:
  - nella VM, un IP temporaneo a ogni avvio:
    `sudo ip addr add 192.168.64.50/24 dev enp0s1`;
  - sul Mac, riavviare `bootpd`:
    `sudo launchctl kickstart -k system/com.apple.bootpd`;
  - in UTM, passare alla rete "VLAN emulata": il Mac diventa 10.0.2.2.
- **Plymouth mostra testo invece del logo, solo nella VM.** Il disco fatto
  con bootc-image-builder aggiunge `console=tty0 console=ttyS0`. Plymouth,
  se c'è una console seriale, forza la modalità `details`
  (`ply-device-manager.c`). Da provare: aggiungere
  `plymouth.ignore-serial-consoles` alla riga del kernel in GRUB. Un PC
  installato dalla ISO non ha il problema.
- **Colori scuri più chiari nelle catture di UTM**, per una doppia codifica
  sRGB. Prima di giudicare la palette, guardarla a schermo.
- **Python del Mac fermo alla 3.9**, senza `tomllib`: `genera.py` di
  tumas-artwork va eseguito in un container `fedora:45`.
- **`git grep` su un clone parziale** scarica tutti gli oggetti mancanti.

## Pilotare la VM dal Mac

Gli script usati per comandare la VM erano in una cartella temporanea della
sessione e **sono andati persi**. Andranno riscritti. Facevano questo:

- **AppleScript su UTM:** catture della finestra, tasti (mappa USA, va bene
  per GRUB), combinazioni (per esempio Ctrl+Alt+T per Konsole), clic e invio
  della password letta da `~/.tumasos/vm-password.txt`, senza mostrarla.
- **Testo con la tastiera italiana:** uno script Python a parte.
- **Server HTTP sul Mac** (192.168.64.1:8088) per passare file alla VM e
  riceverne. Per l'invio serve `curl -T file`, perché `-T -` non manda
  `Content-Length`.
- **Bloccare GRUB al riavvio:** uno script mandava freccia su a ripetizione.

Regole emerse:

- prima di scrivere, controllare che la finestra giusta sia in primo piano:
  il testo è finito in altre app;
- usare sempre `sudo -k` e controllare a schermo la richiesta
  `[sudo] password` prima di inviare la password.

## Quando si riprende

1. Partire da `main` x86_64 alla 1.0, senza differenze tranne l'architettura.
2. Il workflow `build-disk.yml` è stato tolto il 22/12/2026 e resta nella storia
   di git. Se servirà costruire su GitHub per arm64, il workflow va riscritto.
   Le ISO si costruiscono in locale con `scripts/windows/costruisci-iso.ps1`
   e si distribuiscono solo da tumas.net.
3. Ricreare la macchina Podman rootful, poi `scripts/costruisci-vm.sh` e
   `scripts/crea-vm-utm.applescript`.
