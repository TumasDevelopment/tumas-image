from pathlib import Path
import unittest


RADICE = Path(__file__).resolve().parents[1]


class TestTumasCompatLista(unittest.TestCase):
    def test_containerfile_copia_la_lista_dopo_la_policy_e_prima_di_center(self):
        righe = (RADICE / "Containerfile").read_text(encoding="utf-8").splitlines()
        policy = (
            "COPY --from=strumenti --chmod=0644 /strumenti/crates/tumasd/dati/net.tumas.tumasd.policy "
            "/usr/share/polkit-1/actions/net.tumas.tumasd.policy"
        )
        lista = (
            "COPY --from=strumenti --chmod=0644 /strumenti/crates/tumas/dati/compat/programmi.toml "
            "/usr/share/tumas/compat/programmi.toml"
        )
        self.assertEqual(righe.count(lista), 1)
        center = next(i for i, riga in enumerate(righe) if riga.startswith("COPY --from=center "))
        self.assertLess(righe.index(policy), righe.index(lista))
        self.assertLess(righe.index(lista), center)

    def test_build_verifica_esistenza_e_leggibilita_della_lista(self):
        righe = (RADICE / "build_files/build.sh").read_text(encoding="utf-8").splitlines()
        inizio = next(i for i, riga in enumerate(righe) if riga.startswith("### 10. Controlli"))
        controlli = righe[inizio:righe.index("### 11. Pulizia")]
        policy = controlli.index("test -f /usr/share/polkit-1/actions/net.tumas.tumasd.policy")
        self.assertTrue(controlli[policy + 1].startswith("# "))
        self.assertIn("programmi Windows", controlli[policy + 1])
        self.assertEqual(controlli[policy + 2:policy + 5], [
            "test -f /usr/share/tumas/compat/programmi.toml",
            "test -r /usr/share/tumas/compat/programmi.toml",
            "# I permessi devono essere indipendenti dal clone (con umask 002 i dati erano a 0664).",
        ])
