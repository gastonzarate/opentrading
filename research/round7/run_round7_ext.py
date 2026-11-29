"""Ronda 7 (T-20) · R7e (premium index), R7f (open interest) y R7g (funding Binance − Bybit). Reglas en PREREG_7.md, addendum ea3cdb4.

Uso: ~/.cache/opentrading_round4/venv/bin/python research/round7/run_round7_ext.py R7e [R7g]
Requiere fetch_premium.py / fetch_bybit_funding.py. Salida: research/round7/out/results_ext.json, daily_R7e.csv, daily_R7g.csv
"""
import json
import os
import pickle
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import run_round7 as r7  # noqa: E402

rr = r7.rr
CACHE = os.path.expanduser("~/.cache/opentrading_round7")


def panel(sub, M, daily_sum):
    cols = {}
    for s in M["C"].columns:
        p = os.path.join(CACHE, sub, f"{s}.pkl")
        if not os.path.exists(p):
            continue
        x = pickle.load(open(p, "rb"))
        if x is None or len(x) == 0:
            continue
        if daily_sum:
            x = x.copy()
            x.index = x.index - pd.Timedelta("1ns")
            x = x.resample("1D").sum()
        cols[s] = x
    return pd.DataFrame(cols).reindex(M["C"].index).reindex(columns=M["C"].columns)


def signal(M, hid, L, P):
    if hid == "R7e":
        return P.rolling(L, min_periods=L).mean()
    if hid == "R7f":
        return np.log(P / P.shift(L))
    if hid == "R7g":
        return M["F"].rolling(L, min_periods=L).mean() - P.rolling(L, min_periods=L).mean()
    raise ValueError(hid)


def main(ids):
    M = r7.load()
    ex6 = pd.read_csv(rr.EX6, parse_dates=["t"]).set_index("t")["ret"]
    btc = M["C"]["BTCUSDT"]
    bear = btc < btc.rolling(200, min_periods=200).mean()
    path = os.path.join(r7.OUT, "results_ext.json")
    res = json.load(open(path)) if os.path.exists(path) else {"n_acum": r7.N_ACUM, "ideas": {}}
    for hid in ids:
        P = panel({"R7e": "premium", "R7f": "oi", "R7g": "bybit"}[hid], M, daily_sum=(hid == "R7g"))
        if hid in ("R7e", "R7f"):
            P = P.where(M["C"].notna())
        cover = (M["U"] & P.notna()).sum(axis=1)[M["U"].index >= rr.START]
        W = {}
        for L in r7.GRID:
            S = signal(M, hid, L, P)
            ok = M["U"] & S.notna() & M["C"].notna() & M["R"].notna()
            W[L] = r7.rank_w(M, S, ok, r7.K, r7.K)
        bts = {L: rr.backtest(M, W[L]) for L in r7.GRID}
        bts2 = {L: rr.backtest(M, W[L], 2.0) for L in r7.GRID}
        wfs, segs = rr.wf([bts[L] for L in r7.GRID], r7.END)
        wf2, _ = rr.wf([bts2[L] for L in r7.GRID], r7.END)
        isr = {L: rr.summ(bts[L], rr.START, rr.IS_END) for L in r7.GRID}
        Lc = max(r7.GRID, key=lambda L: isr[L]["sharpe"])
        bt = bts[Lc]
        is_d = bt[(bt.index >= rr.START) & (bt.index <= rr.IS_END)]["pnl"]
        both = pd.concat([bt["pnl"], ex6], axis=1, join="inner").dropna()
        both = both[(both.iloc[:, 0] != 0) | (both.iloc[:, 1] != 0)]
        last90 = bt[bt.index > r7.END - pd.Timedelta(days=90)]
        bear_is = bt[(bt.index <= rr.IS_END) & bear.reindex(bt.index).fillna(False)]
        out = {
            "chosen_L": Lc, "is_by_L": isr, "is": isr[Lc], "wf": rr.summ(wfs, rr.WF_FIRST, r7.END), "wf_segments": segs,
            "wf_cost_x2": rr.summ(wf2, rr.WF_FIRST, r7.END), "oos": rr.summ(bt, rr.OOS_START, r7.END),
            "ops_week_last90": round(last90["op"].sum() / (len(last90) / 7), 2),
            "sharpe_is_bear": round(rr.sharpe(bear_is["pnl"]), 3),
            "dsr_v2_n444": round(rr.dsr(is_d, r7.SR_STD, r7.N_ACUM), 3),
            "corr_exploit6": round(float(both.corr().iloc[0, 1]), 3) if len(both) > 30 else None,
            "coverage_min_2022": int(cover[cover.index >= rr.WF_FIRST].min()), "coverage_mean": round(float(cover.mean()), 1),
            "symbols_with_data": int(P.notna().any().sum()),
            "years": {str(y): round(g["pnl"].sum() * 100, 2) for y, g in bt.groupby(bt.index.year)},
        }
        bt.to_csv(os.path.join(r7.OUT, f"daily_{hid}.csv"))
        res["ideas"][hid] = out
        print("==", hid, json.dumps({k: out[k] for k in ("chosen_L", "is", "wf", "wf_cost_x2", "oos", "ops_week_last90",
                                                       "sharpe_is_bear", "dsr_v2_n444", "corr_exploit6",
                                                       "coverage_min_2022", "symbols_with_data")}), flush=True)
    json.dump(res, open(path, "w"), indent=1, default=str)


if __name__ == "__main__":
    main(sys.argv[1:] or ["R7e", "R7g"])
