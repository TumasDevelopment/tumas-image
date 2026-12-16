from pathlib import Path
import unittest


RADICE = Path(__file__).resolve().parents[1]


class TestTumasBenvenuto(unittest.TestCase):
    def test_containerfile_copia_benvenuto_dopo_center_e_prima_della_build(self):
        testo = (RADICE / "Containerfile").read_text(encoding="utf-8")
        sistema = testo.rsplit("\nFROM ", 1)[-1].splitlines()
        ultima_copia_center = sistema.index(
            "COPY --from=center --chmod=0644 "
            "/center-install/usr/share/applications/net.tumas.Center.desktop "
            "/usr/share/applications/net.tumas.Center.desktop"
        )
        avvio_build = next(
            indice for indice, riga in enumerate(sistema) if riga.startswith("RUN --mount=type=bind,from=ctx,")
        )
        self.assertEqual([riga for riga in sistema[ultima_copia_center + 1:avvio_build] if riga], [
            "COPY --from=center --chmod=0755 /center-install/usr/bin/tumas-benvenuto /usr/bin/tumas-benvenuto",
            "COPY --from=center --chmod=0644 "
            "/center-install/usr/share/applications/net.tumas.Benvenuto.desktop "
            "/usr/share/applications/net.tumas.Benvenuto.desktop",
            "COPY --from=center --chmod=0644 "
            "/center-install/etc/xdg/autostart/net.tumas.Benvenuto.desktop "
            "/etc/xdg/autostart/net.tumas.Benvenuto.desktop",
        ])

    def test_build_controlla_benvenuto_dopo_center_e_prima_della_pulizia(self):
        righe = (RADICE / "build_files/build.sh").read_text(encoding="utf-8").splitlines()
        inizio = next(i for i, riga in enumerate(righe) if riga.startswith("### 10. Controlli"))
        fine = righe.index("### 11. Pulizia")
        controlli = righe[inizio:fine]
        fine_center = controlli.index("rpm -q kf6-kirigami qt6-qtdeclarative > /dev/null")
        comandi = [riga for riga in controlli[fine_center + 1:] if riga and not riga.startswith("#")]
        benvenuto = [
            "test -x /usr/bin/tumas-benvenuto",
            'test "$(stat -c %a /usr/bin/tumas-benvenuto)" = 755',
            "test -f /usr/share/applications/net.tumas.Benvenuto.desktop",
            'test "$(stat -c %a /usr/share/applications/net.tumas.Benvenuto.desktop)" = 644',
            "test -f /etc/xdg/autostart/net.tumas.Benvenuto.desktop",
            'test "$(stat -c %a /etc/xdg/autostart/net.tumas.Benvenuto.desktop)" = 644',
            "ldd /usr/bin/tumas-benvenuto > /tmp/tumas-benvenuto-ldd.txt",
            "! grep -q 'not found' /tmp/tumas-benvenuto-ldd.txt",
            'test "$?" -eq 0',
            "grep -q '^Exec=tumas-benvenuto$' /etc/xdg/autostart/net.tumas.Benvenuto.desktop",
            "grep -q '^Exec=tumas-benvenuto --sempre$' /usr/share/applications/net.tumas.Benvenuto.desktop",
        ]
        self.assertEqual(comandi[:len(benvenuto)], benvenuto)
        self.assertEqual(comandi[len(benvenuto):].count("controlla_simboli"), 1)
