"""Filas extra de CRITERIO §2 para la variante elegida de cada U (mitades, sin los 2 mejores trades, por año).

Uso (después de run_unlocks.py): ~/.cache/opentrading_round4/venv/bin/python research/inv2_unlocks/extras_unlocks.py
Salida: research/inv2_unlocks/out/extras.json
"""
import json
import os

import pandas as pd

import run_unlocks as u


def main():
    res = json.load(open(os.path.join(u.OUT, "results.json")))
    M = u.load_market()
    ev, supply = u.load_unlocks(M[0].columns)
    out = {}
    for hid, h in res["hyp"].items():
        p = tuple(h["chosen"])
        if hid == "U3":
            bt = u.sim_u3(supply, M, *p)
            per = None
        else:
            bt, per = u.sim_events(u.trades_u(ev, hid, *p), M)
        x = bt[bt.index <= u.IS_END]
        first = x.index[x["op"].gt(0)].min()
        x = x[x.index >= first]
        mid = x.index[len(x) // 2]
        o = {"h1_pnl_pct": round(x[x.index < mid]["pnl"].sum() * 100, 2),
             "h2_pnl_pct": round(x[x.index >= mid]["pnl"].sum() * 100, 2),
             "by_year_pnl_pct": {str(k): round(v * 100, 2) for k, v in x["pnl"].groupby(x.index.year).sum().items()},
             "ops_week_last_180d_is": round(x[x.index > u.IS_END - pd.Timedelta(days=180)]["op"].sum() / (180 / 7), 2)}
        if per is not None:
            is_tr = sorted(v for a, v in per if a <= u.IS_END)
            o["trades_is"] = len(is_tr)
            o["mean_trade_pct"] = round(sum(is_tr) / max(1, len(is_tr)) * 100, 3)
            o["sum_without_top2_pct_unweighted"] = round(sum(is_tr[:-2]) * 100, 2)
        out[hid] = o
        print(hid, o, flush=True)
    json.dump(out, open(os.path.join(u.OUT, "extras.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
