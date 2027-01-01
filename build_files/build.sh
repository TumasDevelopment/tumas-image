#!/bin/bash
# Costruzione di Tumas OS sopra Fedora Kinoite.
# Gira durante la build del container. In /ctx ci sono build_files, system_files
# e la grafica (/ctx/artwork, con i file generati in /ctx/artwork/generata).
# VERSIONE_TUMAS e DATA_BUILD arrivano dal Containerfile (argomenti di build).

set -ouex pipefail

ARTWORK=/ctx/artwork
VERSIONE_TUMAS="${VERSIONE_TUMAS:-0.5.7}"
DATA_BUILD="${DATA_BUILD:-sviluppo}"

# INIZIO UNIFORMITA
controlla_uniformita_famiglia() {
    local prefisso=$1 esclusioni=$2 pacchetti versioni
    pacchetti=$(rpm -qa --qf '%{NAME} %{VERSION}\n' | awk -v p="$prefisso" -v e="$esclusioni" '
        BEGIN {
            n = split(e, nomi, " ")
            for (i = 1; i <= n; i++) esclusi[nomi[i]] = 1
        }
        index($1, p) == 1 && !($1 in esclusi)
    ' | LC_ALL=C sort) || return 1
    versioni=$(awk '{ print $2 }' <<< "$pacchetti" | LC_ALL=C sort -u) || return 1
    if [[ "$versioni" == *$'\n'* ]]; then
        printf 'ERRORE: versioni diverse nella famiglia %s\n%s\n' "$prefisso" "$pacchetti" >&2
        return 1
    fi
    return 0
}
# FINE UNIFORMITA

# Questo controllo avrebbe fermato la 0.5.3 del 12/12/2026: parte dei pacchetti
# kf6-* era alla 6.33 e il resto alla 6.32. libKF6KIOWidgets 6.33 chiedeva
# un simbolo presente solo in kf6-kcoreaddons 6.33.
controlla_simboli() {
    local oggetto output esito=0
    for oggetto in /usr/lib64/libKF6*.so.6 /usr/lib64/libQt6*.so.6 \
        /usr/lib64/libPlasma*.so.6 /usr/lib64/libkworkspace6.so.6 \
        /usr/libexec/plasma-login-greeter /usr/bin/plasma-login-wallpaper \
        /usr/bin/plasmashell /usr/bin/kwin_wayland /usr/bin/systemsettings \
        /usr/bin/dolphin /usr/bin/konsole /usr/bin/tumas-center /usr/bin/tumas-benvenuto; do
        [[ -e "$oggetto" ]] || continue
        output=$(LC_ALL=C ldd -r "$oggetto" 2>&1) || :
        if grep -E 'undefined symbol|not found' <<< "$output" >&2; then
            esito=1
        fi
    done
    return "$esito"
}

### 1. Pacchetti
PREFISSI_FAMIGLIE=(kf6- qt6-)
ALLINEA=/ctx/pacchetti-da-allineare.txt
if [[ -s "$ALLINEA" ]]; then
    mapfile -t voci_da_allineare < "$ALLINEA"
    printf 'Allineamento di %d voci alle versioni dello stadio center\n' "${#voci_da_allineare[@]}"
    printf '  %s\n' "${voci_da_allineare[@]}"
    dnf5 -y install "${voci_da_allineare[@]}"
    # Le librerie della stessa famiglia devono avere una sola versione. L'elenco
    # dello stadio center indica quali famiglie sono cambiate, ma è parziale.
    for prefisso in "${PREFISSI_FAMIGLIE[@]}"; do
        for voce in "${voci_da_allineare[@]}"; do
            if [[ "$voce" == "$prefisso"* ]]; then
                dnf5 -y upgrade "${prefisso}*"
                break
            fi
        done
    done
    # Nella voce NEVRA il nome precede -<epoch>:. Verifica il nome, perché
    # l'aggiornamento della famiglia può aver installato una versione più nuova.
    for voce in "${voci_da_allineare[@]}"; do
        if [[ ! "$voce" =~ ^(.+)-[0-9]+:[^-]+-[^-]+\.[^.]+$ ]]; then
            echo "ERRORE: impossibile estrarre il nome del pacchetto dalla voce NEVRA $voce" >&2
            exit 1
        fi
        nome=${BASH_REMATCH[1]}
        if ! rpm -q "$nome" > /dev/null; then
            echo "ERRORE: il pacchetto $nome non è installato" >&2
            exit 1
        fi
    done
    # kf6-kirigami-addons ha una numerazione propria.
    if ! controlla_uniformita_famiglia kf6- kf6-kirigami-addons; then
        exit 1
    fi
fi

# Loghi generici al posto di quelli Fedora, come chiedono le linee guida sui
# marchi Fedora per i sistemi derivati. Entrambi forniscono "system-logos".
dnf5 -y swap fedora-logos generic-logos
# Font del terminale (Public Sans, font dell'interfaccia, arriva da tumas-artwork).
# Il tema Plymouth script usa il plugin per mostrare in italiano la richiesta della passphrase.
# Il plugin GStreamer per OpenH264 non contiene il codec.
dnf5 -y install jetbrains-mono-fonts-all plymouth-plugin-script gstreamer1-plugin-openh264
# Wine e font metricamente compatibili con Calibri e Cambria.
# wine-core x86_64 include WoW64 per i programmi a 32 bit: i pacchetti i686
# non servono e il metapacchetto wine li trascinerebbe nell'immagine.
# wine-desktop aggiungerebbe voci di menu e assocerebbe gli .exe a Wine anziché a tumas compat.
# wine-dxvk con i pacchetti dxgi, d3d9 e d3d10 traduce Direct3D 9, 10 e 11
# in Vulkan, steam-devices fornisce le regole udev per i controller, gamemode
# applica ottimizzazioni durante il gioco e vulkan-tools fornisce vulkaninfo.
dnf5 -y install --setopt=install_weak_deps=False \
    wine-core wine-common wine-mono mingw32-wine-gecko mingw64-wine-gecko \
    google-carlito-fonts google-crosextra-caladea-fonts \
    wine-dxvk wine-dxvk-dxgi wine-dxvk-d3d9 wine-dxvk-d3d10 \
    steam-devices gamemode vulkan-tools
# VKD3D-Proton traduce Direct3D 12 in Vulkan. Si aggiorna a mano: cambiare
# versione, URL e impronte SHA256 di archivio e licenza, poi ricostruire.
VKD3D_PROTON_VERSIONE=3.2
VKD3D_PROTON_URL=https://github.com/HansKristian-Work/vkd3d-proton/releases/download/v3.2/vkd3d-proton-3.2.tar.zst
VKD3D_PROTON_SHA256=48c7bec7ce0846d045d97998a66a9d1a34bc7643ef6dae75a3cb81e810d08d9b
VKD3D_PROTON_LICENZA_URL=https://raw.githubusercontent.com/HansKristian-Work/vkd3d-proton/v3.2/LICENSE
VKD3D_PROTON_LICENZA_SHA256=dc626520dcd53a22f727af3ee42c770e56c97a64fe3adb063799d8ab032fe551
VKD3D_PROTON_TMP=$(mktemp -d)
VKD3D_PROTON_ARCHIVIO="$VKD3D_PROTON_TMP/vkd3d-proton-$VKD3D_PROTON_VERSIONE.tar.zst"
VKD3D_PROTON_LICENZA="$VKD3D_PROTON_TMP/LICENSE"
curl -fsSL --retry 3 "$VKD3D_PROTON_URL" -o "$VKD3D_PROTON_ARCHIVIO"
curl -fsSL --retry 3 "$VKD3D_PROTON_LICENZA_URL" -o "$VKD3D_PROTON_LICENZA"
printf '%s  %s\n' "$VKD3D_PROTON_SHA256" "$VKD3D_PROTON_ARCHIVIO" | sha256sum -c
printf '%s  %s\n' "$VKD3D_PROTON_LICENZA_SHA256" "$VKD3D_PROTON_LICENZA" | sha256sum -c
mkdir "$VKD3D_PROTON_TMP/estratto"
tar --zstd -xf "$VKD3D_PROTON_ARCHIVIO" -C "$VKD3D_PROTON_TMP/estratto" \
    vkd3d-proton-3.2/x64/d3d12.dll vkd3d-proton-3.2/x64/d3d12core.dll
for nome in d3d12 d3d12core; do
    if [[ ! -f "/usr/lib64/wine-wow64/wine/x86_64-windows/$nome.dll" || \
        -L "/usr/lib64/wine-wow64/wine/x86_64-windows/$nome.dll" || \
        -e "/usr/lib64/wine-wow64/wine/x86_64-windows/wine-$nome.dll" || \
        -L "/usr/lib64/wine-wow64/wine/x86_64-windows/wine-$nome.dll" ]]; then
        echo "ERRORE: $nome.dll di Wine non è un file normale o wine-$nome.dll esiste già" >&2
        exit 1
    fi
    mv "/usr/lib64/wine-wow64/wine/x86_64-windows/$nome.dll" \
        "/usr/lib64/wine-wow64/wine/x86_64-windows/wine-$nome.dll"
    install -m 0644 "$VKD3D_PROTON_TMP/estratto/vkd3d-proton-3.2/x64/$nome.dll" \
        "/usr/lib64/wine-wow64/wine/x86_64-windows/vkd3d-proton-$nome.dll"
    printf 'Wine builtin DLL\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0' |
        dd of="/usr/lib64/wine-wow64/wine/x86_64-windows/vkd3d-proton-$nome.dll" bs=1 seek=64 conv=notrunc status=none
    ln -sT "/etc/alternatives/wine-$nome(x86-64)" \
        "/usr/lib64/wine-wow64/wine/x86_64-windows/$nome.dll"
done
for nome in dxgi d3d9 d3d10core d3d11 d3d12 d3d12core; do
    ln -sfnT "/usr/lib64/wine-wow64/wine/x86_64-windows/wine-$nome.dll" \
        "/etc/alternatives/wine-$nome(x86-64)"
done
install -D -m 0644 "$VKD3D_PROTON_LICENZA" /usr/share/licenses/vkd3d-proton/LICENSE
rm -rf "$VKD3D_PROTON_TMP"
# Remmina usa i plugin RDP e VNC per il desktop remoto verso i PC Windows.
# remmina-plugins-secret salva le password nel portafoglio tramite Secret Service.
# adcli e sssd-ad servono per realm join in un dominio Active Directory,
# oddjob-mkhomedir crea la home al primo accesso.
dnf5 -y install --setopt=install_weak_deps=False \
    remmina remmina-plugins-rdp remmina-plugins-vnc remmina-plugins-secret \
    adcli sssd-ad oddjob-mkhomedir

# WinBoat si aggiorna manualmente: cambiare versione, URL, nome dell'RPM e
# impronta SHA256, poi ricostruire l'immagine.
WINBOAT_VERSIONE=0.9.2
WINBOAT_URL=https://github.com/winboat-org/winboat/releases/download/v0.9.2/winboat-0.9.2-x86_64.rpm
WINBOAT_SHA256=748dd6cdffe860cf96fc9a1eb34ed8fb9aa035f02f16b385fb1bd97540a2bdf1
WINBOAT_RPM=/tmp/winboat-0.9.2-x86_64.rpm

# WinBoat usa podman-compose per gestire il container Windows.
dnf5 -y install --setopt=install_weak_deps=False podman-compose
curl -fsSL --retry 3 "$WINBOAT_URL" -o "$WINBOAT_RPM"
printf '%s  %s\n' "$WINBOAT_SHA256" "$WINBOAT_RPM" | sha256sum -c

# L'RPM scrive in /opt, che su bootc rimanda a /var/opt. I file del programma
# devono stare in /usr per essere aggiornati da bootc upgrade.
if ! opt_destinazione=$(readlink /opt); then
    echo "ERRORE: /opt deve essere un collegamento simbolico" >&2
    exit 1
fi
rm /opt
mkdir /opt
dnf5 -y install "$WINBOAT_RPM"
rm "$WINBOAT_RPM"
mv -T /opt/winboat /usr/lib/winboat
rmdir /opt
ln -sT "$opt_destinazione" /opt

ln -sfnT /usr/lib/winboat/winboat /usr/bin/winboat
sed -i -E 's@^Exec=/opt/winboat/winboat([[:blank:]]|$)@Exec=/usr/bin/winboat\1@' \
    /usr/share/applications/winboat.desktop
# I namespace utente di Fedora permettono di rimuovere il SUID dello scriptlet.
chmod 0755 /usr/lib/winboat/chrome-sandbox

# LibreOffice completo con integrazione KDE, interfaccia e guida in italiano.
dnf5 -y install --setopt=install_weak_deps=False \
    libreoffice libreoffice-kf6 libreoffice-langpack-it libreoffice-help-it

# Base porta con sé Firebird, che mette i suoi file in /var. Gli aggiornamenti
# bootc mantengono /var dei sistemi già installati. I file iniziali vanno quindi
# in /usr, da cui li copia systemd-tmpfiles.
install -d /usr/share/factory/var/lib
mv -T /var/lib/firebird /usr/share/factory/var/lib/firebird
rm -r /var/log/firebird

# Applicazioni per video, musica, immagini e PDF.
dnf5 -y install --setopt=install_weak_deps=False \
    haruna vlc gwenview okular

# Scanner e controllo ortografico. sane-backends, sane-airscan e ipp-usb
# sono già nell'immagine di base: manca l'app di scansione. I pacchetti *-it
# aggiungono i dizionari italiani a hunspell, hyphen e mythes.
dnf5 -y install --setopt=install_weak_deps=False \
    skanpage hunspell-it hyphen-it mythes-it

# Flathub è la sorgente di applicazioni di Tumas OS. Il file del remoto viene da
# quello di Fedora (stessa chiave GPG di Flathub), senza la riga del filtro.
install -d /usr/share/tumas/flatpak
grep -v '^Filter=' /usr/lib/fedora-third-party/conf.d/fedora-flathub.flatpakrepo \
    > /usr/share/tumas/flatpak/flathub.flatpakrepo
grep -q '^GPGKey=' /usr/share/tumas/flatpak/flathub.flatpakrepo
# Pacchetti con le mascotte e la grafica di KDE o di Fedora, che Tumas OS non usa:
# - plasma-welcome e plasma-welcome-fedora: Centro di benvenuto (pagine con
#   Konqi e con i riferimenti a KDE e a Fedora);
# - plasma-drkonqi: segnalatore di crash di KDE (immagini di Konqi);
# - plasma-workspace-wallpapers: raccolta di sfondi di KDE;
# - fedora-workstation-backgrounds: sfondi di Fedora Workstation.
# Nessuno trascina via altri pacchetti (provato con "dnf5 remove --assumeno").
dnf5 -y remove plasma-welcome plasma-welcome-fedora plasma-drkonqi \
    plasma-workspace-wallpapers fedora-workstation-backgrounds

# Con lib_t i programmi a 32 bit e i file .msi non partono in Wine WoW64.
# La regola usa /usr/lib perché file_contexts.subs_dist equipara /usr/lib64 a /usr/lib.
semanage fcontext -a -f f -t textrel_shlib_t '/usr/lib/wine-wow64/wine/.+-windows/.+'
semanage fcontext -a -t lib_t '/var/lib/tumas/openh264(/.*)?'

### 2. File di sistema del repository (dopo i pacchetti, così nessuna rimozione li cancella)
cp -avf /ctx/system_files/. /

# Imposta tumas compat come predefinito per i file Windows.
MIMEAPPS=/usr/share/applications/mimeapps.list
TIPI_MIME_WINDOWS=(application/x-ms-dos-executable application/x-msdownload application/x-msi)
sorgente_mimeapps=/dev/null
if [[ -e "$MIMEAPPS" ]]; then sorgente_mimeapps=$MIMEAPPS; fi
mimeapps_aggiornato=$(mktemp)
awk -F '[[:blank:]]*=' -v tipi="${TIPI_MIME_WINDOWS[*]}" '
    BEGIN {
        n = split(tipi, ordinati, " ")
        for (i = 1; i <= n; i++) windows[ordinati[i]] = 1
    }
    function scrivi_associazioni(   i) {
        for (i = 1; i <= n; i++) print ordinati[i] "=tumas-compat.desktop;"
    }
    /^[[:blank:]]*\[/ {
        nei_predefiniti = ($0 ~ /^[[:blank:]]*\[Default Applications\][[:space:]]*$/)
        print
        if (nei_predefiniti && !associazioni_scritte) {
            scrivi_associazioni()
            associazioni_scritte = 1
        }
        next
    }
    nei_predefiniti && NF > 1 {
        tipo = $1
        sub(/^[[:blank:]]+/, "", tipo)
        if (tipo in windows) next
    }
    { print }
    END {
        if (!associazioni_scritte) {
            if (NR) print ""
            print "[Default Applications]"
            scrivi_associazioni()
        }
    }
' "$sorgente_mimeapps" > "$mimeapps_aggiornato"
# Scrive attraverso un eventuale collegamento simbolico.
cat "$mimeapps_aggiornato" > "$MIMEAPPS"
rm "$mimeapps_aggiornato"

# Okular è il lettore di PDF. L'associazione serve anche fuori da KDE,
# dove altrimenti i PDF si aprirebbero con Draw.
mimeapps_pdf=$(mktemp)
awk '
    BEGIN { pdf = "application/pdf=org.kde.okular.desktop;" }
    /^[[:blank:]]*\[/ {
        if (nei_predefiniti && !pdf_scritto) {
            print pdf
            pdf_scritto = 1
        }
        nei_predefiniti = ($0 ~ /^[[:blank:]]*\[Default Applications\][[:space:]]*$/)
    }
    nei_predefiniti && /^[[:blank:]]*application\/pdf[[:blank:]]*=/ {
        if (!pdf_scritto) print pdf
        pdf_scritto = 1
        next
    }
    { print }
    END {
        if (!pdf_scritto) {
            if (!nei_predefiniti) print "[Default Applications]"
            print pdf
        }
    }
' "$MIMEAPPS" > "$mimeapps_pdf"
cat "$mimeapps_pdf" > "$MIMEAPPS"
rm "$mimeapps_pdf"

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
# Schemi colore del terminale Konsole, uno per palette e variante.
install -d /usr/share/konsole
install -m644 "$ARTWORK/generata/konsole/"*.colorscheme /usr/share/konsole/
test -f /usr/share/konsole/TumasITScuro.colorscheme
cp -a "$ARTWORK/generata/wallpapers/." /usr/share/wallpapers/
cp -a "$ARTWORK/icons/." /usr/share/icons/
install -Dm644 "$ARTWORK/icons/hicolor/256x256/apps/tumas-os.png" /usr/share/pixmaps/tumas-os.png
install -d /usr/share/fonts/public-sans
install -m644 "$ARTWORK/fonts/public-sans/"*.ttf /usr/share/fonts/public-sans/
install -Dm644 "$ARTWORK/fonts/public-sans/OFL.txt" /usr/share/licenses/tumas-public-sans/OFL.txt
gtk-update-icon-cache -f /usr/share/icons/hicolor || true
# Tema di icone "tumas": è Breeze scuro, ma con il logo di Tumas OS al posto di
# quelli di KDE e di Plasma (menu Start, finestre "Informazioni su", esplora
# oggetti, icona di Plasma nelle Impostazioni). Le
# icone sono collegamenti al logo del tema hicolor. Come breeze-dark, il tema
# segue lo schema colori: KDE ricolora le icone SVG solo se lo dichiara il tema
# scelto, non quello da cui eredita.
TEMA_ICONE=/usr/share/icons/tumas
CARTELLE=()
for n in 16 22 24 32 48 64 96 128 256 512; do
    test -f "/usr/share/icons/hicolor/${n}x${n}/apps/tumas-os.png"
    install -d "$TEMA_ICONE/${n}x${n}/apps" "$TEMA_ICONE/${n}x${n}/places"
    for i in kde kde-symbolic distributor-logo plasma plasmashell; do
        ln -s "../../../hicolor/${n}x${n}/apps/tumas-os.png" "$TEMA_ICONE/${n}x${n}/apps/$i.png"
    done
    for i in start-here start-here-symbolic start-here-kde start-here-kde-symbolic \
             start-here-kde-plasma start-here-kde-plasma-symbolic; do
        ln -s "../../../hicolor/${n}x${n}/apps/tumas-os.png" "$TEMA_ICONE/${n}x${n}/places/$i.png"
    done
    CARTELLE+=("${n}x${n}/apps" "${n}x${n}/places")
done
{
    echo "[Icon Theme]"
    echo "Name=Tumas"
    echo "Comment=Breeze scuro con il logo di Tumas OS"
    echo "Inherits=breeze-dark,hicolor"
    echo "FollowsColorScheme=true"
    echo "Directories=$(IFS=,; echo "${CARTELLE[*]}")"
    for c in "${CARTELLE[@]}"; do
        echo
        echo "[$c]"
        echo "Size=${c%%x*}"
        case "$c" in
            */apps) echo "Context=Applications" ;;
            *) echo "Context=Places" ;;
        esac
        echo "Type=Fixed"
    done
} > "$TEMA_ICONE/index.theme"
gtk-update-icon-cache -f "$TEMA_ICONE"
fc-cache -f

# Grafica di sistema generata da tumas-artwork (scripts/genera-sistema.py), una
# cartella per palette. Tumas OS usa quella di Tumas IT, la palette predefinita.
SISTEMA="$ARTWORK/generata/sistema/tumas-it"
test -f "$SISTEMA/plymouth/tumas-it.plymouth"

### 5. Aspetto di Plasma: look-and-feel "Tumas IT", copiato da quello di Fedora
LNF=/usr/share/plasma/look-and-feel/org.tumas.tumasit.desktop
cp -a /usr/share/plasma/look-and-feel/org.fedoraproject.fedora.desktop "$LNF"
rm -rf "$LNF/contents/previews"
# Gli originali di Fedora non servono più. Il pacchetto plasma-lookandfeel-fedora
# resta, perché lo richiede plasma-workspace: si tolgono solo i file.
rm -rf /usr/share/plasma/look-and-feel/org.fedoraproject.fedora*.desktop
rm -f /usr/share/metainfo/org.fedoraproject.fedora.metainfo.xml
# Splash dopo l'accesso: logo e anello di tumas.it al posto del logo KDE. Va
# anche nel look-and-feel Breeze, che Plasma usa come ripiego.
for d in "$LNF" /usr/share/plasma/look-and-feel/org.kde.breeze.desktop; do
    rm -rf "$d/contents/splash"
    cp -a "$SISTEMA/splash" "$d/contents/splash"
done
# Look-and-feel Breeze: sfondo e splash di Tumas al posto di quelli di KDE
# (lo sfondo "Next" viene tolto più sotto).
for f in /usr/share/plasma/look-and-feel/org.kde.breeze*.desktop/contents/defaults; do
    sed -i -e 's/^Image=Next$/Image=TumasIT/' \
        -e '/^\[ksplashrc\]\[KSplash\]/,/^\[/ s/^Theme=.*/Theme=org.tumas.tumasit.desktop/' "$f"
    grep -q '^Image=TumasIT$' "$f"
    grep -q '^Theme=org.tumas.tumasit.desktop$' "$f"
done
grep -rlE 'start-here-kde-fedora|fedora-logo-icon' "$LNF" \
    | xargs -r sed -i -E 's/start-here-kde-fedora|fedora-logo-icon/tumas-os/g'
# Icona del menu Start: gli script di Fedora mettono l'icona generica
# "start-here", che con generic-logos è un hot dog segnaposto. Usiamo il logo.
sed -i 's/writeConfig("icon", "start-here")/writeConfig("icon", "tumas-os")/' \
    "$LNF"/contents/plasmoidsetupscripts/*.js
grep -q 'writeConfig("icon", "tumas-os")' "$LNF/contents/plasmoidsetupscripts/org.kde.plasma.kickoff.js"
# Layout iniziale di Tumas IT, ereditato anche dai temi delle altre palette.
install -m644 /usr/share/tumas/plasma/tumas-layout.js "$LNF/contents/layouts/org.kde.plasma.desktop-layout.js"
grep -qF 'panel.floating' "$LNF/contents/layouts/org.kde.plasma.desktop-layout.js"
grep -qF 'org.kde.plasma.icontasks' "$LNF/contents/layouts/org.kde.plasma.desktop-layout.js"
if grep -q 'loadTemplate(' "$LNF/contents/layouts/org.kde.plasma.desktop-layout.js"; then false; fi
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
Theme=tumas

[plasmarc][Theme]
name=default

[Wallpaper]
Image=TumasIT

[kcminputrc][Mouse]
cursorTheme=breeze_cursors

[kwinrc][Windows]
ElectricBorderMaximize=true
ElectricBorderTiling=true
ElectricBorderCornerRatio=0.25

[kwinrc][org.kde.kdecoration2]
library=org.kde.breeze
theme=Breeze

[ksplashrc][KSplash]
Theme=org.tumas.tumasit.desktop
EOF

# Temi globali associati alla grafica di sistema (Impostazioni > Aspetto >
# Tema globale): copie di Tumas IT con splash, schema colori e sfondo propri.
# Formato: id della grafica | Id del look-and-feel | nome | schema | sfondo.
# Ogni cartella di generata/sistema deve avere la sua riga: una palette nuova
# senza riga ferma la costruzione.
TEMI_GLOBALI=(
    "tumas-it-chiaro|org.tumas.tumasitchiaro.desktop|Tumas IT Chiaro|TumasITChiaro|TumasIT"
    "solarized|org.tumas.solarized.desktop|Solarized|SolarizedScuro|Solarized"
    "solarized-chiaro|org.tumas.solarizedchiaro.desktop|Solarized Chiaro|SolarizedChiaro|Solarized"
    "tumas-net|org.tumas.tumasdevelopment.desktop|Tumas Development|TumasDevelopmentScuro|TumasDevelopment"
    "tumas-net-chiaro|org.tumas.tumasdevelopmentchiaro.desktop|Tumas Development Chiaro|TumasDevelopmentChiaro|TumasDevelopment"
    "tumas-org|org.tumas.tumasfoundation.desktop|Tumas Foundation|TumasFoundationChiaro|TumasFoundation"
    "tumas-org-scuro|org.tumas.tumasfoundationscuro.desktop|Tumas Foundation Scuro|TumasFoundationScuro|TumasFoundation"
)
for d in "$ARTWORK"/generata/sistema/*/; do
    id=$(basename "$d")
    [ "$id" = tumas-it ] && continue
    printf '%s\n' "${TEMI_GLOBALI[@]}" | grep -q "^$id|"
done
installa_tema_globale() {
    local id lnf nome schema sfondo dest
    IFS='|' read -r id lnf nome schema sfondo <<< "$1"
    test -d "$ARTWORK/generata/sistema/$id/splash"
    test -f "/usr/share/color-schemes/$schema.colors"
    test -f "/usr/share/wallpapers/$sfondo/metadata.json"
    dest="/usr/share/plasma/look-and-feel/$lnf"
    cp -a "$LNF" "$dest"
    cmp -s "$LNF/contents/layouts/org.kde.plasma.desktop-layout.js" "$dest/contents/layouts/org.kde.plasma.desktop-layout.js"
    rm -rf "$dest/contents/splash"
    cp -a "$ARTWORK/generata/sistema/$id/splash" "$dest/contents/splash"
    sed -i -e "s/^ColorScheme=.*/ColorScheme=$schema/" \
        -e "s/^Image=.*/Image=$sfondo/" \
        -e "s/^Theme=org\.tumas\.tumasit\.desktop$/Theme=$lnf/" "$dest/contents/defaults"
    grep -qx "ColorScheme=$schema" "$dest/contents/defaults"
    grep -qx "Image=$sfondo" "$dest/contents/defaults"
    grep -qx "Theme=$lnf" "$dest/contents/defaults"
    sed -i -e "s/\"Id\": \"org\.tumas\.tumasit\.desktop\"/\"Id\": \"$lnf\"/" \
        -e "s/\"Name\": \"Tumas IT\"/\"Name\": \"$nome\"/" \
        -e "s/\"Description\": \"Tema Tumas IT di Tumas OS\"/\"Description\": \"Tema $nome di Tumas OS\"/" \
        "$dest/metadata.json"
    grep -qF "\"Id\": \"$lnf\"" "$dest/metadata.json"
    grep -qF "\"Name\": \"$nome\"" "$dest/metadata.json"
}
for riga in "${TEMI_GLOBALI[@]}"; do
    installa_tema_globale "$riga"
done

# Varianti ad alto contrasto che riusano lo splash di Tumas IT.
VARIANTI_GLOBALI=(
    "tumas-it|org.tumas.tumasaltocontrastochiaro.desktop|Tumas Alto Contrasto Chiaro|TumasAltoContrastoChiaro|TumasAltoContrasto"
    "tumas-it|org.tumas.tumasaltocontrastoscuro.desktop|Tumas Alto Contrasto Scuro|TumasAltoContrastoScuro|TumasAltoContrasto"
)
for riga in "${VARIANTI_GLOBALI[@]}"; do
    installa_tema_globale "$riga"
done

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
Theme=tumas

[KDE]
LookAndFeelPackage=org.tumas.tumasit.desktop
# Il modulo lookandfeelautoswitcher di Plasma usa la coppia chiara e scura di Tumas IT.
# Il cambio automatico resta disattivato finché l'utente non lo attiva in Tema globale.
DefaultLightLookAndFeel=org.tumas.tumasitchiaro.desktop
DefaultDarkLookAndFeel=org.tumas.tumasit.desktop
AutomaticLookAndFeel=false
SingleClick=false
widgetStyle=Breeze

[KDE Action Restrictions]
action/help_about_kde=false
action/help_donate=false

[KDE Control Module Restrictions]
kcm_feedback=false
kcm_kwallet5=false

[WM]
activeFont=Public Sans,10,-1,5,57,0,0,0,0,0
EOF
# Le due righe di [KDE Action Restrictions] tolgono "Informazioni su KDE" e
# "Fai una donazione" (pagine di KDE, con Konqi) dal menu "Aiuto" delle
# applicazioni di sistema fatte con KXmlGui, come Konsole e Dolphin. Non valgono
# per le applicazioni Flatpak, che non leggono questo file, né per le pagine
# "Informazioni" delle applicazioni Kirigami. Restano "Informazioni su
# <applicazione>" e "Segnala un bug".
#
# [KDE Control Module Restrictions] toglie dalle Impostazioni di sistema le
# pagine "Segnalazioni degli utenti" (kcm_feedback, la telemetria di KDE) e
# "Portafogli di KDE" (kcm_kwallet5). Il portafoglio resta attivo: custodisce le
# password salvate dalle applicazioni. Il gestore del portafoglio esce dal menu
# delle applicazioni più sotto.
#
# Terminale Konsole: profilo "Tumas", con lo schema colori Tumas IT scuro,
# come profilo predefinito. Quando l'utente cambia schema colori o tema
# globale, il servizio utente tumas-konsole-colori mette lo schema di Konsole
# con lo stesso nome nella copia dell'utente del profilo (sezione 9). Il font è quello a spaziatura fissa di kdeglobals
# (JetBrains Mono). Il konsolerc di konsole-part ha solo [MainWindow] e
# [FileLocation]: si aggiunge il gruppo [Desktop Entry].
cat > /usr/share/konsole/Tumas.profile << 'EOF'
[Appearance]
ColorScheme=TumasITScuro

[General]
Name=Tumas
Parent=FALLBACK/
EOF
test "$(grep -c '^\[Desktop Entry\]' /etc/xdg/konsolerc)" -eq 0
printf '\n[Desktop Entry]\nDefaultProfile=Tumas.profile\n' >> /etc/xdg/konsolerc
# Centro di aiuto di KDE: fuori dal menu delle applicazioni, dove compariva come
# "Aiuto" e mostrava la guida di KDE. Resta installato: lo aprono il tasto F1 e
# i collegamenti help:/ delle applicazioni.
AIUTO=/usr/share/applications/org.kde.khelpcenter.desktop
# Il file deve avere il solo gruppo [Desktop Entry]: un NoDisplay in un altro
# gruppo (per esempio un [Desktop Action]) non toglierebbe la voce dal menu.
test "$(grep -c '^\[' "$AIUTO")" -eq 1
grep -q '^NoDisplay=' "$AIUTO" || sed -i '/^\[Desktop Entry\]$/a NoDisplay=true' "$AIUTO"
grep -q '^NoDisplay=true$' "$AIUTO"
# Gestore del portafoglio di KDE (KWalletManager): fuori dal menu delle
# applicazioni, come la sua pagina nelle Impostazioni (vedi sopra). Resta
# installato, e kwalletd continua a funzionare.
PORTAFOGLIO=/usr/share/applications/org.kde.kwalletmanager.desktop
test "$(grep -c '^\[Desktop Entry\]$' "$PORTAFOGLIO")" -eq 1
sed -i -e '/^NoDisplay=/d' -e '/^\[Desktop Entry\]$/a NoDisplay=true' "$PORTAFOGLIO"
test "$(grep -c '^NoDisplay=true$' "$PORTAFOGLIO")" -eq 1
sed -i \
    -e 's/^\(font\|menuFont\|toolBarFont\|smallestReadableFont\)=Noto Sans,/\1=Public Sans,/' \
    -e 's/^fixed=Noto Sans Mono,/fixed=JetBrains Mono,/' \
    /usr/share/kde-settings/kde-profile/default/share/config/kdeglobals
# Splash anche nel profilo predefinito, oltre che nei defaults del look-and-feel.
cat > /usr/share/kde-settings/kde-profile/default/xdg/ksplashrc << 'EOF'
[KSplash]
Engine=KSplashQML
Theme=org.tumas.tumasit.desktop
EOF
for sfondo in TumasIT Solarized TumasDevelopment TumasFoundation TumasAltoContrasto; do
    test -f "/usr/share/wallpapers/$sfondo/contents/accesso/3840x2160.png"
    test -f "/usr/share/wallpapers/$sfondo/contents/accesso_dark/3840x2160.png"
done
# Lo sfondo della schermata di accesso appare anche dietro Plasma Setup al
# primo avvio. Il predefinito in /etc/plasmalogin.conf.d/10-tumas-it.conf
# viene letto prima di 50-tumas-palette.conf, che può così sostituirlo.
# Lasciare le immagini fuori da defaults.conf, che viene letto dopo entrambi.
# Per il blocco schermo usare lo sfondo scuro senza logo.
# La sfocatura dietro l'avatar renderebbe il logo una macchia.
SFONDO=/usr/share/wallpapers/TumasIT/contents/accesso_dark/3840x2160.png
test -f "$SFONDO"
sed -i -E "s#^(Image|PreviewImage)=.*#\1=file://${SFONDO}#" \
    /usr/share/kde-settings/kde-profile/default/xdg/kscreenlockerrc
grep -q "^Image=file://${SFONDO}$" \
    /usr/share/kde-settings/kde-profile/default/xdg/kscreenlockerrc
sed -i -E '/^(Image|PreviewImage)=/d' /usr/lib/plasmalogin/defaults.conf
if grep -qE '^(Image|PreviewImage)=' /usr/lib/plasmalogin/defaults.conf; then
    printf 'ERRORE: /usr/lib/plasmalogin/defaults.conf contiene ancora Image o PreviewImage\n' >&2
    exit 1
fi
grep -Fxq "Image=file://${SFONDO}" /etc/plasmalogin.conf.d/10-tumas-it.conf
grep -Fxq "PreviewImage=file://${SFONDO}" /etc/plasmalogin.conf.d/10-tumas-it.conf
# Sfondo di ripiego dei temi di Plasma ("Next", di KDE).
for f in $(grep -l '^defaultWallpaperTheme=' /usr/share/plasma/desktoptheme/*/plasmarc); do
    sed -i 's/^defaultWallpaperTheme=.*/defaultWallpaperTheme=TumasIT/' "$f"
done
grep -q '^defaultWallpaperTheme=TumasIT$' /usr/share/plasma/desktoptheme/default/plasmarc
# Sfondi di Fedora e di KDE i cui pacchetti non si possono togliere senza togliere
# Plasma (f45-backgrounds-*, desktop-backgrounds-kde, kde-settings-plasma,
# plasma-breeze-common): si tolgono i file. Restano solo gli sfondi Tumas.
rm -rf /usr/share/wallpapers/{F45,Default,Fedora,Next} /usr/share/backgrounds/f45
# Plasma Setup, al primo avvio, mostra lo sfondo del pacchetto "Default" con nomi
# fissi (contents/images{,_dark}/5120x2880.jxl e 1440x2960.jxl). "Default" è un
# collegamento a Tumas IT, che ha anche quei file. La scelta dello sfondo non lo
# mostra due volte: segue i collegamenti e salta le cartelle già viste.
ln -s TumasIT /usr/share/wallpapers/Default
for f in images/5120x2880.jxl images/1440x2960.jxl images_dark/5120x2880.jxl images_dark/1440x2960.jxl; do
    test -f "/usr/share/wallpapers/Default/contents/$f"
done
# Plasma Setup però prende le immagini scure solo se lo schema colori si chiama
# "BreezeDark" (confronto letterale in libplasmasetup_prepareutil.so): con
# TumasITScuro prenderebbe contents/images/, la variante chiara. Per la sola
# sessione dell'utente plasma-setup, /etc/xdg/plasma-workspace/env/tumas-plasma-setup.sh
# mette /usr/share/tumas/plasma-setup davanti alle altre cartelle dei dati: lì
# "Default" ha le immagini scure sia in images/ sia in images_dark/.
SETUP_SFONDO=/usr/share/tumas/plasma-setup/wallpapers/Default
SETUP_GENERATO="$ARTWORK/generata/plasma-setup"
test -f "$SETUP_GENERATO/senza-logo"
for f in metadata.json contents/images/{5120x2880,1440x2960}.jxl contents/images_dark/{5120x2880,1440x2960}.jxl; do
    install -Dm644 "$SETUP_GENERATO/wallpapers/Default/$f" "$SETUP_SFONDO/$f"
    test -s "$SETUP_SFONDO/$f"
done
test -f /etc/xdg/plasma-workspace/env/tumas-plasma-setup.sh
# Se una nuova versione di Plasma Setup cambia i nomi che cerca o il confronto,
# la costruzione si ferma qui: questa parte va rivista. Le stringhe vanno in un
# file e non in una variabile, che set -x scriverebbe tutta nel log.
strings -el /usr/libexec/plasma-setup > /tmp/stringhe-setup.txt
for s in wallpapers/Default/contents/images/ wallpapers/Default/contents/images_dark/ 5120x2880.jxl 1440x2960.jxl; do
    grep -qxF "$s" /tmp/stringhe-setup.txt
done
STRINGHE_PREPARA=/usr/lib64/qt6/qml/org/kde/plasmasetup/prepareutil/libplasmasetup_prepareutil.so
{ strings -a "$STRINGHE_PREPARA"; strings -a -el "$STRINGHE_PREPARA"; } > /tmp/stringhe-prepara.txt
grep -qxF BreezeDark /tmp/stringhe-prepara.txt
ls /usr/share/wallpapers

### 7. Avvio grafico: tema Plymouth di Tumas al posto di "bgrt" (logo del firmware)
TEMA_AVVIO=/usr/share/plymouth/themes/tumas-it
install -d "$TEMA_AVVIO"
cp -a "$SISTEMA/plymouth/." "$TEMA_AVVIO/"
# Per il campo password e i pallini si usa spinner se manca l'immagine del tema.
for f in entry bullet; do
    test -f "$SISTEMA/plymouth/$f.png" ||
        install -m644 "/usr/share/plymouth/themes/spinner/$f.png" "$TEMA_AVVIO/$f.png"
done
for f in lock capslock keyboard keymap-render; do
    install -m644 "/usr/share/plymouth/themes/spinner/$f.png" "$TEMA_AVVIO/$f.png"
done
test -f "$TEMA_AVVIO/entry.png"
test -f "$TEMA_AVVIO/bullet.png"
grep -qx 'ModuleName=script' "$TEMA_AVVIO/tumas-it.plymouth"
test -f "$TEMA_AVVIO/tumas-it.script"
# Temi di avvio delle altre palette.
for riga in "${TEMI_GLOBALI[@]}"; do
    IFS='|' read -r id _ <<< "$riga"
    test -f "$ARTWORK/generata/sistema/$id/plymouth/$id.plymouth"
    tema=/usr/share/plymouth/themes/$id
    install -d "$tema"
    cp -a "$ARTWORK/generata/sistema/$id/plymouth/." "$tema/"
    for f in entry bullet; do
        test -f "$ARTWORK/generata/sistema/$id/plymouth/$f.png" ||
            install -m644 "/usr/share/plymouth/themes/spinner/$f.png" "$tema/$f.png"
    done
    for f in lock capslock keyboard keymap-render; do
        install -m644 "/usr/share/plymouth/themes/spinner/$f.png" "$tema/$f.png"
    done
    test -f "$tema/entry.png"
    test -f "$tema/bullet.png"
    grep -qx "ImageDir=$tema" "$tema/$id.plymouth"
done
sed -i 's/^Theme=.*/Theme=tumas-it/' /usr/share/plymouth/plymouthd.defaults
grep -q '^Theme=tumas-it$' /usr/share/plymouth/plymouthd.defaults
# Tutti i temi di avvio sono nell'initramfs. Si scelgono all'avvio con il
# parametro del kernel plymouth.splash=ID. Senza parametro si usa tumas-it.
ID_TEMI=(tumas-it)
for riga in "${TEMI_GLOBALI[@]}"; do
    ID_TEMI+=("${riga%%|*}")
done
FILE_TEMI=()
for id in "${ID_TEMI[@]}"; do
    file_tema=$(find "/usr/share/plymouth/themes/$id" -type f)
    test -n "$file_tema"
    while IFS= read -r file; do
        FILE_TEMI+=("$file")
    done <<< "$file_tema"
done
KVER=$(ls /usr/lib/modules)
test "$(echo "$KVER" | wc -l)" -eq 1
DRACUT_NO_XATTR=1 dracut --reproducible --add ostree --no-hostonly --kver "$KVER" \
    --install "${FILE_TEMI[*]}" \
    -f "/usr/lib/modules/$KVER/initramfs.img"
lsinitrd "/usr/lib/modules/$KVER/initramfs.img" > /tmp/initramfs.txt
# Ferma la costruzione se nell'initramfs manca il file dei gruppi usato da udev.
grep -q 'usr/lib/group' /tmp/initramfs.txt
# Nell'immagine /etc/nsswitch.conf è un collegamento a /etc/authselect/nsswitch.conf.
# Leggiamo il file vero: se manca o se la riga group: non contiene altfiles,
# la costruzione si ferma.
grep -q 'etc/nsswitch.conf' /tmp/initramfs.txt
lsinitrd -f etc/authselect/nsswitch.conf "/usr/lib/modules/$KVER/initramfs.img" > /tmp/nsswitch.txt
grep -q '^group:.*altfiles' /tmp/nsswitch.txt
grep -q 'usr/share/plymouth/themes/tumas-it/throbber-0060.png' /tmp/initramfs.txt
grep -q 'usr/share/plymouth/themes/tumas-it/entry.png' /tmp/initramfs.txt
grep -q 'usr/share/plymouth/themes/tumas-it/bullet.png' /tmp/initramfs.txt
grep -q 'usr/lib64/plymouth/script.so' /tmp/initramfs.txt
grep -q 'usr/share/plymouth/themes/tumas-it/tumas-it.script' /tmp/initramfs.txt
grep -q 'usr/share/plymouth/themes/tumas-it/tumas-it.plymouth' /tmp/initramfs.txt
for riga in "${TEMI_GLOBALI[@]}"; do
    IFS='|' read -r id _ <<< "$riga"
    grep -q " usr/share/plymouth/themes/$id/$id\.plymouth$" /tmp/initramfs.txt
    grep -q " usr/share/plymouth/themes/$id/$id\.script$" /tmp/initramfs.txt
    grep -q " usr/share/plymouth/themes/$id/entry\.png$" /tmp/initramfs.txt
    grep -q " usr/share/plymouth/themes/$id/bullet\.png$" /tmp/initramfs.txt
done

### 8. Primo avvio, account e installatore
# Nei testi italiani di Plasma, "KWallet" e "Portafogli di KDE" diventano
# "Portafogli".
CATALOGHI_PORTAFOGLI=(
    /usr/share/locale/it/LC_MESSAGES/{kcm_krdpserver,krdpserver,kcm_users,kcmkwallet,krfb,kwallet6-query,kwalletd6,kwalletmanager}.mo
)
python3 -I /ctx/tumas-portafogli-mo.py "${CATALOGHI_PORTAFOGLI[@]}"

# Richieste di autenticazione in italiano. Cambiano solo i testi.
python3 -I /ctx/tumas-polkit-italiano.py \
    /usr/share/polkit-1/actions/org.freedesktop.Flatpak.policy /usr/share/polkit-1/actions/org.projectatomic.rpmostree1.policy \
    /usr/share/polkit-1/actions/org.fedoraproject.FirewallD1.policy /usr/share/polkit-1/actions/org.fedoraproject.thirdparty.policy \
    /usr/share/polkit-1/actions/org.freedesktop.bolt.policy /usr/share/polkit-1/actions/org.freedesktop.realmd.policy \
    /usr/share/polkit-1/actions/org.freedesktop.fwupd.policy /usr/share/polkit-1/actions/org.kde.kio.admin.policy

PAGINE=/usr/share/plasma/packages
# Plasma Setup, pagina finale: la nostra immagine al posto di Konqi e Katie.
install -m644 "$SISTEMA/plasma-setup/tumas-benvenuto.png" \
    "$PAGINE/org.kde.plasmasetup.finished/contents/ui/tumas-benvenuto.png"
sed -i 's/source: "konqi-calling.png"/source: "tumas-benvenuto.png"/' \
    "$PAGINE/org.kde.plasmasetup.finished/contents/ui/main.qml"
grep -q 'source: "tumas-benvenuto.png"' "$PAGINE/org.kde.plasmasetup.finished/contents/ui/main.qml"
rm -f "$PAGINE/org.kde.plasmasetup.finished/contents/ui/konqi-calling.png"{,.license}
# Nome del computer proposto: "<utente>-pc", oppure "tumas-pc" al posto di "plasma-pc".
sed -i 's/username : "plasma";/username : "tumas";/' \
    "$PAGINE/org.kde.plasmasetup.hostname/contents/ui/main.qml"
grep -q 'username : "tumas";' "$PAGINE/org.kde.plasmasetup.hostname/contents/ui/main.qml"
# La proposta compare solo se il nome attuale è "localhost": con
# DEFAULT_HOSTNAME="tumas" (sezione 3) la pagina mostrerebbe "tumas" e, se
# l'utente lo lascia, tutti i PC si chiamerebbero così. Si propone quindi
# "<utente>-pc" ogni volta che il nome è quello predefinito: hostnameIsDefault()
# lo confronta con "localhost" e con il DefaultHostname di hostnamed, cioè
# DEFAULT_HOSTNAME di os-release. È la stessa funzione che decide se la pagina
# compare. La pagina scrive il nome statico con Invio o quando il campo perde il
# fuoco (pulsante "Avanti").
sed -i 's/if (HostnameUtil.hostname === "localhost" || HostnameUtil.hostname === "localhost.localdomain") {/if (HostnameUtil.hostnameIsDefault()) {/' \
    "$PAGINE/org.kde.plasmasetup.hostname/contents/ui/main.qml"
grep -q 'if (HostnameUtil.hostnameIsDefault()) {' "$PAGINE/org.kde.plasmasetup.hostname/contents/ui/main.qml"
# Pagina "prepare" di Plasma Setup: contiene solo l'interruttore "Dark Theme".
# L'interruttore conosce solo BreezeDark e BreezeLight, e per cambiare tema
# applica il look-and-feel di Fedora, che nell'immagine non c'è: con il tema
# Tumas, scuro, si vedrebbe spento. La pagina si salta con "available: false",
# come fa Plasma Setup con le pagine che non servono.
sed -i '/^    id: root$/a\    available: false' "$PAGINE/org.kde.plasmasetup.prepare/contents/ui/main.qml"
test "$(grep -c '^    available:' "$PAGINE/org.kde.plasmasetup.prepare/contents/ui/main.qml")" -eq 1
grep -q '^    available: false$' "$PAGINE/org.kde.plasmasetup.prepare/contents/ui/main.qml"
# Pagina della tastiera: la colonna delle varianti si apriva con la prima riga
# evidenziata ("Ladin", poi "Italian (no dead keys)") anche se il sistema ha la
# tastiera "it" senza variante. La ListView delle varianti cambia modello quando
# compare la tastiera scelta a sinistra e torna alla riga 0, dopo che la pagina
# ha già scelto la variante giusta. Si sceglie di nuovo la variante, a fine
# evento, ogni volta che cambiano la tastiera o l'elenco: quella del sistema,
# oppure la variante semplice (variantName vuoto).
PAGINA_TASTIERA="$PAGINE/org.kde.plasmasetup.keyboard/contents/ui/main.qml"
RIGA_MODELLO='^                        model: layoutsView.currentItem ? variantProxy : \[\]$'
RIGA_FILTRO='^                            variantProxy.invalidateFilter();$'
test "$(grep -c "$RIGA_MODELLO" "$PAGINA_TASTIERA")" -eq 1
test "$(grep -c "$RIGA_FILTRO" "$PAGINA_TASTIERA")" -eq 1
test "$(grep -c 'tumasScegliVariante' "$PAGINA_TASTIERA")" -eq 0
cat > /tmp/tumas-variante.qml << 'EOF'
                        function tumasScegliVariante(): void {
                            if (variantView.count === 0) {
                                return;
                            }
                            let riga = variantProxy.findCurrentVariantIndex();
                            for (let i = 0; riga === -1 && i < variantProxy.rowCount(); i++) {
                                if (variantProxy.data(variantProxy.index(i, 0), KItemModels.KRoleNames.role("variantName")) === "") {
                                    riga = i;
                                }
                            }
                            variantView.currentIndex = riga;
                        }
                        onCountChanged: Qt.callLater(variantView.tumasScegliVariante)
EOF
sed -i "/$RIGA_MODELLO/r /tmp/tumas-variante.qml" "$PAGINA_TASTIERA"
sed -i "s/$RIGA_FILTRO/&\n                            Qt.callLater(variantView.tumasScegliVariante);/" "$PAGINA_TASTIERA"
rm -f /tmp/tumas-variante.qml
test "$(grep -c 'function tumasScegliVariante(): void {' "$PAGINA_TASTIERA")" -eq 1
test "$(grep -c 'Qt.callLater(variantView.tumasScegliVariante)' "$PAGINA_TASTIERA")" -eq 2
# Avvio automatico di Plasma Setup: icona e nome di Tumas OS, senza "KDE".
PS_DESKTOP=/usr/share/plasma-setup/plasma-setup.desktop
sed -i -e '/^Name/d' -e '/^Comment/d' -e 's/^Icon=.*/Icon=tumas-os/' -e '$a\' "$PS_DESKTOP"
cat >> "$PS_DESKTOP" << 'EOF'
Name=Tumas OS Setup
Name[it]=Configurazione di Tumas OS
Comment=Initial setup of Tumas OS
Comment[it]=Configurazione iniziale di Tumas OS
EOF
grep -q '^Icon=tumas-os$' "$PS_DESKTOP"
# Immagini per gli account (Impostazioni di sistema, Utenti): le nostre al posto
# di Konqi e Katie. Le foto generiche in photos/ restano.
find /usr/share/plasma/avatars -maxdepth 1 -type f \( -name '*.png' -o -name '*.png.license' \) -delete
install -m644 "$SISTEMA/avatar/"*.png /usr/share/plasma/avatars/
# Il logo Tumas come immagine predefinita degli account:
# - ~/.face e ~/.face.icon (da /etc/skel), per le applicazioni dell'utente;
# - in AccountsService, per la schermata di accesso, il blocco schermo e le
#   Impostazioni: lo mette il servizio tumas-avatar (sezione 9);
# - nella pagina dell'account di Plasma Setup, al posto delle iniziali.
AVATAR="/usr/share/plasma/avatars/Tumas Logo.png"
test -f "$AVATAR"
install -m644 "$AVATAR" /etc/skel/.face
ln -s .face /etc/skel/.face.icon
PAGINA_ACCOUNT="$PAGINE/org.kde.plasmasetup.account/contents/ui/main.qml"
# "source:" si aggiunge una volta sola, dopo l'unico "name: fullNameField.text".
# Se Plasma Setup ne avesse già uno nello stesso oggetto QML, due "source:"
# impedirebbero alla pagina di caricarsi: se il file cambia, la costruzione si
# ferma qui.
test "$(grep -c '^                    name: fullNameField.text$' "$PAGINA_ACCOUNT")" -eq 1
test "$(grep -c 'source:' "$PAGINA_ACCOUNT")" -eq 0
sed -i 's|^                    name: fullNameField.text$|&\n                    source: "file:///usr/share/plasma/avatars/Tumas%20Logo.png"|' \
    "$PAGINA_ACCOUNT"
test "$(grep -c 'source:' "$PAGINA_ACCOUNT")" -eq 1
grep -q '^                    source: "file:///usr/share/plasma/avatars/Tumas%20Logo.png"$' \
    "$PAGINA_ACCOUNT"
# Grafica dell'installatore: scripts/windows/costruisci-iso.sh la prende da qui
# per il product.img della ISO.
install -d /usr/share/tumas/installatore
cp -a "$SISTEMA/anaconda/." /usr/share/tumas/installatore/
# Nome del sistema per chi legge /etc/system-release (per esempio l'etichetta
# della voce di avvio EFI). /etc/fedora-release resta com'è.
echo "Tumas OS release ${VERSIONE_TUMAS} (Alpha)" > /usr/lib/tumas-release
ln -sf ../usr/lib/tumas-release /etc/system-release

### 9. Servizi
systemctl enable podman.socket
systemctl enable tumas-flathub.service
# Lingua della schermata di accesso uguale a quella del sistema (vedi lo script).
chmod 0755 /usr/libexec/tumas-lingua-accesso
systemctl enable tumas-lingua-accesso.service tumas-lingua-accesso.path
# Logo Tumas come immagine degli account che non ne hanno una (vedi lo script).
chmod 0755 /usr/libexec/tumas-avatar
systemctl enable tumas-avatar.service tumas-avatar.path
# Konsole con lo schema colori del sistema, per ogni utente (vedi lo script).
chmod 0755 /usr/libexec/tumas-konsole-colori
systemctl --global enable tumas-konsole-colori.service tumas-konsole-colori.path
# Breeze e colori della palette per le app GTK nella sessione Plasma.
chmod 0755 /usr/libexec/tumas-colori-gtk
systemctl --global enable tumas-colori-gtk.service
glib-compile-schemas --strict /usr/share/glib-2.0/schemas
# Sfondo del desktop che segue il tema globale, per ogni utente (vedi lo script).
chmod 0755 /usr/libexec/tumas-sfondo-tema
systemctl --global enable tumas-sfondo-tema.service tumas-sfondo-tema.path
# Orologio in ora locale se il PC ha Windows (vedi lo script).
chmod 0755 /usr/libexec/tumas-orologio-windows
systemctl enable tumas-orologio-windows.service
chmod 0755 /usr/libexec/tumas-openh264
systemctl enable tumas-openh264.timer
# Sceglie le DLL Direct3D di Wine in base alla scheda grafica a ogni avvio.
chmod 0755 /usr/libexec/tumas-direct3d
systemctl enable tumas-direct3d.service

# Aggiornamenti firmati: bootc accetta l'immagine di Tumas OS da ghcr solo con
# una firma cosign valida della chiave pubblica del repository (cosign.pub).
# La chiave sta in /usr (sola lettura nel sistema installato), la policy anche;
# chi vuole regole diverse parte da una copia di /usr/share/containers/policy.json
# in /etc/containers/policy.json, che prevale: senza la voce di Tumas OS gli
# aggiornamenti si fermano.
install -D -m 0644 /ctx/cosign.pub /usr/share/pki/containers/tumas-os.pub
python3 -I /ctx/tumas-firma-immagine.py /usr/share/containers/policy.json \
    /usr/share/pki/containers/tumas-os.pub
# Una policy in /etc dell'immagine prevarrebbe su quella in /usr/share in tutti
# i sistemi: la costruzione si ferma se l'immagine base ne porta una.
if [[ -e /etc/containers/policy.json ]]; then
    echo "ERRORE: l'immagine contiene /etc/containers/policy.json" >&2
    exit 1
fi

### 10. Controlli: nessuna mascotte di KDE rimasta
for chiave in DefaultLightLookAndFeel DefaultDarkLookAndFeel; do
    tema=$(awk -v prefisso="$chiave=" '
        /^\[/ { in_kde = ($0 == "[KDE]") }
        in_kde && index($0, prefisso) == 1 { print substr($0, length(prefisso) + 1) }
    ' /usr/share/kde-settings/kde-profile/default/xdg/kdeglobals)
    if [[ -z "$tema" || ! -d "/usr/share/plasma/look-and-feel/$tema" ]]; then
        echo "ERRORE: $chiave è assente, vuota o indica un tema globale inesistente: $tema" >&2
        exit 1
    fi
done

RESTI=$(find /usr \( -iname '*konqi*' -o -iname '*katie*' \) -print)
if [ -n "$RESTI" ]; then
    echo "File con Konqi o Katie ancora presenti:" >&2
    echo "$RESTI" >&2
    exit 1
fi
if ! tema_gtk=$(XDG_CURRENT_DESKTOP=KDE GSETTINGS_BACKEND=memory \
    gsettings get org.gnome.desktop.interface gtk-theme) || [[ $tema_gtk != "'Breeze'" ]]; then
    echo "ERRORE: il tema GTK predefinito in Plasma deve essere 'Breeze' (ottenuto: ${tema_gtk:-nessuna risposta})" >&2
    exit 1
fi
# kde-gtk-config applica i colori dello schema KDE scelto (e quindi della
# palette) alle app GTK che usano il tema Breeze, fornito per GTK 3 e GTK 4.
rpm -q kde-gtk-config breeze-gtk-gtk3 breeze-gtk-gtk4
# Nei cataloghi italiani del portafogli non deve più comparire "KWallet".
python3 -I /ctx/tumas-portafogli-mo.py --controlla "${CATALOGHI_PORTAFOGLI[@]}"

# Verifica Wine 11, il supporto a 32 bit e i font per i documenti.
rpm -q wine-core wine-common wine-mono mingw32-wine-gecko mingw64-wine-gecko \
    google-carlito-fonts google-crosextra-caladea-fonts
wine --version | grep '^wine-11\.' > /dev/null
test -d /usr/lib64/wine-wow64/wine/i386-windows
# Ostree applica le etichette dalla policy dell'immagine. Durante la costruzione
# matchpathcon -n restituisce l'etichetta attesa per ciascun file, una per riga.
if ! prima_dll=$(find "/usr/lib64/wine-wow64/wine/i386-windows" -type f -name '*.dll' -print -quit); then
    echo "ERRORE: non riesco a leggere /usr/lib64/wine-wow64/wine/i386-windows" >&2
    exit 1
fi
if [[ -z "$prima_dll" ]]; then
    echo "ERRORE: nessuna DLL in /usr/lib64/wine-wow64/wine/i386-windows" >&2
    exit 1
fi
if ! (
    set -o pipefail
    find "/usr/lib64/wine-wow64/wine" -mindepth 1 -maxdepth 1 -type d -name '*-windows' -print0 \
        | find -files0-from - -type f -print0 \
        | xargs -0 -r matchpathcon -n \
        | awk '$0 != "system_u:object_r:textrel_shlib_t:s0" { errata = 1 }
               END { exit (NR == 0 || errata) }'
); then
    echo "ERRORE: verifica delle etichette attese textrel_shlib_t di Wine fallita" >&2
    exit 1
fi
pacchetti_installati=$(rpm -qa --qf '%{NAME}.%{ARCH}\n')
if grep -q '\.i686$' <<< "$pacchetti_installati"; then echo "ERRORE: l'immagine contiene pacchetti i686" >&2; exit 1; fi
famiglie_font=$(fc-list : family)
grep -qw Carlito <<< "$famiglie_font"
grep -qw Caladea <<< "$famiglie_font"
if rpm -q wine-desktop > /dev/null; then echo "ERRORE: l'immagine contiene wine-desktop" >&2; exit 1; fi

rpm -q wine-dxvk wine-dxvk-dxgi wine-dxvk-d3d9 wine-dxvk-d3d10 steam-devices gamemode vulkan-tools
if ! rpm -ql steam-devices | grep -E '^/usr/lib/udev/rules\.d/[^/]+\.rules$' > /dev/null; then
    echo "ERRORE: steam-devices non fornisce regole in /usr/lib/udev/rules.d" >&2
    exit 1
fi
test -x /usr/bin/gamemoded
# La voce di Windows nel menu di avvio, solo se Windows è installato.
test -f /usr/lib/bootupd/grub2-static/configs.d/35_tumas-windows.cfg
grep -qF 'bootmgfw.efi' /usr/lib/bootupd/grub2-static/configs.d/35_tumas-windows.cfg
grep -qF 'chainloader' /usr/lib/bootupd/grub2-static/configs.d/35_tumas-windows.cfg
grub2-script-check /usr/lib/bootupd/grub2-static/configs.d/35_tumas-windows.cfg
for nome in dxgi d3d9 d3d10core d3d11 d3d12 d3d12core; do
    dll_wine="/usr/lib64/wine-wow64/wine/x86_64-windows/wine-$nome.dll"
    case "$nome" in
        d3d12|d3d12core) dll_alt="/usr/lib64/wine-wow64/wine/x86_64-windows/vkd3d-proton-$nome.dll" ;;
        *) dll_alt="/usr/lib64/wine-wow64/wine/x86_64-windows/dxvk-$nome.dll" ;;
    esac
    if [[ ! -f "$dll_wine" || -L "$dll_wine" || ! -f "$dll_alt" || -L "$dll_alt" ]]; then
        echo "ERRORE: DLL di Wine o alternativa mancante per $nome" >&2
        exit 1
    fi
    if [[ ! -L "/usr/lib64/wine-wow64/wine/x86_64-windows/$nome.dll" || \
        "$(readlink -f "/usr/lib64/wine-wow64/wine/x86_64-windows/$nome.dll")" != "$dll_wine" ]]; then
        echo "ERRORE: $nome.dll non punta alla DLL di Wine" >&2
        exit 1
    fi
done
for nome in d3d12 d3d12core; do
    if [[ "$(dd if="/usr/lib64/wine-wow64/wine/x86_64-windows/vkd3d-proton-$nome.dll" \
        bs=1 skip=64 count=16 status=none)" != "Wine builtin DLL" ]]; then
        echo "ERRORE: firma Wine mancante in vkd3d-proton-$nome.dll" >&2
        exit 1
    fi
done
if [[ ! -s /usr/share/licenses/vkd3d-proton/LICENSE || \
    ! -s /usr/share/licenses/vkd3d-proton/NOTA.txt ]]; then
    echo "ERRORE: licenza o nota di VKD3D-Proton mancante" >&2
    exit 1
fi
test -x /usr/bin/vulkaninfo

# Verifica i pacchetti per il desktop remoto, le condivisioni, la stampa e Active Directory.
if ! rpm -q remmina remmina-plugins-rdp remmina-plugins-vnc remmina-plugins-secret \
    adcli sssd-ad oddjob-mkhomedir krdp samba samba-client samba-usershares cifs-utils \
    kio-extras kdenetwork-filesharing cups plasma-print-manager realmd freerdp sssd-client sssd-common; then echo "ERRORE: mancano pacchetti per le reti Windows" >&2; exit 1; fi

# Verifica lo scanner e i dizionari italiani del controllo ortografico.
if ! rpm -q skanpage hunspell-it hyphen-it mythes-it; then
    echo "ERRORE: mancano pacchetti per lo scanner o il controllo ortografico" >&2
    exit 1
fi
for percorso in /usr/share/hunspell/it_IT.dic /usr/share/hunspell/it_IT.aff \
    /usr/share/applications/org.kde.skanpage.desktop; do
    if [[ ! -f "$percorso" ]]; then
        echo "ERRORE: manca $percorso" >&2
        exit 1
    fi
done

# Verifica LibreOffice, i dati iniziali di Firebird e l'apertura dei PDF.
if ! rpm -q libreoffice-writer libreoffice-calc libreoffice-impress libreoffice-draw libreoffice-math libreoffice-base libreoffice-kf6 libreoffice-langpack-it libreoffice-help-it; then
    echo "ERRORE: mancano pacchetti per LibreOffice" >&2
    exit 1
fi
for percorso in /usr/share/applications/libreoffice-base.desktop \
    /usr/share/applications/libreoffice-calc.desktop \
    /usr/share/applications/libreoffice-draw.desktop \
    /usr/share/applications/libreoffice-impress.desktop \
    /usr/share/applications/libreoffice-math.desktop \
    /usr/share/applications/libreoffice-startcenter.desktop \
    /usr/share/applications/libreoffice-writer.desktop \
    /usr/lib64/libreoffice/program/libvclplug_kf6lo.so; do
    if [[ ! -f "$percorso" ]]; then
        echo "ERRORE: manca $percorso" >&2
        exit 1
    fi
done
for percorso in /usr/lib64/libreoffice/help/it \
    /usr/lib64/libreoffice/program/resource/it /usr/share/factory/var/lib/firebird; do
    if [[ ! -d "$percorso" ]]; then
        echo "ERRORE: manca la cartella $percorso" >&2
        exit 1
    fi
done
if [[ $(systemctl is-enabled firebird.service) == enabled ]]; then
    echo "ERRORE: firebird.service è abilitato" >&2
    exit 1
fi
for percorso in /var/lib/firebird /var/log/firebird; do
    if [[ -e "$percorso" || -L "$percorso" ]]; then
        echo "ERRORE: $percorso è ancora presente nell'immagine" >&2
        exit 1
    fi
done
if ! awk '
    /^[[:blank:]]*\[/ {
        nei_predefiniti = ($0 ~ /^[[:blank:]]*\[Default Applications\][[:space:]]*$/)
    }
    nei_predefiniti && /^[[:blank:]]*application\/pdf[[:blank:]]*=/ {
        righe_pdf++
        if ($0 == "application/pdf=org.kde.okular.desktop;") righe_okular++
    }
    END { exit (righe_pdf != 1 || righe_okular != 1) }
' "$MIMEAPPS"; then
    echo "ERRORE: serve una sola associazione predefinita per i PDF con Okular" >&2
    exit 1
fi

# Verifica le app per immagini, video, musica e PDF.
if ! rpm -q haruna vlc gwenview okular; then
    echo "ERRORE: mancano pacchetti per immagini, video, musica e PDF" >&2
    exit 1
fi
for percorso in /usr/share/applications/org.kde.haruna.desktop \
    /usr/share/applications/vlc.desktop \
    /usr/share/applications/org.kde.gwenview.desktop \
    /usr/share/applications/org.kde.okular.desktop \
    /etc/xdg/kde-mimeapps.list; do
    if [[ ! -f "$percorso" ]]; then
        echo "ERRORE: manca $percorso" >&2
        exit 1
    fi
done

# Verifica i componenti per firmware, stampa, scanner, accessibilità e macchine virtuali.
if ! rpm -q fwupd fwupd-efi plasma-discover; then echo "ERRORE: mancano pacchetti per il firmware del PC" >&2; exit 1; fi
if [[ ! -f /usr/lib64/qt6/plugins/discover/fwupd-backend.so ]]; then echo "ERRORE: manca il backend fwupd per il firmware di Discover" >&2; exit 1; fi
if ! rpm -q cups cups-filters ipp-usb gutenprint-cups hplip plasma-print-manager; then echo "ERRORE: mancano pacchetti per le stampanti" >&2; exit 1; fi
if ! rpm -q sane-backends sane-airscan; then echo "ERRORE: mancano pacchetti per gli scanner" >&2; exit 1; fi
if ! rpm -q orca speech-dispatcher speech-dispatcher-espeak-ng espeak-ng brltty; then echo "ERRORE: mancano pacchetti per l'accessibilità" >&2; exit 1; fi
if ! rpm -q open-vm-tools open-vm-tools-desktop virtualbox-guest-additions hyperv-daemons qemu-guest-agent spice-vdagent; then echo "ERRORE: mancano pacchetti per le macchine virtuali" >&2; exit 1; fi

# Le unità Samba devono essere installate e solo lo stato esatto "enabled" indica l'abilitazione.
for unita in smb.service nmb.service; do
    if [[ ! -f "/usr/lib/systemd/system/$unita" ]]; then echo "ERRORE: manca $unita" >&2; exit 1; fi
    if [[ $(systemctl is-enabled "$unita") == enabled ]]; then echo "ERRORE: $unita è abilitata" >&2; exit 1; fi
done
# Cerca i collegamenti di abilitazione di krdp senza accedere al bus utente.
unita_krdp=$(find /usr/lib/systemd/system /usr/lib/systemd/user -name '*krdp*' -print -quit)
if [[ -n "$unita_krdp" ]]; then
    collegamento_krdp=$(find /etc/systemd -type l -name '*krdp*' -print -quit)
    if [[ -n "$collegamento_krdp" ]]; then echo "ERRORE: krdp è abilitato tramite $collegamento_krdp" >&2; exit 1; fi
fi
# Verifica la zona predefinita del firewall nell'immagine.
if ! grep -qx 'DefaultZone=FedoraWorkstation' /etc/firewalld/firewalld.conf; then echo "ERRORE: la zona predefinita del firewall deve essere FedoraWorkstation" >&2; exit 1; fi

# Verifica i pacchetti e il modulo del kernel per copiare i file da Windows (Tumas Migra).
if ! rpm -q udisks2 xdg-user-dirs ntfs-3g; then echo "ERRORE: mancano pacchetti per Tumas Migra" >&2; exit 1; fi
if ! modulo_ntfs3=$(find "/usr/lib/modules/$KVER" -type f -name 'ntfs3.ko*' -print -quit) || [[ -z "$modulo_ntfs3" ]]; then
    echo "ERRORE: modulo ntfs3.ko non trovato per il kernel $KVER" >&2
    exit 1
fi

# Verifica l'installazione di WinBoat e i suoi percorsi su bootc.
if ! rpm -q podman podman-compose freerdp winboat; then
    echo "ERRORE: mancano pacchetti per WinBoat" >&2
    exit 1
fi
if ! test -x /usr/lib/winboat/winboat; then
    echo "ERRORE: /usr/lib/winboat/winboat manca o non è eseguibile" >&2
    exit 1
fi
if ! test "$(stat -c %a /usr/lib/winboat/chrome-sandbox)" = 755; then
    echo "ERRORE: /usr/lib/winboat/chrome-sandbox deve avere permessi 0755" >&2
    exit 1
fi
if ! test -f /usr/lib/tmpfiles.d/tumas-winboat.conf || \
    ! grep -qxF 'L+ /var/opt/winboat - - - - /usr/lib/winboat' /usr/lib/tmpfiles.d/tumas-winboat.conf; then
    echo "ERRORE: manca la direttiva tmpfiles per /var/opt/winboat" >&2
    exit 1
fi
if ! test -L /opt; then
    echo "ERRORE: il collegamento simbolico /opt non è stato ripristinato" >&2
    exit 1
fi
if ! test -f /usr/share/applications/winboat.desktop || \
    ! grep -q '^Exec=/usr/bin/winboat\([[:blank:]]\|$\)' /usr/share/applications/winboat.desktop; then
    echo "ERRORE: la voce di menu di WinBoat deve avviare /usr/bin/winboat" >&2
    exit 1
fi
if ! test "$(readlink -f /usr/bin/winboat)" = /usr/lib/winboat/winboat; then
    echo "ERRORE: /usr/bin/winboat deve puntare a /usr/lib/winboat/winboat" >&2
    exit 1
fi

# Verifica il caricamento all'avvio, i permessi di /dev/ntsync e il modulo del kernel.
if ! test -f /usr/lib/modules-load.d/ntsync.conf || ! awk -v attesa=ntsync '
    /^[[:blank:]]*(#|$)/ { next }
    { righe++; esatta = ($0 == attesa) }
    END { exit !(righe == 1 && esatta) }
' /usr/lib/modules-load.d/ntsync.conf; then
    echo "ERRORE: /usr/lib/modules-load.d/ntsync.conf manca o non contiene solo la direttiva ntsync" >&2
    exit 1
fi
if ! test -f /usr/lib/udev/rules.d/70-tumas-ntsync.rules || ! awk -v attesa='KERNEL=="ntsync", MODE="0666"' '
    /^[[:blank:]]*(#|$)/ { next }
    { righe++; esatta = ($0 == attesa) }
    END { exit !(righe == 1 && esatta) }
' /usr/lib/udev/rules.d/70-tumas-ntsync.rules; then
    echo "ERRORE: /usr/lib/udev/rules.d/70-tumas-ntsync.rules manca o non contiene solo la regola attesa" >&2
    exit 1
fi
if ! modulo_ntsync=$(find "/usr/lib/modules/$KVER" -type f -name 'ntsync.ko*' -print -quit) || [[ -z "$modulo_ntsync" ]]; then
    echo "ERRORE: modulo ntsync.ko non trovato per il kernel $KVER" >&2
    exit 1
fi
# Lo script e il servizio dell'orologio con Windows devono esserci.
test -x /usr/libexec/tumas-orologio-windows
test -f /usr/lib/systemd/system/tumas-orologio-windows.service

test -f /usr/share/applications/tumas-compat.desktop
grep -Fxq 'Exec=tumas compat run %f' /usr/share/applications/tumas-compat.desktop
grep -Fxq 'NoDisplay=true' /usr/share/applications/tumas-compat.desktop
grep -Fxq 'MimeType=application/x-ms-dos-executable;application/x-msdownload;application/x-msi;' \
    /usr/share/applications/tumas-compat.desktop
if command -v desktop-file-validate > /dev/null; then
    desktop-file-validate /usr/share/applications/tumas-compat.desktop
fi
awk -v tipi="${TIPI_MIME_WINDOWS[*]}" '
    /^[[:blank:]]*\[/ {
        nei_predefiniti = ($0 ~ /^[[:blank:]]*\[Default Applications\][[:space:]]*$/)
    }
    nei_predefiniti { presenti[$0] = 1 }
    END {
        n = split(tipi, windows, " ")
        for (i = 1; i <= n; i++) {
            if (!((windows[i] "=tumas-compat.desktop;") in presenti)) {
                print "ERRORE: associazione predefinita mancante per " windows[i] > "/dev/stderr"
                esito = 1
            }
        }
        exit esito
    }
' "$MIMEAPPS"

test -x /usr/libexec/tumas-direct3d
test -f /usr/lib/systemd/system/tumas-direct3d.service

test -x /usr/bin/tumas
tumas version > /tmp/tumas-versione.txt
grep -qF "Tumas OS ${VERSIONE_TUMAS}" /tmp/tumas-versione.txt
test -x /usr/libexec/tumasd
test -f /usr/lib/systemd/system/tumasd.service
test -f /usr/share/dbus-1/system-services/net.tumas.Tumasd1.service
test -f /usr/share/dbus-1/system.d/net.tumas.Tumasd1.conf
test -f /usr/share/polkit-1/actions/net.tumas.tumasd.policy
# La lista curata dei programmi Windows deve essere presente e leggibile.
test -f /usr/share/tumas/compat/programmi.toml
test -r /usr/share/tumas/compat/programmi.toml
# I permessi devono essere indipendenti dal clone (con umask 002 i dati erano a 0664).
test "$(stat -c %a /usr/bin/tumas)" = 755
test "$(stat -c %a /usr/libexec/tumasd)" = 755
test "$(stat -c %a /usr/lib/systemd/system/tumasd.service)" = 644
test "$(stat -c %a /usr/share/dbus-1/system-services/net.tumas.Tumasd1.service)" = 644
test "$(stat -c %a /usr/share/dbus-1/system.d/net.tumas.Tumasd1.conf)" = 644
test "$(stat -c %a /usr/share/polkit-1/actions/net.tumas.tumasd.policy)" = 644

# Verifica binario, file desktop, librerie dinamiche e pacchetti runtime di Tumas Center.
test -x /usr/bin/tumas-center
test "$(stat -c %a /usr/bin/tumas-center)" = 755
test -f /usr/share/applications/net.tumas.Center.desktop
test "$(stat -c %a /usr/share/applications/net.tumas.Center.desktop)" = 644
ldd /usr/bin/tumas-center > /tmp/tumas-center-ldd.txt
! grep -q 'not found' /tmp/tumas-center-ldd.txt
test "$?" -eq 0
rpm -q kf6-kirigami qt6-qtdeclarative > /dev/null

# Verifica il binario di Tumas Benvenuto e i file desktop del menu e dell'avvio
# automatico, controllando permessi, librerie dinamiche e voci Exec.
test -x /usr/bin/tumas-benvenuto
test "$(stat -c %a /usr/bin/tumas-benvenuto)" = 755
test -f /usr/share/applications/net.tumas.Benvenuto.desktop
test "$(stat -c %a /usr/share/applications/net.tumas.Benvenuto.desktop)" = 644
test -f /etc/xdg/autostart/net.tumas.Benvenuto.desktop
test "$(stat -c %a /etc/xdg/autostart/net.tumas.Benvenuto.desktop)" = 644
ldd /usr/bin/tumas-benvenuto > /tmp/tumas-benvenuto-ldd.txt
! grep -q 'not found' /tmp/tumas-benvenuto-ldd.txt
test "$?" -eq 0
grep -q '^Exec=tumas-benvenuto$' /etc/xdg/autostart/net.tumas.Benvenuto.desktop
grep -q '^Exec=tumas-benvenuto --sempre$' /usr/share/applications/net.tumas.Benvenuto.desktop
controlla_simboli

# Il binario Cisco si scarica sul PC. Nell'immagine serve solo il segnaposto.
errore_openh264() {
    echo "ERRORE: $*" >&2
    exit 1
}
if rpm -q openh264 >/dev/null; then
    errore_openh264 "Il pacchetto openh264 è presente nell'immagine."
fi
if rpm -q mozilla-openh264 >/dev/null; then
    errore_openh264 "Il pacchetto mozilla-openh264 è presente nell'immagine."
fi
rpm -q noopenh264 gstreamer1-plugin-openh264 >/dev/null ||
    errore_openh264 "Manca il segnaposto OpenH264 o il plugin GStreamer."
test -f "/usr/share/pki/rpm-gpg/RPM-GPG-KEY-fedora-$(rpm -E %fedora)-x86_64" ||
    errore_openh264 "Chiave Fedora per OpenH264 assente."
grep -rqs '^\[fedora-cisco-openh264\]' /usr/share/dnf5/repos.d /etc/yum.repos.d ||
    errore_openh264 "Repository fedora-cisco-openh264 assente."
test -x /usr/libexec/tumas-openh264 || errore_openh264 "Script tumas-openh264 assente o non eseguibile."
for percorso in /usr/lib/systemd/system/tumas-openh264.service \
    /usr/lib/systemd/system/tumas-openh264.timer \
    /usr/share/polkit-1/actions/net.tumas.openh264.policy \
    /etc/ld.so.conf.d/00-tumas-openh264.conf; do
    test -f "$percorso" && test -r "$percorso" || errore_openh264 "File assente o illeggibile: $percorso"
done
test -s /usr/share/licenses/tumas-openh264/BINARY_LICENSE.txt ||
    errore_openh264 "Testo della licenza binaria di OpenH264 assente o vuoto."

# Registra il percorso in /var nella cache. Sul PC il caricatore userà la
# libreria in /usr/lib64 finché quella scaricata in /var non sarà disponibile.
install -d -m 0755 /var/lib/tumas/openh264/lib64
install -m 0755 /usr/lib64/libopenh264.so.8 /var/lib/tumas/openh264/lib64/libopenh264.so.8
ldconfig
rm -rf /var/lib/tumas/openh264
rmdir /var/lib/tumas 2>/dev/null || true
ldconfig -p | grep -F '/var/lib/tumas/openh264/lib64/libopenh264.so.8' >/dev/null ||
    errore_openh264 "La cache del caricatore non contiene la libreria OpenH264 in /var."
test ! -e /var/lib/tumas/openh264 || errore_openh264 "La cartella del codec è rimasta nell'immagine."

### 11. Pulizia
dnf5 clean all
# Stato di dnf che non deve finire nell'immagine (segnalato da bootc container lint).
rm -rf /run/dnf /var/lib/dnf/repos
