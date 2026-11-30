"""Post-only real en demo-fapi (LIMIT GTX, consulta/cancela a los 5 min, resto MARKET) con la API mockeada."""
import os
import tempfile
import unittest

os.environ.setdefault("E7_VAR", tempfile.mkdtemp())
import e7_paper as P  # noqa: E402

T = "2026-12-07 08:00:00"


class FakeDemo:
    """Simula demo-fapi: guarda las órdenes por cid y responde según el guion de cada test."""

    def __init__(self, place_status="NEW", exec_at_query=0.0, avg=0.0, cancel_err=None, after_cancel=None,
                 reject_5022=False):
        self.calls, self.orders = [], {}
        self.place_status, self.exec_at_query, self.avg = place_status, exec_at_query, avg
        self.cancel_err, self.after_cancel, self.reject_5022 = cancel_err, after_cancel, reject_5022

    def __call__(self, method, path, **kw):
        self.calls.append((method, kw.get("type"), kw))
        if method == "POST" and kw["type"] == "LIMIT":
            if self.reject_5022:
                raise P.DemoError(-5022, "Due to the order could not be executed as maker, the Post Only order will be rejected.")
            self.orders[kw["newClientOrderId"]] = {"status": self.place_status, "executedQty": "0", "avgPrice": "0"}
            return {"orderId": 11, "status": self.place_status}
        if method == "POST" and kw["type"] == "MARKET":
            return {"orderId": 12, "avgPrice": "101.0", "executedQty": kw["quantity"], "status": "FILLED"}
        if method == "GET":
            o = self.orders[kw["origClientOrderId"]]
            if o["status"] == "NEW" and self.exec_at_query:
                full = self.exec_at_query >= float(kw.get("_q", 2.0))
                o.update(status="FILLED" if full else "PARTIALLY_FILLED", executedQty=str(self.exec_at_query),
                         avgPrice=str(self.avg))
            return dict(o)
        if method == "DELETE":
            if self.cancel_err:
                if self.after_cancel:
                    self.orders[kw["origClientOrderId"]].update(self.after_cancel)
                raise P.DemoError(self.cancel_err, "Unknown order sent.")
            o = self.orders[kw["origClientOrderId"]]
            o["status"] = "CANCELED"
            return dict(o)
        raise AssertionError((method, path, kw))


class TestPostOnlyDemo(unittest.TestCase):
    def setUp(self):
        self._orig = (P.event, P.get, P.demo_req)
        P.event = lambda ev: None
        P.BACKEND = "demo"
        P._FILTERS.clear()
        P._FILTERS["DOGEUSDT"] = (1.0, 0.00001)
        P._FILTERS["BTCUSDT"] = (0.001, 0.1)
        self.bt = {"bidPrice": "99.0", "askPrice": "101.0"}
        P.get = lambda path, base=None, **kw: self.bt

    def tearDown(self):
        P.BACKEND = "sim"
        P.event, P.get, P.demo_req = self._orig
        P._FILTERS.clear()

    def place(self, fake, deltas, reason="entrada", pair="BTCUSDT"):
        P.demo_req = fake
        st = P.new_state()
        P.execute(st, deltas, {pair: 100.0}, T, reason)
        return st

    def test_compra_manda_gtx_al_bid_con_cid(self):
        fake = FakeDemo()
        st = self.place(fake, {("F1", "BTCUSDT"): 2.0004})
        m, typ, kw = fake.calls[0]
        self.assertEqual((m, typ, kw["timeInForce"], kw["side"]), ("POST", "LIMIT", "GTX", "BUY"))
        self.assertEqual(kw["price"], "99.0")                  # string del exchange, sin reformatear
        self.assertEqual(kw["quantity"], "2")                  # redondeado al stepSize 0,001
        self.assertTrue(kw["newClientOrderId"].startswith("7e_F1_BTC_"))
        self.assertLessEqual(len(kw["newClientOrderId"]), 36)
        self.assertEqual(len(st["pending"]), 1)
        self.assertEqual(st["book"]["F1"], {})                 # sin posición hasta resolver

    def test_venta_al_ask_llena_entera_sin_cancelar(self):
        fake = FakeDemo(exec_at_query=2.0, avg=101.0)
        P.demo_req = fake
        st = P.new_state()
        P.apply_fill(st, "F1", "BTCUSDT", 2.0, 90.0, 0.0, "2026-12-06 00:00:00")
        P.execute(st, {("F1", "BTCUSDT"): -2.0}, {"BTCUSDT": 100.0}, T, "salida")
        self.assertEqual(fake.calls[0][2]["price"], "101.0")
        o = st["pending"][0]
        self.assertEqual(P.resolve_due(st, o["t_place_ms"] + P.POST_ONLY_WAIT_MS - 1), 1)   # todavía no
        self.assertEqual(P.resolve_due(st, o["t_place_ms"] + P.POST_ONLY_WAIT_MS), 0)
        self.assertEqual([c[0] for c in fake.calls], ["POST", "GET"])                       # ni DELETE ni MARKET
        f = st["fills"][-1]
        self.assertEqual(f["maker_ratio"], 1.0)
        self.assertAlmostEqual(f["fee"], 2.0 * 101.0 * P.MAKER_FEE)
        self.assertAlmostEqual(f["realized"], 22.0)
        self.assertEqual(st["book"]["F1"]["BTCUSDT"]["qty"], 0.0)

    def test_parcial_cancela_y_resto_market(self):
        fake = FakeDemo(exec_at_query=1.5, avg=99.0)
        st = self.place(fake, {("F1", "BTCUSDT"): 2.0})
        o = st["pending"][0]
        P.resolve_due(st, o["t_place_ms"] + P.POST_ONLY_WAIT_MS)
        self.assertEqual([(c[0], c[1]) for c in fake.calls],
                         [("POST", "LIMIT"), ("GET", None), ("DELETE", None), ("POST", "MARKET")])
        mk = fake.calls[-1][2]
        self.assertEqual((mk["side"], mk["quantity"]), ("BUY", "0.5"))
        self.assertTrue(mk["newClientOrderId"].startswith("7e_F1_BTC_") and mk["newClientOrderId"].endswith("_m"))
        f = st["fills"][-1]
        self.assertAlmostEqual(f["maker_ratio"], 0.75)
        self.assertAlmostEqual(f["px"], (1.5 * 99.0 + 0.5 * 101.0) / 2.0)
        self.assertAlmostEqual(f["fee"], 1.5 * 99.0 * P.MAKER_FEE + 0.5 * 101.0 * P.TAKER_FEE)
        self.assertEqual(f["t"], T)
        self.assertAlmostEqual(st["book"]["F1"]["BTCUSDT"]["qty"], 2.0)

    def test_sin_llenar_cancela_y_todo_market(self):
        fake = FakeDemo()
        st = self.place(fake, {("F1", "BTCUSDT"): 2.0})
        P.resolve_due(st, st["pending"][0]["t_place_ms"] + P.POST_ONLY_WAIT_MS)
        self.assertEqual(fake.calls[-1][2]["quantity"], "2")
        self.assertEqual(st["fills"][-1]["maker_ratio"], 0.0)
        self.assertEqual(st["pending"], [])

    def test_cancel_2011_reconsulta_lleno(self):
        fake = FakeDemo(cancel_err=-2011, after_cancel={"status": "FILLED", "executedQty": "2", "avgPrice": "99.0"})
        st = self.place(fake, {("F1", "BTCUSDT"): 2.0})
        P.resolve_due(st, st["pending"][0]["t_place_ms"] + P.POST_ONLY_WAIT_MS)
        self.assertEqual([c[0] for c in fake.calls], ["POST", "GET", "DELETE", "GET"])      # sin MARKET
        self.assertEqual(st["fills"][-1]["maker_ratio"], 1.0)

    def test_rechazo_5022_va_market_ya(self):
        fake = FakeDemo(reject_5022=True)
        st = self.place(fake, {("F1", "DOGEUSDT"): -1000.4}, reason="salida", pair="DOGEUSDT")
        self.assertEqual(st["pending"], [])
        self.assertEqual((fake.calls[-1][1], fake.calls[-1][2]["side"], fake.calls[-1][2]["quantity"]),
                         ("MARKET", "SELL", "1000"))
        self.assertEqual(st["fills"][-1]["maker_ratio"], 0.0)

    def test_gtx_expirada_al_entrar_va_market_ya(self):
        fake = FakeDemo(place_status="EXPIRED")
        st = self.place(fake, {("F1", "BTCUSDT"): 2.0})
        self.assertEqual(st["pending"], [])
        self.assertEqual(fake.calls[-1][1], "MARKET")

    def test_otro_error_no_se_traga(self):
        def boom(method, path, **kw):
            raise P.DemoError(-2019, "Margin is insufficient.")
        P.demo_req = boom
        with self.assertRaises(P.DemoError):
            P.execute(P.new_state(), {("F1", "BTCUSDT"): 2.0}, {"BTCUSDT": 100.0}, T, "entrada")

    def test_mixto_y_riesgo_siguen_market(self):
        fake = FakeDemo()
        st = self.place(fake, {("F1", "BTCUSDT"): 2.0, ("M7", "BTCUSDT"): 1.0})
        P.execute(st, {("F1", "BTCUSDT"): -3.0}, {"BTCUSDT": 100.0}, T, "riesgo")
        self.assertEqual([c[1] for c in fake.calls], ["MARKET", "MARKET"])
        self.assertEqual(st["pending"], [])


if __name__ == "__main__":
    unittest.main()
