import re
import unittest
from pathlib import Path


RADICE = Path(__file__).resolve().parents[1]
URL_RPM = "https://github.com/winboat-org/winboat/releases/download/v0.9.2/winboat-0.9.2-x86_64.rpm"
SHA256 = "748dd6cdffe860cf96fc9a1eb34ed8fb9aa035f02f16b385fb1bd97540a2bdf1"
DIRETTIVA_TMPFILES = "L+ /var/opt/winboat - - - - /usr/lib/winboat"
FILE_TMPFILES = "/usr/lib/tmpfiles.d/tumas-winboat.conf"
FILE_DESKTOP = "/usr/share/applications/winboat.desktop"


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
