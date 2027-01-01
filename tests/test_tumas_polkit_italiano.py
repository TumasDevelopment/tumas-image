from pathlib import Path
import os, re, runpy, shlex
import stat, subprocess, sys

BUILD = Path(__file__).resolve().parents[1] / "build_files"
SCRIPT = BUILD / "tumas-polkit-italiano.py"
INGLESE = "Authentication is required to change boot configuration"
ITALIANO = "Autenticati per modificare la configurazione di avvio"


def avvia(*argomenti, codice=0):
    esito = subprocess.run([sys.executable, "-I", str(SCRIPT), *map(str, argomenti)],
                           capture_output=True, encoding="utf-8", timeout=10)
    assert esito.returncode == codice, esito.stderr
    return esito


def test_inserimenti_e_file_conservato(tmp_path):
    policy = tmp_path / "avvio.policy"
    messaggio = f"\t<message>{INGLESE}</message>  \r\n"
    regola = ('  <action id="{id}">\r\n\t<description>Avvio</description>\r\n' + messaggio
              + '\t<message xml:lang="ja">認証</message>\r\n{it}'
              '\t<defaults><allow_active>auth_admin_keep</allow_active></defaults>\r\n'
              '\t<annotate key="org.example.key">A &amp; B</annotate>\r\n  </action>\r\n')
    apertura = '<?xml version="1.0"?>\r\n<!DOCTYPE policyconfig>\r\n<policyconfig>\r\n'
    finta = '<!--\r\n' + regola.format(id="finta", it="") + '-->\r\n'
    esistente = regola.format(id="esistente", it='\t<message xml:lang="it">Già tradotto</message>\r\n')
    attive = regola.format(id="avvio", it="") + regola.format(id="riavvio", it="")
    originale = apertura + finta + attive + esistente + '</policyconfig>\r\n'
    aggiunta = f'\t<message xml:lang="it">{ITALIANO}</message>\r\n'
    atteso = originale.replace(attive, attive.replace(messaggio, messaggio + aggiunta)).encode()
    policy.write_bytes(originale.encode())
    policy.chmod(0o640)

    assert f"{policy} — 2 messaggi aggiunti" in avvia(policy).stdout
    assert policy.read_bytes() == atteso
    assert stat.S_IMODE(policy.stat().st_mode) == 0o640
    inode = policy.stat().st_ino
    assert "0 messaggi aggiunti" in avvia(policy).stdout
    assert (policy.read_bytes(), policy.stat().st_ino) == (atteso, inode)


def test_segnaposto():
    for inglese, italiano in runpy.run_path(str(SCRIPT))["TRADUZIONI"].items():
        assert re.findall(r"\$\([^)]*\)", inglese) == re.findall(r"\$\([^)]*\)", italiano)


def test_avvisi_ed_errori(tmp_path):
    presente, mancante = tmp_path / "presente.policy", tmp_path / "mancante.policy"
    presente.write_text(f'<policyconfig><action id="avvio"><message>{INGLESE}</message></action></policyconfig>')
    esito = avvia(mancante, presente)
    assert f"Avviso — file mancante {mancante}" in esito.stderr
    assert "Avviso — messaggio non trovato: Manage files as administrator" in esito.stderr
    assert INGLESE not in esito.stderr
    presente.write_bytes(b"<policyconfig><action></policyconfig>")
    assert "Errore" in avvia(presente, codice=1).stderr
    assert presente.read_bytes() == b"<policyconfig><action></policyconfig>"
    assert "Uso:" in avvia(codice=2).stderr


def test_collegamento_relativo(tmp_path):
    policy = tmp_path / "firewall.policy"
    destinazione = tmp_path / "firewall.desktop.policy.choice"
    policy.symlink_to(destinazione.name)
    destinazione.write_text(f'<policyconfig><action><message>{INGLESE}</message></action></policyconfig>')
    destinazione.chmod(0o640)
    assert f"{policy} — 1 messaggio aggiunto" in avvia(policy).stdout
    dati, stato = destinazione.read_bytes(), destinazione.stat()
    assert f'<message xml:lang="it">{ITALIANO}</message>'.encode() in dati
    assert stat.S_IMODE(stato.st_mode) == 0o640
    assert "0 messaggi aggiunti" in avvia(policy).stdout
    assert (destinazione.read_bytes(), destinazione.stat().st_ino) == (dati, stato.st_ino)
    assert policy.is_symlink() and os.readlink(policy) == destinazione.name


def test_collegamento_senza_destinazione(tmp_path):
    policy = tmp_path / "firewall.policy"
    policy.symlink_to("mancante.policy.choice")
    assert f"Avviso — file mancante {policy}" in avvia(policy).stderr
    assert policy.is_symlink() and os.readlink(policy) == "mancante.policy.choice"


def test_messaggio_con_spazi_doppi(tmp_path):
    policy = tmp_path / "realmd.policy"
    chiave = "Authentication is required to renew the credentials of this computer in a realm or domain."
    inglese = chiave.replace("this computer", "this  computer")
    originale = f'<policyconfig><action><message>{inglese}</message></action></policyconfig>'.encode()
    policy.write_bytes(originale)
    esito = avvia(policy)
    aggiunta = (b'\n<message xml:lang="it">'
                b'Autenticati per rinnovare le credenziali di questo computer nel dominio</message>')
    assert policy.read_bytes() == originale.replace(b'</message>', b'</message>' + aggiunta)
    assert f"Avviso — messaggio non trovato: {chiave}" not in esito.stderr


def test_chiamata_nella_build():
    comandi = (BUILD / "build.sh").read_text().replace("\\\n", " ").splitlines()
    chiamate = [shlex.split(riga) for riga in comandi if "/ctx/tumas-polkit-italiano.py" in riga]
    assert chiamate == [["python3", "-I", "/ctx/tumas-polkit-italiano.py", *[
        f"/usr/share/polkit-1/actions/{nome}.policy" for nome in (
            "org.freedesktop.Flatpak", "org.projectatomic.rpmostree1", "org.fedoraproject.FirewallD1",
            "org.fedoraproject.thirdparty", "org.freedesktop.bolt", "org.freedesktop.realmd",
            "org.freedesktop.fwupd", "org.kde.kio.admin",
        )
    ]]]
