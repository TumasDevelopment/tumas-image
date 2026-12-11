# Guida ai codec

## Cosa si riproduce già

La prova dell'11/12/2026 sull'immagine Tumas OS 0.5.1 ha confermato che
`ffmpeg` può decodificare questi formati.

- AV1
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

## Cosa manca

Nell'immagine provata `ffmpeg` non decodifica H.264 (AVC) e H.265 (HEVC).
Il pacchetto `noopenh264` è un segnaposto senza decodificatore.

Per GStreamer, controlla i decodificatori H.264 e H.265 con lo script
`scripts/inventario-codec.sh`. La prova in macchina virtuale non ha
verificato del tutto quali decodificatori sono disponibili.

## Perché

Fedora esclude i codec coperti da brevetti. Tumas OS parte da Fedora Kinoite
e non aggiunge questi codec all'immagine.

[Fedora e i brevetti sul software](https://docs.fedoraproject.org/en-US/quick-docs/fedora-and-software-patents/)

## Controllare un PC

Esegui questo comando dalla cartella del repository.

```bash
bash scripts/inventario-codec.sh
```

Lo script è di sola lettura e non installa nulla. Mostra la versione del
sistema, i pacchetti dei codec, i decodificatori di `ffmpeg` e le voci
candidate di GStreamer. Cerca anche l'esito di `vainfo` per l'accelerazione
video e controlla se `mozilla-openh264` è installato.

In una macchina virtuale `vainfo` può non funzionare. Per verificare
l'accelerazione video serve un PC reale con grafica Intel o AMD.

## Decisione in sospeso

Il modo di aggiungere H.264 e H.265 sarà deciso con il legale. Fino a quel
momento, questa guida non indica pacchetti, archivi di pacchetti o app da
installare.
