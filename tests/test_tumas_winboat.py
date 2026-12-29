import re
import unittest
from pathlib import Path


RADICE = Path(__file__).resolve().parents[1]
URL_RPM = "https://github.com/winboat-org/winboat/releases/download/v0.9.2/winboat-0.9.2-x86_64.rpm"
SHA256 = "748dd6cdffe860cf96fc9a1eb34ed8fb9aa035f02f16b385fb1bd97540a2bdf1"
DIRETTIVA_TMPFILES = "L+ /var/opt/winboat - - - - /usr/lib/winboat"
FILE_TMPFILES = "/usr/lib/tmpfiles.d/tumas-winboat.conf"
FILE_DESKTOP = "/usr/share/applications/winboat.desktop"
ANCORA_GUIDA = "windows-in-macchina-virtuale-winboat"
TITOLO_GIRO = "## Giro 0.4.6 (Fase 4, Windows in macchina virtuale)"


class TestTumasWinBoat(unittest.TestCase):
    def leggi(self, percorso):
        return (RADICE / percorso).read_text(encoding="utf-8")

    def senza_commenti(self, testo):
        righe = (riga for riga in testo.splitlines(keepends=True)
                 if not riga.lstrip().startswith("#"))
        return re.sub(r"[ \t]*\\\n[ \t]*", " ", "".join(righe))

    def setUp(self):
        self.build = self.leggi("build_files/build.sh")
        pacchetti = self.build.split("### 1. Pacchetti\n", 1)[1].split("\n### 2. ", 1)[0]
        blocco = pacchetti.split("    adcli sssd-ad oddjob-mkhomedir\n", 1)[1]
        self.installazione = self.senza_commenti(blocco.split("# Flathub è", 1)[0])

    def verifica_ordine(self, blocco, righe_attese):
        righe = blocco.splitlines()
        posizione = 0
        for riga in righe_attese:
            self.assertIn(riga, righe[posizione:])
            posizione = righe.index(riga, posizione) + 1

    def verifica_arresto(self, blocco, condizione):
        self.assertRegex(
            blocco,
            rf'(?m)^if {re.escape(condizione)}; then\n'
            r'    echo "ERRORE: [^"\n]+" >&2\n'
            r'    exit 1\nfi$',
        )

    def test_scaricamento_e_installazione_verificata(self):
        self.assertIn("set -ouex pipefail", self.senza_commenti(self.build).splitlines())
        self.verifica_ordine(self.installazione, (
            "WINBOAT_VERSIONE=0.9.2",
            f"WINBOAT_URL={URL_RPM}",
            f"WINBOAT_SHA256={SHA256}",
            "WINBOAT_RPM=/tmp/winboat-0.9.2-x86_64.rpm",
            "dnf5 -y install --setopt=install_weak_deps=False podman-compose",
            'curl -fsSL --retry 3 "$WINBOAT_URL" -o "$WINBOAT_RPM"',
            r"""printf '%s  %s\n' "$WINBOAT_SHA256" "$WINBOAT_RPM" | sha256sum -c""",
            'dnf5 -y install "$WINBOAT_RPM"',
            'rm "$WINBOAT_RPM"',
        ))
        transazioni = re.findall(
            r"(?m)^[ \t]*dnf5\b[^\n]*\binstall\b[^\n]* podman-compose(?:[ \t]|$)",
            self.senza_commenti(self.build),
        )
        self.assertEqual(len(transazioni), 1)

    def test_percorsi_bootc_menu_e_permessi(self):
        lettura_opt = "! opt_destinazione=$(readlink /opt)"
        self.verifica_arresto(self.installazione, lettura_opt)
        self.verifica_ordine(self.installazione, (
            f"if {lettura_opt}; then",
            "rm /opt",
            "mkdir /opt",
            'dnf5 -y install "$WINBOAT_RPM"',
            "mv -T /opt/winboat /usr/lib/winboat",
            "rmdir /opt",
            'ln -sT "$opt_destinazione" /opt',
            "ln -sfnT /usr/lib/winboat/winboat /usr/bin/winboat",
            r"sed -i -E 's@^Exec=/opt/winboat/winboat([[:blank:]]|$)@Exec=/usr/bin/winboat\1@' "
            + FILE_DESKTOP,
            "chmod 0755 /usr/lib/winboat/chrome-sandbox",
        ))

    def test_tmpfiles(self):
        self.assertEqual(self.leggi("system_files" + FILE_TMPFILES), DIRETTIVA_TMPFILES + "\n")

    def test_controlli_della_build(self):
        controlli = self.build.split("\n### 10. ", 1)[1].split("\n### 11. ", 1)[0]
        dopo_migra = controlli.split("if ! modulo_ntfs3=", 1)[1].split("\nfi\n", 1)[1]
        blocco = self.senza_commenti(dopo_migra.split("# Verifica il caricamento all'avvio", 1)[0])
        condizioni = (
            "! rpm -q podman podman-compose freerdp winboat",
            "! test -x /usr/lib/winboat/winboat",
            '! test "$(stat -c %a /usr/lib/winboat/chrome-sandbox)" = 755',
            f"! test -f {FILE_TMPFILES} || ! grep -qxF '{DIRETTIVA_TMPFILES}' {FILE_TMPFILES}",
            "! test -L /opt",
            f"! test -f {FILE_DESKTOP} || "
            rf"! grep -q '^Exec=/usr/bin/winboat\([[:blank:]]\|$\)' {FILE_DESKTOP}",
            '! test "$(readlink -f /usr/bin/winboat)" = /usr/lib/winboat/winboat',
        )
        for condizione in condizioni:
            with self.subTest(condizione=condizione):
                self.verifica_arresto(blocco, condizione)

    def verifica_contenuto(self, testo, frammenti):
        testo = " ".join(testo.split())
        for frammento in frammenti:
            with self.subTest(frammento=frammento):
                self.assertIn(frammento, testo)

    def test_readme_presenta_windows_in_macchina_virtuale(self):
        readme = self.leggi("README.md")
        titolo = "- **Windows in macchina virtuale**"
        self.assertEqual(len(re.findall(rf"(?m)^{re.escape(titolo)}", readme)), 1)
        elenco = readme.split("\n## Cosa cambia rispetto a Fedora Kinoite\n", 1)[1]
        elenco, firma, _ = elenco.partition("\n### Cambiare la chiave di firma\n")
        self.assertTrue(firma)
        voci = re.findall(r"(?m)^- \*\*[^*]+\*\*", elenco)
        self.assertEqual(voci[-2:], ["- **Tumas Migra**", titolo])
        voce = re.search(rf"(?m)^{re.escape(titolo)}:.*(?:\n  .+)*", elenco)
        self.assertIsNotNone(voce)
        self.verifica_contenuto(voce.group(), (
            "WinBoat (licenza MIT)", "Windows completo", "macchina virtuale gestita da Podman",
            "programmi in finestre separate", "Windows e la licenza non sono inclusi",
            "almeno 4 GB di RAM per la macchina virtuale", "2 thread", "32 GB di spazio libero",
            "Con Podman il passaggio USB non è disponibile", "porte di rete sono casuali",
            "`tumas compat vm`", "controlla se il PC è pronto per WinBoat", "cosa manca",
            f"(docs/GUIDA-SISTEMA-INSTALLATO.md#{ANCORA_GUIDA})",
        ))
        self.assertNotIn("Controlla lo stato con", " ".join(voce.group().split()))

    def test_giro_0_4_6_elenca_le_cinque_prove(self):
        documento = self.leggi("docs/windows/DA-CORREGGERE.md")
        titoli = re.findall(r"(?m)^## .+$", documento)
        self.assertEqual(titoli.count(TITOLO_GIRO), 1)
        indice = titoli.index(TITOLO_GIRO)
        self.assertEqual(titoli[indice - 1:indice + 9], [
            "## Giro 0.4.5 (Fase 4, Tumas Migra)", TITOLO_GIRO,
            "## Giro 0.5.1 (Fase 5, accanto a Windows)",
            "## Giro 0.5.2 (Fase 5, Wine a 32 bit e OneDrive)",
            "## Giro 0.5.3 (Fase 5, codec)",
            "## Giro 0.5.4 (Fase 5, correzione KDE Frameworks)",
            "## Giro 0.5.5 (Fase 5, H.264, scanner e italiano)",
            "## Giro 0.5.6 (Fase 5, accesso, guida dei tester e rapporto)",
            "## Giro 0.5.7 (Fase 5, app complete, Benvenuto corretto e guide)",
            "## Ancora da correggere",
        ])
        sezione = documento.split(f"\n{TITOLO_GIRO}\n\n", 1)[1].split("\n## ", 1)[0]
        self.assertTrue(sezione.startswith("La versione dell'immagine è 0.4.6.\n"))
        introduzione = sezione.split("\n- ", 1)[0]
        self.verifica_contenuto(introduzione, (
            "WinBoat 0.9.2", "fissato tramite impronta SHA256", "`podman-compose`",
            "Windows e la licenza non sono inclusi",
            f"(../GUIDA-SISTEMA-INSTALLATO.md#{ANCORA_GUIDA})",
        ))
        prove = re.findall(r"(?m)^- ([^\n]*(?:\n  .+)*)", sezione)
        attese = (
            ("Aprire WinBoat dal menu delle applicazioni", "verificare che si apra",
             "rilevi Podman e la virtualizzazione (KVM)"),
            ("Al primo avvio scegliere Podman", "Docker", "scelta resti dopo il riavvio"),
            ("Installare Windows", "ISO e una licenza proprie", "almeno 4 GB di RAM",
             "2 thread", "32 GB di disco", "verificare che Windows si avvii"),
            ("Aprire un programma Windows", "compaia in una finestra", "`tumas compat vm`",
             "controlli se il PC è pronto per WinBoat", "indichi cosa manca"),
            ("con Podman il passaggio USB non sia disponibile", "porte di rete siano casuali",
             "l'aggiornamento di WinBoat arrivi con l'immagine di Tumas OS"),
        )
        self.assertEqual(len(prove), len(attese))
        for prova, frammenti in zip(prove, attese):
            self.verifica_contenuto(prova, frammenti)

    def test_versione_0_5_7(self):
        for percorso, riga in (
            ("image-template.env", 'VERSIONE_TUMAS="0.5.7"'),
            ("Containerfile", "ARG VERSIONE_TUMAS=0.5.7"),
            ("build_files/build.sh", 'VERSIONE_TUMAS="${VERSIONE_TUMAS:-0.5.7}"'),
            ("scripts/windows/costruisci-iso.sh",
             '# L\'etichetta vale per esempio "0.5.7.AAAAMMGG": versione e data della costruzione.'),
        ):
            with self.subTest(percorso=percorso):
                contenuto = self.leggi(percorso)
                self.assertIn(riga, contenuto.splitlines())
                if percorso == "build_files/build.sh":
                    self.assertNotRegex(contenuto, r"(?m)^VERSIONE_TUMAS=.*0\.5\.6")
                else:
                    self.assertNotIn("0.5.6", contenuto)
        readme = self.leggi("README.md")
        self.assertRegex(readme, r'(?m)^- \*\*Identità\*\*: "Tumas OS 0\.5\.7 Alpha"')
        self.assertNotIn("0.5.6", readme)
