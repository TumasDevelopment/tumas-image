from pathlib import Path
import re
import unittest


RADICE = Path(__file__).resolve().parents[1]
WORKFLOW = RADICE / ".github/workflows"
CHIAVE_CRON = r"^[ \t]*(?:-[ \t]+)?cron[ \t]*:[ \t]*(.*)$"
ESCLUSIONE_PR = r"\bgithub\.event_name\s*!=\s*'pull_request'"


class TestCostruzioneSettimanale(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.build = (WORKFLOW / "build.yml").read_text(encoding="utf-8")
        cls.eventi = re.split(r"(?m)^\w+:", cls.build.split("\non:\n", 1)[1], maxsplit=1)[0]

    def test_pianificazione_settimanale(self):
        self.assertEqual(len(re.findall(r"(?m)^[ \t]*schedule[ \t]*:", self.build)), 1)
        pianificazioni = re.split(r"(?m)^  schedule[ \t]*:", self.eventi)
        self.assertEqual(len(pianificazioni), 2)
        pianificazione = re.split(r"(?m)^  \w+:", pianificazioni[1], maxsplit=1)[0]
        cron = re.findall(CHIAVE_CRON, self.build, re.MULTILINE)
        self.assertEqual(len(cron), 1)
        self.assertEqual(re.findall(CHIAVE_CRON, pianificazione, re.MULTILINE), cron)
        campi = cron[0].split("#", 1)[0].strip().strip("'\"").split()
        self.assertEqual(len(campi), 5)
        self.assertEqual(campi[2:4], ["*", "*"])
        self.assertRegex(campi[4].upper(), r"^(?:[0-7]|MON|TUE|WED|THU|FRI|SAT|SUN)$")

    def test_eventi_esistenti(self):
        for evento in ("push", "pull_request", "workflow_dispatch"):
            with self.subTest(evento=evento):
                self.assertRegex(self.eventi, rf"(?m)^  {evento}[ \t]*:")

    def test_condizioni_di_pubblicazione(self):
        condizioni = re.findall(r"(?m)^ +if:[ \t]*(.+)$", self.build)
        for condizione in condizioni:
            with self.subTest(condizione=condizione):
                self.assertNotIn("github.event_name", re.sub(ESCLUSIONE_PR, "", condizione))

        pubblicazione = (
            "Login to GitHub Container Registry", "Push To GHCR", "Install Cosign",
            "Sign container image", "Verify signature", "Move alias tags",
        )
        passi = re.split(r"(?m)^      - name: ", self.build)[1:]
        passi = dict(passo.split("\n", 1) for passo in passi)
        for nome in pubblicazione:
            with self.subTest(passo=nome):
                self.assertIn(nome, passi)
                self.assertRegex(passi[nome], rf"(?m)^ +if:[^\n]*{ESCLUSIONE_PR}")

    def test_unico_workflow(self):
        nomi = sorted(
            percorso.name for percorso in WORKFLOW.iterdir()
            if percorso.is_file() and percorso.suffix in (".yml", ".yaml")
        )
        self.assertEqual(nomi, ["build.yml"])

    def test_readme_documenta_la_pianificazione(self):
        readme = (RADICE / "README.md").read_text(encoding="utf-8")
        sezione = re.search(r"(?ms)^## GitHub Actions\n(.*?)(?=^## |\Z)", readme)
        self.assertIsNotNone(sezione)
        for testo in ("settimanale", "lunedì", "03:17", "60 giorni"):
            with self.subTest(testo=testo):
                self.assertIn(testo, sezione[1])
