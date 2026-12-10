from pathlib import Path
import unittest


RADICE = Path(__file__).resolve().parents[1]


class TestTumasStrumenti(unittest.TestCase):
    def test_containerfile_compila_e_copia_binari_e_file_di_sistema(self):
        testo = (RADICE / "Containerfile").read_text(encoding="utf-8")
        fasi = [fase.splitlines() for fase in testo.split("\nFROM ")[1:]]
        self.assertEqual([fase[0] for fase in fasi], [
            "registry.fedoraproject.org/fedora:45 AS grafica",
            "registry.fedoraproject.org/fedora:45 AS strumenti",
            "quay.io/fedora-ostree-desktops/kinoite:45 AS center",
            "scratch AS ctx",
            "quay.io/fedora-ostree-desktops/kinoite:45",
        ])
        _, strumenti, _, contesto, sistema = fasi
        self.assertIn("RUN dnf5 install -y --setopt=install_weak_deps=False rust cargo \\", strumenti)
        self.assertIn("    && dnf5 clean all", strumenti)
        self.assertIn("COPY strumenti /strumenti", strumenti)
        self.assertIn("RUN cd /strumenti && cargo build --release --locked", strumenti)
        self.assertFalse(any("strumenti" in riga for riga in contesto if riga.startswith("COPY ")))
        copie = [
            "COPY --from=strumenti --chmod=0755 /strumenti/target/release/tumas "
            "/usr/bin/tumas",
            "COPY --from=strumenti --chmod=0755 /strumenti/target/release/tumasd "
            "/usr/libexec/tumasd",
            "COPY --from=strumenti --chmod=0644 /strumenti/crates/tumasd/dati/tumasd.service "
            "/usr/lib/systemd/system/tumasd.service",
            "COPY --from=strumenti --chmod=0644 /strumenti/crates/tumasd/dati/net.tumas.Tumasd1.service "
            "/usr/share/dbus-1/system-services/net.tumas.Tumasd1.service",
            "COPY --from=strumenti --chmod=0644 /strumenti/crates/tumasd/dati/net.tumas.Tumasd1.conf "
            "/usr/share/dbus-1/system.d/net.tumas.Tumasd1.conf",
            "COPY --from=strumenti --chmod=0644 /strumenti/crates/tumasd/dati/net.tumas.tumasd.policy "
            "/usr/share/polkit-1/actions/net.tumas.tumasd.policy",
            "COPY --from=strumenti --chmod=0644 /strumenti/crates/tumas/dati/compat/programmi.toml "
            "/usr/share/tumas/compat/programmi.toml",
        ]
        self.assertEqual([riga for riga in testo.splitlines() if riga.startswith("COPY --from=strumenti ")], copie)
        inizio = sistema.index("ARG DATA_BUILD")
        fine = sistema.index("    /ctx/build.sh")
        self.assertEqual([
            riga for riga in sistema if riga.startswith("COPY ") and "strumenti" in riga
        ], copie)
        for copia in copie:
            self.assertLess(inizio, sistema.index(copia))
            self.assertLess(sistema.index(copia), fine)

    def test_containerfile_imposta_i_permessi_dei_file_di_tumasd(self):
        righe = (RADICE / "Containerfile").read_text(encoding="utf-8").splitlines()
        copie = [riga for riga in righe if riga.startswith("COPY --from=strumenti ")]
        self.assertEqual(len(copie), 7)
        binari = ("/strumenti/target/release/tumas", "/strumenti/target/release/tumasd")
        for copia in copie:
            with self.subTest(copia=copia):
                campi = copia.split()
                self.assertEqual(len(campi), 5)
                _, _, flag, sorgente, _ = campi
                if sorgente in binari:
                    self.assertEqual(flag, "--chmod=0755")
                elif sorgente == "/strumenti/crates/tumas/dati/compat/programmi.toml":
                    self.assertEqual(flag, "--chmod=0644")
                else:
                    prefisso = "/strumenti/crates/tumasd/dati/"
                    self.assertTrue(sorgente.startswith(prefisso))
                    self.assertIn(sorgente[len(prefisso):], (
                        "tumasd.service", "net.tumas.Tumasd1.service",
                        "net.tumas.Tumasd1.conf", "net.tumas.tumasd.policy",
                    ))
                    self.assertEqual(flag, "--chmod=0644")

    def test_build_controlla_la_versione_dopo_os_release(self):
        righe = (RADICE / "build_files/build.sh").read_text(encoding="utf-8").splitlines()
        inizio = next(i for i, riga in enumerate(righe) if riga.startswith("### 10. Controlli"))
        fine = righe.index("### 11. Pulizia")
        self.assertLess(righe.index("} >> /usr/lib/os-release"), inizio)
        controlli = righe[inizio:fine]
        eseguibile = controlli.index("test -x /usr/bin/tumas")
        versione = controlli.index("tumas versione > /tmp/tumas-versione.txt")
        confronto = controlli.index('grep -qF "Tumas OS ${VERSIONE_TUMAS}" /tmp/tumas-versione.txt')
        self.assertLess(eseguibile, versione)
        self.assertLess(versione, confronto)

    def test_build_controlla_tumasd_e_i_file_di_sistema(self):
        righe = (RADICE / "build_files/build.sh").read_text(encoding="utf-8").splitlines()
        inizio = next(i for i, riga in enumerate(righe) if riga.startswith("### 10. Controlli"))
        fine = righe.index("### 11. Pulizia")
        controlli = righe[inizio:fine]
        confronto = controlli.index('grep -qF "Tumas OS ${VERSIONE_TUMAS}" /tmp/tumas-versione.txt')
        attesi = [
            "test -x /usr/libexec/tumasd",
            "test -f /usr/lib/systemd/system/tumasd.service",
            "test -f /usr/share/dbus-1/system-services/net.tumas.Tumasd1.service",
            "test -f /usr/share/dbus-1/system.d/net.tumas.Tumasd1.conf",
            "test -f /usr/share/polkit-1/actions/net.tumas.tumasd.policy",
        ]
        self.assertEqual(controlli[confronto + 1:confronto + 1 + len(attesi)], attesi)

    def test_build_controlla_i_permessi_dei_file_di_tumasd(self):
        righe = (RADICE / "build_files/build.sh").read_text(encoding="utf-8").splitlines()
        inizio = next(i for i, riga in enumerate(righe) if riga.startswith("### 10. Controlli"))
        fine = righe.index("### 11. Pulizia")
        controlli = righe[inizio:fine]
        esistenza = [
            "test -x /usr/libexec/tumasd",
            "test -f /usr/lib/systemd/system/tumasd.service",
            "test -f /usr/share/dbus-1/system-services/net.tumas.Tumasd1.service",
            "test -f /usr/share/dbus-1/system.d/net.tumas.Tumasd1.conf",
            "test -f /usr/share/polkit-1/actions/net.tumas.tumasd.policy",
        ]
        ultimo = controlli.index(esistenza[-1])
        self.assertEqual(controlli[ultimo + 1 - len(esistenza):ultimo + 1], esistenza)
        permessi = [
            'test "$(stat -c %a /usr/bin/tumas)" = 755',
            'test "$(stat -c %a /usr/libexec/tumasd)" = 755',
            'test "$(stat -c %a /usr/lib/systemd/system/tumasd.service)" = 644',
            'test "$(stat -c %a /usr/share/dbus-1/system-services/net.tumas.Tumasd1.service)" = 644',
            'test "$(stat -c %a /usr/share/dbus-1/system.d/net.tumas.Tumasd1.conf)" = 644',
            'test "$(stat -c %a /usr/share/polkit-1/actions/net.tumas.tumasd.policy)" = 644',
        ]
        self.assertTrue(controlli[ultimo + 1].startswith("# "))
        self.assertIn("programmi Windows", controlli[ultimo + 1])
        self.assertEqual(controlli[ultimo + 2:ultimo + 4], [
            "test -f /usr/share/tumas/compat/programmi.toml",
            "test -r /usr/share/tumas/compat/programmi.toml",
        ])
        self.assertTrue(controlli[ultimo + 4].startswith("# I permessi "))
        self.assertEqual(controlli[ultimo + 5:ultimo + 5 + len(permessi)], permessi)

    def test_guida_spiega_i_due_comandi_del_tema_di_avvio(self):
        guida = (RADICE / "docs/GUIDA-SISTEMA-INSTALLATO.md").read_text(encoding="utf-8")
        _, titolo, testo = guida.partition("\n## Cambiare il tema di avvio")
        self.assertTrue(titolo)
        sezione = testo.split("\n## ", 1)[0]
        paragrafo = sezione.rsplit("\n\n", 1)[-1]
        self.assertIn("`tumasd`", paragrafo)
        self.assertIn("`sudo tumas-palette avvio PALETTE chiaro|scuro`", paragrafo)
        self.assertIn("`tumas theme avvio PALETTE chiaro|scuro`", paragrafo)
        self.assertIn("password di amministratore", paragrafo)
        self.assertIn("dal riavvio successivo", paragrafo)
        self.assertNotIn("introdurrà", paragrafo)
        self.assertNotIn("provvisorio", paragrafo)

    def test_workflow_fa_il_checkout_prima_del_build(self):
        self.assertIn("strumenti/", (RADICE / ".gitignore").read_text(encoding="utf-8").splitlines())
        testo = (RADICE / ".github/workflows/build.yml").read_text(encoding="utf-8")
        intestazione, corpo = testo.split("\nname: ", 1)
        self.assertIn("STRUMENTI_DEPLOY_KEY", intestazione)
        passi = [blocco.split("\n", 1) for blocco in corpo.split("\n      - name: ")[1:]]
        nomi = [nome for nome, _ in passi]
        checkout = "Checkout tumas-strumenti"
        self.assertEqual(nomi.count(checkout), 1)
        self.assertLess(nomi.index("Checkout tumas-artwork"), nomi.index(checkout))
        self.assertLess(nomi.index(checkout), nomi.index("Build Image"))
        righe = [riga.strip() for riga in dict(passi)[checkout].splitlines()]
        for riga in (
            "repository: TumasDevelopment/tumas-strumenti",
            "path: strumenti",
            "ssh-key: ${{ secrets.STRUMENTI_DEPLOY_KEY }}",
            "persist-credentials: false",
        ):
            self.assertIn(riga, righe)

    def test_justfile_prepara_il_ramo_scelto(self):
        testo = (RADICE / "Justfile").read_text(encoding="utf-8")
        intestazione = "[group('Utility')]\nprepara-strumenti ramo=\"main\":\n"
        self.assertIn(intestazione, testo)
        ricetta = testo.split(intestazione, 1)[1].split("\n\n", 1)[0].strip()
        self.assertTrue(ricetta.startswith("scripts/prepara-strumenti.sh ../tumas-strumenti "))
        self.assertIn("ramo", ricetta)

    def test_script_esporta_i_file_salvati(self):
        righe = (RADICE / "scripts/prepara-strumenti.sh").read_text(encoding="utf-8").splitlines()
        for riga in (
            "set -euo pipefail",
            'sorgente="${1:-../tumas-strumenti}"',
            'ramo="${2:-main}"',
            'git -C "$sorgente" archive --format=tar "$ramo" | tar -x -C strumenti',
            'commit=$(git -C "$sorgente" rev-parse "$ramo^{commit}" | cut -c1-7)',
        ):
            self.assertIn(riga, righe)

    def test_iso_prepara_gli_strumenti_e_registra_la_provenienza(self):
        testo = (RADICE / "scripts/windows/costruisci-iso.sh").read_text(encoding="utf-8")
        self.assertIn('[rif. strumenti]', testo)
        self.assertIn('repo_strumenti="$(dirname "$repo_grafica")/tumas-strumenti"', testo)
        self.assertIn('rif_strumenti="${6:-main}"', testo)
        self.assertIn('aggiorna_copia "$repo_strumenti" "$lavoro/tumas-strumenti" "$rif_strumenti"', testo)
        locale = testo.split("\nif (( immagine_locale )); then\n", 1)[1].split("\nelse\n", 1)[0]
        prepara = 'scripts/prepara-strumenti.sh "$lavoro/tumas-strumenti" HEAD'
        self.assertLess(locale.index(prepara), locale.index("\n    just build\n"))
        righe = testo.splitlines()
        grafica = next(i for i, riga in enumerate(righe) if 'echo "tumas-artwork: $rif_grafica @' in riga)
        self.assertIn('echo "tumas-strumenti: $rif_strumenti @', righe[grafica + 1])
