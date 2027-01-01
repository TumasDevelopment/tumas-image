# Problemi noti

Questa pagina vale per la versione 0.5.7.

Le voci su Haruna e VLC valgono per i sistemi aggiornati dal 22/12/2026: la
ISO 0.5.6 non contiene queste app.

- **Plasma Setup, titolo.** La prima pagina dice «Benvenuto in Plasma Desktop»
  e non «Benvenuto in Tumas OS». Non blocca nulla.
- **Plasma Setup, lingua.** Con la ISO Plasma Setup è in italiano. Se il sistema
  è stato installato senza la ISO, la prima pagina dice
  `Welcome to Plasma Desktop` e i testi restano in inglese anche dopo aver
  scelto l'italiano. Non blocca nulla.
- **Plasma Setup, ricerca della lingua.** Cercando `Ital` l'elenco delle lingue
  può restare vuoto. `Italiano (Italia)` si trova scorrendo, dopo `Íslenska`.
  Non blocca nulla.
- **Versione in Anaconda.** L'installatore mostra la versione con il trattino
  basso, per esempio `0.5_7`. È voluto.
- **Discover durante un aggiornamento.** Se è aperto mentre un aggiornamento è
  in corso da terminale, mostra un errore. Aspetta la fine.
- **`/boot` da 2 GiB.** Chi ha installato una versione precedente alla 0.5.4 e
  poi aggiorna conserva `/boot` da 2 GiB. I 3 GiB arrivano solo con una
  installazione nuova.
- **Colori del menu di avvio.** I colori nuovi del menu di avvio arrivano solo
  con un'installazione nuova. Chi aggiorna vede il menu di prima, che funziona
  allo stesso modo.
- **Schermo nero dopo l'accesso.** Le versioni dalla 0.1.11 alla 0.5.3, su
  alcuni PC, mostrano uno schermo nero dopo l'accesso. Corretto nella 0.5.4:
  non installare quelle versioni.
- **Codec.** Manca H.265; H.264 a 10 bit (High 10) non funziona; H.264
  interlacciato non è garantito. Vedi la [guida ai codec](CODEC.md).
- **Haruna, righe nere.** Nelle prove in macchina virtuale il video a volte si
  apre con righe nere o tutto nero, e resta così finché non si chiude la
  finestra. La causa non è nota. Chiudi e riapri il video, oppure aprilo con
  VLC («Apri con»).
- **VLC, primo avvio.** Chiede se può scaricare da Internet le informazioni sui
  file, con la casella già attiva. Se non vuoi, togli la spunta prima di
  continuare.
- **Programmi Windows.** La compatibilità non è garantita per anti-cheat a
  livello di kernel, Adobe Creative Cloud, Office recente, driver per Windows e
  alcuni sistemi anticopia.
- **WinBoat con Podman.** Il passaggio USB non è disponibile.
- **Schede NVIDIA.** Si usa il driver libero: il driver proprietario non c'è.
- **Solo x86_64.** La versione ARM64 arriva dopo la 1.0.
- **App GNOME da Flatpak.** Le app che usano libadwaita seguono il tema chiaro
  o scuro e il colore di accento. Mantengono gli sfondi grigi di GNOME al posto
  di quelli della palette Tumas. Non blocca nulla.

## Non ancora provato

- L'installazione accanto a un Windows vero.
- BitLocker.
- I controller RST o VMD.
- L'accelerazione video su PC reali.
- Haruna, VLC, Gwenview e Okular su PC reali.
