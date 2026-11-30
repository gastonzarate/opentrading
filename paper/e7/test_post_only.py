import os
import tempfile
import unittest

os.environ.setdefault("E7_VAR", tempfile.mkdtemp())
import e7_paper as P  # noqa: E402

T = "2026-12-01 04:00:00"


class TestPostOnlyF1(unittest.TestCase):
    def setUp(self):
        P.event = lambda ev: None
        P.BACKEND = "sim"
        P.book_ticker = lambda p: (99.0, 101.0)
        self.taker = []

        def fake_sim(p, q, cid):
            self.taker.append((p, q, cid))
            return {"px": 101.0 if q > 0 else 99.0, "qty": q, "fee": abs(q) * 100 * P.TAKER_FEE, "cid": cid, "backend": "sim"}
        P.exec_sim = fake_sim

    def test_solo_f1_queda_pendiente(self):
        st = P.new_state()
        P.execute(st, {("F1", "BTCUSDT"): 2.0}, {"BTCUSDT": 100.0}, T, "entrada")
        self.assertEqual(self.taker, [])
        self.assertEqual(len(st["pending"]), 1)
        o = st["pending"][0]
        self.assertEqual(o["limit_px"], 99.0)       # compra post-only al bid
        self.assertEqual(st["book"]["F1"], {})      # sin posición hasta resolver
        self.assertTrue(o["cid"].startswith("7e_F1_BTC_"))

    def test_mixto_y_riesgo_van_taker(self):
        st = P.new_state()
        P.execute(st, {("F1", "BTCUSDT"): 2.0, ("M7", "BTCUSDT"): 1.0}, {"BTCUSDT": 100.0}, T, "entrada")
        P.execute(st, {("F1", "ETHUSDT"): -1.0}, {"ETHUSDT": 100.0}, T, "riesgo")
        P.execute(st, {("E2", "SOLUSDT"): 1.0}, {"SOLUSDT": 100.0}, T, "entrada")
        self.assertEqual(len(self.taker), 3)
        self.assertEqual(st["pending"], [])
        self.assertTrue(P.use_post_only({"F1": 1.0}, "entrada", backend="demo"))
        self.assertFalse(P.use_post_only({"F1": 1.0}, "riesgo", backend="demo"))

    def test_resuelve_maker_parcial_y_taker(self):
        st = P.new_state()
        P.execute(st, {("F1", "BTCUSDT"): 2.0}, {"BTCUSDT": 100.0}, T, "entrada")
        o = st["pending"][0]
        trades = [(98.5, 0.5), (99.0, 5.0), (98.9, 1.0)]   # solo lo de abajo del límite 99 cuenta: 1,5
        book = [(101.0, 0.2), (101.5, 10.0)]
        self.assertEqual(P.resolve_due(st, o["t_place_ms"] + P.POST_ONLY_WAIT_MS - 1,
                                       trades_fn=lambda *a: trades, depth_fn=lambda *a: book), 1)  # todavía no
        left = P.resolve_due(st, o["t_place_ms"] + P.POST_ONLY_WAIT_MS, trades_fn=lambda *a: trades, depth_fn=lambda *a: book)
        self.assertEqual(left, 0)
        f = st["fills"][-1]
        self.assertAlmostEqual(f["maker_ratio"], 0.75)
        taker_px = (0.2 * 101.0 + 0.3 * 101.5) / 0.5
        px = (1.5 * 99.0 + 0.5 * taker_px) / 2.0
        self.assertAlmostEqual(f["px"], px)
        self.assertAlmostEqual(f["fee"], 1.5 * 99.0 * P.MAKER_FEE + 0.5 * taker_px * P.TAKER_FEE)
        self.assertAlmostEqual(st["book"]["F1"]["BTCUSDT"]["qty"], 2.0)
        self.assertEqual(f["t"], T)                 # el fill cuenta en la barra de decisión
        self.assertAlmostEqual(f["slippage"], px / 100.0 - 1)
        self.assertAlmostEqual(P.maker_ratio_weighted(st["fills"]), 0.75)

    def test_venta_llena_todo_maker(self):
        st = P.new_state()
        P.apply_fill(st, "F1", "ETHUSDT", 1.0, 90.0, 0.0, "2026-11-30 00:00:00")
        P.execute(st, {("F1", "ETHUSDT"): -1.0}, {"ETHUSDT": 100.0}, T, "salida")
        o = st["pending"][0]
        self.assertEqual(o["limit_px"], 101.0)      # venta post-only al ask
        P.resolve_due(st, o["t_place_ms"] + P.POST_ONLY_WAIT_MS, trades_fn=lambda *a: [(101.2, 3.0)],
                      depth_fn=lambda *a: self.fail("no debe tocar el libro"))
        f = st["fills"][-1]
        self.assertEqual(f["maker_ratio"], 1.0)
        self.assertAlmostEqual(f["realized"], 11.0)
        self.assertEqual(st["book"]["F1"]["ETHUSDT"]["qty"], 0.0)
        self.assertIsNone(P.maker_ratio_weighted([{"qty": 1, "px": 1}]))


if __name__ == "__main__":
    unittest.main()
