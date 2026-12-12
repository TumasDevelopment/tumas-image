# Tumas OS: la ricetta del sistema.
# Base: Fedora Kinoite (KDE Plasma) con bootc. La grafica arriva da tumas-artwork,
# copiata in ./artwork da scripts/prepara-grafica.sh (sul Mac) o dal workflow (in CI).

# Versione di Tumas OS e data della costruzione: le passano il Justfile (CI) e
# scripts/costruisci-vm.sh, leggendo VERSIONE_TUMAS da image-template.env.
# I valori qui sotto valgono solo per un "podman build" lanciato a mano.
ARG VERSIONE_TUMAS=0.5.3
ARG DATA_BUILD=sviluppo

# Fase 1: genera dalle palette schemi colore, sfondi e grafica di sistema (avvio,
# splash, Plasma Setup, avatar, installatore), controllando il contrasto.
FROM registry.fedoraproject.org/fedora:45 AS grafica
RUN dnf5 install -y --setopt=install_weak_deps=False python3 librsvg2-tools libjxl-utils \
    && dnf5 clean all
COPY artwork/palettes /artwork/palettes
COPY artwork/logos /artwork/logos
COPY artwork/scripts /artwork/scripts
COPY build_files/tumas-sfondo-setup.py /tumas-sfondo-setup.py
RUN python3 -I /artwork/scripts/contrasto.py /artwork/palettes \
    && python3 -I /artwork/scripts/genera.py /artwork /out \
    && python3 -I /tumas-sfondo-setup.py /out \
    && bash /artwork/scripts/genera-png.sh /out \
    && python3 -I /artwork/scripts/genera-sistema.py /artwork /out

# Fase 2: compila tumas e tumasd dai sorgenti di tumas-strumenti.
FROM registry.fedoraproject.org/fedora:45 AS strumenti
RUN dnf5 install -y --setopt=install_weak_deps=False rust cargo \
    && dnf5 clean all
COPY strumenti /strumenti
RUN cd /strumenti && cargo build --release --locked

# Fase 3: compila Tumas Center con le stesse librerie Qt/KDE dell'immagine finale.
FROM quay.io/fedora-ostree-desktops/kinoite:45 AS center
COPY build_files/pacchetti-da-allineare.sh /pacchetti-da-allineare.sh
RUN set -o pipefail && mkdir -p /center-meta \
    && rpm -qa --qf '%{NAME} %{EPOCHNUM}:%{VERSION}-%{RELEASE}.%{ARCH}\n' \
    | LC_ALL=C sort > /center-meta/prima.txt
RUN dnf5 install -y --setopt=install_weak_deps=False \
    gcc-c++ cmake ninja-build qt6-qtbase-devel qt6-qtdeclarative-devel \
    kf6-kirigami-devel extra-cmake-modules \
    && dnf5 clean all
RUN set -o pipefail \
    && rpm -qa --qf '%{NAME} %{EPOCHNUM}:%{VERSION}-%{RELEASE}.%{ARCH}\n' \
    | LC_ALL=C sort > /center-meta/dopo.txt \
    && bash /pacchetti-da-allineare.sh /center-meta/prima.txt /center-meta/dopo.txt \
    > /center-meta/pacchetti-da-allineare.txt
COPY strumenti/center /center
RUN cmake -S /center -B /center-build -G Ninja \
    -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_INSTALL_PREFIX=/usr \
    -DBUILD_TESTING=OFF \
    && cmake --build /center-build \
    && DESTDIR=/center-install cmake --install /center-build

# Fase 4: contesto per build.sh. Non finisce nell'immagine finale.
FROM scratch AS ctx
COPY build_files /
COPY system_files /system_files
COPY cosign.pub /cosign.pub
COPY artwork/icons /artwork/icons
COPY artwork/fonts /artwork/fonts
COPY artwork/logos /artwork/logos
COPY --from=grafica /out /artwork/generata
COPY \
    --from=center /center-meta/pacchetti-da-allineare.txt /pacchetti-da-allineare.txt

# Fase 5: il sistema.
FROM quay.io/fedora-ostree-desktops/kinoite:45
ARG VERSIONE_TUMAS
ARG DATA_BUILD

COPY --from=strumenti --chmod=0755 /strumenti/target/release/tumas /usr/bin/tumas
COPY --from=strumenti --chmod=0755 /strumenti/target/release/tumasd /usr/libexec/tumasd
COPY --from=strumenti --chmod=0644 /strumenti/crates/tumasd/dati/tumasd.service /usr/lib/systemd/system/tumasd.service
COPY --from=strumenti --chmod=0644 /strumenti/crates/tumasd/dati/net.tumas.Tumasd1.service /usr/share/dbus-1/system-services/net.tumas.Tumasd1.service
COPY --from=strumenti --chmod=0644 /strumenti/crates/tumasd/dati/net.tumas.Tumasd1.conf /usr/share/dbus-1/system.d/net.tumas.Tumasd1.conf
COPY --from=strumenti --chmod=0644 /strumenti/crates/tumasd/dati/net.tumas.tumasd.policy /usr/share/polkit-1/actions/net.tumas.tumasd.policy
COPY --from=strumenti --chmod=0644 /strumenti/crates/tumas/dati/compat/programmi.toml /usr/share/tumas/compat/programmi.toml
COPY --from=center --chmod=0755 /center-install/usr/bin/tumas-center /usr/bin/tumas-center
COPY --from=center --chmod=0644 /center-install/usr/share/applications/net.tumas.Center.desktop /usr/share/applications/net.tumas.Center.desktop
COPY --from=center --chmod=0755 /center-install/usr/bin/tumas-benvenuto /usr/bin/tumas-benvenuto
COPY --from=center --chmod=0644 /center-install/usr/share/applications/net.tumas.Benvenuto.desktop /usr/share/applications/net.tumas.Benvenuto.desktop
COPY --from=center --chmod=0644 /center-install/etc/xdg/autostart/net.tumas.Benvenuto.desktop /etc/xdg/autostart/net.tumas.Benvenuto.desktop

RUN --mount=type=bind,from=ctx,source=/,target=/ctx \
    --mount=type=cache,dst=/var/cache \
    --mount=type=cache,dst=/var/log \
    --mount=type=tmpfs,dst=/tmp \
    /ctx/build.sh

# Versione mostrata da "bootc status" (altrimenti resterebbe quella di Kinoite).
LABEL org.opencontainers.image.version="${VERSIONE_TUMAS}.${DATA_BUILD}"

# Verifica che l'immagine sia un sistema bootc valido.
RUN bootc container lint
