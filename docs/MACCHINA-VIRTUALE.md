# Provare Tumas OS in una macchina virtuale o emulata

## Prima di iniziare

Usa questa guida per provare la ISO x86_64 di Tumas OS in una macchina
virtuale o emulata, senza installare il sistema sul PC.

- Procurati la ISO x86_64 di Tumas OS.
- Scegli un programma per macchine virtuali, come QEMU, VirtualBox, Hyper-V, UTM o VMware Workstation.
- Verifica che il processore sia compatibile con il programma e la modalità scelti.

Crea una macchina virtuale, collega la ISO come CD/DVD e avvia la macchina.
La macchina virtuale legge direttamente il file ISO. Non serve una chiavetta USB.

## Virtualizzare o emulare

Virtualizzare significa far girare il sistema ospite direttamente sulla CPU del computer.
Emulare significa che QEMU traduce le istruzioni x86_64 in istruzioni della CPU del computer.

- Su x86_64 (PC Intel o AMD, Mac Intel), usa la virtualizzazione. Scegli KVM su
  Linux, WHPX o VMware su Windows, oppure Hypervisor.framework su Mac Intel.
  La virtualizzazione è veloce e il JIT non serve.
- Su ARM (Mac Apple Silicon, PC Windows ARM, iPhone e iPad), puoi solo emulare
  la ISO x86_64. Il JIT di TCG è integrato in QEMU. Attivalo nell'emulatore,
  senza cambiare impostazioni dentro Tumas OS.

## Piattaforme

| Piattaforma | Come si esegue | Cosa aspettarsi | Provato |
| --- | --- | --- | --- |
| PC Windows o Linux x86_64 | Su Linux, QEMU con KVM o in emulazione. Su Windows, VMware Workstation o QEMU con WHPX. | Veloce con la virtualizzazione, come una macchina virtuale normale. Il JIT non serve. L'emulazione su Linux è molto più lenta. | Provati QEMU 11.1.3 con KVM e in emulazione su Linux e VMware Workstation su Windows. QEMU con WHPX non provato. |
| PC Windows o Linux x86_64 con VirtualBox | VirtualBox, con EFI attivo. | Non provato. | Non provato. |
| PC Windows con Hyper-V | Hyper-V, con una macchina di seconda generazione. | Non provato. Se l'avvio protetto rifiuta la ISO, scegli il modello «Autorità di certificazione UEFI Microsoft». | Non provato. |
| Mac Intel | QEMU con Hypervisor.framework, per esempio UTM in modalità **Virtualize**. | Veloce. Il JIT non serve. | Non provato. |
| Mac Apple Silicon | UTM con **Emulate** e architettura **x86_64**. | Lento perché la ISO x86_64 è emulata. Prestazioni non misurate su ARM. | Non provato. |
| Windows su ARM | QEMU con TCG. | Lento perché la ISO x86_64 è emulata. Prestazioni non misurate su ARM. | Non provato. |
| iPhone e iPad | UTM SE. | Troppo lento per un desktop completo. Sconsigliato. | Non provato. |

Abbiamo provato solo QEMU 11.1.3 su Linux x86_64 con KVM e in emulazione,
e VMware Workstation su Windows. Tutto il resto resta da provare.

## Misure

Abbiamo misurato con QEMU 11.1.3 su Linux in WSL, su un Intel i7-14700,
con 4 processori virtuali e 9 GB di memoria.

- Avvio in 9,1 s con KVM e in 86,5 s in emulazione.
- Calcolo in un solo processo 31 volte più lento in emulazione.
- Cifratura AES-256 13 volte più lenta in emulazione.
- In emulazione con VGA standard, dopo 8-10 minuti sfondo e pannello non erano comparsi.
- Con la scheda virtio e OpenGL (VirGL), il desktop era completo in circa un
  minuto dalla password e a riposo quasi senza carico. Nella prova VirGL,
  il disegno era fatto dalla CPU del computer che eseguiva la macchina virtuale.

Non abbiamo fatto misure su un processore ARM.

## Impostazioni QEMU per l'emulazione

Adatta questo comando di esempio. Sostituisci i nomi dei file con i percorsi
della ISO, del disco virtuale e dei file OVMF forniti da QEMU o dalla tua
distribuzione. Usa una copia scrivibile di `OVMF_VARS.fd` per la macchina virtuale.

```bash
qemu-system-x86_64 \
  -machine q35 \
  -accel tcg,thread=multi,tb-size=1024 \
  -cpu max -smp 4 -m 8192 \
  -drive if=pflash,format=raw,readonly=on,file="OVMF_CODE.fd" \
  -drive if=pflash,format=raw,file="OVMF_VARS.fd" \
  -device virtio-vga-gl -display gtk,gl=on \
  -netdev user,id=rete -device virtio-net-pci,netdev=rete \
  -device qemu-xhci -device usb-kbd -device usb-tablet \
  -drive file="disco.qcow2",format=qcow2,if=virtio \
  -cdrom "Tumas-OS.iso"
```

Se la macchina virtuale non parte dalla ISO, scegli il CD nel menu di avvio UEFI.
Il comando è un esempio. Le misure usavano `-display egl-headless`, quindi
`-display gtk,gl=on` non è stato provato.

- `-accel tcg,thread=multi` usa l'emulatore TCG con un thread del computer per
  ogni processore virtuale.
- `tb-size=1024` assegna 1 GiB alla cache delle traduzioni, così QEMU ritraduce
  meno spesso lo stesso codice.
- `-cpu max` espone a Tumas OS tutte le istruzioni che TCG sa tradurre.
- Usa `-smp 4` per assegnare quattro processori virtuali se il computer ha core
  liberi. Su Apple Silicon, leggi la sezione UTM.
- Usa `-m 8192` per assegnare 8 GB di memoria ed evitare lo scambio su disco.
  Le misure hanno usato 9 GB.
- `-device virtio-vga-gl` con `-display gtk,gl=on` usa una scheda video
  paravirtualizzata con OpenGL, molto più veloce della VGA standard.
- `virtio-net-pci` usa una scheda di rete paravirtualizzata, più veloce delle
  schede di rete emulate.
- `-machine q35` usa un chipset moderno con PCIe, adatto ai dispositivi virtio.
- Usa il firmware OVMF per avviare la ISO in modalità UEFI.
- Usa tastiera e mouse USB per interagire con la macchina virtuale.
  `usb-tablet` muove il puntatore in modo assoluto.

## VirtualBox e Hyper-V

I componenti per l'ospite sono già nell'immagine: non serve installare le
Guest Additions.

In VirtualBox attiva EFI nella macchina virtuale. In Hyper-V usa una macchina
di seconda generazione; se l'avvio protetto rifiuta la ISO, scegli il modello
«Autorità di certificazione UEFI Microsoft».

Come negli altri esempi, assegna 4 processori e 8 GB di memoria.

Nessuno dei due è stato provato.

## UTM su Mac Apple Silicon

Questa configurazione non è stata provata.

1. Scegli **Emulate** e l'architettura **x86_64**. Evita **Virtualize**.
2. Aggiungi la ISO come unità CD/DVD.
3. Scegli una scheda video segnata **GPU Supported**.
   [Documentazione UTM sullo schermo](https://docs.getutm.app/settings-qemu/devices/display/)
4. Lascia **JIT Cache** al valore predefinito, un quarto della memoria.
5. Lascia **Force multicore** disattivata durante l'installazione. Su Apple
   Silicon l'emulazione x86_64 usa un solo core per impostazione predefinita.
   UTM avverte che forzarne di più non garantisce la correttezza dell'emulazione.
   [Documentazione UTM sul sistema](https://docs.getutm.app/settings-qemu/system/)

## iPhone e iPad

Evita UTM SE per provare il desktop completo. UTM SE non usa il JIT ed è troppo
lento per questo uso. Il JIT richiede strumenti esterni e dipende dalla versione
di iOS. Non abbiamo provato iPhone e iPad.
[Documentazione UTM per iOS](https://docs.getutm.app/installation/ios/)

Per provare serve UTM completo installato a mano, non UTM SE, che non supporta il JIT.
Il JIT si attiva con uno strumento come StikDebug, che la documentazione di UTM
cita. StikDebug si installa su iPhone o iPad e si usa prima di avviare la
macchina virtuale: dentro Tumas OS non serve e non si può installare. StikDebug
chiede iOS 17.4 o successivo; da iOS 26 funziona solo con alcune app e può
smettere di funzionare dopo un aggiornamento di iOS. Anche con il JIT la ISO
x86_64 resta emulata e lenta; non l'abbiamo provato. Scarica StikDebug solo da https://github.com/StikDebug/StikDebug.
Usare Tumas OS su iPhone e iPad resta sconsigliato. Fonti: quella pagina, https://docs.getutm.app/installation/ios/ e https://docs.sidestore.io/docs/advanced/jit.

## Limiti

La ISO disponibile è x86_64. La variante ARM64 è rinviata a dopo la 1.0 x86_64.
Vedi [APPUNTI-MAC.md](arm/APPUNTI-MAC.md).

Solo una variante ARM64 permetterebbe di eseguire Tumas OS velocemente su Mac
Apple Silicon e Windows ARM. Fino ad allora, su ARM la ISO x86_64 resta emulata
e lenta.

## Come controllare

Apri un terminale dentro Tumas OS ed esegui `systemd-detect-virt`.

- Con l'accelerazione aspettati `kvm`, `vmware`, `microsoft` o un valore simile.
- In emulazione QEMU il comando risponde `qemu`.
- Se risponde `none`, il sistema non è in una macchina virtuale.

## Cosa è stato provato

- Provato QEMU 11.1.3 su Linux x86_64 con KVM e in emulazione, e VMware Workstation su Windows.
- Non provati QEMU con WHPX, VirtualBox, Hyper-V, Mac Intel, Mac Apple Silicon
  con UTM, Windows su ARM, iPhone e iPad e `-display gtk,gl=on`. Nessuna misura
  su un processore ARM.
- Le misure riguardano avvio, calcolo, cifratura e desktop.
- Non abbiamo provato tutte le combinazioni di hardware e software.
