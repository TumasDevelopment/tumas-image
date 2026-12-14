from pathlib import Path
import os
import subprocess
import tempfile
import unittest


RADICE = Path(__file__).resolve().parents[1]
SCRIPT = RADICE / "build_files/pacchetti-da-allineare.sh"


class TestPacchettiDaAllineare(unittest.TestCase):
    def confronta(self, prima, dopo):
        with tempfile.TemporaryDirectory() as cartella:
            elenco_prima = Path(cartella) / "prima.txt"
            elenco_dopo = Path(cartella) / "dopo.txt"
            elenco_prima.write_text(prima, encoding="utf-8")
            elenco_dopo.write_text(dopo, encoding="utf-8")
            esito = subprocess.run(
                ["bash", SCRIPT, elenco_prima, elenco_dopo],
                check=True, capture_output=True, text=True,
            )
        return esito.stdout

    def test_elenchi_identici(self):
        elenco = "qt6-qtbase 0:6.11.2-1.fc45.x86_64\n"
        self.assertEqual(self.confronta(elenco, elenco), "")

    def test_pacchetto_aggiornato(self):
        self.assertEqual(self.confronta(
            "qt6-qtbase 0:6.11.2-1.fc45.x86_64\n",
            "qt6-qtbase 0:6.12.1-1.fc45.x86_64\n",
        ), "qt6-qtbase-0:6.12.1-1.fc45.x86_64\n")

    def test_pacchetto_solo_nel_secondo_elenco(self):
        elenco = "qt6-qtbase 0:6.12.1-1.fc45.x86_64\n"
        self.assertEqual(self.confronta(elenco, elenco + "gcc-c++ 0:1-1.x86_64\n"), "")

    def test_pacchetto_solo_nel_primo_elenco(self):
        elenco = "qt6-qtbase 0:6.12.1-1.fc45.x86_64\n"
        self.assertEqual(self.confronta(elenco + "pacchetto 0:1-1.noarch\n", elenco), "")

    def test_differenza_di_sola_epoch(self):
        self.assertEqual(self.confronta(
            "pacchetto 0:1.0-1.fc45.x86_64\n", "pacchetto 1:1.0-1.fc45.x86_64\n",
        ), "pacchetto-1:1.0-1.fc45.x86_64\n")

    def test_righe_vuote(self):
        self.assertEqual(self.confronta(
            "\npacchetto 0:1-1.noarch\n\n", "\n\npacchetto 0:2-1.noarch\n\n",
        ), "pacchetto-0:2-1.noarch\n")

    def test_primo_elenco_vuoto(self):
        self.assertEqual(self.confronta("", "pacchetto 0:1-1.noarch\n"), "")

    def test_uscita_ordinata(self):
        self.assertEqual(self.confronta(
            "zeta 0:1-1.noarch\nalfa 0:1-1.noarch\n",
            "zeta 0:2-1.noarch\nalfa 0:2-1.noarch\n",
        ), "alfa-0:2-1.noarch\nzeta-0:2-1.noarch\n")

    def test_stesso_pacchetto_su_piu_architetture(self):
        self.assertEqual(self.confronta(
            "pacchetto 0:1-1.i686\npacchetto 0:1-1.x86_64\n",
            "pacchetto 0:2-1.x86_64\npacchetto 0:1-1.i686\n",
        ), "pacchetto-0:2-1.x86_64\n")

    def test_sintassi_bash(self):
        subprocess.run(["bash", "-n", SCRIPT], check=True)

    def test_numero_di_argomenti_errato(self):
        for argomenti in ([], ["prima"], ["prima", "dopo", "altro"]):
            with self.subTest(argomenti=argomenti):
                esito = subprocess.run(["bash", SCRIPT, *argomenti], capture_output=True, text=True)
                self.assertEqual(esito.returncode, 2)
                self.assertEqual(esito.stdout, "")
                self.assertIn("Uso:", esito.stderr)

    def test_center_registra_i_pacchetti_e_ctx_copia_il_risultato(self):
        testo = (RADICE / "Containerfile").read_text(encoding="utf-8")
        fasi = testo.replace("\\\n", "").split("\nFROM ")[1:]
        center = next(fase for fase in fasi if fase.splitlines()[0].endswith(" AS center"))
        center = "\n".join(" ".join(riga.split()) for riga in center.splitlines())
        elenco_rpm = "rpm -qa --qf '%{NAME} %{EPOCHNUM}:%{VERSION}-%{RELEASE}.%{ARCH}\\n'"
        istruzioni = [
            "COPY build_files/pacchetti-da-allineare.sh /pacchetti-da-allineare.sh",
            f"{elenco_rpm} | LC_ALL=C sort > /center-meta/prima.txt",
            "RUN dnf5 install -y --setopt=install_weak_deps=False ",
            f"{elenco_rpm} | LC_ALL=C sort > /center-meta/dopo.txt",
            "bash /pacchetti-da-allineare.sh /center-meta/prima.txt /center-meta/dopo.txt "
            "> /center-meta/pacchetti-da-allineare.txt",
        ]
        posizione = 0
        for istruzione in istruzioni:
            posizione = center.index(istruzione, posizione) + len(istruzione)

        ctx = next(fase for fase in fasi if fase.splitlines()[0] == "scratch AS ctx")
        self.assertIn(
            "COPY --from=center /center-meta/pacchetti-da-allineare.txt /pacchetti-da-allineare.txt",
            [" ".join(riga.split()) for riga in ctx.splitlines()],
        )

    def test_build_allinea_i_pacchetti_prima_dello_swap_e_di_ldd(self):
        testo = (RADICE / "build_files/build.sh").read_text(encoding="utf-8")
        inizio = testo.index("\n### 1. Pacchetti\n")
        fine = testo.index("\n### 2. ", inizio)
        istruzioni = [
            "PREFISSI_FAMIGLIE=(kf6- qt6-)",
            "ALLINEA=/ctx/pacchetti-da-allineare.txt",
            'if [[ -s "$ALLINEA" ]]; then',
            'dnf5 -y install "${voci_da_allineare[@]}"',
            'dnf5 -y upgrade "${prefisso}*"',
            'if ! rpm -q "$nome" > /dev/null; then',
            "controlla_uniformita_famiglia kf6- kf6-kirigami-addons",
            "dnf5 -y swap fedora-logos generic-logos",
            "semanage fcontext",
        ]
        posizione = inizio
        for istruzione in istruzioni:
            posizione = testo.index(istruzione, posizione, fine) + len(istruzione)
        for programma in ("tumas-center", "tumas-benvenuto"):
            self.assertLess(fine, testo.index(f"ldd /usr/bin/{programma}"))

    def test_build_aggiorna_le_famiglie_presenti_per_intero(self):
        testo = (RADICE / "build_files/build.sh").read_text(encoding="utf-8")
        sezione = testo.split("### 1. Pacchetti\n", 1)[1].split("\n### 2. ", 1)[0]
        self.assertTrue(sezione.startswith("PREFISSI_FAMIGLIE=(kf6- qt6-)\n"))
        self.assertIn(
            'for prefisso in "${PREFISSI_FAMIGLIE[@]}"; do\n'
            '        for voce in "${voci_da_allineare[@]}"; do\n'
            '            if [[ "$voce" == "$prefisso"* ]]; then\n'
            '                dnf5 -y upgrade "${prefisso}*"\n'
            '                break\n',
            sezione,
        )

    def test_build_controlla_le_versioni_kf6_con_esclusione(self):
        testo = (RADICE / "build_files/build.sh").read_text(encoding="utf-8")
        funzione = testo.split("# INIZIO UNIFORMITA\n", 1)[1].split("# FINE UNIFORMITA", 1)[0]
        self.assertIn("rpm -qa --qf '%{NAME} %{VERSION}\\n'", funzione)
        self.assertIn("sort -u", funzione)
        self.assertIn('!($1 in esclusi)', funzione)
        self.assertIn('"$prefisso" "$pacchetti" >&2', funzione)
        self.assertIn("if ! controlla_uniformita_famiglia kf6- kf6-kirigami-addons; then\n"
                      "        exit 1", testo)

    def test_uniformita_famiglia_con_rpm_finto(self):
        testo = (RADICE / "build_files/build.sh").read_text(encoding="utf-8")
        funzione = testo.split("# INIZIO UNIFORMITA\n", 1)[1].split("# FINE UNIFORMITA", 1)[0]
        casi = (
            ("kf6-kcoreaddons 6.33.0\nkf6-kio 6.33.0", 0),
            ("kf6-kcoreaddons 6.33.0\nkf6-kio 6.32.0", 1),
            ("kf6-kcoreaddons 6.33.0\nkf6-kio 6.33.0\nkf6-kirigami-addons 1.0\nqt6-qtbase 6.12.1", 0),
        )
        with tempfile.TemporaryDirectory() as cartella:
            script = Path(cartella) / "uniformita.sh"
            script.write_text(
                'set -euo pipefail\nrpm() { printf "%s\\n" "$RIGHE_RPM"; }\n'
                + funzione + "controlla_uniformita_famiglia kf6- kf6-kirigami-addons\n",
                encoding="utf-8",
            )
            for righe, codice in casi:
                with self.subTest(righe=righe):
                    esito = subprocess.run(
                        ["bash", script], env={**os.environ, "RIGHE_RPM": righe},
                        capture_output=True, text=True,
                    )
                    self.assertEqual(esito.returncode, codice, esito.stderr)
                    if codice:
                        self.assertIn("versioni diverse nella famiglia kf6-", esito.stderr)
                        for riga in righe.splitlines():
                            self.assertIn(riga, esito.stderr)
                    else:
                        self.assertEqual(esito.stderr, "")

    def test_build_controlla_i_simboli_del_desktop_prima_della_pulizia(self):
        testo = (RADICE / "build_files/build.sh").read_text(encoding="utf-8")
        funzione = testo.split("controlla_simboli() {\n", 1)[1].split("\n}\n", 1)[0]
        for elemento in (
            '[[ -e "$oggetto" ]] || continue', 'ldd -r "$oggetto"', "undefined symbol", "not found",
            "/usr/lib64/libKF6*.so.6", "/usr/lib64/libQt6*.so.6", "/usr/lib64/libPlasma*.so.6",
            "/usr/lib64/libkworkspace6.so.6", "/usr/libexec/plasma-login-greeter",
            "/usr/bin/plasma-login-wallpaper", "/usr/bin/plasmashell", "/usr/bin/kwin_wayland",
            "/usr/bin/systemsettings", "/usr/bin/dolphin", "/usr/bin/konsole", "/usr/bin/tumas-center",
            "/usr/bin/tumas-benvenuto",
        ):
            self.assertIn(elemento, funzione)
        sezione = testo.split("\n### 10. Controlli", 1)[1].split("\n### 11. Pulizia", 1)[0]
        self.assertLess(sezione.index("grep -q '^Exec=tumas-benvenuto --sempre$'"),
                        sezione.index("\ncontrolla_simboli\n"))
