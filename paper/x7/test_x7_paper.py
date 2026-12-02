"""Tests de la regla X7 del paper.

- Unitarios con stdlib (python3 -m unittest paper/x7/test_x7_paper.py).
- Equivalencia contra research/round5_xs/run_round5.py (la regla congelada): se salta si no están pandas, la caché de la
  ronda 4c o el runner. Correr con ~/.cache/opentrading_round4/venv/bin/python.
"""
import importlib.util
import os
import random
import unittest

import x7_paper as x

DAY = x.DAY_MS
CACHE = os.path.expanduser("~/.cache/opentrading_round4/round4c_data.pkl")
RUNNER = os.environ.get("X7_RUNNER", os.path.expanduser(
    "~/orca/workspaces/opentrading/round5-xs/research/round5_xs/run_round5.py"))


class Unit(unittest.TestCase):
    def test_zscores_ddof1_and_none(self):
        z = x.zscores({"a": 1.0, "b": 2.0, "c": 3.0, "d": None})
        self.assertAlmostEqual(z["a"], -1.0)
        self.assertAlmostEqual(z["c"], 1.0)
        self.assertIsNone(z["d"])

    def test_daily_funding_window(self):
        d = 100 * DAY
        ev = [(d, 1.0), (d + 8 * 3_600_000, 2.0), (d + DAY + 3, 4.0), (d + DAY + 8 * 3_600_000, 8.0)]
        self.assertEqual(x.daily_funding(ev, d), 6.0)  # el de 00:00 de d es del día anterior; el de d+1 00:00 (con ms) es de d

    def test_walk_book(self):
        self.assertEqual(x.walk_book([(10.0, 1.0), (11.0, 1.0)], 2.0), (10.5, True))
        self.assertEqual(x.walk_book([(10.0, 1.0)], 2.0)[1], False)

    def test_weights_5_5_neutral(self):
        random.seed(1)
        d = 400 * DAY
        kl, fund, first = {}, {}, {}
        for s in x.POOL40:
            kl[s] = {d - i * DAY: (random.uniform(1, 2), random.uniform(1, 9)) for i in range(150)}
            fund[s] = [(d - i * 8 * 3_600_000, random.uniform(-1e-3, 1e-3)) for i in range(30)]
            first[s] = 0
        w, S, U, ok = x.x7_weights(kl, fund, first, d)
        self.assertEqual(len(U), 25)
        self.assertEqual(sum(1 for v in w.values() if v > 0), 5)
        self.assertEqual(sum(1 for v in w.values() if v < 0), 5)
        self.assertAlmostEqual(sum(w.values()), 0.0)
        longs = [s for s in w if w[s] > 0]
        shorts = [s for s in w if w[s] < 0]
        self.assertLess(max(S[s] for s in longs), min(S[s] for s in shorts))
        self.assertEqual(set(S), set(U))  # ficha: z solo sobre la sección del día
        wr, *_ = x.x7_weights(kl, fund, first, d, mode="runner")
        self.assertEqual(len(wr), 10)

    def test_min_universe(self):
        d = 400 * DAY
        kl = {s: {} for s in x.POOL40}
        w, *_ = x.x7_weights(kl, {}, {s: 0 for s in x.POOL40}, d)
        self.assertEqual(w, {})


@unittest.skipUnless(importlib.util.find_spec("pandas") and os.path.exists(CACHE) and os.path.exists(RUNNER),
                     "sin pandas/caché/runner de la ronda 5")
class EquivalenceWithBacktest(unittest.TestCase):
    """Mismos pesos que run_round5.weights(score X7, R=1, k=5) en 60 días al azar del histórico."""

    def test_same_weights(self):
        import pandas as pd
        spec = importlib.util.spec_from_file_location("r5", RUNNER)
        r5 = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(r5)
        M = r5.load()
        W = r5.weights(M, r5.score(M, "X7", 7), 1, 5)
        import pickle
        D = pickle.load(open(CACHE, "rb"))
        kl, fund, first = {}, {}, {}
        for s, b in D["h1"].items():
            g = b.resample("1D")
            c, q, n = g["close"].last(), g["qvol"].sum(), g["close"].count()
            kl[s] = {int(t.value // 1_000_000): (float(cv), float(qv)) for t, cv, qv, nn in zip(c.index, c, q, n)
                     if nn >= 20 and cv == cv}
            first[s] = int(b.index[0].value // 1_000_000)
            f = D["funding"].get(s)
            fund[s] = [(int(t.value // 1_000_000), float(v)) for t, v in f.items()] if f is not None else []
        days = [t for t in W.index if t >= pd.Timestamp("2021-01-01")]
        random.seed(7)
        mism = []
        for t in random.sample(days, 60) + days[-5:]:
            d_ms = int(t.value // 1_000_000)
            fd = {s: [e for e in ev if d_ms - 9 * DAY < e[0] <= d_ms + DAY] for s, ev in fund.items()}
            w, *_ = x.x7_weights(kl, fd, first, d_ms, mode="runner")
            ref = {s: v for s, v in W.loc[t].items() if v != 0}
            if w != ref:
                mism.append((str(t.date()), sorted(set(w.items()) ^ set(ref.items()))))
        self.assertEqual(mism, [])


class Tracking(unittest.TestCase):
    """Etiqueta «descartada, en observación», movimiento/PnL por pata y peor día (pedido de @lead en #t-13). Sin red."""

    def test_leg_moves_and_worst_day(self):
        import json
        import tempfile
        from unittest import mock
        import shutil
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        px = {"AUSDT": 1.0, "BUSDT": 1.0}
        today = x.day_start_ms(int(x.dt.datetime.now(x.dt.timezone.utc).timestamp() * 1000))
        kl = {s: {today - DAY: (1.0, 1e9), today - 2 * DAY: (1.0, 1e9)} for s in px}
        meta = {s: {"step": 0.001} for s in px}

        def fake_get(path, **kw):
            if path.endswith("bookTicker"):
                return {"bidPrice": px[kw["symbol"]], "askPrice": px[kw["symbol"]]}
            if path.endswith("depth"):
                p = px[kw["symbol"]]
                return {"asks": [[str(p), "1e9"]], "bids": [[str(p), "1e9"]]}
            return []

        w = {"AUSDT": 0.1, "BUSDT": -0.1}
        with mock.patch.object(x, "VAR", tmp), mock.patch.object(x, "get", fake_get), \
                mock.patch.object(x, "fetch_market", lambda *a, **k: (meta, kl, {}, {s: 0 for s in px})), \
                mock.patch.object(x, "universe", lambda *a, **k: sorted(px)), \
                mock.patch.object(x, "x7_weights", lambda *a, **k: (w, {}, sorted(px), sorted(px))):
            x.rebalance(initial=True)
            px["BUSDT"] = 1.25  # el short sube 25 %: en contra
            rec = x.rebalance()
            st = json.load(open(os.path.join(tmp, "state.json")))
            logtxt = open(os.path.join(tmp, "x7.log")).read()
        self.assertEqual(rec["status"], "X7 · descartada, en observación")
        self.assertAlmostEqual(rec["move_by_leg_pct"]["BUSDT"], 25.0)
        self.assertEqual(rec["max_leg_move"]["symbol"], "BUSDT")
        self.assertEqual(rec["max_leg_move"]["side"], "short")
        self.assertLess(rec["pnl_by_leg"]["BUSDT"], 0)
        self.assertEqual(st["worst_day"]["ret_pct"], rec["held_return_pct"])
        self.assertEqual(st["max_leg_move"]["symbol"], "BUSDT")
        self.assertIn("ALERTA pata BUSDT short", logtxt)
        self.assertTrue(all("[X7 · descartada, en observación]" in l for l in logtxt.splitlines()))


    def test_held_return_includes_costs_like_shadow(self):
        """Sin slippage y con comisión = 0,07 %: el día después de abrir, paper y sombra restan el mismo costo (desvío ~0)."""
        import tempfile
        from unittest import mock
        import shutil
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        px = {"AUSDT": 1.0, "BUSDT": 1.0}
        today = x.day_start_ms(int(x.dt.datetime.now(x.dt.timezone.utc).timestamp() * 1000))
        kl = {s: {today - DAY: (1.0, 1e9), today - 2 * DAY: (1.0, 1e9)} for s in px}
        meta = {s: {"step": 0.001} for s in px}

        def fake_get(path, **kw):
            if path.endswith("bookTicker"):
                return {"bidPrice": px[kw["symbol"]], "askPrice": px[kw["symbol"]]}
            if path.endswith("depth"):
                p = px[kw["symbol"]]
                return {"asks": [[str(p), "1e9"]], "bids": [[str(p), "1e9"]]}
            return []

        w = {"AUSDT": 0.1, "BUSDT": -0.1}
        with mock.patch.object(x, "VAR", tmp), mock.patch.object(x, "get", fake_get), \
                mock.patch.object(x, "TAKER_FEE", x.SIDE_COST_ASSUMED), \
                mock.patch.object(x, "fetch_market", lambda *a, **k: (meta, kl, {}, {s: 0 for s in px})), \
                mock.patch.object(x, "universe", lambda *a, **k: sorted(px)), \
                mock.patch.object(x, "x7_weights", lambda *a, **k: (w, {}, sorted(px), sorted(px))):
            x.rebalance(initial=True)
            rec = x.rebalance()
        self.assertAlmostEqual(rec["backtest_return_pct"], -0.014, places=6)  # 0,07 % x |dW| 0,2
        self.assertAlmostEqual(rec["held_return_pct"], -0.014, places=4)
        self.assertAlmostEqual(rec["deviation_pp"], 0.0, places=4)


ALLPERPS = os.path.expanduser("~/.cache/opentrading_round5/allperps_daily.pkl")


@unittest.skipUnless(importlib.util.find_spec("pandas") and os.path.exists(ALLPERPS), "sin pandas o caché con deslistados")
class UniverseMonthEnd(unittest.TestCase):
    """Universo de un fin de mes con las velas que baja el paper (KLINE_LIMIT) = universo con toda la historia (backtest)."""

    def test_month_end_same_set(self):
        import pickle
        D = pickle.load(open(ALLPERPS, "rb"))
        Q, C = D["qvol"], D["close"]
        first = {s: int(D["first"][s].value // 1_000_000) for s in C.columns if D["first"][s] is not None}
        for end in ("2026-08-31", "2026-10-31"):
            d = int(__import__("pandas").Timestamp(end).value // 1_000_000)
            today = d + DAY
            full = {s: {int(t.value // 1_000_000): (1.0, float(q)) for t, q in Q[s].items() if q == q and t.value // 1_000_000 < today}
                    for s in C.columns}
            cut = {s: {t: v for t, v in r.items() if t >= today - x.KLINE_LIMIT * DAY} for s, r in full.items()}
            old = {s: {t: v for t, v in r.items() if t >= today - 99 * DAY} for s, r in full.items()}
            self.assertEqual(x.universe(cut, first, d), x.universe(full, first, d), end)
            self.assertNotEqual(x.universe(old, first, d), x.universe(full, first, d), f"{end}: con 99 velas debería diferir")


if __name__ == "__main__":
    unittest.main()
