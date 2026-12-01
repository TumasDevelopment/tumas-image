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
install -Dm644 "$ARTWORK/icons/hicolor/256x256/apps/tumas-os.png" /usr/share/pixmaps/tumas-os.png
install -d /usr/share/fonts/public-sans
install -m644 "$ARTWORK/fonts/public-sans/"*.ttf /usr/share/fonts/public-sans/
install -Dm644 "$ARTWORK/fonts/public-sans/OFL.txt" /usr/share/licenses/tumas-public-sans/OFL.txt
gtk-update-icon-cache -f /usr/share/icons/hicolor || true
fc-cache -f

### 5. Aspetto di Plasma: look-and-feel "Tumas IT", copiato da quello di Fedora
LNF=/usr/share/plasma/look-and-feel/org.tumas.tumasit.desktop
cp -a /usr/share/plasma/look-and-feel/org.fedoraproject.fedora.desktop "$LNF"
rm -rf "$LNF/contents/previews"
grep -rlE 'start-here-kde-fedora|fedora-logo-icon' "$LNF" \
    | xargs -r sed -i -E 's/start-here-kde-fedora|fedora-logo-icon/tumas-os/g'
# Icona del menu Start: gli script di Fedora mettono l'icona generica
# "start-here", che con generic-logos è un hot dog segnaposto. Usiamo il logo.
sed -i 's/writeConfig("icon", "start-here")/writeConfig("icon", "tumas-os")/' \
    "$LNF"/contents/plasmoidsetupscripts/*.js
grep -q 'writeConfig("icon", "tumas-os")' "$LNF/contents/plasmoidsetupscripts/org.kde.plasma.kickoff.js"
cat > "$LNF/metadata.json" << 'EOF'
{
    "KPackageStructure": "Plasma/LookAndFeel",
    "KPlugin": {
        "Authors": [{ "Name": "Tumas Development" }],
        "Description": "Tema Tumas IT di Tumas OS",
        "Id": "org.tumas.tumasit.desktop",
        "License": "GPLv2+",
        "Name": "Tumas IT",
        "Website": "https://tumas.net"
    }
}
EOF
cat > "$LNF/contents/defaults" << 'EOF'
[kdeglobals][KDE]
widgetStyle=Breeze

[kdeglobals][General]
ColorScheme=TumasITScuro

[kdeglobals][Icons]
Theme=breeze-dark

[plasmarc][Theme]
name=default

[Wallpaper]
Image=TumasIT

[kcminputrc][Mouse]
cursorTheme=breeze_cursors

[kwinrc][org.kde.kdecoration2]
library=org.kde.breeze
theme=Breeze

[ksplashrc][KSplash]
Theme=org.kde.breeze.desktop
EOF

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
Theme=breeze-dark

[KDE]
LookAndFeelPackage=org.tumas.tumasit.desktop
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
