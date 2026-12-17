import hashlib
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


RADICE = Path(__file__).resolve().parents[1]
REGISTRO_IMMAGINE = "ghcr.io"
NOME_IMMAGINE = "tumas/immagine"
IMMAGINE = f"{REGISTRO_IMMAGINE}/{NOME_IMMAGINE}"
TAG = "latest"
MANIFESTO_FIRMATO = '{"versione": "firmata"}'
MANIFESTO_VECCHIO = '{"versione": "vecchia"}'
SHA = "a" * 40
RAMO = "main"

INTESTAZIONE_FINTA = r"""#!/bin/bash
set -eu
printf '%s %s\n' "${0##*/}" "$*" >> "$REGISTRO"
"""

GIT_FINTO = r"""[[ "$1" == ls-remote ]] || exit 2
printf '%s\trefs/heads/%s\n' "$SHA_REMOTO" "$DEFAULT_BRANCH"
"""

SKOPEO_FINTO = r"""case "$1" in
    copy) exit "$ESITO_COPIA" ;;
    inspect) ;;
    *) exit 2 ;;
esac
indice=0
if [[ -f conteggio-inspect ]]; then
    read -r indice < conteggio-inspect
fi
printf '%s\n' "$((indice + 1))" > conteggio-inspect
read -r -a esiti <<< "$ESITI_LETTURA"
if (( indice >= ${#esiti[@]} )); then
    indice=$((${#esiti[@]} - 1))
fi
case "${esiti[indice]}" in
    errore) exit 1 ;;
    vecchia) printf '%s\n' "$MANIFESTO_VECCHIO" ;;
    firma) printf '%s\n' "$MANIFESTO_FIRMATO" ;;
    *) exit 2 ;;
esac
"""


class TestEtichetteCI(unittest.TestCase):
    def estrai_blocco(self):
        workflow = RADICE / ".github/workflows/build.yml"
        righe = workflow.read_text(encoding="utf-8").splitlines()
        nome_passo = "      - name: Move alias tags"
        self.assertIn(nome_passo, righe)
        passo = iter(righe[righe.index(nome_passo) + 1:])
        for riga in passo:
            if riga == "        run: |":
                break
            if riga.strip() and not riga.startswith("        "):
                self.fail("Blocco run assente nel passo Move alias tags")
        else:
            self.fail("Blocco run assente nel passo Move alias tags")

        corpo = []
        for riga in passo:
            if riga.strip() and not riga.startswith("          "):
                break
            corpo.append(riga[10:])
        blocco = "\n".join(corpo) + "\n"
        self.assertTrue(blocco.strip())
        self.assertIn("set -euox pipefail", blocco)
        self.assertIn("for tag in ${ALIAS_TAGS}; do", blocco)
        return blocco

    def setUp(self):
        temporanea = tempfile.TemporaryDirectory()
        self.addCleanup(temporanea.cleanup)
        self.cartella = Path(temporanea.name)
        self.script = self.cartella / "script.sh"
        self.script.write_text(self.estrai_blocco(), encoding="utf-8")
        self.registro = self.cartella / "registro"
        self.binari = self.cartella / "bin"
        self.binari.mkdir()
        for nome, corpo in (
            ("git", GIT_FINTO),
            ("skopeo", SKOPEO_FINTO),
            ("sleep", "exit 0\n"),
        ):
            comando = self.binari / nome
            comando.write_text(INTESTAZIONE_FINTA + corpo, encoding="utf-8")
            comando.chmod(0o755)
        self.lettura_git = f"git ls-remote origin refs/heads/{RAMO}"
        self.illeggibile = f"ERRORE: {TAG} non è leggibile nel registro"
        self.diversa = f"ERRORE: {TAG} ha un digest diverso da quello firmato"

    def esegui(
        self, esiti="firma", *, esito_copia=0, sha_remoto=SHA,
        manifesto=MANIFESTO_FIRMATO + "\n",
    ):
        self.digest = "sha256:" + hashlib.sha256(manifesto.encode("utf-8")).hexdigest()
        ambiente = {
            **os.environ,
            "PATH": str(self.binari) + os.pathsep + os.environ["PATH"],
            "ALIAS_TAGS": TAG,
            "DIGEST": self.digest,
            "DEFAULT_BRANCH": RAMO,
            "GITHUB_SHA": SHA,
            "IMAGE_REGISTRY": REGISTRO_IMMAGINE,
            "IMAGE_NAME": NOME_IMMAGINE,
            "REGISTRO": str(self.registro),
            "SHA_REMOTO": sha_remoto,
            "ESITO_COPIA": str(esito_copia),
            "ESITI_LETTURA": esiti,
            "MANIFESTO_FIRMATO": MANIFESTO_FIRMATO,
            "MANIFESTO_VECCHIO": MANIFESTO_VECCHIO,
        }
        risultato = subprocess.run(
            ["bash", str(self.script)], cwd=self.cartella, env=ambiente,
            stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8",
            timeout=10,
        )
        self.chiamate = self.registro.read_text(encoding="utf-8").splitlines()
        return risultato

    def comando_copia(self):
        return (
            f"skopeo copy --preserve-digests docker://{IMMAGINE}@{self.digest} "
            f"docker://{IMMAGINE}:{TAG}"
        )

    def verifica_letture(self, *attese):
        lettura = f"skopeo inspect --raw docker://{IMMAGINE}:{TAG}"
        previste = [self.lettura_git, self.comando_copia(), lettura]
        for secondi in attese:
            previste.extend([f"sleep {secondi}", lettura])
        self.assertEqual(self.chiamate, previste)

    def test_digest_giusto_alla_prima_lettura(self):
        risultato = self.esegui()
        self.assertEqual(risultato.returncode, 0, risultato.stderr)
        self.verifica_letture()

    def test_prima_lettura_fallita_seconda_giusta(self):
        risultato = self.esegui("errore firma")
        self.assertEqual(risultato.returncode, 0, risultato.stderr)
        self.verifica_letture(5)

    def test_prima_impronta_vecchia_seconda_giusta(self):
        risultato = self.esegui("vecchia firma")
        self.assertEqual(risultato.returncode, 0, risultato.stderr)
        self.verifica_letture(5)

    def test_etichetta_sempre_illeggibile(self):
        # La pipeline calcola comunque il digest dello stdout vuoto di inspect.
        risultato = self.esegui("errore", manifesto="")
        self.assertEqual(risultato.returncode, 1, risultato.stderr)
        self.verifica_letture(5, 10, 15, 20, 25)
        self.assertIn(self.illeggibile, risultato.stderr.splitlines())
        self.assertNotIn(self.diversa, risultato.stderr.splitlines())

    def test_digest_sempre_diverso(self):
        risultato = self.esegui("vecchia")
        self.assertEqual(risultato.returncode, 1, risultato.stderr)
        self.verifica_letture(5, 10, 15, 20, 25)
        self.assertIn(self.diversa, risultato.stderr.splitlines())
        self.assertNotIn(self.illeggibile, risultato.stderr.splitlines())

    def test_copia_fallita(self):
        risultato = self.esegui(esito_copia=1)
        self.assertNotEqual(risultato.returncode, 0, risultato.stderr)
        self.assertEqual(self.chiamate, [self.lettura_git, self.comando_copia()])

    def test_commit_non_piu_in_testa_al_ramo(self):
        risultato = self.esegui(sha_remoto="b" * 40)
        self.assertEqual(risultato.returncode, 0, risultato.stderr)
        self.assertEqual(self.chiamate, [self.lettura_git])
