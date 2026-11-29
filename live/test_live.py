"""Tests offline del modo live (stdlib): python3 -m unittest live.test_live -v

Usan SimBroker (exchange en memoria). La prueba contra la testnet real está en live/e2e_testnet.py.
"""
import datetime as dt
import json
import os
import shutil
import tempfile
import unittest

from live import executor as ex
from live.brokers import SimBroker


def cfg(tmp, **kw):
    c = dict(ex.DEFAULTS)
    c.update({"name": "t", "var_dir": tmp, "capital_usd": 500.0, "max_leverage": 2.0, "max_order_usd": 250.0,
              "max_drawdown_pct": 0.10, "max_daily_loss_pct": 0.05, "symbols": ["AAA", "BBB", "CCC"]})
    c.update(kw)
    ex.validate(c)
    return c


class Clock:
    def __init__(self):
        self.t = dt.datetime(2026, 11, 30, 0, 5, tzinfo=dt.timezone.utc)

    def __call__(self):
        return self.t


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.clock = Clock()
        self.b = SimBroker({"AAA": 100.0, "BBB": 10.0, "CCC": 1.0})
        self.e = ex.Executor(cfg(self.tmp), self.b, now_fn=self.clock)

    def tearDown(self):
        shutil.rmtree(self.tmp)


class Config(unittest.TestCase):
    def test_limits_required(self):
        with self.assertRaises(ex.ConfigError):
            ex.validate(dict(ex.DEFAULTS, name="x"))

    def test_mainnet_blocked_without_arming(self):
        c = dict(ex.DEFAULTS, name="x", max_drawdown_pct=0.1, max_daily_loss_pct=0.05,
                 base_url="https://fapi.binance.com")
        with self.assertRaises(ex.ConfigError):
            ex.validate(c)
        c["allow_mainnet"] = True
        with self.assertRaises(ex.ConfigError):  # falta OPENTRADING_LIVE_ARMED
            ex.validate(c)
        os.environ["OPENTRADING_LIVE_ARMED"] = "x"
        try:
            with self.assertRaises(ex.ConfigError):  # faltan pilot_limits, shadow_csv y sr_p_daily (§7.2)
                ex.validate(c)
            c.update(pilot_limits={"file": "x", "id": "E6"}, shadow_csv="s.csv", sr_p_daily=0.05)
            ex.validate(c)
        finally:
            del os.environ["OPENTRADING_LIVE_ARMED"]

    def test_example_config_loads(self):
        c = ex.load_config(os.path.join(os.path.dirname(ex.__file__), "configs", "example-testnet.json"))
        self.assertEqual(ex.load_strategy(c)(None, **c["strategy_args"]), {"LTCUSDT": 0.2, "ADAUSDT": -0.2})

    def test_leverage_cap_hard(self):
        with self.assertRaises(ex.ConfigError):
            ex.validate(dict(ex.DEFAULTS, name="x", max_drawdown_pct=0.1, max_daily_loss_pct=0.05, max_leverage=10))


class Sizing(Base):
    def test_open_and_split_orders(self):
        r = self.e.tick(rebalance=True, weights={"AAA": 0.5, "BBB": -0.5})
        self.assertAlmostEqual(self.b.pos["AAA"], 2.5)
        self.assertAlmostEqual(self.b.pos["BBB"], -25.0)
        self.assertTrue(all(o["qty"] * o["mid"] <= 250.0 + 1e-6 for o in r["orders"]))
        self.assertTrue(r["reconcile"]["ok"])
        self.assertEqual(self.b.lev["AAA"], 2)

    def test_order_cap_splits(self):
        self.e.cfg["max_order_usd"] = 100.0
        r = self.e.tick(rebalance=True, weights={"AAA": 1.0})
        self.assertEqual(len(r["orders"]), 5)
        self.assertAlmostEqual(self.b.pos["AAA"], 5.0)

    def test_leverage_cap_scales(self):
        self.e.tick(rebalance=True, weights={"AAA": 2.0, "BBB": -2.0})  # 4x bruto -> se escala a 2x
        gross = abs(self.b.pos["AAA"]) * 100 + abs(self.b.pos["BBB"]) * 10
        self.assertAlmostEqual(gross, 1000.0, delta=1.0)

    def test_symbol_outside_allowlist_refused(self):
        with self.assertRaises(ex.ConfigError):
            self.e.tick(rebalance=True, weights={"ZZZ": 0.1})

    def test_rebalance_reduce_flip_close(self):
        self.e.tick(rebalance=True, weights={"AAA": 0.5, "BBB": -0.5})
        self.clock.t += dt.timedelta(days=1)
        r = self.e.tick(rebalance=True, weights={"AAA": 0.2, "BBB": 0.3, "CCC": 0.0})
        self.assertAlmostEqual(self.b.pos["AAA"], 1.0, delta=0.01)
        self.assertAlmostEqual(self.b.pos["BBB"], 15.0, delta=0.05)
        self.assertTrue(any(o["reduce_only"] for o in r["orders"] if o["symbol"] == "BBB"))
        self.assertTrue(r["reconcile"]["ok"])

    def test_daily_log_has_costs(self):
        self.e.tick(rebalance=True, weights={"AAA": 0.5})
        self.b.funding = {"AAA": -0.12, "ZZZ": 5.0}  # ZZZ no es de la estrategia: no cuenta
        self.clock.t += dt.timedelta(hours=8)
        self.e.tick(rebalance=True, weights={"AAA": 0.5})
        day = json.load(open(os.path.join(self.tmp, "daily", "2026-11-30.json")))
        self.assertAlmostEqual(day["funding_total"], -0.12)
        self.assertGreater(day["fees"], 0)
        self.assertGreater(day["slippage_cost"], 0)
        e0 = day["events"][0]
        for k in ("pnl_net_day", "cost_per_side_real_pct", "slippage_assumed_pct", "positions", "equity"):
            self.assertIn(k, e0)
        # PnL neto = -comisiones - slippage + funding (precio sin cambio)
        self.assertAlmostEqual(day["events"][-1]["pnl_net_total"], -(day["fees"] + day["slippage_cost"]) - 0.12, places=4)


class Cuts(Base):
    def test_drawdown_cut_closes_and_stays_off(self):
        self.e.tick(rebalance=True, weights={"AAA": 1.0})
        self.b.px["AAA"] = 89.0  # -11 % sobre 500 de nocional -> dd ~ -11 % > 10 %
        self.clock.t += dt.timedelta(days=1)
        r = self.e.tick()
        self.assertTrue(r["killed"])
        self.assertIn("C1 drawdown", r["kill_reason"])
        self.assertEqual(self.b.positions(), {})
        self.assertTrue(os.path.exists(os.path.join(self.tmp, "KILLED")))
        n = len(self.b.orders)
        r = self.e.tick(rebalance=True, weights={"AAA": 1.0})
        self.assertTrue(r["killed"])
        self.assertEqual(len(self.b.orders), n)  # apagada: no opera

    def test_daily_loss_cut(self):
        self.e.tick(rebalance=True, weights={"AAA": 1.0})
        self.b.px["AAA"] = 94.0  # -6 % en el día > 5 %, dd -6 % < 10 %
        r = self.e.tick()
        self.assertTrue(r["killed"])
        self.assertIn("C2 pérdida diaria", r["kill_reason"])
        self.assertEqual(self.b.positions(), {})

    def test_daily_limit_resets_next_day(self):
        self.e.tick(rebalance=True, weights={"AAA": 1.0})
        self.b.px["AAA"] = 97.0
        self.assertFalse(self.e.tick()["killed"])
        self.clock.t += dt.timedelta(days=1)
        self.b.px["AAA"] = 94.0  # -3 % en el día nuevo, -6 % desde el inicio
        self.assertFalse(self.e.tick()["killed"])

    def test_manual_kill(self):
        self.e.tick(rebalance=True, weights={"AAA": 0.5, "BBB": -0.5})
        ok, r = self.e.kill()
        self.assertTrue(ok)
        self.assertEqual(self.b.positions(), {})
        self.assertTrue(all(o["reduce_only"] for o in r["orders"]))
        self.assertTrue(self.e.tick(rebalance=True, weights={"AAA": 0.5})["killed"])
        self.e.rearm()
        self.assertFalse(self.e.tick(rebalance=True, weights={"AAA": 0.5})["killed"])

    def test_kill_file_from_outside(self):
        self.e.tick(rebalance=True, weights={"AAA": 0.5})
        open(os.path.join(self.tmp, "KILL"), "w").close()
        r = self.e.tick()
        self.assertEqual(r["kill_reason"], "KILL manual")
        self.assertEqual(self.b.positions(), {})

    def test_kill_does_not_touch_foreign_symbols(self):
        self.b.px["BTCUSDT"] = 90000.0
        self.b.pos["BTCUSDT"] = 0.01  # posición de otra estrategia en la misma cuenta
        self.e.tick(rebalance=True, weights={"AAA": 0.5})
        self.e.kill()
        self.assertEqual(self.b.positions(), {"BTCUSDT": 0.01})


class Reconcile(Base):
    def test_alert_on_mismatch(self):
        self.e.tick(rebalance=True, weights={"AAA": 0.5})
        self.b.pos["AAA"] = 1.0  # alguien cerró a mano parte de la posición
        r = self.e.reconcile(self.e.load())
        self.assertFalse(r["ok"])
        self.assertEqual(r["diffs"][0]["symbol"], "AAA")
        log = open(os.path.join(self.tmp, "live.log")).read()
        self.assertIn("ALERTA conciliación", log)

    def test_partial_failure_is_flagged(self):
        self.b.fail_on.add("BBB")
        with self.assertRaises(Exception):
            self.e.tick(rebalance=True, weights={"AAA": 0.5, "BBB": -0.5})
        self.b.fail_on.clear()
        r = self.e.reconcile(self.e.load())
        self.assertTrue(r["ok"])  # lo ejecutado (AAA) quedó en el libro: no hay posiciones huérfanas


if __name__ == "__main__":
    unittest.main()
