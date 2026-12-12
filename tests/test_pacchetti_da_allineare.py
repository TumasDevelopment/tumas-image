from pathlib import Path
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
            "ALLINEA=/ctx/pacchetti-da-allineare.txt",
            'if [[ -s "$ALLINEA" ]]; then',
            'dnf5 -y install "${voci_da_allineare[@]}"',
            'if ! rpm -q "$voce" > /dev/null; then',
            "dnf5 -y swap fedora-logos generic-logos",
            "semanage fcontext",
        ]
        posizione = inizio
        for istruzione in istruzioni:
            posizione = testo.index(istruzione, posizione, fine) + len(istruzione)
        for programma in ("tumas-center", "tumas-benvenuto"):
            self.assertLess(fine, testo.index(f"ldd /usr/bin/{programma}"))
