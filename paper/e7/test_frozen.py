import json
import tempfile
import unittest
from pathlib import Path

import frozen


class TestFrozenReal(unittest.TestCase):
    """Contra el congelado real de e430825 en el worktree de investigación."""

    def test_spec_y_sha256_coinciden(self):
        f = frozen.load()
        self.assertEqual(f.weights, {m: 0.2 for m in frozen.MEMBERS})
        self.assertEqual(f.params("E2"), [30, 24])
        self.assertEqual(f.params("E3"), [8, 120])
        self.assertEqual(f.params("D2"), [2.5, 72])
        self.assertEqual(f.params("M7"), [0.03, 5])
        self.assertEqual(f.params("F1")["horizons_4h"], [6, 18, 42, 84])


class TestFrozenDetectaCambios(unittest.TestCase):
    def test_archivo_modificado_no_pasa(self):
        spec = frozen.load_spec()
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            for name in spec["code_sha256"]:
                (d / name).write_bytes((frozen.RESEARCH_DIR / name).read_bytes())
            self.assertEqual(frozen.verify(spec, d), [])
            (d / "r5a_run.py").write_text("# cambiado\n")
            self.assertEqual(frozen.verify(spec, d), ["r5a_run.py: sha256 distinto"])

    def test_pesos_cambiados_no_pasan(self):
        spec = json.loads(json.dumps(frozen.load_spec()))
        spec["weights"]["F1"] = 0.3
        self.assertIn("los pesos no suman 1", frozen.verify(spec))


if __name__ == "__main__":
    unittest.main()
