"""Tests de los cortes C1-C5 de CRITERIO v2.2 §7.2 y de la carga de pilot_limits.json (offline, SimBroker).

  python3 -m unittest live.test_pilot_cuts -v
"""
import datetime as dt
import json
import os
import shutil
import tempfile
import unittest

from live import executor as ex
from live import pilot as lp
from live import pilot_cuts as pc
from live.brokers import SimBroker
from live.test_live import Clock, cfg

LIMITS = {
    "version": "CRITERIO v2.2 §7",
    "rules": {"deviation": {"min_ops": 20, "rel": 0.25, "abs_floor": 0.005, "ops_miss_max": 0.10,
                            "ops_window_weeks": 4, "slip_bps_max": 4.0, "slip_window_fills": 20},
              "state_unconfirmed_cycles_max": 2, "futility_z": -2.326, "futility_from_day": 14},
    "strategies": {"E6": {"maxdd_bt": -0.2808, "worst_day_bt": -0.0533, "cut_drawdown": -0.4213,
                          "cut_daily_loss": -0.0533, "sr_p_daily": 0.06}},
}


class Tmp(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.clock = Clock()
        self.b = SimBroker({"AAA": 100.0, "BBB": 10.0, "CCC": 1.0})

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def write(self, name, obj):
        p = os.path.join(self.tmp, name)
        with open(p, "w") as f:
            if isinstance(obj, str):
                f.write(obj)
            else:
                json.dump(obj, f)
        return p

    def executor(self, **kw):
        return ex.Executor(cfg(os.path.join(self.tmp, "var"), **kw), self.b, now_fn=self.clock)


class LoadLimits(Tmp):
    def config(self, **kw):
        lim = self.write("pilot_limits.json", LIMITS)
        c = {"name": "e6", "pilot_limits": {"file": lim, "id": "E6"}, "max_drawdown_pct": None,
             "symbols": ["AAA"], "strategy": "live.executor:fixed_weights"}
        c.update(kw)
        return ex.load_config(self.write("e6.json", c))

    def test_cuts_come_from_file(self):
        c = self.config()
        self.assertAlmostEqual(c["max_drawdown_pct"], 0.4213)
        self.assertAlmostEqual(c["max_daily_loss_pct"], 0.0533)
        self.assertEqual(c["sr_p_daily"], 0.06)
        self.assertEqual(c["rules"]["deviation"]["slip_bps_max"], 4.0)

    def test_daily_loss_stricter_config_wins(self):
        self.assertAlmostEqual(self.config(max_daily_loss_pct=0.05)["max_daily_loss_pct"], 0.05)  # exploit_6: 5 %
        self.assertAlmostEqual(self.config(max_daily_loss_pct=0.08)["max_daily_loss_pct"], 0.0533)

    def test_strategy_not_loaded_is_not_eligible(self):
        lim = self.write("pilot_limits.json", dict(LIMITS, strategies={}))
        p = self.write("x7.json", {"name": "x7", "pilot_limits": {"file": lim, "id": "X7"}})
        with self.assertRaisesRegex(ex.ConfigError, "no es elegible"):
            ex.load_config(p)

    def test_bad_sign_refused(self):
        bad = json.loads(json.dumps(LIMITS))
        bad["strategies"]["E6"]["cut_drawdown"] = 0.42
        lim = self.write("pilot_limits.json", bad)
        with self.assertRaises(ex.ConfigError):
            ex.load_config(self.write("e6.json", {"name": "e6", "pilot_limits": {"file": lim, "id": "E6"}}))


class C1PeakToTrough(Tmp):
    def test_drawdown_is_from_peak(self):
        e = self.executor(max_drawdown_pct=0.10, max_daily_loss_pct=0.5)
        e.tick(rebalance=True, weights={"AAA": 1.0})
        self.b.px["AAA"] = 120.0  # +20 %: nuevo pico ~ 600
        self.clock.t += dt.timedelta(days=1)
        self.assertFalse(e.tick()["killed"])
        self.b.px["AAA"] = 107.0  # sigue arriba del capital (+7 %) pero -10,8 % desde el pico
        self.clock.t += dt.timedelta(days=1)
        r = e.tick()
        self.assertTrue(r["killed"])
        self.assertTrue(r["kill_reason"].startswith("C1"))
        self.assertGreater(r["pnl_from_start_pct"], 0)


class C3(Tmp):
    def test_c3a_slippage(self):
        self.b.slip = 0.0005  # 5 bps por lado > 4
        e = self.executor(max_order_usd=20.0)  # 500 USD en órdenes de 20 -> 25 órdenes
        r = e.tick(rebalance=True, weights={"AAA": 1.0})
        self.assertTrue(r["killed"])
        self.assertTrue(r["kill_reason"].startswith("C3a"))
        self.assertEqual(self.b.positions(), {})

    def test_c3a_needs_window(self):
        self.b.slip = 0.0005
        r = self.executor().tick(rebalance=True, weights={"AAA": 1.0})  # 2 órdenes: < 20, no se evalúa
        self.assertFalse(r["killed"])

    def test_c3a_ok_with_normal_slippage(self):
        r = self.executor(max_order_usd=20.0).tick(rebalance=True, weights={"AAA": 1.0})  # 2 bps
        self.assertFalse(r["killed"])

    def shadow(self, rows):
        return self.write("shadow.csv", "date,pnl_shadow,ops_shadow\n" + "".join(f"{d},{p},{o}\n" for d, p, o in rows))

    def run_days(self, e, n, weights):
        for _ in range(n):
            e.tick(rebalance=True, weights=weights(self.clock.t))
            self.clock.t += dt.timedelta(days=1)
        return e.tick()  # primer tick del día siguiente: cierra el último día

    def test_c3b_pnl_vs_shadow(self):
        days = [(dt.date(2026, 11, 30) + dt.timedelta(days=i)).isoformat() for i in range(10)]
        # la sombra ganó 1 % por día con 3 ops; el real queda plano: desvío de ~50 USD > banda
        e = self.executor(shadow_csv=self.shadow([(d, 0.01, 3) for d in days]), max_daily_loss_pct=0.5)
        flip = {"v": 1}

        def w(_):
            flip["v"] *= -1
            return {"AAA": 0.1 * flip["v"], "BBB": 0.1 * flip["v"], "CCC": 0.1 * flip["v"]}
        r = self.run_days(e, 8, w)
        self.assertTrue(r["killed"])
        self.assertTrue(r["kill_reason"].startswith("C3b"), r["kill_reason"])

    def test_c3c_ops_vs_shadow(self):
        days = [(dt.date(2026, 11, 30) + dt.timedelta(days=i)).isoformat() for i in range(10)]
        # la sombra hace 5 ops/día con PnL 0; el real 1 op/día (cambia solo AAA)
        e = self.executor(shadow_csv=self.shadow([(d, 0.0, 5) for d in days]), max_daily_loss_pct=0.5)
        e.cfg["rules"] = dict(pc.RULES_DEFAULT, deviation=dict(pc.RULES_DEFAULT["deviation"], abs_floor=0.5))
        flip = {"v": 1}

        def w(_):
            flip["v"] *= -1
            return {"AAA": 0.2 * flip["v"]}
        r = self.run_days(e, 5, w)
        self.assertTrue(r["killed"])
        self.assertTrue(r["kill_reason"].startswith("C3c"), r["kill_reason"])

    def test_c3d_unconfirmed_state(self):
        e = self.executor()
        e.tick(rebalance=True, weights={"AAA": 0.5})
        self.b.down = True
        self.assertFalse(e.tick()["killed"])  # 1 ciclo: alerta, sigue
        r = e.tick()  # 2 ciclos: corte (el cierre falla porque el exchange no responde, pero queda apagada)
        self.assertTrue(r["killed"])
        self.assertTrue(r["kill_reason"].startswith("C3d"))
        self.b.down = False
        self.assertTrue(e.tick(rebalance=True, weights={"AAA": 0.5})["killed"])
        ok, _ = e.kill()  # KILL a mano cuando vuelve el exchange
        self.assertTrue(ok)
        self.assertEqual(self.b.positions(), {})

    def test_c3d_mismatch_unresolved_next_rebalance(self):
        e = self.executor()
        e.tick(rebalance=True, weights={"AAA": 0.5})
        self.b.pos["BBB"] = 3.0  # alguien abrió BBB a mano: ni libro ni objetivo lo tienen
        self.clock.t += dt.timedelta(days=1)
        self.assertFalse(e.tick(rebalance=True, weights={"AAA": 0.5})["killed"])  # 1er rebalanceo con descuadre
        self.clock.t += dt.timedelta(days=1)
        r = e.tick(rebalance=True, weights={"AAA": 0.5})
        self.assertTrue(r["killed"])
        self.assertTrue(r["kill_reason"].startswith("C3d"))
        self.assertEqual(self.b.positions(), {})  # también cierra lo ajeno dentro de symbols


class C4(Tmp):
    def test_z_futility_formula(self):
        rets = [0.01, -0.01] * 10
        z = pc.z_futility(rets, 0.1)
        sd = (sum(r * r for r in rets) / 19) ** 0.5
        self.assertAlmostEqual(z, (0 - 0.1 * sd) / (sd / 20 ** 0.5))

    def test_only_from_day_14_weekly(self):
        bad = {f"d{i:02d}": {"ret": -0.01 + 0.001 * (i % 3), "ops": 1} for i in range(13)}
        self.assertIsNone(pc.c4_futility(bad, 0.1, pc.RULES_DEFAULT))  # 13 días: no se mira
        bad["d13"] = {"ret": -0.01, "ops": 1}
        self.assertTrue(pc.c4_futility(bad, 0.1, pc.RULES_DEFAULT).startswith("C4"))
        bad["d14"] = {"ret": -0.01, "ops": 1}
        self.assertIsNone(pc.c4_futility(bad, 0.1, pc.RULES_DEFAULT))  # día 15: no toca (cada 7)

    def test_no_cut_if_matches_backtest(self):
        good = {f"d{i:02d}": {"ret": 0.01 if i % 2 else -0.005, "ops": 1} for i in range(14)}
        self.assertIsNone(pc.c4_futility(good, 0.1, pc.RULES_DEFAULT))

    def test_executor_cuts_on_day_14(self):
        e = self.executor(sr_p_daily=0.2, max_daily_loss_pct=0.5, max_drawdown_pct=0.9)
        e.tick(rebalance=True, weights={"AAA": 1.0})
        r = None
        for i in range(14):  # pierde un poco casi todos los días
            self.b.px["AAA"] *= 0.995 if i % 4 else 1.001
            self.clock.t += dt.timedelta(days=1)
            r = e.tick()
            if r["killed"]:
                break
        self.assertTrue(r["killed"])
        self.assertTrue(r["kill_reason"].startswith("C4"), r["kill_reason"])
        self.assertEqual(len(e.load()["days"]), 14)


class Rearm(Tmp):
    def test_rearm_needs_ref_after_rule_cut(self):
        e = self.executor()
        e.tick(rebalance=True, weights={"AAA": 1.0})
        self.b.px["AAA"] = 89.0
        self.clock.t += dt.timedelta(days=1)
        self.assertTrue(e.tick()["killed"])
        with self.assertRaisesRegex(ex.ConfigError, "C1"):
            e.rearm()
        e.rearm(ref="#a-99")
        self.assertFalse(e.load()["killed"])
        self.assertIn("#a-99", open(e.path("live.log")).read())


class C5(Tmp):
    def test_pilot_cut_closes_all(self):
        b2 = SimBroker({"DDD": 50.0})
        e1 = self.executor(max_drawdown_pct=0.5, max_daily_loss_pct=0.5)
        c2 = cfg(os.path.join(self.tmp, "var2"), name="t2", symbols=["DDD"], max_drawdown_pct=0.5,
                 max_daily_loss_pct=0.5)
        e2 = ex.Executor(c2, b2, now_fn=self.clock)
        e1.tick(rebalance=True, weights={"AAA": 1.0})
        e2.tick(rebalance=True, weights={"DDD": 1.0})
        pilot = {"name": "p", "cut_pilot": -0.15, "configs": []}
        self.assertIsNone(lp.tick(pilot, [e1, e2])["cut"])
        self.b.px["AAA"] = 85.0   # -15 % en e1
        b2.px["DDD"] = 42.5       # -15 % en e2 -> piloto -15 %
        self.assertFalse(e1.tick()["killed"])  # cada una sola sigue dentro de sus topes
        res = lp.tick(pilot, [e1, e2])
        self.assertTrue(res["cut"].startswith("C5"))
        self.assertEqual(self.b.positions(), {})
        self.assertEqual(b2.positions(), {})
        for e in (e1, e2):
            self.assertTrue(e.tick(rebalance=True, weights={list(e.cfg["symbols"])[0]: 1.0})["killed"])
            with self.assertRaises(ex.ConfigError):
                e.rearm()

    def test_pilot_config_validated(self):
        p = self.write("pilot.json", {"name": "p", "cut_pilot": 0.4, "configs": ["a.json"]})
        with self.assertRaises(ex.ConfigError):
            lp.load_pilot(p)


if __name__ == "__main__":
    unittest.main()
