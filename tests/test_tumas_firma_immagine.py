import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import tomllib
import unittest


RADICE = Path(__file__).resolve().parents[1]
SCRIPT = RADICE / "build_files/tumas-firma-immagine.py"
REPOSITORY = "ghcr.io/tumasdevelopment/tumas-os"
CHIAVE_INSTALLATA = "/usr/share/pki/containers/tumas-os.pub"

# Come /usr/share/containers/policy.json di containers-common 0.70 (Fedora 45),
# letto nel sistema installato il 07/12/2026.
POLICY_FEDORA = {
    "default": [{"type": "insecureAcceptAnything"}],
    "transports": {
        "docker": {
            "registry.access.redhat.com": [{
                "type": "sigstoreSigned",
                "keyPath": "/etc/pki/sigstore/SIGSTORE-redhat-release3",
                "rekorPublicKeyPath": "/etc/pki/sigstore/REKOR-signing-key",
            }],
            "registry.redhat.io": [{
                "type": "sigstoreSigned",
                "keyPath": "/etc/pki/sigstore/SIGSTORE-redhat-release3",
                "rekorPublicKeyPath": "/etc/pki/sigstore/REKOR-signing-key",
            }],
        },
        "docker-daemon": {"": [{"type": "insecureAcceptAnything"}]},
    },
}
TRASPORTI = (
    "docker", "docker-archive", "docker-daemon", "oci", "oci-archive", "dir",
    "containers-storage", "tarball", "sif", "ostree",
)


class TestTumasFirmaImmagine(unittest.TestCase):
    def setUp(self):
        temporanea = tempfile.TemporaryDirectory(prefix="tumas-firma-immagine-")
        self.addCleanup(temporanea.cleanup)
        self.cartella = Path(temporanea.name).resolve()
        self.policy = self.cartella / "policy.json"
        self.chiave = self.cartella / "tumas-os.pub"
        self.chiave.write_text((RADICE / "cosign.pub").read_text(encoding="ascii"), encoding="ascii")

    def scrivi_policy(self, policy, modo=0o644):
        self.policy.write_text(json.dumps(policy), encoding="utf-8")
        os.chmod(self.policy, modo)

    def avvia(self, *argomenti):
        return subprocess.run(
            [sys.executable, "-I", "-B", str(SCRIPT), *argomenti],
            capture_output=True, encoding="utf-8", timeout=10,
        )

    def avvia_normale(self):
        return self.avvia(str(self.policy), str(self.chiave))

    def leggi_policy(self):
        return json.loads(self.policy.read_text(encoding="utf-8"))

    def test_policy_di_fedora(self):
        self.scrivi_policy(POLICY_FEDORA)
        esito = self.avvia_normale()
        self.assertEqual(esito.returncode, 0, esito.stderr)
        self.assertEqual(esito.stderr, "")
        policy = self.leggi_policy()
        self.assertEqual(policy["default"], [{"type": "reject"}])
        docker = policy["transports"]["docker"]
        self.assertEqual(docker[REPOSITORY], [{
            "type": "sigstoreSigned",
            "keyPath": str(self.chiave),
            "signedIdentity": {"type": "matchRepository"},
        }])
        # Le regole di Red Hat restano com'erano.
        for registro in ("registry.access.redhat.com", "registry.redhat.io"):
            with self.subTest(registro=registro):
                self.assertEqual(docker[registro], POLICY_FEDORA["transports"]["docker"][registro])
        # Ogni trasporto conserva la vecchia regola generale: podman e skopeo
        # si comportano come prima per tutto il resto.
        for trasporto in TRASPORTI:
            with self.subTest(trasporto=trasporto):
                self.assertEqual(
                    policy["transports"][trasporto][""], [{"type": "insecureAcceptAnything"}],
                )

    def test_rieseguire_non_cambia_nulla(self):
        self.scrivi_policy(POLICY_FEDORA)
        self.assertEqual(self.avvia_normale().returncode, 0)
        primo = self.policy.read_bytes()
        esito = self.avvia_normale()
        self.assertEqual(esito.returncode, 0, esito.stderr)
        self.assertEqual(self.policy.read_bytes(), primo)

    def test_regole_dei_trasporti_esistenti_restano(self):
        policy = json.loads(json.dumps(POLICY_FEDORA))
        policy["transports"]["oci"] = {"": [{"type": "reject"}]}
        policy["transports"]["docker"][""] = [{"type": "reject"}]
        self.scrivi_policy(policy)
        self.assertEqual(self.avvia_normale().returncode, 0)
        nuova = self.leggi_policy()
        self.assertEqual(nuova["transports"]["oci"][""], [{"type": "reject"}])
        self.assertEqual(nuova["transports"]["docker"][""], [{"type": "reject"}])

    def test_regola_generale_gia_rifiuta(self):
        self.scrivi_policy({"default": [{"type": "reject"}]})
        self.assertEqual(self.avvia_normale().returncode, 0)
        nuova = self.leggi_policy()
        self.assertEqual(nuova["default"], [{"type": "reject"}])
        self.assertNotIn("", nuova["transports"]["docker"])
        self.assertEqual(nuova["transports"]["oci"], {})

    def test_voce_tumas_sbagliata_viene_sostituita(self):
        policy = json.loads(json.dumps(POLICY_FEDORA))
        policy["transports"]["docker"][REPOSITORY] = [{"type": "insecureAcceptAnything"}]
        self.scrivi_policy(policy)
        self.assertEqual(self.avvia_normale().returncode, 0)
        voce = self.leggi_policy()["transports"]["docker"][REPOSITORY]
        self.assertEqual(voce[0]["type"], "sigstoreSigned")
        self.assertEqual(len(voce), 1)

    def test_regole_piu_specifiche_del_repository_fermano(self):
        for ambito in (f"{REPOSITORY}:latest", f"{REPOSITORY}@sha256:" + "0" * 64):
            with self.subTest(ambito=ambito):
                policy = json.loads(json.dumps(POLICY_FEDORA))
                policy["transports"]["docker"][ambito] = [{"type": "insecureAcceptAnything"}]
                self.scrivi_policy(policy)
                originale = self.policy.read_bytes()
                esito = self.avvia_normale()
                self.assertEqual(esito.returncode, 1)
                self.assertIn(ambito, esito.stderr)
                self.assertEqual(self.policy.read_bytes(), originale)

    def test_altri_repository_con_lo_stesso_prefisso_restano(self):
        policy = json.loads(json.dumps(POLICY_FEDORA))
        altro = f"{REPOSITORY}-prove"
        policy["transports"]["docker"][altro] = [{"type": "reject"}]
        self.scrivi_policy(policy)
        self.assertEqual(self.avvia_normale().returncode, 0)
        self.assertEqual(self.leggi_policy()["transports"]["docker"][altro], [{"type": "reject"}])

    def test_permessi_conservati(self):
        self.scrivi_policy(POLICY_FEDORA, modo=0o640)
        self.assertEqual(self.avvia_normale().returncode, 0)
        self.assertEqual(stat.S_IMODE(self.policy.stat().st_mode), 0o640)
        self.assertEqual(sorted(p.name for p in self.cartella.iterdir()), ["policy.json", "tumas-os.pub"])

    def test_policy_non_valide(self):
        casi = (
            "non è json",
            "[]",
            json.dumps({"transports": {}}),
            json.dumps({"default": []}),
            json.dumps({"default": [{"type": "insecureAcceptAnything"}], "transports": []}),
            json.dumps({"default": [{"type": "insecureAcceptAnything"}], "transports": {"docker": []}}),
        )
        for testo in casi:
            with self.subTest(testo=testo):
                self.policy.write_text(testo, encoding="utf-8")
                esito = self.avvia_normale()
                self.assertEqual(esito.returncode, 1)
                self.assertTrue(esito.stderr.startswith("tumas-firma-immagine: "), esito.stderr)
                self.assertEqual(self.policy.read_text(encoding="utf-8"), testo)

    def test_policy_mancante(self):
        esito = self.avvia_normale()
        self.assertEqual(esito.returncode, 1)
        self.assertFalse(self.policy.exists())

    def test_chiavi_non_valide(self):
        self.scrivi_policy(POLICY_FEDORA)
        originale = self.policy.read_bytes()
        casi = {
            "vuota": "",
            "testo": "ciao\n",
            "privata": "-----BEGIN PUBLIC KEY-----\nENCRYPTED PRIVATE\n-----END PUBLIC KEY-----\n",
            "privata-pem": "-----BEGIN ENCRYPTED SIGSTORE PRIVATE KEY-----\nabc\n"
                           "-----END ENCRYPTED SIGSTORE PRIVATE KEY-----\n",
            "base64-rotto": "-----BEGIN PUBLIC KEY-----\nnon-base64!\n-----END PUBLIC KEY-----\n",
            "base64-incompleto": "-----BEGIN PUBLIC KEY-----\nMFkwEwYH\nKoZ\n-----END PUBLIC KEY-----\n",
        }
        for nome, contenuto in casi.items():
            with self.subTest(nome=nome):
                self.chiave.write_text(contenuto, encoding="ascii")
                esito = self.avvia_normale()
                self.assertEqual(esito.returncode, 1)
                self.assertEqual(self.policy.read_bytes(), originale)
        esito = self.avvia(str(self.policy), str(self.cartella / "manca.pub"))
        self.assertEqual(esito.returncode, 1)

    def test_chiave_con_percorso_relativo(self):
        self.scrivi_policy(POLICY_FEDORA)
        esito = subprocess.run(
            [sys.executable, "-I", "-B", str(SCRIPT), str(self.policy), "tumas-os.pub"],
            capture_output=True, encoding="utf-8", timeout=10, cwd=self.cartella,
        )
        self.assertEqual(esito.returncode, 1)
        self.assertIn("percorso assoluto", esito.stderr)

    def test_numero_di_argomenti_errato(self):
        for argomenti in ((), ("uno",), ("uno", "due", "tre")):
            with self.subTest(argomenti=argomenti):
                esito = self.avvia(*argomenti)
                self.assertEqual(esito.returncode, 2)
                self.assertEqual(esito.stdout, "")


class TestFirmaNelProgetto(unittest.TestCase):
    """Controlla che i pezzi della verifica della firma siano collegati."""

    def test_chiave_pubblica_nel_contesto(self):
        containerfile = (RADICE / "Containerfile").read_text(encoding="utf-8")
        self.assertIn("\nCOPY cosign.pub /cosign.pub\n", containerfile)
        testo = (RADICE / "cosign.pub").read_text(encoding="ascii")
        self.assertTrue(testo.startswith("-----BEGIN PUBLIC KEY-----\n"))
        self.assertNotIn("PRIVATE", testo)

    def test_build_installa_chiave_e_policy(self):
        build = (RADICE / "build_files/build.sh").read_text(encoding="utf-8")
        self.assertIn(f"install -D -m 0644 /ctx/cosign.pub {CHIAVE_INSTALLATA}\n", build)
        self.assertIn(
            "python3 -I /ctx/tumas-firma-immagine.py /usr/share/containers/policy.json \\\n"
            f"    {CHIAVE_INSTALLATA}\n",
            build,
        )
        # Dopo la copia di system_files, così niente la sovrascrive.
        self.assertLess(build.index("cp -avf /ctx/system_files/. /"), build.index("tumas-firma-immagine.py"))
        # Una policy in /etc prevarrebbe: la costruzione si ferma.
        controllo = build.index("if [[ -e /etc/containers/policy.json ]]; then\n")
        self.assertLess(build.index("tumas-firma-immagine.py"), controllo)
        self.assertIn("    exit 1\nfi\n", build[controllo:controllo + 200])

    def test_registries_d_cerca_le_firme_nel_registro(self):
        testo = (RADICE / "system_files/etc/containers/registries.d/tumas-os.yaml").read_text(encoding="utf-8")
        righe = [riga for riga in testo.splitlines() if riga and not riga.startswith("#")]
        self.assertEqual(righe, [
            "docker:",
            f"  {REPOSITORY}:",
            "    use-sigstore-attachments: true",
        ])

    def test_kickstart_chiede_la_firma(self):
        dati = tomllib.loads((RADICE / "disk_config/iso.toml").read_text(encoding="utf-8"))
        kickstart = dati["customizations"]["installer"]["kickstart"]["contents"]
        righe = [riga for riga in kickstart.splitlines() if riga.startswith("bootc switch")]
        self.assertEqual(righe, [
            "bootc switch --mutate-in-place --enforce-container-sigpolicy "
            f"--transport registry {REPOSITORY}:latest",
        ])

    def test_workflow_firma_per_digest(self):
        # Che la chiave del segreto corrisponda a cosign.pub lo prova solo la
        # verifica in una VM (07/12/2026), non questo test.
        workflow = (RADICE / ".github/workflows/build.yml").read_text(encoding="utf-8")
        self.assertIn("cosign sign -y", workflow)
        self.assertIn("${IMAGE_REGISTRY}/${IMAGE_NAME}@${DIGEST}", workflow)

    def test_workflow_sposta_latest_solo_dopo_la_verifica(self):
        workflow = (RADICE / ".github/workflows/build.yml").read_text(encoding="utf-8")
        passi = [
            "podman push --digestfile=/tmp/digestfile ${IMAGE_NAME}:${unico}",
            "cosign sign -y",
            "cosign verify --key cosign.pub ${IMAGE_REGISTRY}/${IMAGE_NAME}@${DIGEST}",
            'if [[ "${testa}" != "${GITHUB_SHA}" ]]; then',
            "for tag in ${ALIAS_TAGS}; do",
            "skopeo copy --preserve-digests docker://${IMAGE_REGISTRY}/${IMAGE_NAME}@${DIGEST}",
            '!= "${DIGEST#sha256:}" ]]; then',
        ]
        posizioni = [workflow.find(passo) for passo in passi]
        self.assertNotIn(-1, posizioni)
        self.assertEqual(posizioni, sorted(posizioni))
        self.assertEqual(workflow.count("for tag in ${ALIAS_TAGS}; do"), 1)
        self.assertIn("cancel-in-progress: ${{ github.event_name == 'pull_request' }}", workflow)
        # Un passo che va avanti dopo un errore annullerebbe l'ordine.
        self.assertNotIn("continue-on-error", workflow)
        self.assertNotIn("always()", workflow)
        self.assertNotIn("podman push --digestfile=/tmp/digestfile-alias", workflow)

    def test_workflow_senza_id_token(self):
        percorsi = sorted(
            percorso for percorso in (RADICE / ".github/workflows").iterdir()
            if percorso.is_file() and percorso.suffix in (".yml", ".yaml")
        )
        self.assertTrue(percorsi)
        for percorso in percorsi:
            with self.subTest(nome=percorso.name):
                workflow = percorso.read_text(encoding="utf-8")
                self.assertNotIn("id-token", workflow)


if __name__ == "__main__":
    unittest.main()
