import re
import unittest
from pathlib import Path


RADICE = Path(__file__).resolve().parents[1]
GUIDA = RADICE / "docs/GUIDA-SISTEMA-INSTALLATO.md"
TITOLI = (
    "## Aggiornare e tornare indietro",
    "## Cambiare il tema di avvio (schermata della passphrase del disco cifrato)",
    '## Avviso "fstab has been modified" sui sistemi installati prima della 0.1.11',
    "## Verifica della firma degli aggiornamenti",
    "## Installare applicazioni",
    "## Librerie su richiesta",
    "## Codec",
    "## Tumas Center",
    "## Tumas Benvenuto",
    "## Programmi Windows",
    "## Windows in macchina virtuale (WinBoat)",
    "## Dual boot con Windows",
    "## Copiare i file da Windows (Tumas Migra)",
    "## Reti Windows",
    "## Stampanti",
    "## Documenti e ufficio",
    "## Immagini, video e PDF",
    "## Scanner",
    "## Controllo ortografico",
    "## Firmware del PC",
    "## Accessibilità",
)
TITOLO_GIRO_COMPAT = "## Giro 0.4.1 (Fase 4, Wine e programmi Windows)"
TITOLO_GIRO_GIOCHI = "## Giro 0.4.2 (Fase 4, giochi e NTSYNC)"
TITOLO_GIRO_DUALBOOT = "## Giro 0.4.3 (Fase 4, dual boot)"
TITOLO_GIRO_RETI = "## Giro 0.4.4 (Fase 4, reti Windows)"
TITOLO_GIRO_MIGRA = "## Giro 0.4.5 (Fase 4, Tumas Migra)"
TITOLO_GIRO_VM = "## Giro 0.4.6 (Fase 4, Windows in macchina virtuale)"
TITOLO_GIRO_ACCANTO_A_WINDOWS = "## Giro 0.5.1 (Fase 5, accanto a Windows)"
VOCI_DUALBOOT = (
    "salva la chiave di ripristino BitLocker", "Windows può chiederla dopo modifiche all'avvio",
    "Lascia Secure Boot attivo", "come amministratore", "`powercfg /h off`",
    "disattivare l'Avvio rapido",
    "Con l'Avvio rapido attivo, le partizioni NTFS si aprono solo in lettura",
    "voce «Windows» nel menu di avvio", "solo nelle installazioni nuove dalla 0.4.3",
    "menu di avvio del firmware",
    "Lo sblocco tramite TPM non è disponibile in Dolphin",
    "All'avvio, se Tumas OS rileva Windows", "in ora locale", "`timedatectl`",
    "`RTC in local TZ: yes`", "`sudo timedatectl set-local-rtc 0`",
)
LIMITI_COMPAT = (
    "anti-cheat a livello di kernel", "Adobe Creative Cloud", "Office recente",
    "driver per Windows", "alcuni sistemi anticopia",
)
VOCE_FSTAB = '### Avviso "fstab has been modified" a ogni comando bootc'
COLLEGAMENTO = (
    "Per chi ha già installato Tumas OS: "
    "[Guida al sistema installato](docs/GUIDA-SISTEMA-INSTALLATO.md)."
)


class TestGuidaSistemaInstallato(unittest.TestCase):
    def setUp(self):
        self.assertTrue(GUIDA.is_file(), f"Guida mancante: {GUIDA.name}")
        self.guida = GUIDA.read_bytes().decode("utf-8")

    def corpo_sezione(self, documento, titolo):
        inizio = re.search(rf"^{re.escape(titolo)}\n", documento, re.MULTILINE)
        self.assertIsNotNone(inizio, f"Intestazione mancante: {titolo}")
        livello = titolo.index(" ")
        return re.split(
            rf"^#{{1,{livello}}} ", documento[inizio.end():],
            maxsplit=1, flags=re.MULTILINE,
        )[0]

    def blocco_sh(self, sezione):
        blocchi = re.findall(r"^```sh\n(.*?)^```$", sezione, re.MULTILINE | re.DOTALL)
        self.assertEqual(len(blocchi), 1)
        return blocchi[0].removesuffix("\n")

    def test_intestazioni_in_ordine(self):
        intestazioni = re.findall(r"^## .+$", self.guida, re.MULTILINE)
        self.assertEqual(intestazioni, list(TITOLI))

    def test_sezioni_firmware_stampanti_accessibilita_una_volta_e_in_ordine(self):
        intestazioni = re.findall(r"(?m)^## .+$", self.guida)
        for titolo in ("## Stampanti", "## Firmware del PC", "## Accessibilità"):
            with self.subTest(titolo=titolo):
                self.assertEqual(intestazioni.count(titolo), 1)

        ordine = (
            "## Stampanti", "## Scanner", "## Controllo ortografico",
            "## Firmware del PC", "## Accessibilità",
        )
        for prima, dopo in zip(ordine, ordine[1:]):
            with self.subTest(prima=prima, dopo=dopo):
                self.assertLess(intestazioni.index(prima), intestazioni.index(dopo))

    def test_guida_spiega_il_firmware(self):
        sezione = " ".join(self.corpo_sezione(self.guida, "## Firmware del PC").split())
        for voce in (
            "fwupd", "LVFS", "Discover", "`fwupdmgr get-devices`",
            "`fwupdmgr refresh`", "`fwupdmgr get-updates`", "`fwupdmgr update`",
            "Non tutti i produttori pubblicano su LVFS", "istruzioni del produttore del PC",
            "salva i dati importanti", "collega l'alimentatore", "non spegnere il PC",
            "BitLocker", "chiave di ripristino",
            "`tumas update` aggiorna il sistema, non il firmware.",
            "`tumas rollback` non riporta indietro il firmware.",
            "I comandi di lettura sono stati provati in una macchina virtuale; nessun aggiornamento di firmware è stato provato su un PC reale.",
        ):
            with self.subTest(voce=voce):
                self.assertIn(voce, sezione)

    def test_guida_spiega_le_stampanti(self):
        sezione = " ".join(self.corpo_sezione(self.guida, "## Stampanti").split())
        for voce in (
            "Impostazioni di sistema", "Stampanti", "«Aggiungi…»",
            "`ipp://INDIRIZZO/ipp/print`", "IPP Everywhere", "AirPrint",
            "non hanno bisogno di un driver", "HPLIP", "Gutenprint",
            "Il primo utente, che è amministratore, aggiunge e toglie una stampante senza password.",
            "Reti Windows", "Cartelle e stampanti di altri PC",
            "Non è stato provato con una stampante vera.",
        ):
            with self.subTest(voce=voce):
                self.assertIn(voce, sezione)

    def test_guida_spiega_l_accessibilita(self):
        sezione = " ".join(self.corpo_sezione(self.guida, "## Accessibilità").split())
        for voce in (
            "Accessibilità", "zoom", "lente d'ingrandimento", "Meta+Ctrl", "rotella",
            "tasti modificatori", "filtri tastiera", "navigazione con mouse",
            "clic temporizzato", "correzione del daltonismo", "inversione dei colori",
            "Orca", "espeak-ng", "«Abilita il lettore dello schermo»", "Meta+Alt+S",
            "Tumas Alto Contrasto", "Colori", "«Mostra tastiera su schermo»",
            "Orca si avvia e si ferma in una macchina virtuale, ma la qualità della voce non è stata ascoltata e non c'è stata una prova con persone che usano un lettore dello schermo ogni giorno.",
        ):
            with self.subTest(voce=voce):
                self.assertIn(voce, sezione)

    def test_comando_fstab_identico_alla_voce_di_riferimento(self):
        riferimento = (RADICE / "docs/windows/DA-CORREGGERE.md").read_bytes()
        sezione_guida = self.corpo_sezione(self.guida, TITOLI[2])
        sezione_riferimento = self.corpo_sezione(riferimento.decode("utf-8"), VOCE_FSTAB)
        self.assertEqual(self.blocco_sh(sezione_guida), self.blocco_sh(sezione_riferimento))

    def test_sezione_della_firma(self):
        _, titolo, corpo = self.guida.partition(f"\n{TITOLI[3]}\n")
        self.assertTrue(titolo, "Intestazione della firma mancante")
        self.assertNotIn("Questa sezione la completa Claude.", corpo)
        self.assertIn("`signature: containerPolicy`", corpo)
        self.assertIn(
            "sudo bootc switch --enforce-container-sigpolicy "
            "ghcr.io/tumasdevelopment/tumas-os:latest",
            self.blocco_sh(corpo),
        )

    def test_temi_installati(self):
        sezione = self.corpo_sezione(self.guida, TITOLI[1])
        for tema in (
            "tumas-it", "tumas-it-chiaro", "solarized", "solarized-chiaro",
            "tumas-net", "tumas-net-chiaro", "tumas-org", "tumas-org-scuro",
        ):
            with self.subTest(tema=tema):
                self.assertIn(f"`{tema}`", sezione)

    def test_collegamento_nel_readme(self):
        readme = (RADICE / "README.md").read_text(encoding="utf-8")
        righe = readme.splitlines()
        self.assertEqual(righe.count(COLLEGAMENTO), 1)
        self.assertLess(righe.index(COLLEGAMENTO), righe.index("## Versione"))

    def test_readme_descrive_gli_strumenti_tumas(self):
        readme = (RADICE / "README.md").read_text(encoding="utf-8")
        self.assertNotIn("comando provvisorio", readme)
        for voce in (
            "tumas theme set", "tumas theme boot", "tumas install",
            "tumas-palette", "tumasd",
        ):
            with self.subTest(voce=voce):
                self.assertIn(voce, readme)

    def test_guida_spiega_aggiornamenti_e_applicazioni(self):
        aggiornamenti = self.corpo_sezione(self.guida, TITOLI[0])
        for comando in ("tumas update", "tumas rollback"):
            with self.subTest(comando=comando):
                self.assertIn(comando, aggiornamenti)

        applicazioni = self.corpo_sezione(self.guida, TITOLI[4])
        for voce in ("tumas install", "org.gnome.Calculator"):
            with self.subTest(voce=voce):
                self.assertIn(voce, applicazioni)

    def test_readme_e_guida_descrivono_tumas_center(self):
        readme = (RADICE / "README.md").read_text(encoding="utf-8")
        strumenti = self.corpo_sezione(readme, "## Cosa cambia rispetto a Fedora Kinoite")
        voce_readme = re.search(
            r"(?m)^- \*\*Strumenti Tumas\*\*:.*(?:\n  .+)*", strumenti,
        )
        self.assertIsNotNone(voce_readme, "Voce Strumenti Tumas mancante")
        descrizione = " ".join(voce_readme.group().split())
        center = self.corpo_sezione(self.guida, TITOLI[7])

        for voce in (
            "Tumas Center", "`tumas-center`", "menu delle applicazioni", "`tumas`", "polkit",
        ):
            with self.subTest(voce=voce):
                self.assertIn(voce, descrizione)
        for pagina in ("Sistema", "Aspetto", "Aggiornamenti", "Applicazioni"):
            with self.subTest(pagina=pagina):
                self.assertIn(pagina, descrizione)
                self.assertIn(f"- **{pagina}**", center)
        self.assertIn("menu delle applicazioni", " ".join(center.split()))
        for voce in ("`tumas`", "polkit", "`tumas --help`"):
            with self.subTest(voce=voce):
                self.assertIn(voce, center)

    def test_readme_e_guida_descrivono_tumas_benvenuto(self):
        readme = (RADICE / "README.md").read_text(encoding="utf-8")
        strumenti = self.corpo_sezione(readme, "## Cosa cambia rispetto a Fedora Kinoite")
        voce_readme = re.search(
            r"(?m)^- \*\*Strumenti Tumas\*\*:.*(?:\n  .+)*", strumenti,
        )
        self.assertIsNotNone(voce_readme, "Voce Strumenti Tumas mancante")
        descrizione = " ".join(voce_readme.group().split())
        inizio_benvenuto = descrizione.find("Tumas Benvenuto")
        self.assertNotEqual(
            inizio_benvenuto, -1, "Tumas Benvenuto mancante nella voce Strumenti Tumas",
        )
        benvenuto_readme = descrizione[inizio_benvenuto:]
        benvenuto = " ".join(self.corpo_sezione(self.guida, TITOLI[8]).split())

        for voce in (
            "Tumas Benvenuto", "`tumas-benvenuto`", "Plasma Setup",
            "«Benvenuto in Tumas OS»", "menu delle applicazioni", "Aspetto",
            "App consigliate", "pagina finale", "`~/.config/tumas/benvenuto-fatto`",
        ):
            with self.subTest(voce=voce):
                self.assertIn(voce, benvenuto_readme)
                self.assertIn(voce, benvenuto)
        self.assertIn("`tumas --help`", benvenuto)
        self.assertIn("polkit", benvenuto)

    def test_da_correggere_ha_il_giro_0_3(self):
        documento = (RADICE / "docs/windows/DA-CORREGGERE.md").read_text(
            encoding="utf-8"
        )
        intestazioni = re.findall(r"^## .+$", documento, re.MULTILINE)
        titolo = "## Giro 0.3 (Fase 3, strumenti Tumas)"
        self.assertEqual(intestazioni.count(titolo), 1)
        inizio = intestazioni.index(titolo)
        self.assertEqual(
            intestazioni[inizio + 1:inizio + 15],
            [TITOLO_GIRO_COMPAT, TITOLO_GIRO_GIOCHI, TITOLO_GIRO_DUALBOOT,
             TITOLO_GIRO_RETI, TITOLO_GIRO_MIGRA, TITOLO_GIRO_VM,
             TITOLO_GIRO_ACCANTO_A_WINDOWS,
             "## Giro 0.5.2 (Fase 5, Wine a 32 bit e OneDrive)",
             "## Giro 0.5.3 (Fase 5, codec)",
             "## Giro 0.5.4 (Fase 5, correzione KDE Frameworks)",
             "## Giro 0.5.5 (Fase 5, H.264, scanner e italiano)",
             "## Giro 0.5.6 (Fase 5, accesso, guida dei tester e rapporto)",
             "## Giro 0.5.7 (Fase 5, app complete, Benvenuto corretto e guide)",
             "## Ancora da correggere"],
        )

        sezione = self.corpo_sezione(documento, titolo)
        for voce in (
            "tumas version", "tumas status", "tumas theme list",
            "tumas theme set", "tumas theme boot", "tumas update",
            "tumas rollback", "tumas install", "tumas remove", "tumas list",
            "tumas search", "docs/DA-PROVARE.md",
        ):
            with self.subTest(voce=voce):
                self.assertIn(voce, sezione)

        center = self.corpo_sezione(sezione, "### Tumas Center")
        self.assertIn("menu delle applicazioni", center)
        self.assertIn("TUMAS_COMANDO=/percorso/inesistente tumas-center", center)
        self.assertIn("docs/DA-PROVARE.md", center)

        benvenuto = self.corpo_sezione(sezione, "### Tumas Benvenuto")
        benvenuto = " ".join(benvenuto.split())
        self.assertIn(
            "Riaprire Tumas Benvenuto dalla voce di menu «Benvenuto in Tumas OS» "
            "del menu delle applicazioni.",
            benvenuto,
        )
        sottosezioni = re.findall(r"^### .+$", sezione, re.MULTILINE)
        self.assertLess(
            sottosezioni.index("### Tumas Center"),
            sottosezioni.index("### Tumas Benvenuto"),
        )
        for voce in (
            "Plasma Setup", "«Benvenuto in Tumas OS»", "Aspetto", "App consigliate",
            "pagina finale", "«Inizia»", "`~/.config/tumas/benvenuto-fatto`",
            "docs/DA-PROVARE.md",
        ):
            with self.subTest(voce=voce):
                self.assertIn(voce, benvenuto)

        for giro in ("0.2.1", "0.2.2", "0.2.3"):
            with self.subTest(giro=giro):
                self.assertRegex(documento, rf"(?m)^## Giro {re.escape(giro)}\b")

    def test_readme_descrive_tumas_compat(self):
        readme = (RADICE / "README.md").read_text(encoding="utf-8")
        sezione = self.corpo_sezione(readme, "## Cosa cambia rispetto a Fedora Kinoite")
        elenco, titolo_firma, _ = sezione.partition("\n### Cambiare la chiave di firma\n")
        self.assertTrue(titolo_firma)
        self.assertRegex(elenco, r'(?m)^- \*\*Identità\*\*: "Tumas OS 0\.5\.7 Alpha"')
        voci = re.findall(r"(?m)^- \*\*([^*]+)\*\*", elenco)
        self.assertEqual(voci.count("Tumas Compat"), 1)
        self.assertEqual(voci[-3:], ["Reti Windows", "Tumas Migra", "Windows in macchina virtuale"])
        voce_compat = re.search(r"(?m)^- \*\*Tumas Compat\*\*:.*(?:\n  .+)*", elenco)
        self.assertIsNotNone(voce_compat, "Voce Tumas Compat mancante")
        descrizione = " ".join(voce_compat.group().split())
        for voce in (
            "Wine 11 di Fedora", "`wine-core`", "`wine-common`", "`wine-mono`",
            "Gecko", "senza `wine-desktop`", "doppio clic", "`.exe`", "`.msi`",
            "`tumas compat run`", "Carlito", "Caladea", "Bottles, Steam e Heroic",
            "solo da Flatpak", "`tumas install`", "non sono preinstallati", *LIMITI_COMPAT,
            "DXVK, `steam-devices` e `gamemode`", "modulo `ntsync`", "`/dev/ntsync`",
            "`0666`", "`com.valvesoftware.Steam`", "`com.heroicgameslauncher.hgl`",
            "`tumas compat status` mostra lo stato di NTSYNC, DXVK e gamemode",
            "VKD3D-Proton", "DirectX 12", "`tumas-direct3d.service`",
            "`/etc/tumas/direct3d`", "32 bit",
            "`tumas compat list`", "lista curata", "`/usr/share/tumas/compat/programmi.toml`",
            "collegamento a ProtonDB",
        ):
            with self.subTest(voce=voce):
                self.assertIn(voce, descrizione)

    def test_guida_spiega_come_avviare_i_programmi_windows(self):
        sezione = " ".join(self.corpo_sezione(self.guida, "## Programmi Windows").split())
        for voce in (
            "Wine 11 di Fedora", "`wine /percorso/programma.exe`", "doppio clic",
            "`.exe`", "`.msi`", "`tumas compat run`", "Carlito", "Caladea",
            "Bottles, Steam e Heroic", "solo da Flatpak", "`tumas install`", *LIMITI_COMPAT,
            "DXVK, `steam-devices` e `gamemode`", "modulo `ntsync`", "`/dev/ntsync`",
            "`0666`", "`tumas install com.valvesoftware.Steam`",
            "`tumas install com.heroicgameslauncher.hgl`", "`tumas compat list`",
            "lista curata", "`/usr/share/tumas/compat/programmi.toml`", "collegamento a ProtonDB",
            "`ls -l /dev/ntsync`", "`crw-rw-rw-`", "`lsmod`",
            "`tumas compat status` per vedere lo stato di NTSYNC, DXVK e gamemode",
            "VKD3D-Proton", "DirectX 12", "`tumas-direct3d.service`",
            "`/etc/tumas/direct3d`", "32 bit", "sudo rm /etc/tumas/direct3d",
            "controller e verifica che Steam lo riconosca", "`gamemoded -s`",
        ):
            with self.subTest(voce=voce):
                self.assertIn(voce, sezione)

    def test_guida_descrive_windows_in_macchina_virtuale(self):
        titolo = "## Windows in macchina virtuale (WinBoat)"
        intestazioni = re.findall(r"(?m)^## .+$", self.guida)
        self.assertEqual(intestazioni.count(titolo), 1)
        posizione = intestazioni.index(titolo)
        self.assertEqual(intestazioni[posizione - 1:posizione + 2], [
            "## Programmi Windows", titolo, "## Dual boot con Windows",
        ])
        corpo = self.corpo_sezione(self.guida, titolo)
        self.assertIn("```bash\ntumas compat vm\n```", corpo)
        sezione = " ".join(corpo.split())
        for voce in (
            "WinBoat", "MIT", "ancora in sviluppo", "Windows completo", "Wine",
            "gestita da Podman", "finestre separate",
            "Windows, l'immagine ISO e la licenza non sono inclusi",
            "BIOS o nell'UEFI", "virtualizzazione annidata", "/dev/kvm",
            "almeno 4 GB di RAM e 2 thread", "16 GB di RAM", "32 GB di spazio libero",
            "scegli Podman", "Docker", "socket di Podman è già attivo",
            "Scegli l'ISO di Windows", "32 GB di disco", "segui l'installazione",
            "Windows si avvia", "pagina Apps di WinBoat", "si aprono in finestre separate",
            "se il PC è pronto per WinBoat", "cosa manca",
            "passaggio USB non è disponibile", "porte di rete sono casuali",
            "WinBoat fa parte dell'immagine e si aggiorna con essa",
            "tumas update", "bootc upgrade", "versione e l'impronta SHA256",
        ):
            with self.subTest(voce=voce):
                self.assertIn(voce, sezione)
        self.assertNotIn("compaiono nel menu delle applicazioni", sezione)
        self.assertNotIn("Per controllare lo stato della macchina virtuale", sezione)

    def test_readme_descrive_il_dual_boot_con_windows(self):
        readme = (RADICE / "README.md").read_text(encoding="utf-8")
        titolo = "## Dual boot con Windows"
        intestazioni = re.findall(r"^#{2,3} .+$", readme, re.MULTILINE)
        self.assertEqual(intestazioni.count(titolo), 1)
        posizione = intestazioni.index(titolo)
        self.assertEqual(
            intestazioni[posizione - 1:posizione + 2],
            ["### Cambiare la chiave di firma", titolo, "## File principali"],
        )
        sezione = " ".join(self.corpo_sezione(readme, titolo).split())
        for voce in (
            *VOCI_DUALBOOT, "In Dolphin puoi aprire le partizioni NTFS in lettura e scrittura",
            "sbloccare una partizione BitLocker", "usa la password o la chiave di ripristino",
        ):
            with self.subTest(voce=voce):
                self.assertIn(voce, sezione)

    def test_guida_spiega_come_verificare_il_dual_boot_con_windows(self):
        titolo = "## Dual boot con Windows"
        sezione = " ".join(self.corpo_sezione(self.guida, titolo).split())
        for voce in (
            *VOCI_DUALBOOT, "scegli la voce e verifica che Windows si avvii con Secure Boot attivo",
            "in Dolphin in lettura e scrittura", "Verifica di poter creare un file di prova",
            "sblocchi con la password",
            "ripeti la prova con la chiave di ripristino",
        ):
            with self.subTest(voce=voce):
                self.assertIn(voce, sezione)

    def test_da_correggere_elenca_le_prove_del_giro_0_4_1(self):
        documento = (RADICE / "docs/windows/DA-CORREGGERE.md").read_text(encoding="utf-8")
        self.assertEqual(documento.splitlines().count(TITOLO_GIRO_COMPAT), 1)
        sezione = " ".join(self.corpo_sezione(documento, TITOLO_GIRO_COMPAT).split())
        for voce in (
            "La versione dell'immagine è 0.4.1.", "Wine 11 di Fedora", "`wine --version`",
            "versione 11.x", "`/usr/lib64/wine-wow64/wine/i386-windows`", "pacchetti `.i686`",
            "`fc-list`", "Carlito", "Caladea", "doppio clic", "`.exe`", "`.msi`",
            "«Esegui programma Windows»", "`tumas compat run`", "Bottles da Flatpak",
            "`tumas install com.usebottles.bottles`", "verificare che si avvii",
            "immagini prima e dopo", "`podman image inspect --format '{{.Size}}'`",
            "10/12/2026 in WSL con podman", "7,78 GB", "10,05 GB", *LIMITI_COMPAT,
        ):
            with self.subTest(voce=voce):
                self.assertIn(voce, sezione)

    def test_da_correggere_elenca_le_prove_del_giro_0_4_2(self):
        documento = (RADICE / "docs/windows/DA-CORREGGERE.md").read_text(encoding="utf-8")
        self.assertEqual(documento.splitlines().count(TITOLO_GIRO_GIOCHI), 1)
        sezione = " ".join(self.corpo_sezione(documento, TITOLO_GIRO_GIOCHI).split())
        self.assertTrue(sezione.startswith("La versione dell'immagine è 0.4.2."))
        for voce in (
            "DXVK, `steam-devices` e `gamemode`", "modulo `ntsync`", "`/dev/ntsync`",
            "`0666`", "Steam e Heroic si installano da Flatpak",
            "`tumas install com.valvesoftware.Steam`", "`tumas install com.heroicgameslauncher.hgl`",
            "`tumas compat status` mostra lo stato di NTSYNC, DXVK e gamemode",
            "`tumas compat list`", "lista curata", "`/usr/share/tumas/compat/programmi.toml`",
            "collegamento a ProtonDB", "`ls -l /dev/ntsync`", "`crw-rw-rw-`", "`lsmod`",
            "controller e verificare che Steam lo riconosca", "`gamemoded -s`",
        ):
            with self.subTest(voce=voce):
                self.assertIn(voce, sezione)

    def test_da_correggere_elenca_le_prove_del_giro_0_4_3(self):
        documento = (RADICE / "docs/windows/DA-CORREGGERE.md").read_text(encoding="utf-8")
        self.assertEqual(documento.splitlines().count(TITOLO_GIRO_DUALBOOT), 1)
        sezione = " ".join(self.corpo_sezione(documento, TITOLO_GIRO_DUALBOOT).split())
        self.assertTrue(sezione.startswith("La versione dell'immagine è 0.4.3."))
        for voce in (
            "PC o una VM con Windows", "voce «Windows» compaia nel menu di avvio",
            "Windows si avvii con Secure Boot attivo", "menu resti visibile per qualche secondo",
            "Dopo il primo avvio di Tumas OS", "`timedatectl`", "hardware sia in ora locale",
            "partizione NTFS in Dolphin", "leggere e scrivere un file di prova",
            "Sbloccare una partizione BitLocker in Dolphin con la password",
            "ripetere la prova con la chiave di ripristino", "l'Avvio rapido acceso e spento",
            "la partizione sia in sola lettura", "`powercfg /h off`",
        ):
            with self.subTest(voce=voce):
                self.assertIn(voce, sezione)

    def test_guida_spiega_le_librerie_su_richiesta(self):
        sezione = self.corpo_sezione(self.guida, "## Librerie su richiesta")
        for gruppo in (
            "compat", "python", "java", "dotnet",
            "opencl", "gtk2", "qt5", "windows",
        ):
            with self.subTest(gruppo=gruppo):
                self.assertIn(f"| `{gruppo}` |", sezione)
        for voce in (
            "tumas libs", "tumas libs install", "tumas libs remove",
            "Internet", "repository di Fedora", "amministratore",
            "dopo il riavvio", "tumas update", "conserva",
            "non sono nell'immagine",
        ):
            with self.subTest(voce=voce):
                self.assertIn(voce, sezione)

    def test_guida_spiega_i_componenti_di_windows(self):
        sezione = " ".join(
            self.corpo_sezione(self.guida, "## Programmi Windows").split()
        )
        for voce in (
            "`tumas compat add`", "`tumas compat add vcredist dotnet`",
            "Visual C++ v14 Redistributable", ".NET Desktop Runtime 10",
            "x64 e x86", "Microsoft", "licenze", "conferma",
            "`--accept-license`", "senza privilegi", "prefisso di Wine",
            "riapri i programmi Windows", "non serve riavviare il PC",
            "Tumas OS non distribuisce", "`winetricks`",
            "gruppo `windows` di `tumas libs`", "siti di terze parti",
            "`dotnet` di `tumas libs`", "`dotnet` di `tumas compat add`",
        ):
            with self.subTest(voce=voce):
                self.assertIn(voce, sezione)

    def test_guida_spiega_gli_aggiornamenti_con_le_librerie(self):
        sezione = " ".join(
            self.corpo_sezione(self.guida, TITOLI[0]).split()
        )
        self.assertIn("rpm-ostree upgrade", sezione)
        self.assertIn("bootc upgrade", sezione)
        self.assertNotIn(
            "esegue la stessa operazione di `sudo bootc upgrade`", sezione
        )
        self.assertIn("può fallire", sezione)
        self.assertIn("resta com'è", sezione)
        self.assertIn("tumas rollback", sezione)
        self.assertIn("polkit", sezione)
        self.assertIn("riavvio", sezione)

    def test_guida_descrive_ritorno_appimage_condivisione_e_dominio(self):
        guida = " ".join(self.guida.split())
        self.assertNotIn("equivale a `sudo bootc rollback`", guida)

        for titolo, voci in (
            (
                "## Aggiornare e tornare indietro",
                ("sudo rpm-ostree rollback", "una volta sola"),
            ),
            ("## Librerie su richiesta", ("`fuse`", "installato in parte")),
            ("### Condividere le proprie cartelle", (r"`\\nome-pc\cartella`",)),
            ("### Active Directory", ("`.local`",)),
        ):
            sezione = " ".join(self.corpo_sezione(self.guida, titolo).split())
            for voce in voci:
                with self.subTest(titolo=titolo, voce=voce):
                    self.assertIn(voce, sezione)

    def test_nessun_rimando_ai_repository(self):
        self.assertNotIn("tumas-strumenti", self.guida)
        self.assertNotIn("DA-PROVARE.md", self.guida)
        for titolo in ("## Tumas Center", "## Tumas Benvenuto"):
            with self.subTest(titolo=titolo):
                sezione = self.corpo_sezione(self.guida, titolo)
                self.assertIn("`tumas --help`", sezione)
                self.assertIn("`tumas COMANDO --help`", sezione)
