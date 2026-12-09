from pathlib import Path
import re
import subprocess
import unittest


RADICE = Path(__file__).resolve().parents[1]


class TestCommitBreve(unittest.TestCase):
    def test_tag_nella_ricetta_just(self):
        justfile = (RADICE / "Justfile").read_text(encoding="utf-8")
        ricetta = re.search(r"^generate-build-tags\b[^\n]*\n((?:[ \t][^\n]*\n|\n)*)", justfile, re.MULTILINE)
        self.assertIsNotNone(ricetta)
        corpo = ricetta.group(1)
        righe = [riga.strip() for riga in corpo.splitlines()]
        self.assertIn("GIT_SHA=$(git rev-parse HEAD | cut -c1-7)", righe)
        self.assertNotIn("rev-parse --short", corpo)
        for tag in ("${tag}-${GIT_SHA}", "${tag}-${DATE}-${GIT_SHA}", "${DATE}-${GIT_SHA}"):
            self.assertIn(f'BUILD_TAGS+=("{tag}")', righe)

    def test_tag_unico_nel_workflow(self):
        workflow = (RADICE / ".github/workflows/build.yml").read_text(encoding="utf-8")
        push = workflow.split("\n      - name: Push To GHCR\n", 1)[1]
        passo = push.split("\n      - ", 1)[0]
        self.assertIn(
            '          unico="${DEFAULT_TAG}-$(git rev-parse HEAD | cut -c1-7)"',
            passo.splitlines(),
        )
        self.assertNotIn("rev-parse --short", workflow)

    def test_commit_condiviso_nello_script_iso(self):
        script = (RADICE / "scripts/windows/costruisci-iso.sh").read_text(encoding="utf-8")
        definizione = 'commit="$(git rev-parse HEAD | cut -c1-7)"'
        righe = script.splitlines()
        self.assertEqual(script.count(definizione), 1)
        self.assertLess(righe.index(definizione), righe.index("if (( immagine_locale )); then"))
        self.assertIn(
            'nome="${IMAGE_NAME}-${VERSIONE_TUMAS}-${data}-${commit}-x86_64.iso"',
            righe,
        )
        self.assertNotIn("rev-parse --short", script)

    def test_primi_sette_caratteri_del_commit_locale(self):
        esito = subprocess.run(
            ["git", "-C", str(RADICE), "rev-parse", "HEAD"],
            check=True, capture_output=True, encoding="utf-8", timeout=10,
        )
        self.assertRegex(esito.stdout.strip()[:7], r"\A[0-9a-f]{7}\Z")

    def test_voce_nelle_correzioni_di_windows(self):
        note = (RADICE / "docs/windows/DA-CORREGGERE.md").read_text(encoding="utf-8")
        sezione = note.split("\n## Corretto con il giro 0.1.11\n", 1)[1].split("\n## ", 1)[0]
        self.assertIn(
            "### Commit breve sempre di 7 caratteri nella CI e nello script della ISO",
            sezione.splitlines(),
        )

    def test_etichette_oci_nella_ricetta_build(self):
        justfile = (RADICE / "Justfile").read_text(encoding="utf-8")
        ricetta = re.search(r"^build\b[^\n]*\n((?:[ \t][^\n]*\n|\n)*)", justfile, re.MULTILINE)
        self.assertIsNotNone(ricetta)
        corpo = ricetta.group(1)
        righe = [riga.strip() for riga in corpo.splitlines()]
        self.assertIn("GIT_SHA=$(git rev-parse HEAD | cut -c1-7)", righe)
        self.assertNotIn("rev-parse --short", corpo)
        self.assertIn('LABELS+=("--label" "org.opencontainers.image.revision=${GIT_SHA}")', righe)

    def test_commit_nel_messaggio_della_grafica(self):
        script = (RADICE / "scripts/prepara-grafica.sh").read_text(encoding="utf-8")
        self.assertIn(
            'echo "Grafica copiata da $sorgente (commit $(git -C "$sorgente" rev-parse HEAD | cut -c1-7))"',
            script.splitlines(),
        )
        self.assertNotIn("rev-parse --short", script)

    def test_nessuna_abbreviazione_variabile(self):
        percorsi = [RADICE / "Justfile"]
        for cartella in ("scripts", ".github"):
            percorsi.extend(percorso for percorso in (RADICE / cartella).rglob("*") if percorso.is_file())
        for percorso in percorsi:
            with self.subTest(file=percorso.relative_to(RADICE)):
                testo = percorso.read_text(encoding="utf-8", errors="replace")
                self.assertNotIn("rev-parse --short", testo, str(percorso.relative_to(RADICE)))

    def test_etichette_e_grafica_nelle_correzioni_di_windows(self):
        note = (RADICE / "docs/windows/DA-CORREGGERE.md").read_text(encoding="utf-8")
        sezione = note.split("\n## Corretto con il giro 0.1.11\n", 1)[1].split("\n## ", 1)[0]
        voce = sezione.split(
            "\n### Commit breve sempre di 7 caratteri nella CI e nello script della ISO\n", 1,
        )[1].split("\n### ", 1)[0]
        self.assertIn(
            "dei tag e dei file restano identici. "
            "Anche le etichette OCI della ricetta `build` del `Justfile` e il messaggio finale di "
            "`scripts/prepara-grafica.sh` usano la stessa espressione; nei casi normali restano identici. "
            "Prova riuscita con la ISO 0.1.11 del 09/12/2026 "
            "(`tumas-os-0.1.11-20261209-0322b9d-x86_64.iso`) e l'immagine "
            "`ghcr.io/tumasdevelopment/tumas-os:latest-0322b9d`, entrambe con il commit "
            "breve `0322b9d` di 7 caratteri.",
            " ".join(voce.split()),
        )
