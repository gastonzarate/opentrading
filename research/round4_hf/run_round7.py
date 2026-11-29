"""Ronda 7 HF (T-19): H6, H7, H8, H9, H11 (grillas completas) y R6d con costo maker medido (PREREG_7.md, N=472).

    python research/round4_hf/run_round7.py

Salida: out/results_7.json y out/DONE_7 (también si falla).
"""
import importlib.util
import json
import math
import os
import traceback

import numpy as np
import pandas as pd

import hf_lib as L
import neff as NE
import run_round4 as R4
import run_round4b as R4B
import run_round5hf as R5
import run_round6 as R6

OUT = R4.OUT
N_TOTAL = 472
COSTS = {"maker": 0.00075, "taker_meas": 0.00106, "x2": 0.0015}
HYPS = ("H6", "H7", "H8", "H9", "H11")

_spec = importlib.util.spec_from_file_location(
    "vdsr", os.path.join(L.ROOT, "research", "validation", "dsr.py"))
VD = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(VD)


def daily(t):
    return L.daily_series(t, start=L.START, end=R5.IS_END)


def stats(t, d):
    h1, h2 = d[d.index < R5.MID], d[d.index >= R5.MID]
    weeks = (d.index[-1] - d.index[0]).days / 7
    return {"trades": int(len(t)), "ops_week": round(len(t) / weeks, 2),
            "gross_pct": round(float(t["gross"].mean() * 100), 4) if len(t) else None,
            "net_pct": round(float(t["net"].mean() * 100), 4) if len(t) else None,
            "pnl_pct": round(float(d.sum() * 100), 2), "sharpe": round(L.sharpe(d), 3),
            "maxdd_pct": round(L.max_dd(d) * 100, 2),
            "h1_pnl": round(float(h1.sum() * 100), 2), "h2_pnl": round(float(h2.sum() * 100), 2)}


def run_cost(D, cost, e6):
    L.COST = cost
    res = {}
    grids = {h: R4.GRID[h] for h in HYPS}
    for h, (fn, grid) in grids.items():
        rows = []
        for p in grid:
            t = R4.run_variant(D, fn, p)
            t = t[t["t_in"] < L.OOS_START].reset_index(drop=True)
            rows.append({"params": list(p), "_t": t})
        res[h] = rows
    t6 = R6.run(R6.r6d(D, None), D)
    res["R6d"] = [{"params": ["z2.5", 12], "_t": t6[t6["t_in"] < L.OOS_START].reset_index(drop=True)}]
    out = {}
    for h, rows in res.items():
        ds_ = [daily(r["_t"]) for r in rows]
        sh = [L.sharpe(d) for d in ds_]
        j = int(np.argmax(sh))
        best, d = rows[j], ds_[j]
        r = {"best_params": best["params"], "grid_n": len(rows),
             "grid_sharpes": [round(s, 3) for s in sh], "is": stats(best["_t"], d)}
        if len(rows) > 1:
            wt, segs = R4B.walk_forward(rows, R5.IS_END + pd.Timedelta("1D"))
        else:
            wt, segs = best["_t"][best["_t"]["t_in"] >= R5.WF_START], []
        wd = L.daily_series(wt, start=R5.WF_START, end=R5.IS_END)
        r["wf"] = {"sharpe": round(L.sharpe(wd), 3), "pnl_pct": round(float(wd.sum() * 100), 2),
                   "trades": int(len(wt)), "segs": [s["params"] for s in segs]}
        r["dsr_n472"] = VD.dsr(d, N_TOTAL)
        r["dsr_neff43"] = round(NE.dsr_v11(d, 43), 3)
        if e6 is not None:
            o = e6.reindex(d.index).fillna(0)
            m = d.index >= o[o != 0].index.min()
            r["corr_exploit6"] = round(float(d[m].corr(o[m])), 3)
        out[h] = r
        print(cost, h, r["is"], r["wf"]["sharpe"], r["dsr_n472"]["dsr"], flush=True)
    return out


def main():
    raw = L.load()
    D = {"k15": raw["k15"], "funding": raw["funding"], "oi": raw["oi"],
         "h1": {s: L.resample(raw["k15"][s], "1h") for s in L.PAIRS},
         "h4": {s: L.resample(raw["k15"][s], "4h") for s in L.PAIRS}}
    e6 = pd.read_csv(L.EXPLOIT6_CSV, index_col=0, parse_dates=True).iloc[:, 0] if os.path.exists(L.EXPLOIT6_CSV) else None
    res = {"n_total": N_TOTAL, "costs_rt": COSTS, "by_cost": {}}
    for k, c in COSTS.items():
        res["by_cost"][k] = run_cost(D, c, e6)
    m, x2 = res["by_cost"]["maker"], res["by_cost"]["x2"]
    res["verdict"] = {}
    for h, r in m.items():
        ok = {"trades>=100": r["is"]["trades"] >= 100, "pnl>0": r["is"]["pnl_pct"] > 0,
              "halves>0": r["is"]["h1_pnl"] > 0 and r["is"]["h2_pnl"] > 0,
              "wf>=0.5": r["wf"]["sharpe"] >= 0.5 and r["wf"]["pnl_pct"] > 0,
              "x2>=0": x2[h]["is"]["pnl_pct"] >= 0,
              "net>=3x": (r["is"]["net_pct"] or 0) >= 3 * COSTS["maker"] * 100,
              "dsr>=0.90": r["dsr_n472"]["dsr"] >= 0.90}
        res["verdict"][h] = {"checks": ok, "candidate": all(ok.values())}
    json.dump(res, open(os.path.join(OUT, "results_7.json"), "w"), indent=1, default=str)
    print(json.dumps(res["verdict"], indent=1))


if __name__ == "__main__":
    try:
        main()
        open(os.path.join(OUT, "DONE_7"), "w").write("ok " + pd.Timestamp.now("UTC").isoformat())
    except Exception:  # noqa: BLE001
        open(os.path.join(OUT, "DONE_7"), "w").write("FAIL\n" + traceback.format_exc())
        raise
