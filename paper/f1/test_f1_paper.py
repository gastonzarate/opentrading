import json
import math
import os
import unittest

import f1_paper as F


class TestSignal(unittest.TestCase):
    def test_faltan_datos(self):
        self.assertEqual(F.signal([1.0] * 100)[0], 0)

    def test_tendencia_y_peso(self):
        # tendencia alcista con ruido alterno: los 4 horizontes positivos -> long, w = min(2, 0,02/sigma)
        c = [100 * math.exp(0.001 * i + (0.01 if i % 2 else -0.01)) for i in range(300)]
        want, w, score, sigma = F.signal(c)
        self.assertEqual((want, score), (1, 1.0))
        self.assertAlmostEqual(w, min(2.0, 0.02 / sigma))
        down = [1 / x for x in c]
        self.assertEqual(F.signal(down)[0], -1)

    def test_umbral(self):
        # score 0 (dos horizontes arriba, dos abajo) -> plano
        c = [100.0] * 300
        c[-1 - 6] = 99.0   # r_6 > 0
        c[-1 - 18] = 99.0  # r_18 > 0
        c[-1 - 42] = 101.0
        c[-1 - 84] = 101.0
        c[-2] = 100.5      # vol > 0
        self.assertEqual(F.signal(c)[:1], (0,))


class TestStateMachine(unittest.TestCase):
    def test_salida_sin_reentrada_misma_vela(self):
        p = {"side": 1, "w": 0.5, "held": 3}
        p, act = F.step(p, -1, 0.7)
        self.assertEqual(act, ("close", 1))
        self.assertEqual(p["side"], 0)
        p, act = F.step(p, -1, 0.7)
        self.assertEqual(act, ("open", -1, 0.7))

    def test_peso_fijo_y_salida_84(self):
        p = {"side": 0, "w": 0.0, "held": 0}
        p, act = F.step(p, 1, 0.6)
        for _ in range(83):
            p, act = F.step(p, 1, 1.9)
            self.assertIsNone(act)
            self.assertEqual(p["w"], 0.6)
        p, act = F.step(p, 1, 1.9)
        self.assertEqual(act, ("close", 1))


class TestFills(unittest.TestCase):
    def test_maker_solo_a_traves(self):
        tr = [(100.0, 5), (99.9, 2), (100.1, 1)]
        self.assertEqual(F.maker_fill_qty(tr, 1, 100.0, 10), 2)
        self.assertEqual(F.maker_fill_qty(tr, -1, 100.0, 10), 1)
        self.assertEqual(F.maker_fill_qty(tr, 1, 100.05, 1), 1)

    def test_walk_book(self):
        px, ok = F.walk_book([(10, 1), (11, 1)], 1.5)
        self.assertTrue(ok)
        self.assertAlmostEqual(px, (10 + 5.5) / 1.5)


@unittest.skipUnless(os.environ.get("F1_NET"), "F1_NET=1 para comparar con la sombra (red + json de f1_shadow)")
class TestEquivalenciaSombra(unittest.TestCase):
    def test_ultima_vela(self):
        with open(os.environ["F1_SHADOW_JSON"]) as f:
            sh = json.load(f)
        slot = sh["slots"][-1]
        t = F.now_ms()
        for sym, sig in slot["signal_at_close_of_prev_bar"].items():
            bars, _ = F.closed_klines(sym, t)
            last = sh["data_last_bar_open_utc"][sym]
            i = max(j for j, b in enumerate(bars) if F.iso(b[0]).startswith(last.replace(" ", "T")))
            want, w, score, sigma = F.signal([b[2] for b in bars[: i + 1]])
            self.assertEqual(want, sig["want"], sym)
            self.assertAlmostEqual(score, sig["score"], 6, sym)
            self.assertAlmostEqual(sigma, sig["vol_d30"], 5, sym)
            self.assertAlmostEqual(w, sig["w_candidate"], 4, sym)


if __name__ == "__main__":
    unittest.main()
