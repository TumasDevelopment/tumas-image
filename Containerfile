# Tumas OS: la ricetta del sistema.
# Base: Fedora Kinoite (KDE Plasma) con bootc. La grafica arriva da tumas-artwork,
# copiata in ./artwork da scripts/prepara-grafica.sh (sul Mac) o dal workflow (in CI).

# Fase 1: genera schemi colore e sfondi dalle palette, controllando il contrasto.
FROM registry.fedoraproject.org/fedora:45 AS grafica
RUN dnf5 install -y --setopt=install_weak_deps=False python3 librsvg2-tools \
    && dnf5 clean all
COPY artwork/palettes /artwork/palettes
COPY artwork/logos /artwork/logos
COPY artwork/scripts /artwork/scripts
RUN python3 -I /artwork/scripts/contrasto.py /artwork/palettes \
    && python3 -I /artwork/scripts/genera.py /artwork /out \
    && bash /artwork/scripts/genera-png.sh /out

# Fase 2: contesto per build.sh. Non finisce nell'immagine finale.
FROM scratch AS ctx
COPY build_files /
COPY system_files /system_files
COPY artwork/icons /artwork/icons
COPY artwork/fonts /artwork/fonts
COPY artwork/logos /artwork/logos
COPY --from=grafica /out /artwork/generata

# Fase 3: il sistema.
FROM quay.io/fedora-ostree-desktops/kinoite:45

RUN --mount=type=bind,from=ctx,source=/,target=/ctx \
    --mount=type=cache,dst=/var/cache \
    --mount=type=cache,dst=/var/log \
    --mount=type=tmpfs,dst=/tmp \
    /ctx/build.sh

# Verifica che l'immagine sia un sistema bootc valido.
RUN bootc container lint
