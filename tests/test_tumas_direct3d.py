import os
import shlex
import shutil
import subprocess
from pathlib import Path

import pytest


RADICE = Path(__file__).resolve().parents[1]
SCRIPT = "/usr/libexec/tumas-direct3d"
SERVIZIO = "/usr/lib/systemd/system/tumas-direct3d.service"
NOMI = ("dxgi", "d3d9", "d3d10core", "d3d11", "d3d12", "d3d12core")
ESTENSIONI = ("VK_KHR_maintenance5", "VK_KHR_maintenance6", "VK_EXT_robustness2", "VK_KHR_push_descriptor")
FUNZIONI = ("robustBufferAccess2", "robustImageAccess2", "nullDescriptor")
SCHEDA = (
    "VkPhysicalDeviceProperties:\n"
    "\tapiVersion        = 1.3.0 (4206592)\n"
    "\tdeviceType        = PHYSICAL_DEVICE_TYPE_DISCRETE_GPU\n"
    "Device Extensions: count = 4\n"
    + "".join(f"\t{nome:44} : extension revision 1\n" for nome in ESTENSIONI)
    + "VkPhysicalDeviceRobustness2FeaturesKHR:\n"
    + "".join(f"\t{nome:20} = true\n" for nome in FUNZIONI)
)
LLVMPIPE = SCHEDA.replace("DISCRETE_GPU", "CPU")


def rapporto(*schede):
    return (
        "\t\tGPU id = 0 (llvmpipe)\n"
        "Device Groups:\nGroup 0:\nDevice Properties and Extensions:\n"
        "=================================\n"
        + "".join(f"GPU{indice}:\n{scheda}" for indice, scheda in enumerate(schede))
    )


def scrivi_eseguibile(percorso, testo):
    percorso.write_text(testo, encoding="utf-8")
    percorso.chmod(0o755)


class AmbienteDirect3D:
    def __init__(self, cartella):
        self.dll = cartella / "dll"
        self.alternative = cartella / "alternatives"
        self.configurazione = cartella / "direct3d"
        self.comandi = cartella / "bin"
        self.registro = cartella / "chiamate"
        self.script = cartella / "tumas-direct3d"
        for percorso in (self.dll, self.alternative, self.comandi):
            percorso.mkdir()
        for nome in NOMI:
            for scelta in ("wine", "dxvk"):
                self.destinazione(nome, scelta).touch()
        for nome in ("awk", "ln", "readlink", "timeout"):
            (self.comandi / nome).symlink_to(shutil.which(nome))
        scrivi_eseguibile(
            self.comandi / "vulkaninfo",
            '#!/bin/bash\n'
            'printf "chiamato\\n" >> "$REGISTRO"\n'
            'printf "avviso di vulkaninfo\\n" >&2\n'
            'printf "%s" "$USCITA"\n'
            'exit "$CODICE"\n',
        )
        script = (RADICE / f"system_files{SCRIPT}").read_text(encoding="utf-8")
        for originale, temporaneo in (
            ("/usr/lib64/wine-wow64/wine/x86_64-windows", self.dll),
            ("/etc/alternatives", self.alternative),
            ("/etc/tumas/direct3d", self.configurazione),
        ):
            script = script.replace(originale, shlex.quote(str(temporaneo)))
        scrivi_eseguibile(self.script, script)

    def destinazione(self, nome, scelta):
        if scelta == "dxvk" and nome in ("d3d12", "d3d12core"):
            scelta = "vkd3d-proton"
        return self.dll / f"{scelta}-{nome}.dll"

    def collegamenti(self, architettura="x86-64"):
        return [self.alternative / f"wine-{nome}({architettura})" for nome in NOMI]

    def esegui(self, uscita, codice=0):
        return subprocess.run(
            [self.script], capture_output=True, text=True, timeout=5,
            env={"PATH": str(self.comandi), "REGISTRO": str(self.registro),
                 "USCITA": uscita, "CODICE": str(codice)},
        )

    def verifica_scelta(self, esito, scelta, motivo):
        assert esito.returncode == 0, esito.stderr
        assert esito.stdout == f"Direct3D: {scelta} ({motivo}).\n"
        assert [os.readlink(link) for link in self.collegamenti()] == [
            str(self.destinazione(nome, scelta)) for nome in NOMI
        ]

    def inode(self, architettura="x86-64"):
        return [link.lstat().st_ino for link in self.collegamenti(architettura)]


@pytest.fixture
def ambiente(tmp_path):
    return AmbienteDirect3D(tmp_path)


@pytest.mark.parametrize("schede", [
    (SCHEDA,), (SCHEDA.replace("DISCRETE_GPU", "INTEGRATED_GPU"),),
    (LLVMPIPE, SCHEDA), (SCHEDA, LLVMPIPE), (SCHEDA.replace("1.3.0", "1.10.0"),),
    (SCHEDA, LLVMPIPE + "\tproprieta = valore\n" * 1600),
])
def test_scheda_adatta(ambiente, schede):
    esito = ambiente.esegui(rapporto(*schede))
    ambiente.verifica_scelta(esito, "dxvk", "scheda adatta")
    assert esito.stderr == ""


@pytest.mark.parametrize("vecchio,nuovo", [
    *((f"\t{nome:44} : extension revision 1\n", "") for nome in ESTENSIONI),
    *((f"\t{nome:20} = true", f"\t{nome:20} = false") for nome in FUNZIONI),
    ("1.3.0", "1.2.0"),
    ("\tdeviceType        = PHYSICAL_DEVICE_TYPE_DISCRETE_GPU\n", ""),
    ("VK_KHR_maintenance5", "VK_KHR_maintenance5_simile"),
])
def test_requisito_mancante(ambiente, vecchio, nuovo):
    esito = ambiente.esegui(rapporto(SCHEDA.replace(vecchio, nuovo)))
    ambiente.verifica_scelta(esito, "wine", "nessuna scheda adatta")


@pytest.mark.parametrize("uscita", [
    rapporto(LLVMPIPE), rapporto(), f"GPU8:\n{SCHEDA}{rapporto(LLVMPIPE)}",
    rapporto(SCHEDA.replace("VK_KHR_maintenance5", "VK_KHR_altra"),
             SCHEDA.replace("nullDescriptor", "altraFunzione")),
    "",
])
def test_nessuna_scheda_adatta(ambiente, uscita):
    ambiente.verifica_scelta(ambiente.esegui(uscita), "wine", "nessuna scheda adatta")


def test_vulkaninfo_assente(ambiente):
    (ambiente.comandi / "vulkaninfo").unlink()
    ambiente.verifica_scelta(ambiente.esegui(""), "wine", "nessuna scheda adatta")


def test_vulkaninfo_fallisce(ambiente):
    esito = ambiente.esegui(rapporto(SCHEDA), codice=1)
    ambiente.verifica_scelta(esito, "wine", "nessuna scheda adatta")
    assert esito.stderr == ""


def test_vulkaninfo_scade(ambiente):
    timeout = ambiente.comandi / "timeout"
    timeout.unlink()
    scrivi_eseguibile(timeout, '#!/bin/bash\nprintf "%s\\n" "$@" > "$REGISTRO"\nexit 124\n')
    ambiente.verifica_scelta(ambiente.esegui(""), "wine", "nessuna scheda adatta")
    assert ambiente.registro.read_text(encoding="utf-8").splitlines() == ["20", "vulkaninfo"]


@pytest.mark.parametrize("valore,scelta,motivo", [
    (" \twine \t\r\ndxvk\n", "wine", "scelta forzata"),
    ("dxvk", "dxvk", "scelta forzata"),
    ("auto\n", "dxvk", "scheda adatta"),
    ("", "dxvk", "scheda adatta"),
    ("altro\n", "dxvk", "scheda adatta"),
])
def test_configurazione(ambiente, valore, scelta, motivo):
    ambiente.configurazione.write_text(valore, encoding="utf-8")
    uscita = "" if valore == "dxvk" else rapporto(SCHEDA)
    esito = ambiente.esegui(uscita)
    ambiente.verifica_scelta(esito, scelta, motivo)
    assert ambiente.registro.exists() == (motivo != "scelta forzata")
    if valore == "altro\n":
        assert "Avviso" in esito.stderr and "altro" in esito.stderr
    else:
        assert esito.stderr == ""


def test_cambio_e_secondo_giro(ambiente):
    collegamenti_32 = ambiente.collegamenti("x86-32")
    for link in collegamenti_32:
        link.symlink_to("destinazione-originale")
    inode_32 = ambiente.inode("x86-32")
    uscita = rapporto(SCHEDA)
    ambiente.verifica_scelta(ambiente.esegui(uscita), "dxvk", "scheda adatta")
    ambiente.verifica_scelta(ambiente.esegui(rapporto(LLVMPIPE)), "wine", "nessuna scheda adatta")
    ambiente.verifica_scelta(ambiente.esegui(uscita), "dxvk", "scheda adatta")
    inode_64 = ambiente.inode()
    ambiente.verifica_scelta(ambiente.esegui(uscita), "dxvk", "scheda adatta")
    assert ambiente.inode() == inode_64
    assert ambiente.inode("x86-32") == inode_32
    assert all(os.readlink(link) == "destinazione-originale" for link in collegamenti_32)


def test_dll_alternativa_mancante(ambiente):
    ambiente.destinazione("d3d12core", "dxvk").unlink()
    esito = ambiente.esegui(rapporto(SCHEDA))
    ambiente.verifica_scelta(esito, "wine", "DLL mancanti")
    assert "Avviso" in esito.stderr and "vkd3d-proton-d3d12core.dll" in esito.stderr


def test_dll_wine_mancante(ambiente):
    ambiente.verifica_scelta(ambiente.esegui(rapporto(SCHEDA)), "dxvk", "scheda adatta")
    inode = ambiente.inode()
    destinazioni = [os.readlink(link) for link in ambiente.collegamenti()]
    ambiente.destinazione("d3d12core", "wine").unlink()
    esito = ambiente.esegui(rapporto(LLVMPIPE))
    assert esito.returncode == 1
    assert "Errore" in esito.stderr and "wine-d3d12core.dll" in esito.stderr
    assert ambiente.inode() == inode
    assert [os.readlink(link) for link in ambiente.collegamenti()] == destinazioni


def test_servizio():
    righe = (RADICE / f"system_files{SERVIZIO}").read_text(encoding="utf-8").splitlines()
    assert righe[0].startswith("#") and "/etc/tumas/direct3d" in righe[0]
    assert [riga for riga in righe if riga and not riga.startswith(("#", "Description="))] == [
        "[Unit]", "After=display-manager.service", "[Service]", "Type=oneshot",
        "RemainAfterExit=yes", "Environment=MESA_SHADER_CACHE_DISABLE=true",
        f"ExecStart={SCRIPT}", "[Install]", "WantedBy=graphical.target",
    ]


def test_integrazione_nella_build():
    build = (RADICE / "build_files/build.sh").read_text(encoding="utf-8")
    sezione_9, seguito = build.split("\n### 9. Servizi", 1)[1].split("\n### 10. Controlli", 1)
    righe = sezione_9.split("\nsystemctl enable tumas-openh264.timer\n", 1)[1].splitlines()
    assert righe[0].startswith("#")
    assert righe[1:3] == [f"chmod 0755 {SCRIPT}", "systemctl enable tumas-direct3d.service"]
    sezione_10 = seguito.split("\n### 11.", 1)[0].splitlines()
    controllo_desktop = sezione_10.index("    desktop-file-validate /usr/share/applications/tumas-compat.desktop")
    controllo_script = sezione_10.index(f"test -x {SCRIPT}", controllo_desktop + 1)
    assert sezione_10[controllo_script + 1] == f"test -f {SERVIZIO}"
    modo = subprocess.run(
        ["git", "ls-files", "-s", "--", f"system_files{SCRIPT}"],
        cwd=RADICE,
        check=True,
        capture_output=True,
        encoding="utf-8",
    )
    assert modo.stdout.startswith("100755 ")
