from pathlib import Path
import subprocess

import pytest


RADICE = Path(__file__).resolve().parents[1]
SCRIPT = Path("scripts/windows/ritocca-iso.sh")
FRAMMENTO = Path("system_files/usr/lib/bootupd/grub2-static/configs.d/30_tumas-colori-menu.cfg")
ANCORA = b"set gfxpayload=keep\n"
GRUB = b"""set default=1
set timeout=30
set gfxpayload=keep

menuentry 'Install Tumas OS 45' {
    %s /images/pxeboot/vmlinuz inst.stage2=hd:LABEL=Fedora-S-dvd-x86_64-45 versione=45
    initrd /images/pxeboot/initrd.img
}
menuentry 'Install Tumas OS 45 in basic graphics mode' {
    %s /images/pxeboot/vmlinuz inst.stage2=hd:LABEL=Fedora-S-dvd-x86_64-45 nomodeset
    initrd /images/pxeboot/initrd.img
}
"""


@pytest.fixture
def checkout(tmp_path):
    copia = tmp_path / "copia del checkout"
    script = (RADICE / SCRIPT).read_text(encoding="utf-8")
    errore = next(riga for riga in script.splitlines() if riga.startswith("errore()"))
    inizio = script.index("\ninserisci_colori_grub() {")
    ciclo = script.index("\nfor f in ", inizio)
    fine = script.index("\nmcopy ", ciclo)
    (copia / SCRIPT).parent.mkdir(parents=True)
    (copia / SCRIPT).write_text(
        f"set -euo pipefail\n{errore}\n{script[inizio:ciclo]}\n"
        'if [[ $# == 2 ]]; then inserisci_colori_grub "$2"; exit; fi\n'
        'lavoro="$1"\nvecchia=Fedora-S-dvd-x86_64-45\nvecchia_versione=45\n'
        'etichetta=Tumas-S-dvd-x86_64-0.5.7\nversione=0.5.7\n'
        + script[ciclo:fine],
        encoding="utf-8",
    )
    (copia / FRAMMENTO).parent.mkdir(parents=True)
    (copia / FRAMMENTO).write_bytes((RADICE / FRAMMENTO).read_bytes())
    return copia


def esegui(checkout, cwd, *argomenti):
    return subprocess.run(
        ["bash", checkout / SCRIPT, *argomenti], cwd=cwd,
        capture_output=True, encoding="utf-8", timeout=10,
    )


def test_colori_nelle_tre_configurazioni(checkout, tmp_path):
    configurazioni = {}
    for nome, comando in (("efi", b"linuxefi"), ("bios", b"linux"), ("efiboot", b"linuxefi")):
        file = tmp_path / f"grub-{nome}.cfg"
        originale = f"# {nome}\n".encode() + GRUB % (comando, comando)
        file.write_bytes(originale)
        configurazioni[file] = originale.replace(
            b"Fedora-S-dvd-x86_64-45", b"Tumas-S-dvd-x86_64-0.5.7"
        ).replace(b"'Install Tumas OS 45", b"'Install Tumas OS 0.5.7")

    esito = esegui(checkout, tmp_path, tmp_path)
    assert esito.returncode == 0, esito.stderr
    colori = (RADICE / FRAMMENTO).read_bytes()
    assert colori == b"set menu_color_normal=white/black\nset menu_color_highlight=black/light-cyan\n"
    for file, atteso in configurazioni.items():
        ritoccato = file.read_bytes()
        assert ANCORA + colori in ritoccato, file.name
        assert ritoccato.count(b"set menu_color_normal=") == 1, file.name
        assert ritoccato.count(b"set menu_color_highlight=") == 1, file.name
        assert ritoccato.replace(ANCORA + colori, ANCORA, 1) == atteso, file.name


@pytest.mark.parametrize("riga, messaggio", [
    (b"", "attesa una sola riga set gfxpayload=keep"),
    (ANCORA * 2, "attesa una sola riga set gfxpayload=keep"),
    (b"    " + ANCORA, "set gfxpayload=keep deve essere globale"),
    (b"menuentry 'Prima' { true; }\n" + ANCORA, "set gfxpayload=keep deve essere globale"),
    (ANCORA + b"    set menu_color_normal=yellow/blue\n", "assegnazioni menu_color"),
    (ANCORA + b'if true; then set "menu_color_highlight=white/blue"; fi\n', "assegnazioni menu_color"),
])
def test_rifiuta_configurazioni_inattese(checkout, tmp_path, riga, messaggio):
    file = tmp_path / "grub-bios.cfg"
    originale = (GRUB % (b"linux", b"linux")).replace(ANCORA, riga)
    file.write_bytes(originale)
    esito = esegui(checkout, tmp_path, tmp_path, file)
    assert esito.returncode == 1
    assert f"in {file.name}: {messaggio}" in esito.stderr
    assert file.read_bytes() == originale


@pytest.mark.parametrize("stato", ["mancante", "vuoto", "directory"])
def test_rifiuta_frammento_inutilizzabile(checkout, tmp_path, stato):
    file = tmp_path / "grub-efi.cfg"
    originale = GRUB % (b"linuxefi", b"linuxefi")
    file.write_bytes(originale)
    frammento = checkout / FRAMMENTO
    frammento.unlink()
    if stato == "vuoto":
        frammento.touch()
    if stato == "directory":
        frammento.mkdir()
    esito = esegui(checkout, tmp_path, tmp_path, file)
    assert esito.returncode == 1
    assert f"in {file.name}: frammento " in esito.stderr
    assert ("vuoto" if stato == "vuoto" else "mancante o non leggibile") in esito.stderr
    assert file.read_bytes() == originale
