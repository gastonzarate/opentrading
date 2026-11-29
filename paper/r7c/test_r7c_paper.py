"""Tests de la regla R7c de la simulación (T-27).

- Unitarios con stdlib: python3 -m unittest test_r7c_paper (desde paper/r7c).
- Equivalencia contra research/round7/run_round7.py build("R7c") sobre la caché con deslistados: se salta si faltan
  pandas, la caché o el runner. Correr con ~/.cache/opentrading_round4/venv/bin/python.
"""
import importlib.util
import os
import sys
import unittest

import r7c_paper as x

DAY = x.DAY_MS
ALL = os.path.expanduser("~/.cache/opentrading_round5/allperps_daily.pkl")
RUNNER = os.environ.get("R7C_RUNNER", os.path.expanduser(
    "~/orca/workspaces/opentrading/round7/research/round7/run_round7.py"))


def market(fund_ann, d):
    """Mercado sintético: 20 símbolos con historia larga, volumen decreciente y funding diario constante."""
    kl, fund, first = {}, {}, {}
    for i, (s, fa) in enumerate(fund_ann.items()):
        kl[s] = {d - j * DAY: (100.0 + j, 1e9 - i * 1e6) for j in range(130)}
        fund[s] = [(d - j * DAY + h * 3_600_000, fa / 365 / 3) for j in range(-1, 30) for h in (0, 8, 16)]
        first[s] = d - 800 * DAY
    return kl, fund, first


class Unit(unittest.TestCase):
    d = 20_000 * DAY  # 2024-10-04, mitad de mes

    def test_three_shorts_btc_long_sum(self):
        fa = {"BTCUSDT": 0.30, **{f"A{i}USDT": 0.01 * i for i in range(19)}}
        w, F, U, ok = x.r7c_weights(*market(fa, self.d), self.d, L=14)
        self.assertEqual(len(U), 15)
        self.assertNotIn("BTCUSDT", ok)  # BTC nunca es short aunque pague más
        shorts = sorted(s for s, v in w.items() if v < 0)
        self.assertEqual(shorts, ["A11USDT", "A12USDT", "A13USDT"])  # top-15 por volumen = A0..A13 + BTC
        self.assertAlmostEqual(w["BTCUSDT"], 0.30)

    def test_threshold_fewer_shorts_and_flat(self):
        fa = {"BTCUSDT": 0.0, "A0USDT": 0.06, **{f"B{i}USDT": 0.01 for i in range(18)}}
        w, *_ = x.r7c_weights(*market(fa, self.d), self.d, L=14)
        self.assertEqual(w, {"A0USDT": -0.10, "BTCUSDT": 0.10})
        fa = {"BTCUSDT": 0.0, **{f"B{i}USDT": 0.049 for i in range(19)}}
        w, *_ = x.r7c_weights(*market(fa, self.d), self.d, L=14)
        self.assertEqual(w, {})

    def test_history_365(self):
        fa = {"BTCUSDT": 0.0, **{f"A{i}USDT": 0.10 + 0.01 * i for i in range(19)}}
        kl, fund, first = market(fa, self.d)
        first["A18USDT"] = self.d - 300 * DAY  # el de funding más alto tiene < 365 d: no entra
        _, _, U, _ = x.r7c_weights(kl, fund, first, self.d, L=14)
        self.assertNotIn("A18USDT", U)

    def test_main_refuses_without_ficha(self):
        if x.FICHA_OK and x.LOOKBACK:
            self.skipTest("ficha ya cargada")
        sys.argv = ["r7c_paper.py"]
        with self.assertRaises(SystemExit):
            x.main()


@unittest.skipUnless(os.path.exists(ALL) and os.path.exists(RUNNER), "sin caché o runner")
class Equivalence(unittest.TestCase):
    def test_same_weights_as_runner_last_60d(self):
        try:
            import pandas as pd  # noqa: F401
        except ImportError:
            self.skipTest("sin pandas")
        sys.path.insert(0, os.path.join(os.path.dirname(RUNNER), "..", "round5_xs"))
        spec = importlib.util.spec_from_file_location("rr7", RUNNER)
        rr7 = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(rr7)
        M = rr7.load()
        D = __import__("pickle").load(open(ALL, "rb"))
        for L in (7, 14):
            W = rr7.build(M, "R7c", L)
            kl = {s: {int(t.value // 1_000_000): (float(c), float(q))
                      for t, c, q in zip(M["C"].index, M["C"][s], D["qvol"][s].reindex(M["C"].index).fillna(0.0))
                      if c == c} for s in M["C"].columns}
            fund = {s: [(int(t.value // 1_000_000), float(r)) for t, r in f.items()] for s, f in D["funding"].items()}
            first = {s: (int(D["first"][s].value // 1_000_000) if D["first"][s] is not None else 10**15)
                     for s in M["C"].columns}
            n = 0
            for t in W.index[-60:]:
                d = int(t.value // 1_000_000)
                w, *_ = x.r7c_weights(kl, fund, first, d, L=L)
                ref = {s: v for s, v in W.loc[t].items() if abs(v) > 1e-12}
                self.assertEqual(set(w), set(ref), f"L={L} {t.date()}")
                for s in ref:
                    self.assertAlmostEqual(w[s], ref[s], places=9)
                n += 1
            self.assertEqual(n, 60)


if __name__ == "__main__":
    unittest.main()
