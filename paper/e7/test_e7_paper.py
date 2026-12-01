import os
import tempfile
import unittest

os.environ.setdefault("E7_VAR", tempfile.mkdtemp())
import e7_paper as P  # noqa: E402


class TestLibro(unittest.TestCase):
    def test_target_qty_tamano(self):
        tq = P.target_qty([{"member": "F1", "pair": "BTCUSDT", "side": -1, "w": 0.5},
                           {"member": "E3", "pair": "BTCUSDT", "side": 1, "w": 1.0}], {"BTCUSDT": 100.0})
        self.assertAlmostEqual(tq[("F1", "BTCUSDT")], -P.CAPITAL / 30 * 0.5 / 100)
        self.assertAlmostEqual(tq[("E3", "BTCUSDT")], P.CAPITAL / 30 / 100)

    def test_diff_no_redimensiona_y_apaga(self):
        book = {"F1": {"BTCUSDT": {"qty": 1.0}}, "E2": {"ETHUSDT": {"qty": -2.0}}}
        tq = {("F1", "BTCUSDT"): 1.3, ("M7", "SOLUSDT"): 5.0}
        d = P.diff(book, tq)
        self.assertNotIn(("F1", "BTCUSDT"), d)          # trade vivo, mismo lado: no se toca
        self.assertEqual(d[("E2", "ETHUSDT")], 2.0)     # ya no está en el objetivo: cerrar
        self.assertEqual(d[("M7", "SOLUSDT")], 5.0)
        d = P.diff(book, tq, off={"F1"})
        self.assertEqual(d[("F1", "BTCUSDT")], -1.0)    # miembro apagado → a cero
        d = P.diff(book, {("F1", "BTCUSDT"): -1.0})
        self.assertEqual(d[("F1", "BTCUSDT")], -2.0)    # cambio de lado

    def test_neteo(self):
        self.assertEqual(P.net_by_pair({("F1", "BTCUSDT"): -1.0, ("E3", "BTCUSDT"): 1.0, ("M7", "ETHUSDT"): 2.0}),
                         {"BTCUSDT": 0.0, "ETHUSDT": 2.0})

    def test_apply_fill_realiza(self):
        st = P.new_state()
        P.apply_fill(st, "D2", "BTCUSDT", 2.0, 100.0, 0.1, "2026-12-01 00:00:00")
        rz = P.apply_fill(st, "D2", "BTCUSDT", -2.0, 110.0, 0.1, "2026-12-01 01:00:00")
        self.assertAlmostEqual(rz, 20.0)
        self.assertEqual(st["book"]["D2"]["BTCUSDT"]["qty"], 0.0)
        eq, by = P.equity(st, {"BTCUSDT": 120.0})
        self.assertAlmostEqual(by["D2"], 20.0 - 0.2)
        self.assertAlmostEqual(eq, P.CAPITAL + 19.8)

    def test_execute_sim_cid_y_prorrata(self):
        st = P.new_state()
        P.exec_sim = None  # no se usa: lo reemplazamos abajo
        calls = []

        def fake(p, q, cid):
            calls.append((p, q, cid))
            return {"px": 101.0, "qty": q, "fee": abs(q) * 101 * P.TAKER_FEE, "cid": cid, "backend": "sim"}
        P.exec_sim = fake
        P.event = lambda ev: None
        P.execute(st, {("E2", "BTCUSDT"): 1.0, ("M7", "BTCUSDT"): 1.0}, {"BTCUSDT": 100.0}, "2026-12-01 00:15:00", "entrada")
        self.assertEqual(len(calls), 1)
        self.assertTrue(calls[0][2].startswith("7e_E2+M7_BTC_"))
        self.assertAlmostEqual(st["fills"][0]["slippage"], 0.01)
        self.assertAlmostEqual(st["fees"], 2 * 101 * P.TAKER_FEE)


class TestExecCost(unittest.TestCase):
    def test_excluye_adopcion_y_separa_post_only(self):
        f = lambda reason, slip, fee, maker=None: {"reason": reason, "qty": -1.0, "px": 100.0, "slippage": slip,
                                                   "fee": fee, **({"maker_ratio": maker} if maker is not None else {})}
        fills = [f("adopcion", 0.003, 0.05), f("salida", 0.0001, 0.05), f("entrada", 0.0007, 0.02, 1.0),
                 f("entrada", -0.0003, 0.02, 1.0)]
        c = P.exec_cost(fills)
        self.assertEqual(c["adopciones"], 1)
        self.assertEqual(c["todas"]["n"], 3)
        self.assertAlmostEqual(c["post_only"]["slippage_bp"], 2.0)
        self.assertAlmostEqual(c["post_only"]["fee_bp"], 2.0)
        self.assertAlmostEqual(c["taker"]["fee_bp"], 5.0)
        self.assertAlmostEqual(c["todas"]["slippage_bp"], 5 / 3)

    def test_sin_fills(self):
        c = P.exec_cost([])
        self.assertEqual(c["todas"], {"n": 0, "slippage_bp": None, "fee_bp": None})


if __name__ == "__main__":
    unittest.main()
