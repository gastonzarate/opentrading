"""Ronda 7 (T-20) · R7a-R7d sobre el universo con deslistados top-15. Ver PREREG_7.md (commit cd9da2e, antes de correr).

Uso: ~/.cache/opentrading_round4/venv/bin/python research/round7/run_round7.py
Salida: research/round7/out/results.json, daily_*.csv
"""
import json
import math
import os
import pickle
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "round5_xs"))
import run_round5 as rr  # noqa: E402

OUT = os.path.join(HERE, "out")
ALL = os.path.expanduser("~/.cache/opentrading_round5/allperps_daily.pkl")
END = pd.Timestamp("2026-10-31")
N_ACUM = 496  # N oficial de la empresa (CRITERIO §2.2 v2.4, T-26, commit 0a29931)
SR_STD = 0.71  # regla v1 (desvío entre variantes de ronda 5); ya no se usa para el DSR: ver dsr_v2


def dsr_v2(d, n=N_ACUM):
    """DSR según CRITERIO v2 §2.1.3 (= research/validation/dsr.py): σ nula = 1/sqrt(T-1) por día,
    T = calendario IS completo con ceros, skew/curtosis con ddof=0."""
    x = pd.Series(d, dtype=float)
    T = len(x)
    if T < 30 or x.std() == 0:
        return 0.0
    sr = x.mean() / x.std()
    g3 = float(((x - x.mean()) ** 3).mean() / x.std(ddof=0) ** 3)
    g4 = float(((x - x.mean()) ** 4).mean() / x.std(ddof=0) ** 4)
    emc, nd = 0.5772156649015329, rr.NormalDist()
    sr0 = (1 / math.sqrt(T - 1)) * ((1 - emc) * nd.inv_cdf(1 - 1 / n) + emc * nd.inv_cdf(1 - 1 / (n * math.e)))
    den = math.sqrt(max(1e-12, 1 - g3 * sr + (g4 - 1) / 4 * sr ** 2))
    return float(nd.cdf((sr - sr0) * math.sqrt(T - 1) / den))
TOP, HIST, K, LEG = 15, 365, 3, 0.10
GRID = [7, 14]


def load():
    D = pickle.load(open(ALL, "rb"))
    days = pd.date_range(rr.START, END, freq="D")
    C = D["close"].reindex(days)
    Q = D["qvol"].reindex(days).fillna(0.0)
    fund = {}
    for s, f in D["funding"].items():
        f = f.copy()
        f.index = f.index - pd.Timedelta("1ns")
        fund[s] = f.resample("1D").sum()
    F = pd.DataFrame(fund).reindex(days).reindex(columns=C.columns).fillna(0.0)
    first = D["first"]
    months = pd.date_range(rr.START, END + pd.offsets.MonthBegin(1), freq="MS")
    mem = pd.DataFrame(False, index=months, columns=C.columns)
    for m in months:
        win = Q[(Q.index >= m - pd.Timedelta(days=90)) & (Q.index < m)].sum()
        elig = [s for s in C.columns if first[s] is not None and first[s] <= m - pd.Timedelta(days=HIST)]
        mem.loc[m, win[elig].nlargest(TOP).index] = True
    U = mem.reindex(days, method="ffill").fillna(False).astype(bool)
    R = C.pct_change(fill_method=None)
    return {"C": C, "R": R, "F": F, "U": U, "mem": mem, "fetched_at": D.get("fetched_at")}


def rank_w(M, S, ok, long_k, short_k, gate=None, extra=None):
    W = np.zeros(S.shape)
    sv, okv = S.to_numpy(), ok.to_numpy()
    for i in range(len(S)):
        if gate is not None and not gate[i]:
            continue
        idx = np.where(okv[i])[0]
        if len(idx) < 2 * K:
            continue
        order = idx[np.argsort(sv[i, idx], kind="stable")]
        if long_k:
            W[i, order[:long_k]] = LEG
        if short_k:
            W[i, order[-short_k:]] = -LEG
        if extra is not None:
            extra(i, W, order, sv)
    return pd.DataFrame(W, index=S.index, columns=S.columns)


def build(M, hid, L):
    F = M["F"].rolling(L, min_periods=L).mean()  # funding diario medio (fracción por día)
    ok = M["U"] & F.notna() & M["C"].notna() & M["R"].notna()
    if hid in ("R7a", "R7d"):
        gate = None
        if hid == "R7d":
            btc = M["C"]["BTCUSDT"]
            gate = (btc < btc.rolling(200, min_periods=200).mean()).to_numpy()
        return rank_w(M, F, ok, K, K, gate=gate)
    if hid == "R7b":
        Fv, okv = F.to_numpy(), ok.to_numpy()
        gate = np.zeros(len(F), bool)
        for i in range(len(F)):
            x = np.sort(Fv[i, okv[i]])
            if len(x) >= 2 * K:
                gate[i] = (x[-K:].mean() - x[:K].mean()) * 365 >= 0.10
        return rank_w(M, F, ok, K, K, gate=gate)
    if hid == "R7c":
        j = M["C"].columns.get_loc("BTCUSDT")
        ok2 = ok.copy()
        ok2["BTCUSDT"] = False
        ok2 = ok2 & (F * 365 >= 0.05)
        W = np.zeros(F.shape)
        Fv, okv = F.to_numpy(), ok2.to_numpy()
        for i in range(len(F)):
            idx = np.where(okv[i])[0]
            if len(idx) == 0:
                continue
            top = idx[np.argsort(Fv[i, idx], kind="stable")][-K:]
            W[i, top] = -LEG
            W[i, j] = LEG * len(top)
        return pd.DataFrame(W, index=F.index, columns=F.columns)
    raise ValueError(hid)


def run():
    os.makedirs(OUT, exist_ok=True)
    M = load()
    ex6 = pd.read_csv(rr.EX6, parse_dates=["t"]).set_index("t")["ret"]
    btc = M["C"]["BTCUSDT"]
    bear = btc < btc.rolling(200, min_periods=200).mean()
    res = {"end": str(END.date()), "fetched_at": M["fetched_at"], "n_acum": N_ACUM, "dsr_rule": "CRITERIO v2 §2.1.3", "ideas": {}}
    mem = M["mem"][M["mem"].index <= END]
    res["universe_symbols"] = int(mem.any().sum())
    res["universe_last"] = sorted(mem.columns[mem.iloc[-1]].tolist())
    for hid in ("R7a", "R7b", "R7c", "R7d"):
        bts = {L: rr.backtest(M, build(M, hid, L)) for L in GRID}
        bts2 = {L: rr.backtest(M, build(M, hid, L), 2.0) for L in GRID}
        wfs, segs = rr.wf([bts[L] for L in GRID], END)
        wf2, _ = rr.wf([bts2[L] for L in GRID], END)
        isr = {L: rr.summ(bts[L], rr.START, rr.IS_END) for L in GRID}
        Lc = max(GRID, key=lambda L: isr[L]["sharpe"])
        bt = bts[Lc]
        is_d = bt[(bt.index >= rr.START) & (bt.index <= rr.IS_END)]["pnl"]
        both = pd.concat([bt["pnl"], ex6], axis=1, join="inner").dropna()
        both = both[(both.iloc[:, 0] != 0) | (both.iloc[:, 1] != 0)]
        last90 = bt[bt.index > END - pd.Timedelta(days=90)]
        bear_is = bt[(bt.index <= rr.IS_END) & bear.reindex(bt.index).fillna(False)]
        out = {
            "chosen_L": Lc, "is_by_L": isr, "is": isr[Lc], "wf": rr.summ(wfs, rr.WF_FIRST, END), "wf_segments": segs,
            "wf_cost_x2": rr.summ(wf2, rr.WF_FIRST, END), "oos": rr.summ(bt, rr.OOS_START, END),
            "ops_week_last90": round(last90["op"].sum() / (len(last90) / 7), 2),
            "sharpe_is_bear": round(rr.sharpe(bear_is["pnl"]), 3), "pnl_is_bear_pct": round(bear_is["pnl"].sum() * 100, 2),
            "dsr_v2_n496": round(dsr_v2(is_d), 3),
            "corr_exploit6": round(float(both.corr().iloc[0, 1]), 3) if len(both) > 30 else None,
            "years": {str(y): round(g["pnl"].sum() * 100, 2) for y, g in bt.groupby(bt.index.year)},
        }
        bt.to_csv(os.path.join(OUT, f"daily_{hid}.csv"))
        res["ideas"][hid] = out
        print("==", hid, json.dumps({k: out[k] for k in ("chosen_L", "is", "wf", "wf_cost_x2", "oos", "ops_week_last90",
                                                       "sharpe_is_bear", "dsr_v2_n496", "corr_exploit6")}), flush=True)
    json.dump(res, open(os.path.join(OUT, "results.json"), "w"), indent=1, default=str)


if __name__ == "__main__":
    run()
