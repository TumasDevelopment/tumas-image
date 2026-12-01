#!/bin/bash
# Costruzione di Tumas OS sopra Fedora Kinoite.
# Gira durante la build del container. In /ctx ci sono build_files, system_files
# e la grafica (/ctx/artwork, con i file generati in /ctx/artwork/generata).

set -ouex pipefail

ARTWORK=/ctx/artwork
VERSIONE_TUMAS="0.1"
DATA_BUILD="$(date -u +%Y%m%d)"

### 1. File di sistema del repository
cp -avf /ctx/system_files/. /

### 2. Pacchetti
# Loghi generici al posto di quelli Fedora, come chiedono le linee guida sui
# marchi Fedora per i sistemi derivati. Entrambi forniscono "system-logos".
dnf5 -y swap fedora-logos generic-logos
# Font del terminale (Public Sans, font dell'interfaccia, arriva da tumas-artwork).
dnf5 -y install jetbrains-mono-fonts-all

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
# Icona del menu Start: il logo della palette.
grep -rlE 'start-here-kde-fedora|fedora-logo-icon' "$LNF" \
    | xargs -r sed -i -E 's/start-here-kde-fedora|fedora-logo-icon/tumas-os/g'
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

### 8. Pulizia
dnf5 clean all
# Stato di dnf che non deve finire nell'immagine (segnalato da bootc container lint).
rm -rf /run/dnf /var/lib/dnf/repos
