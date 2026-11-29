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


if __name__ == "__main__":
    unittest.main()
