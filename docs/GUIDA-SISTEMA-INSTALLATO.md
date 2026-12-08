# Guida al sistema installato

## Aggiornare e tornare indietro

- Per controllare se c'è un aggiornamento senza installarlo, usa
  `sudo bootc upgrade --check`.
- Per installare l'aggiornamento, usa `sudo bootc upgrade`. Quando il comando
  finisce, riavvia il computer.
- Per tornare all'immagine precedente, usa `sudo bootc rollback` e poi riavvia.
- Per vedere quale immagine stai usando, usa `bootc status`. La riga `Version`
  mostra la versione.

Provato il 07/12/2026 in QEMU.

## Cambiare il tema di avvio (schermata della passphrase del disco cifrato)

Il tema predefinito è `tumas-it` ed è già nell'initramfs, che il sistema usa
all'avvio. Gli altri temi installati sono `solarized`, `solarized-chiaro`,
`tumas-net` e `tumas-org`. Per usare uno di questi temi, serve un initramfs
locale perché i loro file non sono inclusi in quello predefinito.

1. Esegui `sudo plymouth-set-default-theme nome-del-tema`, sostituendo
   `nome-del-tema` con il nome del tema scelto.
2. Esegui `sudo rpm-ostree initramfs --enable`.
3. Riavvia il computer.

Con `--enable`, il sistema rigenera l'initramfs locale a ogni aggiornamento.
Per annullare la modifica, esegui `sudo rpm-ostree initramfs --disable` e riavvia.

Provato il 07/12/2026.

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

Questa sezione la completa Claude.
