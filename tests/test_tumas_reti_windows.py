import re
import shlex
import unittest
from pathlib import Path


RADICE = Path(__file__).resolve().parents[1]
PACCHETTI_NUOVI = {
    "remmina", "remmina-plugins-rdp", "remmina-plugins-vnc", "remmina-plugins-secret",
    "adcli", "sssd-ad", "oddjob-mkhomedir",
}
PACCHETTI_VERIFICATI = PACCHETTI_NUOVI | {
    "krdp", "samba", "samba-client", "samba-usershares", "cifs-utils", "kio-extras",
    "kdenetwork-filesharing", "cups", "plasma-print-manager", "realmd", "freerdp",
    "sssd-client", "sssd-common",
}
TITOLO_GUIDA = "## Reti Windows"
TITOLO_GIRO = "## Giro 0.4.4 (Fase 4, reti Windows)"
PACCHETTI_AD = "`realmd`, `adcli`, `sssd-ad` e `oddjob-mkhomedir`"
STATO_PREDEFINITO = (
    "Samba (`smb`, `nmb`) e krdp sono spenti di serie. "
    "Il firewall usa la zona `FedoraWorkstation` di Fedora: la porta 445 è chiusa, "
    "le porte da 1025 a 65535 sono aperte. La porta 3389 del Desktop remoto è tra "
    "queste e risponde solo quando accendi il server RDP."
)
RICARICA_FIREWALL = "sudo firewall-cmd --reload"


class TestTumasRetiWindows(unittest.TestCase):
    def leggi(self, percorso):
        return (RADICE / percorso).read_text(encoding="utf-8")

    def build_senza_commenti(self):
        build = self.leggi("build_files/build.sh").replace("\\\n", " ")
        return "\n".join(riga for riga in build.splitlines() if not riga.lstrip().startswith("#"))

    def verifica_contenuto(self, testo, frammenti):
        testo = " ".join(testo.split())
        for frammento in frammenti:
            with self.subTest(frammento=frammento):
                self.assertIn(frammento, testo)

    def test_pacchetti_in_una_sola_transazione(self):
        transazioni = []
        for riga in re.findall(r"(?m)^[ \t]*dnf5\b[^\n]*", self.build_senza_commenti()):
            argomenti = shlex.split(riga, comments=True)
            if "install" in argomenti and PACCHETTI_NUOVI.intersection(argomenti):
                transazioni.append(argomenti)

        self.assertEqual(len(transazioni), 1)
        transazione = transazioni[0]
        self.assertEqual(transazione[:4], ["dnf5", "-y", "install", "--setopt=install_weak_deps=False"])
        self.assertFalse(any(argomento.endswith(".i686") for argomento in transazione[4:]))
        self.assertCountEqual(transazione[4:], PACCHETTI_NUOVI)

    def test_controlli_della_build(self):
        build = self.build_senza_commenti()
        verifiche_rpm = re.findall(r"(?m)^if ! rpm -q ([^;]+); then [^\n]*exit 1; fi$", build)
        verifiche_reti = [
            pacchetti for pacchetti in map(shlex.split, verifiche_rpm)
            if PACCHETTI_NUOVI.intersection(pacchetti)
        ]
        self.assertEqual(len(verifiche_reti), 1)
        self.assertCountEqual(verifiche_reti[0], PACCHETTI_VERIFICATI)
        self.assertRegex(
            build,
            r'(?m)^for unita in smb\.service nmb\.service; do\n'
            r'    if \[\[ ! -f "/usr/lib/systemd/system/\$unita" \]\]; then [^\n]*exit 1; fi\n'
            r'    if \[\[ \$\(systemctl is-enabled "\$unita"\) == enabled \]\]; '
            r'then [^\n]*exit 1; fi\ndone$',
        )
        self.assertRegex(
            build,
            r"(?m)^unita_krdp=\$\(find /usr/lib/systemd/system /usr/lib/systemd/user "
            r"-name '\*krdp\*' -print -quit\)\n"
            r'if \[\[ -n "\$unita_krdp" \]\]; then\n'
            r"    collegamento_krdp=\$\(find /etc/systemd -type l -name '\*krdp\*' -print -quit\)\n"
            r'    if \[\[ -n "\$collegamento_krdp" \]\]; then [^\n]*exit 1; fi\nfi$',
        )
        self.assertRegex(
            build,
            r"(?m)^if ! grep -qx 'DefaultZone=FedoraWorkstation' /etc/firewalld/firewalld\.conf; "
            r"then [^\n]*exit 1; fi$",
        )
        self.assertNotRegex(build, r"\bsystemctl\b[^\n;]*\benable\s+[^\n;]*\b(?:smb|nmb|krdp)\b")
        self.assertNotRegex(build, r"\bfirewall-cmd\b|/etc/samba\b")

    def test_guida_descrive_le_reti_windows(self):
        guida = self.leggi("docs/GUIDA-SISTEMA-INSTALLATO.md")
        titoli = re.findall(r"(?m)^## .+$", guida)
        self.assertEqual(titoli.count(TITOLO_GUIDA), 1)
        self.assertEqual(titoli[-10:], [
            "## Dual boot con Windows", "## Copiare i file da Windows (Tumas Migra)",
            TITOLO_GUIDA, "## Stampanti", "## Documenti e ufficio",
            "## Immagini, video e PDF", "## Scanner",
            "## Controllo ortografico", "## Firmware del PC", "## Accessibilità",
        ])
        sezioni = re.split(r"(?m)^### (.+)\n", guida.split(f"{TITOLO_GUIDA}\n", 1)[1])
        self.assertEqual(sezioni[1::2], [
            "Cartelle e stampanti di altri PC",
            "Condividere le proprie cartelle",
            "Collegarsi a un PC Windows",
            "Farsi controllare da remoto",
            "Active Directory",
        ])
        introduzione, cartelle, condivisione, rdp, remoto, dominio = sezioni[::2]
        self.verifica_contenuto(introduzione, (STATO_PREDEFINITO,))
        self.verifica_contenuto(cartelle, (
            "In Dolphin apri la voce Rete", "`smb://nome-pc` nella barra degli indirizzi",
            "Impostazioni di sistema e scegli Stampanti",
            "Il client Samba e il supporto per la stampa sono già installati",
            "Non serve attivare servizi né modificare il firewall",
        ))
        self.verifica_contenuto(condivisione, (
            "La condivisione è spenta di serie",
            "`smb` e `nmb` non sono abilitate e la porta 445 è chiusa",
            "La riga con `getent` copia in `/etc/group` il gruppo `usershares` fornito "
            "dall'immagine prima di aggiungervi l'utente",
            "Esci e rientra nella sessione",
            "In Dolphin fai clic con il tasto destro sulla cartella, apri Proprietà e scegli Condivisione",
            "La prima volta Dolphin ti chiede di impostare una password per Samba. "
            "Usala insieme al tuo nome utente per accedere dagli altri PC",
            "senza premere «Correggi i permessi»",
            "Le altre cartelle personali restano protette",
            "Se sposti file da un'altra cartella, ripeti `chcon` per renderli accessibili",
        ))
        self.assertNotRegex(condivisione, r"\b(?:setsebool|semanage)\b")
        self.assertEqual(re.findall(r"(?ms)^```bash\n(.*?)^```$", condivisione), [
            "\n".join((
                "sudo systemctl enable --now smb",
                "sudo firewall-cmd --permanent --add-service=samba",
                RICARICA_FIREWALL,
                "grep -q '^usershares:' /etc/group || getent group usershares | sudo tee -a /etc/group",
                "sudo usermod -aG usershares NOMEUTENTE",
                "",
            )),
            "chcon -R -t samba_share_t ~/CARTELLA\n",
            "\n".join((
                "sudo systemctl disable --now smb",
                "sudo firewall-cmd --permanent --remove-service=samba",
                RICARICA_FIREWALL,
                "",
            )),
            "restorecon -R -F ~/CARTELLA\n",
        ])
        self.verifica_contenuto(rdp, (
            "In Remmina scegli il protocollo RDP", "il nome o l'indirizzo del PC Windows",
            "deve essere attivo il Desktop remoto, disponibile nelle edizioni Pro",
            "salvare le password nel portafoglio tramite Secret Service (`remmina-plugins-secret`)",
        ))
        self.verifica_contenuto(remoto, (
            "Apri Impostazioni di sistema e scegli Desktop remoto (krdp). "
            "Con «Aggiungi nuovo…» crea un utente e una password dedicati, "
            "poi accendi «Abilita il server RDP». "
            "Da quel momento gli altri PC della rete possono raggiungere la porta 3389 "
            "senza comandi per il firewall. Accendi il server solo su reti fidate. "
            "Per chiudere l'accesso spegni «Abilita il server RDP» nella stessa "
            "schermata e lascia spento «Automaticamente all'accesso».",
        ))
        self.assertNotIn("firewall-cmd", remoto)
        self.assertNotRegex(remoto, r"(?m)^(?: {0,3}(?:`{3,}|~{3,})|(?: {4}|\t)\S)")
        self.verifica_contenuto(dominio, (
            f"I pacchetti {PACCHETTI_AD} sono già nell'immagine",
            "`realm discover DOMINIO`", "`sudo realm join -U amministratore DOMINIO`",
            "Accedi con `utente@dominio`", "Per uscire dal dominio esegui `sudo realm leave`",
            "L'operazione è manuale. La versione guidata è prevista nella PRO.",
        ))

    def test_readme_descrive_le_reti_windows(self):
        readme = self.leggi("README.md")
        self.assertEqual(len(re.findall(r"(?m)^- \*\*Reti Windows\*\*", readme)), 1)
        elenco = readme.split("\n## Cosa cambia rispetto a Fedora Kinoite\n", 1)[1]
        elenco, firma, _ = elenco.partition("\n### Cambiare la chiave di firma\n")
        self.assertTrue(firma)
        voci = re.findall(r"(?m)^- \*\*([^*]+)\*\*", elenco)
        self.assertEqual(voci[-3:], ["Reti Windows", "Tumas Migra", "Windows in macchina virtuale"])
        voce = elenco.split("- **Reti Windows**:", 1)[1].split("\n- **Tumas Migra**", 1)[0]
        self.verifica_contenuto(voce, (
            "il client Samba e il supporto per la stampa condivisa",
            "aprire le cartelle dei PC Windows da Dolphin e di usare le loro stampanti condivise",
            "Remmina si collega ai PC Windows con RDP", f"{PACCHETTI_AD} per Active Directory",
            STATO_PREDEFINITO, "docs/GUIDA-SISTEMA-INSTALLATO.md#reti-windows",
            "spiega come attivare e disattivare i servizi e come richiudere le porte",
        ))

    def test_giro_0_4_4_elenca_le_sei_prove(self):
        documento = self.leggi("docs/windows/DA-CORREGGERE.md")
        titoli = re.findall(r"(?m)^## .+$", documento)
        self.assertEqual(titoli.count(TITOLO_GIRO), 1)
        indice = titoli.index(TITOLO_GIRO)
        self.assertEqual(titoli[indice - 1:indice + 11], [
            "## Giro 0.4.3 (Fase 4, dual boot)", TITOLO_GIRO,
            "## Giro 0.4.5 (Fase 4, Tumas Migra)",
            "## Giro 0.4.6 (Fase 4, Windows in macchina virtuale)",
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
        self.assertTrue(sezione.startswith("La versione dell'immagine è 0.4.4.\n"))
        self.verifica_contenuto(sezione, (
            "client Samba e il supporto per la stampa condivisa",
            "Remmina con i plugin RDP, VNC e Secret Service", STATO_PREDEFINITO,
        ))
        self.assertIn("Active Directory (`realmd`, `adcli`, `sssd-ad`, `oddjob-mkhomedir`)",
                      " ".join(sezione.split()))
        prove = re.findall(r"(?m)^- (.+(?:\n  .+)*)", sezione)
        attese = (
            ("cartella condivisa di un PC Windows in Dolphin dalla voce Rete",
             "`smb://nome-pc`", "leggere e scrivere un file di prova"),
            ("stampante condivisa da un PC Windows", "stampare una pagina di prova"),
            ("Condividere una cartella con i comandi della guida", "un PC Windows la veda",
             "richiudere la condivisione", "non sia più raggiungibile"),
            ("Collegarsi a un PC Windows con Remmina (RDP)", "la password si salvi nel portafoglio"),
            ("Farsi controllare da un PC Windows con il Desktop remoto di Plasma (krdp) "
             "dopo avere acceso il server RDP. Poi spegnere il server RDP e verificare "
             "che il PC non sia più raggiungibile via RDP.",),
            ("Se c'è un dominio di prova", "`realm discover DOMINIO`", "che trovi il dominio"),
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
