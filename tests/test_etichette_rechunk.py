import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


RADICE = Path(__file__).resolve().parents[1]
HELPER = "scripts/etichette-rechunk.py"
IMMAGINE = "localhost/tumas:latest"


class TestEtichetteRechunk(unittest.TestCase):
    def avvia(self, *argomenti):
        return subprocess.run(
            [sys.executable, "-I", "-B", str(RADICE / HELPER), *argomenti],
            capture_output=True, encoding="utf-8", timeout=10,
        )

    def converti(self, dati):
        with TemporaryDirectory() as cartella:
            percorso = Path(cartella) / "inspect.json"
            percorso.write_text(json.dumps(dati), encoding="utf-8")
            return self.avvia(str(percorso), IMMAGINE)

    def test_filtra_ordina_e_sfugge_le_etichette(self):
        esito = self.converti([{"Config": {"Labels": {
            "org.opencontainers.image.version": "0.1.10.20261207",
            "ostree.commit": "commit",
            "ostree.final-diffid": "diffid",
            "io.artifacthub.package.readme-url": "url",
            'org.opencontainers.image.titolo\\"$': 'Tumas \\"$OS"',
            "containers.bootc": "1",
        }}}])
        self.assertEqual(esito.returncode, 0, esito.stderr)
        self.assertEqual(esito.stderr, "")
        self.assertEqual(esito.stdout.splitlines(), [
            f"FROM {IMMAGINE}",
            'LABEL "containers.bootc"="1"',
            r'LABEL "org.opencontainers.image.titolo\\\"\$"="Tumas \\\"\$OS\""',
            'LABEL "org.opencontainers.image.version"="0.1.10.20261207"',
        ])

    def test_ripiego_su_labels(self):
        etichette = {"org.opencontainers.image.title": "Tumas OS"}
        for dati in ({"Labels": etichette}, {"Config": {}, "Labels": etichette}):
            with self.subTest(dati=dati):
                esito = self.converti([dati])
                self.assertEqual(esito.returncode, 0, esito.stderr)
                self.assertEqual(esito.stdout, f'FROM {IMMAGINE}\n'
                                 'LABEL "org.opencontainers.image.title"="Tumas OS"\n')

    def test_errore_senza_etichette_oci(self):
        for dati in ({}, {"Config": {"Labels": {}}},
                     {"Labels": {"containers.bootc": "1", "ostree.commit": "commit"}}):
            with self.subTest(dati=dati):
                esito = self.converti([dati])
                self.assertEqual(esito.returncode, 1)
                self.assertEqual(esito.stdout, "")
                self.assertTrue(esito.stderr)

    def test_errore_con_a_capo(self):
        chiave = "org.opencontainers.image.title"
        for a_capo in ("\n", "\r"):
            for etichette in ({chiave + a_capo: "Tumas"}, {chiave: "Tumas" + a_capo}):
                with self.subTest(etichette=etichette):
                    esito = self.converti([{"Config": {"Labels": etichette}}])
                    self.assertEqual(esito.returncode, 1)
                    self.assertEqual(esito.stdout, "")
                    self.assertIn("a capo", esito.stderr)

    def test_numero_di_argomenti_errato(self):
        for argomenti in ((), ("inspect.json",), ("inspect.json", IMMAGINE, "altro")):
            with self.subTest(argomenti=argomenti):
                esito = self.avvia(*argomenti)
                self.assertEqual(esito.returncode, 2)
                self.assertEqual(esito.stdout, "")
                self.assertEqual(
                    esito.stderr, "Uso: etichette-rechunk.py <file-json> <immagine>\n",
                )

    def test_ordine_dei_comandi_nella_ricetta(self):
        justfile = (RADICE / "Justfile").read_text(encoding="utf-8")
        ricetta = justfile.split("\nostree-rechunk ", 1)[1].split("\n# Generate Default Tag", 1)[0]
        comandi = (
            'RECHUNK_TMP_DIR="$(mktemp -d)"',
            """trap 'rm -rf -- "${RECHUNK_TMP_DIR}"' EXIT""",
            'podman inspect "${RPM_OSTREE_CHUNKER_IMAGE}" > "${RECHUNK_TMP_DIR}/inspect.json"',
            "podman run ",
            "compose build-chunked-oci",
            f'python3 -I {HELPER} "${{RECHUNK_TMP_DIR}}/inspect.json"',
            'podman build --pull=never --tag "localhost/${target_image}:${tag}"',
        )
        posizioni = [ricetta.index(comando) for comando in comandi]
        self.assertEqual(posizioni, sorted(posizioni))

    def test_voce_nelle_correzioni_di_windows(self):
        documento = (RADICE / "docs/windows/DA-CORREGGERE.md").read_text(encoding="utf-8")
        sezione = documento.split("\n## Corretto con il giro 0.1.11\n", 1)[1]
        self.assertIn("\n### Le etichette OCI si perdono nel rechunk\n", sezione.split("\n## ", 1)[0])
