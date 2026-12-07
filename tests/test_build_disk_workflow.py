from pathlib import Path
import unittest


WORKFLOW = Path(__file__).resolve().parents[1] / ".github/workflows/build-disk.yml"
BUILD = "Build disk images"
RITOCCO = "Ritocca la ISO con la grafica di Tumas"
UPLOAD = "Upload disk images and Checksum to Job Artifacts"


class TestBuildDiskWorkflow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        testo = WORKFLOW.read_text(encoding="utf-8")
        cls.passi = {}
        cls.nomi = []
        for blocco in testo.split("\n      - name: ")[1:]:
            nome, corpo = blocco.split("\n", 1)
            cls.nomi.append(nome)
            cls.passi[nome] = [riga.strip() for riga in corpo.splitlines()]

    def test_posizione_e_condizione(self):
        self.assertEqual(self.nomi.count(RITOCCO), 1)
        self.assertLess(self.nomi.index(BUILD), self.nomi.index(RITOCCO))
        self.assertLess(self.nomi.index(RITOCCO), self.nomi.index(UPLOAD))
        righe = self.passi[RITOCCO]
        self.assertIn("if: matrix.disk-type == 'anaconda-iso' && inputs.platform != 'arm64'", righe)
        self.assertIn("shell: bash", righe)
        self.assertNotIn("continue-on-error: true", "\n".join(righe))
        self.assertNotIn("|| true", "\n".join(righe))

    def test_ritocco_e_sostituzione(self):
        righe = self.passi[RITOCCO]
        self.assertIn("OUTPUT_DIR: ${{ steps.build.outputs.output-directory }}", righe)
        self.assertIn('ISO="${OUTPUT_DIR}/bootiso/install.iso"', righe)
        self.assertIn('NUOVA="${OUTPUT_DIR}/bootiso/tumas.iso"', righe)
        self.assertIn('if ! test -s "$ISO"; then', righe)
        comandi = [
            "set -euo pipefail",
            'IMAGE="${IMAGE_REGISTRY}/${IMAGE_NAME}:${DEFAULT_TAG}"',
            "source image-template.env",
            "sudo apt-get update",
            "sudo apt-get install -y xorriso mtools cpio squashfs-tools isomd5sum",
            'sudo podman image exists "$IMAGE" || sudo podman pull "$IMAGE"',
            'sudo scripts/ritocca-iso-immagine.sh "$IMAGE" "$ISO" "$NUOVA" "$VERSIONE_TUMAS"',
            'sudo mv -f "$NUOVA" "$ISO"',
            'sudo chown "$(id -u):$(id -g)" "$ISO"',
        ]
        posizioni = [righe.index(comando) for comando in comandi]
        self.assertEqual(posizioni, sorted(posizioni))

    def test_somma_opzionale(self):
        righe = self.passi[RITOCCO]
        inizio = righe.index('if [[ -f "${ISO}.sha256" ]]; then')
        blocco = righe[inizio:righe.index("fi", inizio)]
        self.assertIn('cd "$(dirname "$ISO")"', blocco)
        self.assertIn("sha256sum install.iso > install.iso.sha256", blocco)
