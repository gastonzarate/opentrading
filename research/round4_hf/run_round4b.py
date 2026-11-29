"""Ronda 4b — H1b y H3b con filtro BTC>SMA200 (PREREG_4b.md, N acumulado 113). @quant.

    python research/round4_hf/run_round4b.py

Usa la caché de datos de la ronda 4. Salida: out/results_4b.json, out/<H>_wf_daily.csv,
out/<H>_best_trades.csv, out/DONE_4b.
"""
import itertools
import json
import os

import numpy as np
import pandas as pd

import hf_lib as L
import run_round4 as R4

OUT = R4.OUT
N_TOTAL = 113
E6_MAIN = "/Users/gaston/Documents/Code/opentrading/research/validation/out/exploit6_daily_returns.csv"
E6 = L.EXPLOIT6_CSV if os.path.exists(L.EXPLOIT6_CSV) else E6_MAIN


def bull_by_day(btc_daily):
    sma = btc_daily["close"].rolling(200).mean()
    return (btc_daily["close"] > sma).shift(1).fillna(False).astype(bool)  # día d: cierre d-1 > SMA200(d-1)


def _filter(b, sig, bull):
    ok = bull.reindex(b.index.normalize()).fillna(False).to_numpy()
    return np.where(ok, sig, 0)


def h1b(D, k, h):
    for s, b, sig, hold in R4.h1(D, k, h, "long"):
        yield s, b, _filter(b, sig, D["bull"]), hold


def h3b(D, p, exit_h):
    for s, b, sig, hold in R4.h3(D, p, exit_h):
        yield s, b, _filter(b, sig, D["bull"]), hold


GRID = {
    "H1b": (h1b, list(itertools.product([2.8, 3.5, 4.2], [8, 12, 16, 24]))),
    "H3b": (h3b, list(itertools.product([80, 90, 95], [20, 24]))),
}
assert 95 + sum(len(v[1]) for v in GRID.values()) == N_TOTAL


def window(t, a, b):
    return t[(t["t_in"] >= a) & (t["t_in"] < b)]


def walk_forward(rows, end, train=730, test=182, first=pd.Timestamp("2022-01-01")):
    segs, parts, s0 = [], [], first
    while s0 < end:
        s1 = min(s0 + pd.Timedelta(days=test), end)
        a = s0 - pd.Timedelta(days=train)
        scores = [L.sharpe(L.daily_series(window(r["_t"], a, s0), start=a, end=s0 - pd.Timedelta("1D")))
                  for r in rows]
        j = int(np.argmax(scores))
        tt = window(rows[j]["_t"], s0, s1)
        parts.append(tt)
        segs.append({"start": str(s0.date()), "params": rows[j]["params"], "train_sharpe": round(scores[j], 3),
                     "trades": int(len(tt)), "pnl_port_pct": round(float(tt["net"].sum() * 100 / 6), 2)})
        s0 = s1
    t = pd.concat(parts, ignore_index=True)
    return t, segs


def main():
    os.makedirs(OUT, exist_ok=True)
    raw = L.load()
    D = {"k15": raw["k15"], "funding": raw["funding"], "oi": raw["oi"],
         "h1": {s: L.resample(raw["k15"][s], "1h") for s in L.PAIRS}}
    btc_daily = L.resample(raw["k15"]["BTCUSDT"], "1D")
    D["bull"] = bull_by_day(btc_daily)
    e6 = pd.read_csv(E6, index_col=0, parse_dates=True).iloc[:, 0]
    old = json.load(open(os.path.join(OUT, "results.json")))["hyp"]
    all_sr = [g["sharpe"] / np.sqrt(365) for h in old.values() for g in h["grid"]]

    end = pd.Timestamp.now("UTC").tz_localize(None).normalize()
    is_end = L.OOS_START - pd.Timedelta("1D")
    mid = L.START + (L.OOS_START - L.START) / 2
    bull_days_is = int(D["bull"][(D["bull"].index >= L.START) & (D["bull"].index < L.OOS_START)].sum())
    res_all = {"fetched_at": raw["fetched_at"], "n_total": N_TOTAL, "bull_days_is": bull_days_is,
               "bull_today": bool(D["bull"].iloc[-1]), "hyp": {}}
    for hid, (fn, grid) in GRID.items():
        rows = []
        for params in grid:
            t = R4.run_variant(D, fn, params)
            m = L.summarize(t[t["t_in"] < L.OOS_START], end=is_end)
            all_sr.append(m["sharpe"] / np.sqrt(365))
            rows.append({"params": list(params), "is": m, "_t": t})
            print(hid, params, m, flush=True)
        best = max(rows, key=lambda r: r["is"]["sharpe"])
        t = best["_t"]
        t_is, t_oos = t[t["t_in"] < L.OOS_START], t[t["t_in"] >= L.OOS_START]
        top2 = t_is["net"].nlargest(2).index
        d_full = L.daily_series(t)
        years = {str(y): round(float(g["net"].sum() * 100 / 6), 2) for y, g in t_is.groupby(t_is["t_in"].dt.year)}
        wf_t, segs = walk_forward(rows, end)
        wf_cut = wf_t[wf_t["t_in"] < L.OOS_START]
        wf_start = pd.Timestamp("2022-01-01")
        res = {
            "grid": [{"params": r["params"], **r["is"]} for r in rows],
            "best_params": best["params"],
            "is": best["is"],
            "ops_week_bull_days": round(len(t_is) / (bull_days_is / 7), 2),
            "h1": L.summarize(t_is[t_is["t_in"] < mid], end=mid),
            "h2": L.summarize(t_is[t_is["t_in"] >= mid], start=mid.normalize(), end=is_end),
            "is_cost_x2_pnl_pct": round(float(L.daily_series(t_is, cost_mult=2, end=is_end).sum() * 100), 2),
            "is_pnl_ex_top2_pct": round(float(t_is.drop(top2)["net"].sum() * 100 / 6), 2),
            "grid_sign_positive": int(sum(r["is"]["pnl_port_pct"] > 0 for r in rows)),
            "grid_worst_sharpe": min(r["is"]["sharpe"] for r in rows),
            "years_is_pnl_pct": years,
            "oos_contaminated": L.summarize(t_oos, start=L.OOS_START),
            "wf_full": L.summarize(wf_t, start=wf_start),
            "wf_cut_2026_05_31": L.summarize(wf_cut, start=wf_start, end=is_end),
            "wf_segments": segs,
            "corr_exploit6": round(float(d_full.corr(e6.reindex(d_full.index).fillna(0))), 3),
            "_d_is": L.daily_series(t_is, end=is_end),
        }
        res_all["hyp"][hid] = res
        L.daily_series(wf_t, start=wf_start).to_csv(os.path.join(OUT, f"{hid}_wf_daily.csv"), header=["ret"])
        d_full.to_csv(os.path.join(OUT, f"{hid}_best_daily.csv"), header=["ret"])
        t.drop(columns="legs").to_csv(os.path.join(OUT, f"{hid}_best_trades.csv"), index=False)
    sr_std = float(np.std(all_sr))
    assert len(all_sr) == N_TOTAL
    for res in res_all["hyp"].values():
        res["dsr"] = round(L.deflated_sharpe(res.pop("_d_is"), sr_std, N_TOTAL), 3)
    with open(os.path.join(OUT, "results_4b.json"), "w") as f:
        json.dump(res_all, f, indent=1, default=str)
    open(os.path.join(OUT, "DONE_4b"), "w").write(pd.Timestamp.now("UTC").isoformat())
    print("done")


if __name__ == "__main__":
    main()
