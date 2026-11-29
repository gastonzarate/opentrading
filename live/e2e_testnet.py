"""Prueba de punta a punta del modo live en la testnet de Binance Futures (demo-fapi, dinero ficticio).

  set -a; . <archivo .env con BINANCE_DEMO_API_KEY/SECRET>; set +a
  python3 -m live.e2e_testnet

Pasos: abrir -> rebalancear (reducir, invertir, abrir) -> conciliar -> corte por drawdown simulado -> rearm y reabrir
-> KILL manual. Usa símbolos que no opera exploit_6 (LTC, ADA, LINK) para no mezclarse con su paper en la misma
cuenta. Escribe el resultado en live/var/e2e-testnet/e2e_result.json.
"""
import json
import os
import shutil

from live import executor as ex
from live.brokers import TESTNET

SYMS = ["LTCUSDT", "ADAUSDT", "LINKUSDT"]


def main():
    var = os.path.join(os.path.dirname(os.path.abspath(__file__)), "var", "e2e-testnet")
    shutil.rmtree(var, ignore_errors=True)
    cfg = dict(ex.DEFAULTS, name="e2e-testnet", var_dir=var, base_url=TESTNET, capital_usd=500.0, max_leverage=2.0,
               max_order_usd=150.0, max_drawdown_pct=0.10, max_daily_loss_pct=0.08, symbols=SYMS)
    ex.validate(cfg)
    b = ex.make_broker(cfg)
    assert b.position_mode_one_way(), "la cuenta testnet tiene que estar en one-way"
    pre = {s: q for s, q in b.positions().items() if s in SYMS}
    assert not pre, f"la cuenta ya tiene posiciones en {pre}: abortar"
    e = ex.Executor(cfg, b)
    out = {}

    r = e.tick(rebalance=True, weights={"LTCUSDT": 0.4, "ADAUSDT": -0.4})
    out["1_abrir"] = {"orders": len(r["orders"]), "reconcile": r["reconcile"], "positions": r["positions"],
                      "fees": r["fees"], "cost_per_side_real_pct": r["cost_per_side_real_pct"]}
    assert r["reconcile"]["ok"] and len(r["positions"]) == 2

    r = e.tick(rebalance=True, weights={"LTCUSDT": 0.2, "ADAUSDT": 0.3, "LINKUSDT": -0.3})
    out["2_rebalancear"] = {"orders": len(r["orders"]), "reconcile": r["reconcile"], "positions": r["positions"],
                            "reduce_only_orders": sum(o["reduce_only"] for o in r["orders"])}
    assert r["reconcile"]["ok"] and r["positions"]["ADAUSDT"] > 0 and r["positions"]["LINKUSDT"] < 0

    # drawdown simulado: se carga una pérdida ficticia de 60 USD en el libro (12 % del capital > 10 %)
    st = e.load()
    st["cash"] -= 60.0
    e.save(st)
    r = e.tick()
    left = {s: q for s, q in b.positions().items() if s in SYMS}
    out["3_corte_drawdown"] = {"killed": r["killed"], "reason": r.get("kill_reason"), "orders": len(r["orders"]),
                               "exchange_after": left}
    assert r["killed"] and not left
    r = e.tick(rebalance=True, weights={"LTCUSDT": 0.4})
    assert r["killed"] and not r["orders"], "apagada no debe operar"

    st = e.load()
    st["cash"] += 60.0
    e.save(st)
    e.rearm(ref="e2e-testnet")  # tras C1 el rearm exige referencia (CRITERIO §7.2)
    r = e.tick(rebalance=True, weights={"LTCUSDT": 0.3, "LINKUSDT": -0.3})
    assert r["reconcile"]["ok"] and len(r["positions"]) == 2
    ok, r = e.kill()
    left = {s: q for s, q in b.positions().items() if s in SYMS}
    out["4_kill"] = {"ok": ok, "orders": len(r["orders"]), "exchange_after": left}
    assert ok and not left
    st = e.load()
    out["totales"] = {k: st[k] for k in ("fees_total", "funding_total", "slippage_total")}
    out["pnl_net_total"] = round(e.equity(st, {}) - st["capital"] + 0.0, 4) if not st["pos"] else None
    with open(os.path.join(var, "e2e_result.json"), "w") as f:
        json.dump(out, f, indent=1)
    print(json.dumps(out, indent=1))
    print("E2E OK")


if __name__ == "__main__":
    main()
