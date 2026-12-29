#!/usr/bin/env bash
# Ritocca la ISO prodotta da bootc-image-builder. Di solito lo lancia
# scripts/windows/costruisci-iso.sh, come root.
#
# Uso: ritocca-iso.sh <ISO originale> <ISO nuova> <versione> <grafica di Anaconda>
#   <versione>: versione di Tumas OS (VERSIONE_TUMAS di image-template.env)
#   <grafica di Anaconda>: cartella con sidebar-bg.png, sidebar-logo.png,
#     topbar-bg.png, anaconda_header.png e fedora.css (nell'immagine di Tumas OS:
#     /usr/share/tumas/installatore, generata da tumas-artwork)
#
# bootc-image-builder ricava nome e versione da os-release, dove ID=fedora e
# VERSION_ID=45 restano perché servono ai pacchetti e agli strumenti di Fedora.
# Così la ISO si chiamerebbe "Fedora-S-dvd-x86_64-45" e il menu direbbe
# "Install Tumas OS 45". Questo script:
# - cambia l'etichetta del volume in "Tumas-S-dvd-<arch>-<versione>", anche nei
#   tre grub.cfg (EFI, BIOS e quello dentro images/efiboot.img), che la usano per
#   trovare il disco dell'installatore;
# - mette la versione di Tumas OS nelle voci del menu di avvio;
# - aggiunge images/product.img, che l'initrd di Anaconda copia sopra
#   l'installatore: .buildstamp con la versione per l'interfaccia di Anaconda
#   (l'ultimo punto diventa un trattino basso se ci sono almeno due punti)
#   e la grafica di Anaconda al posto di quella di Fedora;
# - porta /boot a 3 GiB nel partizionamento automatico, perché la misura è nel codice di Anaconda e non nella configurazione del prodotto;
# - rifà la partizione EFI aggiunta in coda alla ISO (copia di efiboot.img: è
#   quella che avviano i PC UEFI);
# - impianta di nuovo la somma MD5, che la voce "Test this media" controlla.
# Poi controlla il risultato. La ISO originale non viene modificata.
set -euo pipefail

controlla_platform() {
    python3 -I - "$@" <<'PY'
import ast
from pathlib import Path
import sys

modo, nome = sys.argv[1:]
file = Path(nome)
errore = "Anaconda è cambiato: la correzione di platform.py va rivista"
try:
    sorgente = file.read_bytes()
    testo = sorgente.decode("utf-8")
    modulo = ast.parse(testo)
except (OSError, UnicodeError, SyntaxError) as causa:
    sys.exit(f"{errore} ({causa}).")

misura = 'size=Size("2GiB")'
nuova_misura = 'size=Size("3GiB")'
attesa = misura if modo == "correggi" else nuova_misura

def misure_classe(nome_classe, attesa):
    classi = [nodo for nodo in modulo.body if isinstance(nodo, ast.ClassDef)
              and nodo.name == nome_classe]
    if len(classi) != 1:
        sys.exit(f"{errore} (classe {nome_classe} assente o duplicata).")
    return [nodo for nodo in ast.walk(classi[0]) if isinstance(nodo, ast.keyword)
            and ast.get_source_segment(testo, nodo) == attesa]

misure = misure_classe("Platform", attesa)
if len(misure) != 1 or not misure_classe("S390", misura):
    sys.exit(f"{errore} (attese una misura {attesa} in Platform e {misura} in S390).")

if modo == "correggi":
    nodo = misure[0]
    righe = sorgente.splitlines(keepends=True)
    inizio = sum(map(len, righe[:nodo.lineno - 1])) + nodo.col_offset
    fine = inizio + len(misura)
    file.write_bytes(sorgente[:inizio] + nuova_misura.encode() + sorgente[fine:])
PY
}

if [[ ${1:-} == --correggi-platform ]]; then
    [[ $# == 2 ]] || { echo "Uso: $0 --correggi-platform FILE" >&2; exit 1; }
    controlla_platform correggi "$2"
    exit
fi

originale="${1:?indica la ISO originale}"
nuova="${2:?indica la ISO da scrivere}"
versione="${3:?indica la versione di Tumas OS}"
grafica="${4:?indica la cartella con la grafica di Anaconda}"

errore() { echo "ritocca-iso.sh: $*" >&2; exit 1; }

[[ -s $originale ]] || errore "non trovo la ISO $originale."
[[ $versione =~ ^[0-9A-Za-z.]+$ ]] || errore "versione non valida: \"$versione\"."
pixmaps=(sidebar-bg.png sidebar-logo.png topbar-bg.png anaconda_header.png fedora.css)
for f in "${pixmaps[@]}"; do
    [[ -s $grafica/$f ]] || errore "manca $grafica/$f."
done
for s in xorriso mtype mcopy mdir mdel unsquashfs cpio gzip implantisomd5 checkisomd5 blkid cmp python3; do
    command -v "$s" > /dev/null || errore "manca il programma $s (scripts/windows/prepara-distro.sh configura)."
done
if ! versione_interfaccia="$(python3 -I \
    "$(dirname -- "${BASH_SOURCE[0]}")/../versione-interfaccia.py" "$versione")" \
    || [[ -z $versione_interfaccia ]]; then
    errore "non riesco a ricavare la versione per l'interfaccia di Anaconda."
fi

# La ISO di partenza deve essere quella che questo script conosce: se
# bootc-image-builder cambia formato, meglio fermarsi che ritoccare a metà.
vecchia="$(xorriso -indev "$originale" -pvd_info 2> /dev/null | sed -n 's/^Volume Id *: //p')"
if [[ ! $vecchia =~ ^Fedora-S-dvd-([A-Za-z0-9_]+)-([0-9]+)$ ]]; then
    errore "etichetta del volume inattesa (\"$vecchia\"): bootc-image-builder è cambiato, va rivisto questo script."
fi
arch="${BASH_REMATCH[1]}"
vecchia_versione="${BASH_REMATCH[2]}"
etichetta="Tumas-S-dvd-${arch}-${versione}"
(( ${#etichetta} <= 32 )) || errore "l'etichetta $etichetta supera i 32 caratteri della ISO 9660."
echo "Etichetta: $vecchia -> $etichetta"

# Accanto alla ISO nuova, non in /tmp: nella distro di costruzione /tmp è in RAM.
lavoro="$(mktemp -d -p "$(dirname "$nuova")" .ritocco.XXXXXX)"
trap 'rm -rf "$lavoro"' EXIT
export MTOOLS_SKIP_CHECK=1

xorriso -report_about WARNING -osirrox on -indev "$originale" \
    -extract /EFI/BOOT/grub.cfg "$lavoro/grub-efi.cfg" \
    -extract /boot/grub2/grub.cfg "$lavoro/grub-bios.cfg" \
    -extract /images/efiboot.img "$lavoro/efiboot.img" \
    -extract /images/install.img "$lavoro/install.img"
chmod u+w "$lavoro"/*
mtype -i "$lavoro/efiboot.img" ::/EFI/BOOT/grub.cfg > "$lavoro/grub-efiboot.cfg"

inserisci_colori_grub() {
    local f="$1" frammento motivo
    frammento="$(dirname -- "${BASH_SOURCE[0]}")/../../system_files/usr/lib/bootupd/grub2-static/configs.d/30_tumas-colori-menu.cfg"
    [[ -f $frammento && -r $frammento ]] || errore "in $(basename "$f"): frammento $frammento mancante o non leggibile."
    motivo="$(python3 -I - "$f" "$frammento" 2>&1 <<'PY'
from pathlib import Path
import re
import sys

configurazione, frammento = map(Path, sys.argv[1:])
try:
    colori = frammento.read_bytes()
except OSError as causa:
    sys.exit(f"frammento non leggibile ({causa}).")
if not colori.strip():
    sys.exit(f"frammento {frammento} vuoto.")

# Conserva tutti i byte originali e copia il frammento senza interpretarlo.
testo = configurazione.read_bytes()
ancore = list(re.finditer(rb"(?m)^[ \t]*set[ \t]+gfxpayload=keep[ \t]*\r?\n", testo))
if len(ancore) != 1:
    sys.exit("attesa una sola riga set gfxpayload=keep.")
ancora = ancore[0]
menu = re.search(rb"(?m)^[ \t]*(?:menuentry|submenu)[ \t]", testo)
if not ancora[0].startswith(b"set") or (menu and menu.start() < ancora.start()):
    sys.exit("set gfxpayload=keep deve essere globale e precedere le voci del menu.")
assegnazione = rb"""(?m)(?:^|;)[ \t]*(?:(?:then|else|do)[ \t]+)?set[ \t]+['"]?menu_color_(?:normal|highlight)="""
if re.search(assegnazione, testo):
    sys.exit("assegnazioni menu_color già presenti.")

posizione = ancora.end()
configurazione.write_bytes(testo[:posizione] + colori + testo[posizione:])
PY
    )" || errore "in $(basename "$f"): $motivo"
}

# Etichetta ovunque; versione solo nel titolo delle voci del menu, tra gli apici
# ('Install Tumas OS 45', 'Install Tumas OS 45 in basic graphics mode').
ritocca_grub() {
    local f="$1" prima
    prima="$(grep -c -F -- "$vecchia" "$f" || true)"
    (( prima > 0 )) || errore "in $(basename "$f") non c'è l'etichetta $vecchia."
    sed -i \
        -e "s/${vecchia}/${etichetta}/g" \
        -e "s/^\([[:space:]]*menuentry '[^']*\) ${vecchia_versione}\([' ]\)/\1 ${versione}\2/" \
        "$f"
    if grep -q -F -- "$vecchia" "$f"; then
        errore "in $(basename "$f") è rimasta l'etichetta $vecchia."
    fi
    if grep -q -E "^[[:space:]]*menuentry '[^']* ${vecchia_versione}[' ]" "$f"; then
        errore "in $(basename "$f") è rimasto \"${vecchia_versione}\" nel titolo di una voce."
    fi
    [[ "$(grep -c -F -- "$etichetta" "$f")" == "$prima" ]] \
        || errore "in $(basename "$f") il numero di etichette non torna."
    grep -q -E "^[[:space:]]*menuentry '[^']* ${versione//./[.]}'" "$f" \
        || errore "in $(basename "$f") non trovo voci con la versione ${versione}."
    inserisci_colori_grub "$f"
}
for f in grub-efi.cfg grub-bios.cfg grub-efiboot.cfg; do
    ritocca_grub "$lavoro/$f"
done
mcopy -o -i "$lavoro/efiboot.img" "$lavoro/grub-efiboot.cfg" ::/EFI/BOOT/grub.cfg
# mcopy scrive il file nuovo e lascia il contenuto del vecchio nei cluster
# liberati: si riempiono di zeri tutti i cluster liberi, con un file temporaneo
# grande quanto lo spazio libero.
liberi="$(mdir -i "$lavoro/efiboot.img" :: \
    | awk '/ bytes free$/ { s = ""; for (i = 1; i <= NF - 2; i++) s = s $i; print s }')"
[[ $liberi =~ ^[0-9]+$ ]] || errore "non riesco a leggere lo spazio libero di efiboot.img."
if (( liberi > 0 )); then
    head -c "$liberi" /dev/zero > "$lavoro/zeri"
    mcopy -i "$lavoro/efiboot.img" "$lavoro/zeri" ::/ZERI
    mdel -i "$lavoro/efiboot.img" ::/ZERI
    rm -f "$lavoro/zeri"
fi
if grep -a -q -F -- "$vecchia" "$lavoro/efiboot.img"; then
    errore "in efiboot.img è rimasta l'etichetta $vecchia."
fi

# product.img: archivio cpio (newc) compresso con gzip. L'initrd di Anaconda lo
# cerca in images/ sul disco dell'installatore e lo copia sopra la sua radice.
unsquashfs -q -n -d "$lavoro/stage2" "$lavoro/install.img" .buildstamp > /dev/null
[[ -s $lavoro/stage2/.buildstamp ]] || errore "install.img non contiene .buildstamp."
file_platform="$(unsquashfs -l "$lavoro/install.img" | sed -nE \
    's@^squashfs-root/(usr/lib64/python[^/]*/site-packages/pyanaconda/modules/storage/(platform\.py|__pycache__/platform\.[^/]+\.pyc))$@\1@p')" \
    || errore "non riesco a trovare platform.py in install.img."
percorsi_platform=()
while IFS= read -r percorso; do
    [[ $percorso != */platform.py ]] || percorsi_platform+=("$percorso")
done <<< "$file_platform"
(( ${#percorsi_platform[@]} == 1 )) \
    || errore "Anaconda è cambiato: la correzione va rivista (platform.py assente o duplicato in install.img)."
percorso_platform="${percorsi_platform[0]}"
pyc_platform=()
while IFS= read -r percorso; do
    if [[ $percorso == "${percorso_platform%/*}"/__pycache__/platform.*.pyc ]]; then
        pyc_platform+=("$percorso")
    fi
done <<< "$file_platform"
# La prima estrazione di .buildstamp ha già creato stage2.
unsquashfs -f -q -n -d "$lavoro/stage2" "$lavoro/install.img" \
    "$percorso_platform" "${pyc_platform[@]}" > /dev/null \
    || errore "non riesco a estrarre platform.py e il suo bytecode da install.img."
controlla_platform correggi "$lavoro/stage2/$percorso_platform"
install -D -m 644 "$lavoro/stage2/$percorso_platform" "$lavoro/product/$percorso_platform"
# Un .pyc unchecked-hash farebbe usare il bytecode vecchio e ignorare il sorgente corretto.
python3 -I - "$lavoro" "$percorso_platform" "${pyc_platform[@]}" <<'PY'
import os
from pathlib import Path
import sys

lavoro, percorso, *bytecode = sys.argv[1:]
date_pyc = set()
for nome in bytecode:
    try:
        with (Path(lavoro) / "stage2" / nome).open("rb") as file:
            intestazione = file.read(16)
    except OSError as causa:
        sys.exit(f"Non riesco a leggere il bytecode estratto da install.img: {nome} ({causa}).")
    if len(intestazione) != 16:
        sys.exit(f"Intestazione .pyc incompleta in install.img: {nome}.")
    flags = int.from_bytes(intestazione[4:8], "little")
    if flags & 1 and not flags & 2:
        sys.exit(f"Bytecode unchecked-hash in install.img: {nome} ignorerebbe la correzione di platform.py.")
    if not flags & 1:
        date_pyc.add(int.from_bytes(intestazione[8:12], "little"))

# La sostituzione lascia invariata la dimensione: la data deve essere diversa.
sorgente = Path(lavoro) / "product" / percorso
stato = sorgente.stat()
data = int(stato.st_mtime)
while (data & 0xFFFFFFFF) in date_pyc:
    data -= 1
if data != int(stato.st_mtime):
    os.utime(sorgente, (stato.st_atime, data))
PY
install -d -m 755 "$lavoro/product/usr/share/anaconda/pixmaps"
sed -E "s/^(version[[:space:]]*=[[:space:]]*).*/\1${versione_interfaccia}/" \
    "$lavoro/stage2/.buildstamp" > "$lavoro/product/.buildstamp"
grep -q -x -F "version = ${versione_interfaccia}" "$lavoro/product/.buildstamp" \
    || errore "non sono riuscito a mettere la versione in .buildstamp."
for f in "${pixmaps[@]}"; do
    install -m 644 "$grafica/$f" "$lavoro/product/usr/share/anaconda/pixmaps/$f"
done
(cd "$lavoro/product" && find . -mindepth 1 | LC_ALL=C sort | cpio --quiet -o -H newc -R 0:0) \
    | gzip -9n > "$lavoro/product.img"
chmod 644 "$lavoro"/grub-*.cfg "$lavoro/efiboot.img" "$lavoro/product.img"

# Nuova ISO. "replay" rifà l'avvio della ISO originale (MBR di GRUB, GPT,
# El Torito BIOS ed EFI) e va dato dopo le modifiche ai file; dopo il replay
# vengono l'etichetta e la partizione EFI aggiunta, rifatta dal nuovo
# efiboot.img (il replay rimetterebbe quella della ISO originale).
# L'avviso "-volid text does not comply to ISO 9660 / ECMA 119 rules" è atteso:
# anche l'etichetta di Fedora ha minuscole e trattini.
tipo_esp=28732ac11ff8d211ba4b00a0c93ec93b
rm -f "$lavoro/nuova.iso"
xorriso -report_about WARNING -indev "$originale" -outdev "$lavoro/nuova.iso" \
    -map "$lavoro/grub-efi.cfg" /EFI/BOOT/grub.cfg \
    -map "$lavoro/grub-bios.cfg" /boot/grub2/grub.cfg \
    -map "$lavoro/efiboot.img" /images/efiboot.img \
    -map "$lavoro/product.img" /images/product.img \
    -boot_image any replay \
    -volid "$etichetta" \
    -append_partition 2 "$tipo_esp" "$lavoro/efiboot.img"

echo "Controlli sulla ISO nuova:"
rapporto="$(xorriso -indev "$lavoro/nuova.iso" -report_el_torito as_mkisofs 2> /dev/null)"
echo "$rapporto" | sed 's/^/    /'
grep -q -F -- "-V '$etichetta'" <<< "$rapporto" || errore "etichetta del volume sbagliata."
grep -q -F -- "-b '/images/eltorito.img'" <<< "$rapporto" || errore "manca l'avvio El Torito per BIOS."
grep -q -F -- "-e '--interval:appended_partition_2" <<< "$rapporto" \
    || errore "manca l'avvio El Torito per EFI dalla partizione aggiunta."
regex="-append_partition 2 ${tipo_esp} --interval:local_fs:([0-9]+)d-([0-9]+)d::"
[[ $rapporto =~ $regex ]] || errore "manca la partizione EFI aggiunta."
inizio=$(( BASH_REMATCH[1] * 512 ))
dimensione=$(( (BASH_REMATCH[2] - BASH_REMATCH[1] + 1) * 512 ))
(( dimensione == $(stat -c %s "$lavoro/efiboot.img") )) \
    || errore "la partizione EFI aggiunta ha una dimensione diversa da efiboot.img."
cmp -s -i "$inizio:0" -n "$dimensione" "$lavoro/nuova.iso" "$lavoro/efiboot.img" \
    || errore "la partizione EFI aggiunta non è il nuovo efiboot.img."
[[ $rapporto =~ appended_partition_2_start_([0-9]+)s_size_([0-9]+)d ]] \
    || errore "non trovo la posizione dell'immagine EFI di El Torito."
(( BASH_REMATCH[1] * 2048 == inizio )) \
    || errore "l'immagine EFI di El Torito non è la partizione aggiunta."
echo "  ok  partizione EFI aggiunta = efiboot.img ritoccato, ed è l'immagine EFI di El Torito"

# Tabella El Torito: voci uguali all'originale (piattaforma, emulazione,
# dimensione caricata: 40960 settori per EFI, che il firmware UEFI usa come
# dimensione del disco EFI); cambia solo la posizione (LBA).
voci_eltorito() {
    xorriso -indev "$1" -report_el_torito plain 2> /dev/null \
        | awk '/^El Torito boot img :/ { print $6, $7, $8, $9, $10, $11, $12 }'
}
voci_originale="$(voci_eltorito "$originale")"
voci_nuova="$(voci_eltorito "$lavoro/nuova.iso")"
[[ -n $voci_nuova && $voci_nuova == "$voci_originale" ]] \
    || errore "tabella El Torito diversa dall'originale: \"$voci_nuova\" invece di \"$voci_originale\"."
echo "  ok  tabella El Torito come l'originale ($(tr '\n' ';' <<< "$voci_nuova"))"

xorriso -report_about WARNING -osirrox on -indev "$lavoro/nuova.iso" \
    -extract /EFI/BOOT/grub.cfg "$lavoro/verifica-efi.cfg" \
    -extract /boot/grub2/grub.cfg "$lavoro/verifica-bios.cfg" \
    -extract /images/efiboot.img "$lavoro/verifica-efiboot.img" \
    -extract /images/product.img "$lavoro/verifica-product.img"
cmp -s "$lavoro/verifica-efi.cfg" "$lavoro/grub-efi.cfg" || errore "EFI/BOOT/grub.cfg diverso."
cmp -s "$lavoro/verifica-bios.cfg" "$lavoro/grub-bios.cfg" || errore "boot/grub2/grub.cfg diverso."
cmp -s "$lavoro/verifica-efiboot.img" "$lavoro/efiboot.img" || errore "images/efiboot.img diverso."
python3 -I "$(dirname -- "${BASH_SOURCE[0]}")/../controlla-buildstamp.py" \
    "$lavoro/verifica-product.img" "$versione_interfaccia" \
    || errore "images/product.img: .buildstamp senza versione $versione_interfaccia."
gzip -dc "$lavoro/verifica-product.img" \
    | cpio --quiet -i --to-stdout -- "$percorso_platform" \
        > "$lavoro/verifica-platform.py" \
    || errore "non riesco a estrarre platform.py da images/product.img nella ISO nuova."
cmp -s "$lavoro/verifica-platform.py" "$lavoro/product/$percorso_platform" \
    || errore "platform.py assente o diverso in images/product.img nella ISO nuova."
controlla_platform verifica "$lavoro/verifica-platform.py"
cmp -s "$lavoro/verifica-product.img" "$lavoro/product.img" || errore "images/product.img diverso."
echo "  ok  grub.cfg, efiboot.img e product.img nella ISO nuova"
gzip -dc "$lavoro/verifica-product.img" | cpio --quiet -t | sed 's/^/        /'

[[ "$(blkid -p -o value -s LABEL "$lavoro/nuova.iso")" == "$etichetta" ]] \
    || errore "blkid non vede l'etichetta $etichetta (l'installatore cerca il disco per etichetta)."
echo "  ok  blkid: LABEL=$etichetta"
residui="$(grep -a -b -o -F -- "$vecchia" "$lavoro/nuova.iso" | cut -d: -f1 | head -n 5 | tr '\n' ' ' || true)"
[[ -z $residui ]] || errore "nella ISO nuova è rimasta l'etichetta $vecchia (byte $residui)."
echo "  ok  nessuna traccia di $vecchia"

implantisomd5 --force "$lavoro/nuova.iso" > /dev/null
checkisomd5 "$lavoro/nuova.iso" > /dev/null || errore "la somma MD5 impiantata non torna."
echo "  ok  somma MD5 impiantata e verificata con checkisomd5"

mv -f "$lavoro/nuova.iso" "$nuova"
echo "ISO ritoccata: $nuova"
