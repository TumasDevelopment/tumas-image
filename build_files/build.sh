#!/bin/bash
# Costruzione di Tumas OS sopra Fedora Kinoite.
# Gira durante la build del container. In /ctx ci sono build_files, system_files
# e la grafica (/ctx/artwork, con i file generati in /ctx/artwork/generata).
# VERSIONE_TUMAS e DATA_BUILD arrivano dal Containerfile (argomenti di build).

set -ouex pipefail

ARTWORK=/ctx/artwork
VERSIONE_TUMAS="${VERSIONE_TUMAS:-0.1}"
DATA_BUILD="${DATA_BUILD:-sviluppo}"

### 1. Pacchetti
# Loghi generici al posto di quelli Fedora, come chiedono le linee guida sui
# marchi Fedora per i sistemi derivati. Entrambi forniscono "system-logos".
dnf5 -y swap fedora-logos generic-logos
# Font del terminale (Public Sans, font dell'interfaccia, arriva da tumas-artwork).
dnf5 -y install jetbrains-mono-fonts-all
# Flathub è la sorgente di applicazioni di Tumas OS. Il file del remoto viene da
# quello di Fedora (stessa chiave GPG di Flathub), senza la riga del filtro.
install -d /usr/share/tumas/flatpak
grep -v '^Filter=' /usr/lib/fedora-third-party/conf.d/fedora-flathub.flatpakrepo \
    > /usr/share/tumas/flatpak/flathub.flatpakrepo
grep -q '^GPGKey=' /usr/share/tumas/flatpak/flathub.flatpakrepo
# Pagine di Fedora nel Centro di benvenuto ("Benvenuti in Fedora!" e repository
# di terze parti): al loro posto c'è la pagina di Tumas OS in system_files.
dnf5 -y remove plasma-welcome-fedora

### 2. File di sistema del repository (dopo i pacchetti, così nessuna rimozione li cancella)
cp -avf /ctx/system_files/. /

### 3. Identità del sistema (os-release)
# ID e VERSION_ID restano "fedora" e "45": li usano dnf, bootc-image-builder e
# altri strumenti. Cambia solo ciò che vede l'utente.
sed -i \
    -e 's|^NAME=.*|NAME="Tumas OS"|' \
    -e "s|^VERSION=.*|VERSION=\"${VERSIONE_TUMAS} Alpha (Standard)\"|" \
    -e "s|^PRETTY_NAME=.*|PRETTY_NAME=\"Tumas OS ${VERSIONE_TUMAS} Alpha\"|" \
    -e 's|^ANSI_COLOR=.*|ANSI_COLOR="0;38;2;238;22;120"|' \
    -e 's|^LOGO=.*|LOGO=tumas-os|' \
    -e 's|^DEFAULT_HOSTNAME=.*|DEFAULT_HOSTNAME="tumas"|' \
    -e 's|^HOME_URL=.*|HOME_URL="https://tumas.net"|' \
    -e 's|^DOCUMENTATION_URL=.*|DOCUMENTATION_URL="https://tumas.net"|' \
    -e 's|^SUPPORT_URL=.*|SUPPORT_URL="https://tumas.it"|' \
    -e 's|^BUG_REPORT_URL=.*|BUG_REPORT_URL="https://tumas.net"|' \
    -e 's|^VARIANT=.*|VARIANT="Standard"|' \
    /usr/lib/os-release
{
    echo "IMAGE_ID=tumas-os"
    echo "IMAGE_VERSION=${VERSIONE_TUMAS}.${DATA_BUILD}"
} >> /usr/lib/os-release

### 4. Grafica: loghi, icone, font, schemi colore, sfondi
install -d /usr/share/tumas
cp -a "$ARTWORK/logos" /usr/share/tumas/logos
install -m644 "$ARTWORK/generata/palettes.json" /usr/share/tumas/palettes.json
cp -a "$ARTWORK/generata/color-schemes/." /usr/share/color-schemes/
cp -a "$ARTWORK/generata/wallpapers/." /usr/share/wallpapers/
cp -a "$ARTWORK/icons/." /usr/share/icons/
# Temi di icone delle palette (Breeze con il logo della palette come "tumas-os").
cp -a "$ARTWORK/generata/icons/." /usr/share/icons/
# Schemi colore di Konsole, uno per palette e variante.
install -d /usr/share/konsole
cp -a "$ARTWORK/generata/konsole/." /usr/share/konsole/
install -Dm644 "$ARTWORK/icons/hicolor/256x256/apps/tumas-os.png" /usr/share/pixmaps/tumas-os.png
install -d /usr/share/fonts/public-sans
install -m644 "$ARTWORK/fonts/public-sans/"*.ttf /usr/share/fonts/public-sans/
install -Dm644 "$ARTWORK/fonts/public-sans/OFL.txt" /usr/share/licenses/tumas-public-sans/OFL.txt
gtk-update-icon-cache -f /usr/share/icons/hicolor || true
for tema in "$ARTWORK"/generata/icons/*/; do
    gtk-update-icon-cache -f "/usr/share/icons/$(basename "$tema")"
done
fc-cache -f

### 5. Aspetto di Plasma: un tema globale (look-and-feel) per palette e variante
# Ognuno parte da quello di Fedora (pannello, menu, script dei widget) e prende
# da tumas-artwork le parti legate alla palette: colori, icone col logo della
# palette, sfondo e schermata di avvio. Cambiando tema globale cambia tutto
# insieme, compreso il logo del pulsante Start.
BASE_LNF=/usr/share/plasma/look-and-feel/org.fedoraproject.fedora.desktop
for generato in "$ARTWORK"/generata/look-and-feel/org.tumas.*.desktop; do
    LNF="/usr/share/plasma/look-and-feel/$(basename "$generato")"
    cp -a "$BASE_LNF" "$LNF"
    rm -rf "$LNF/contents/previews"
    grep -rlE 'start-here-kde-fedora|fedora-logo-icon' "$LNF" \
        | xargs -r sed -i -E 's/start-here-kde-fedora|fedora-logo-icon/tumas-os/g'
    # Icona del menu Start: gli script di Fedora mettono l'icona generica
    # "start-here", che con generic-logos è un hot dog segnaposto. Usiamo il logo.
    sed -i 's/writeConfig("icon", "start-here")/writeConfig("icon", "tumas-os")/' \
        "$LNF"/contents/plasmoidsetupscripts/*.js
    grep -q 'writeConfig("icon", "tumas-os")' "$LNF/contents/plasmoidsetupscripts/org.kde.plasma.kickoff.js"
    # Pannello di Tumas OS (system_files/usr/share/plasma/layout-templates).
    sed -i 's/loadTemplate("org.kde.plasma.desktop.defaultPanel")/loadTemplate("org.tumas.desktop.pannello")/' \
        "$LNF/contents/layouts/org.kde.plasma.desktop-layout.js"
    grep -q 'org.tumas.desktop.pannello' "$LNF/contents/layouts/org.kde.plasma.desktop-layout.js"
    # metadata.json, contents/defaults e contents/splash della palette.
    rm -rf "$LNF/contents/splash"
    cp -a "$generato/." "$LNF/"
    # Sfondo della palette. Plasma 6.8 non applica [Wallpaper] di contents/defaults
    # (KLookAndFeelManager::save: "Currently managed together within the DesktopLayout
    # content"), quindi lo imposta il layout: vale per il primo accesso e per chi
    # applica il tema con il layout. Senza #light o #dark Plasma sceglie da solo
    # le immagini chiare o scure in base allo schema di colori.
    SFONDO="$(sed -n 's/^Image=//p' "$generato/contents/defaults")"
    test -f "/usr/share/wallpapers/$SFONDO/metadata.json"
    cat >> "$LNF/contents/layouts/org.kde.plasma.desktop-layout.js" << EOF

// Tumas OS: sfondo della palette su tutti i desktop.
for (var k = 0; k < desktopsArray.length; k++) {
    desktopsArray[k].currentConfigGroup = ["Wallpaper", "org.kde.image", "General"];
    desktopsArray[k].writeConfig("Image", "file:///usr/share/wallpapers/$SFONDO/");
}
EOF
done
test -d /usr/share/plasma/look-and-feel/org.tumas.tumasitscuro.desktop
# I temi globali di Fedora (Fedora, Fedora Dark, Fedora Light) servivano solo come
# base. Il pacchetto resta, perché plasma-workspace lo richiede, ma i temi si tolgono:
# su Tumas OS mostrerebbero lo sfondo di Fedora e l'icona segnaposto di generic-logos
# sul pulsante Start. In Impostazioni → Tema globale restano Breeze e i temi Tumas.
# Nessun file di configurazione li nomina (kde-settings, /etc/xdg, Plasma Login).
rm -rf /usr/share/plasma/look-and-feel/org.fedoraproject.fedora*.desktop

### 5b. Terminale: profilo Konsole "Tumas", predefinito per tutti gli utenti
cat > /usr/share/konsole/Tumas.profile << 'EOF'
[Appearance]
ColorScheme=TumasITScuro

[General]
Name=Tumas
Parent=FALLBACK/
EOF
install -d /etc/xdg
cat > /etc/xdg/konsolerc << 'EOF'
[Desktop Entry]
DefaultProfile=Tumas.profile
EOF

### 5c. Schermata di accesso (Plasma Login) e procedura del primo avvio
# Lo sfondo predefinito di Fedora ("Default", "Fedora") diventa quello di Tumas IT:
# lo usano la schermata di accesso (/usr/lib/plasmalogin/defaults.conf punta a
# /usr/share/wallpapers/Fedora/) e le sessioni senza un tema Tumas.
ln -sfn TumasIT /usr/share/wallpapers/Default
sed -i 's|/usr/share/wallpapers/Fedora/|/usr/share/wallpapers/TumasIT/|g' /usr/lib/plasmalogin/defaults.conf
grep -q 'wallpapers/TumasIT/' /usr/lib/plasmalogin/defaults.conf
# La schermata di accesso legge le impostazioni di KDE solo da /etc/xdg, non dal
# profilo di kde-settings: le stesse impostazioni predefinite (tema globale,
# colori, font) arrivano anche lì.
install -d /etc/xdg
ln -sfn /usr/share/kde-settings/kde-profile/default/xdg/kdeglobals /etc/xdg/kdeglobals

### 5d. Avvio grafico (Plymouth) con il logo di Tumas OS
# Tema "tumas" sul modulo two-step di Plymouth: logo al centro e indicatore di
# attesa sotto, sullo sfondo della palette predefinita. Le immagini dell'indicatore
# e dei campi password (dischi cifrati) vengono dal tema "spinner" di Plymouth.
# Il tema sta nell'initramfs, quindi è uno solo per tutto il sistema.
PLY=/usr/share/plymouth/themes/tumas
install -d "$PLY"
cp -a /usr/share/plymouth/themes/spinner/throbber-*.png "$PLY/"
for immagine in bullet capslock entry keyboard keymap-render lock; do
    cp -a "/usr/share/plymouth/themes/spinner/$immagine.png" "$PLY/"
done
install -m644 "$ARTWORK/icons/hicolor/128x128/apps/tumas-os.png" "$PLY/watermark.png"
cat > "$PLY/tumas.plymouth" << 'EOF'
[Plymouth Theme]
Name=Tumas OS
Description=Avvio di Tumas OS: logo e indicatore di attesa
ModuleName=two-step

[two-step]
Font=Public Sans 12
TitleFont=Public Sans Light 30
ImageDir=/usr/share/plymouth/themes/tumas
DialogHorizontalAlignment=.5
DialogVerticalAlignment=.382
TitleHorizontalAlignment=.5
TitleVerticalAlignment=.382
HorizontalAlignment=.5
VerticalAlignment=.75
WatermarkHorizontalAlignment=.5
WatermarkVerticalAlignment=.5
Transition=none
TransitionDuration=0.0
BackgroundStartColor=0x07000E
BackgroundEndColor=0x07000E
ProgressBarBackgroundColor=0x12021F
ProgressBarForegroundColor=0x3FBFD6
MessageBelowAnimation=true

[boot-up]
UseEndAnimation=false

[shutdown]
UseEndAnimation=false

[reboot]
UseEndAnimation=false
EOF
plymouth-set-default-theme tumas
# Argomenti del kernel per l'avvio grafico, applicati da bootc a installazioni
# e aggiornamenti.
install -d /usr/lib/bootc/kargs.d
cat > /usr/lib/bootc/kargs.d/10-tumas-avvio.toml << 'EOF'
kargs = ["rhgb", "quiet"]
EOF
# Nuovo initramfs con il tema di avvio (come fanno le immagini di Universal Blue).
# /root è un link a var/roothome, che nel container non esiste: senza la cartella
# dracut non riesce a copiare /root ("installing '/root' to '/root'"). Sul sistema
# installato /var/roothome la crea tmpfiles, quindi dopo dracut si toglie.
KVER="$(ls /usr/lib/modules)"
test "$(echo "$KVER" | wc -l)" -eq 1
install -d -m 0700 /var/roothome
dracut --no-hostonly --kver "$KVER" --reproducible --zstd --add ostree \
    -f "/usr/lib/modules/$KVER/initramfs.img"
rmdir /var/roothome
chmod 0600 "/usr/lib/modules/$KVER/initramfs.img"

### 6. Impostazioni predefinite di KDE (i file di kde-settings di Fedora)
cat > /usr/share/kde-settings/kde-profile/default/xdg/kdeglobals << 'EOF'
[General]
ColorScheme=TumasITScuro
fixed=JetBrains Mono,10,-1,5,50,0,0,0,0,0
font=Public Sans,10,-1,5,50,0,0,0,0,0
menuFont=Public Sans,10,-1,5,50,0,0,0,0,0
smallestReadableFont=Public Sans,8,-1,5,50,0,0,0,0,0
toolBarFont=Public Sans,9,-1,5,50,0,0,0,0,0

[Icons]
Theme=TumasITScuro

[KDE]
DefaultDarkLookAndFeel=org.tumas.tumasitscuro.desktop
DefaultLightLookAndFeel=org.tumas.tumasitchiaro.desktop
LookAndFeelPackage=org.tumas.tumasitscuro.desktop
SingleClick=false
widgetStyle=Breeze

[WM]
activeFont=Public Sans,10,-1,5,57,0,0,0,0,0
EOF
sed -i \
    -e 's/^\(font\|menuFont\|toolBarFont\|smallestReadableFont\)=Noto Sans,/\1=Public Sans,/' \
    -e 's/^fixed=Noto Sans Mono,/fixed=JetBrains Mono,/' \
    /usr/share/kde-settings/kde-profile/default/share/config/kdeglobals

### 7. Servizi
systemctl enable podman.socket
systemctl enable tumas-flathub.service

### 8. Pulizia
dnf5 clean all
# Stato di dnf che non deve finire nell'immagine (segnalato da bootc container lint).
rm -rf /run/dnf /var/lib/dnf/repos
