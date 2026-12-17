# Problemi noti

Questa pagina vale per la versione 0.5.6.

- **Plasma Setup, titolo.** La prima pagina dice `Welcome to Plasma Desktop`.
  Non blocca nulla.
- **Plasma Setup, lingua.** Scelto l'italiano, descrizioni e pulsanti restano
  in inglese. Non blocca nulla.
- **Plasma Setup, ricerca della lingua.** Cercando `Ital` l'elenco delle lingue
  può restare vuoto. `Italiano (Italia)` si trova scorrendo, dopo `Íslenska`.
  Non blocca nulla.
- **Versione in Anaconda.** L'installatore mostra la versione con il trattino
  basso, per esempio `0.5_6`. È voluto.
- **Discover durante un aggiornamento.** Se è aperto mentre un aggiornamento è
  in corso da terminale, mostra un errore. Aspetta la fine.
- **`/boot` da 2 GiB.** Chi ha installato una versione precedente alla 0.5.4 e
  poi aggiorna conserva `/boot` da 2 GiB. I 3 GiB arrivano solo con una
  installazione nuova.
- **Schermo nero dopo l'accesso.** Le versioni dalla 0.1.11 alla 0.5.3, su
  alcuni PC, mostrano uno schermo nero dopo l'accesso. Corretto nella 0.5.4:
  non installare quelle versioni.
- **Codec.** Manca H.265; H.264 a 10 bit (High 10) non funziona; H.264
  interlacciato non è garantito. Vedi la [guida ai codec](CODEC.md).
- **Programmi Windows.** La compatibilità non è garantita per anti-cheat a
  livello di kernel, Adobe Creative Cloud, Office recente, driver per Windows e
  alcuni sistemi anticopia.
- **WinBoat con Podman.** Il passaggio USB non è disponibile.
- **Schede NVIDIA.** Si usa il driver libero: il driver proprietario non c'è.
- **Solo x86_64.** La versione ARM64 arriva dopo la 1.0.

## Non ancora provato

- L'installazione accanto a un Windows vero.
- BitLocker.
- I controller RST o VMD.
- Uno scanner vero.
- L'accelerazione video su PC reali.
