import importlib.util
import os
import tempfile
import unittest

import signals


class TestDsrRedirect(unittest.TestCase):
    def setUp(self):
        self.orig = importlib.util.spec_from_file_location

    def tearDown(self):
        importlib.util.spec_from_file_location = self.orig

    def test_rechaza_copia_distinta(self):
        with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False) as f:
            f.write("X = 1\n")
        try:
            with self.assertRaises(signals.DsrMismatch):
                signals._install_dsr_redirect(f.name)
        finally:
            os.remove(f.name)

    def test_redirige_solo_dsr_de_documents(self):
        copy = os.environ.get("E7_DSR_PY") or os.path.expanduser("~/opentrading-runtime/e7/vendor/dsr.py")
        if not os.path.exists(copy):
            self.skipTest("sin copia verificada de dsr.py")
        signals._install_dsr_redirect(copy)
        spec = importlib.util.spec_from_file_location("vdsr", signals.DSR_DOCUMENTS)
        self.assertEqual(spec.origin, copy)
        other = importlib.util.spec_from_file_location("otro", __file__)
        self.assertEqual(other.origin, __file__)

    def test_sin_copia_no_toca_nada(self):
        signals._install_dsr_redirect(None)
        self.assertIs(importlib.util.spec_from_file_location, self.orig)


if __name__ == "__main__":
    unittest.main()
