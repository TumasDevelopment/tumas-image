# tumas-image

La ricetta di **Tumas OS**: un'immagine [bootc](https://github.com/bootc-dev/bootc)
basata su Fedora Kinoite 45 (KDE Plasma), costruita a partire dal modello
[ublue-os/image-template](https://github.com/ublue-os/image-template).

## Cosa cambia rispetto a Fedora Kinoite

- **Identità**: "Tumas OS 0.1 Alpha" in `os-release`, nel menu di avvio e in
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
  - logo Tumas IT sul menu Start.
- **Font**: Public Sans per l'interfaccia, JetBrains Mono per il terminale.

## File principali

| File | Contenuto |
|---|---|
| `Containerfile` | Le tre fasi: grafica generata dalle palette, contesto, sistema |
| `build_files/build.sh` | Tutte le modifiche al sistema |
| `system_files/` | File copiati così come sono nel sistema (per esempio `/etc/xdg/kcm-about-distrorc`) |
| `image-template.env` | Nome dell'immagine e parametri della costruzione |
| `disk_config/` | Configurazione di dischi e ISO per bootc-image-builder |
| `scripts/prepara-grafica.sh` | Copia `../tumas-artwork` in `./artwork` (solo i file salvati nel repository) |
| `scripts/costruisci-vm.sh` | Costruzione ARM sul Mac e disco qcow2 da 25 GiB per UTM |
| `scripts/crea-vm-utm.applescript` | Crea in UTM la macchina virtuale con quel disco |
| `cosign.pub` | Chiave pubblica per verificare le immagini firmate |

## Provare Tumas OS sul Mac

Servono Podman con la macchina in modalità rootful e `tumas-artwork` nella
cartella accanto (`~/TumasOS/tumas-artwork`).

```bash
scripts/costruisci-vm.sh
```

Il risultato è `output/qcow2/disk.qcow2`, da avviare in UTM (virtualizzazione
ARM64). Il disco contiene l'utente di prova `tumas`, amministratore; la sua
password è in `~/.tumasos/vm-password.txt`.

## GitHub Actions

- **`build.yml`**:
  - costruisce l'immagine x86_64 a ogni modifica su `main` e in ogni pull request;
  - **non pubblica nulla** finché i repository sono privati;
  - per pubblicare su GHCR, con rechunk e firma, imposta la variabile del
    repository `PUBBLICA_IMMAGINE` a `true`.
- **`build-disk.yml`**: disattivato. Verrà adattato per creare la ISO x86_64 su
  richiesta e caricarla su Cloudflare R2 (download da tumas.net) quando il bucket
  sarà pronto.

**Segreti del repository:**

| Nome | Contenuto |
|---|---|
| `ARTWORK_DEPLOY_KEY` | Chiave SSH in sola lettura per `tumas-artwork` (copia in `~/.tumasos/artwork-deploy-key`) |
| `SIGNING_SECRET` | Chiave privata cosign (copia in `~/.tumasos/cosign.key`) |

Le chiavi private non vanno mai nel repository. Della chiave cosign va tenuta
una copia di sicurezza, per esempio in un gestore di password: se si perde,
gli utenti dovranno fidarsi di una chiave nuova.

## Licenza

Apache-2.0, come il modello di partenza (vedi `LICENSE`). Loghi e grafica hanno
le loro condizioni, descritte in `tumas-artwork`.
