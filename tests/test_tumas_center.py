from pathlib import Path
import unittest


RADICE = Path(__file__).resolve().parents[1]


class TestTumasCenter(unittest.TestCase):
    def setUp(self):
        testo = (RADICE / "Containerfile").read_text(encoding="utf-8")
        fasi = [fase.splitlines() for fase in testo.split("\nFROM ")[1:]]
        self.center = next(fase for fase in fasi if fase[0].endswith(" AS center"))
        self.sistema = fasi[-1]

    def test_containerfile_compila_center_sulla_base_finale(self):
        self.assertEqual(self.center[0], self.sistema[0] + " AS center")
        self.assertEqual(self.sistema[0], "quay.io/fedora-ostree-desktops/kinoite:45")
        istruzioni = "\n".join(self.center[1:]).replace("\\\n", "").splitlines()
        istruzioni = [" ".join(riga.split()) for riga in istruzioni]
        self.assertEqual([riga for riga in istruzioni if riga.startswith(("RUN ", "COPY "))], [
            "COPY build_files/pacchetti-da-allineare.sh /pacchetti-da-allineare.sh",
            "RUN set -o pipefail && mkdir -p /center-meta "
            "&& rpm -qa --qf '%{NAME} %{EPOCHNUM}:%{VERSION}-%{RELEASE}.%{ARCH}\\n' "
            "| LC_ALL=C sort > /center-meta/prima.txt",
            "RUN dnf5 install -y --setopt=install_weak_deps=False "
            "gcc-c++ cmake ninja-build qt6-qtbase-devel qt6-qtdeclarative-devel "
            "kf6-kirigami-devel extra-cmake-modules && dnf5 clean all",
            "RUN set -o pipefail "
            "&& rpm -qa --qf '%{NAME} %{EPOCHNUM}:%{VERSION}-%{RELEASE}.%{ARCH}\\n' "
            "| LC_ALL=C sort > /center-meta/dopo.txt "
            "&& bash /pacchetti-da-allineare.sh /center-meta/prima.txt /center-meta/dopo.txt "
            "> /center-meta/pacchetti-da-allineare.txt",
            "COPY strumenti/center /center",
            "RUN cmake -S /center -B /center-build -G Ninja "
            "-DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX=/usr -DBUILD_TESTING=OFF "
            "&& cmake --build /center-build "
            "&& DESTDIR=/center-install cmake --install /center-build",
        ])

    def test_containerfile_copia_solo_i_file_installati_di_center(self):
        copie = [
            "COPY --from=center --chmod=0755 /center-install/usr/bin/tumas-center /usr/bin/tumas-center",
            "COPY --from=center --chmod=0644 "
            "/center-install/usr/share/applications/net.tumas.Center.desktop "
            "/usr/share/applications/net.tumas.Center.desktop",
            "COPY --from=center --chmod=0755 /center-install/usr/bin/tumas-benvenuto /usr/bin/tumas-benvenuto",
            "COPY --from=center --chmod=0644 "
            "/center-install/usr/share/applications/net.tumas.Benvenuto.desktop "
            "/usr/share/applications/net.tumas.Benvenuto.desktop",
            "COPY --from=center --chmod=0644 "
            "/center-install/etc/xdg/autostart/net.tumas.Benvenuto.desktop "
            "/etc/xdg/autostart/net.tumas.Benvenuto.desktop",
        ]
        self.assertEqual([riga for riga in self.sistema if riga.startswith("COPY --from=center ")], copie)
        ultima_copia_strumenti = max(
            indice for indice, riga in enumerate(self.sistema) if riga.startswith("COPY --from=strumenti ")
        )
        avvio_build = next(
            indice for indice, riga in enumerate(self.sistema) if riga.startswith("RUN --mount=type=bind,from=ctx,")
        )
        self.assertLess(ultima_copia_strumenti, self.sistema.index(copie[0]))
        self.assertLess(self.sistema.index(copie[-1]), avvio_build)
        self.assertNotRegex("\n".join(self.sistema), r"-devel|extra-cmake-modules|gcc-c\+\+|cmake|ninja-build")

    def test_build_controlla_center_dopo_tumas_e_prima_della_pulizia(self):
        righe = (RADICE / "build_files/build.sh").read_text(encoding="utf-8").splitlines()
        inizio = next(i for i, riga in enumerate(righe) if riga.startswith("### 10. Controlli"))
        fine = righe.index("### 11. Pulizia")
        controlli = righe[inizio:fine]
        ultimo_permesso = controlli.index(
            'test "$(stat -c %a /usr/share/polkit-1/actions/net.tumas.tumasd.policy)" = 644'
        )
        self.assertIn("test -x /usr/bin/tumas-benvenuto", controlli)
        inizio_benvenuto = controlli.index("test -x /usr/bin/tumas-benvenuto")
        self.assertEqual([
            riga for riga in controlli[ultimo_permesso + 1:inizio_benvenuto]
            if riga and not riga.startswith("#")
        ], [
            "test -x /usr/bin/tumas-center",
            'test "$(stat -c %a /usr/bin/tumas-center)" = 755',
            "test -f /usr/share/applications/net.tumas.Center.desktop",
            'test "$(stat -c %a /usr/share/applications/net.tumas.Center.desktop)" = 644',
            "ldd /usr/bin/tumas-center > /tmp/tumas-center-ldd.txt",
            "! grep -q 'not found' /tmp/tumas-center-ldd.txt",
            'test "$?" -eq 0',
            "rpm -q kf6-kirigami qt6-qtdeclarative > /dev/null",
        ])
