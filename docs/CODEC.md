# Guida ai codec

## Cosa si riproduce

Tumas OS riproduce questi formati. Per H.264 serve il codec di Cisco.

- AV1
- H.264 (Baseline, Main e High a 8 bit)
- MPEG-2 video
- MPEG-4 parte 2
- VP8
- VP9
- AAC
- AC-3
- FLAC
- MP3
- Opus
- Vorbis

## H.264: il codec di Cisco

Per via dei brevetti e delle condizioni di licenza, l'immagine di Tumas OS
non include il codec H.264 di Cisco. La licenza richiede che il binario
OpenH264 venga scaricato a parte sul tuo PC.

Al primo collegamento a Internet, Tumas OS scarica automaticamente il codec
dal repository `fedora-cisco-openh264` e ne controlla la firma.

OpenH264 Video Codec provided by Cisco Systems, Inc.

[Licenza del codec di Cisco](https://www.openh264.org/BINARY_LICENSE.txt)

Dopo il primo scaricamento, occorre riavviare il browser e i programmi video
aperti.

## Attivare e disattivare

- `tumas codec status` mostra lo stato del codec.
- `tumas codec enable` chiede la password di amministratore per scaricare e
  attivare il codec.
- Puoi eseguire più volte `tumas codec disable`, anche senza Internet, per
  disattivare il codec e rimuoverne la cartella.
- `tumas codec license` mostra la licenza di Cisco.

## Cosa manca

- H.265 manca per via dei brevetti.
- H.264 a 10 bit (High 10) non funziona.
- La riproduzione di H.264 interlacciato non è garantita.

Le app Flatpak usano i codec del loro runtime.

[Fedora e i brevetti sul software](https://docs.fedoraproject.org/en-US/quick-docs/fedora-and-software-patents/)

## Controllare un PC

Se hai il pacchetto per i tester, apri un terminale nella cartella del
pacchetto estratto ed esegui:

```bash
bash strumenti/inventario-codec.sh
```

Se hai il repository, esegui questo comando dalla cartella del repository:

```bash
bash scripts/inventario-codec.sh
```

Lo script è di sola lettura e non installa nulla. Mostra la versione del
sistema, i pacchetti dei codec e i decodificatori di `ffmpeg` e GStreamer.
Mostra anche l'esito di `vainfo` per l'accelerazione video e indica se
`mozilla-openh264` è installato.

In una macchina virtuale `vainfo` può non funzionare. Per verificare
l'accelerazione video serve un PC reale con grafica Intel o AMD.
