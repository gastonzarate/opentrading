"""Ronda 7F · reversión de shocks residuales vs beta de BTC: R1-R3 de PREREG_7F_residual.md (12 variantes). @quant.

    ~/.cache/opentrading_round4/venv/bin/python research/round4_hf/r7f_run.py

Elige variante por Sharpe IS (hasta 2026-05-31), escribe out/r7f_IS_frozen.json y recién entonces calcula el OOS.
Placebo (no suma a N): 50 réplicas con las señales movidas a barras IS al azar. Salida: out/results_7F.json,
out/daily_7F_<id>_IS.csv, out/DONE_7F. N_TOTAL por entorno; por defecto 667.
"""
import json
import os
import traceback

import numpy as np
import pandas as pd

import hf_lib as L
import r5a_run as A
import run_round4b as R4B
from run_round8 import entry_w, scale

OUT = A.OUT
N_TOTAL, N_ROUND = int(os.environ.get("N_TOTAL", 667)), 12
N_PLACEBO = int(os.environ.get("N_PLACEBO", 50))
IS_END = A.IS_END
START = pd.Timestamp("2021-01-01")
ALTS = ("ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT", "DOGEUSDT")
W = 720
SEED = 20261130


def load():
    raw = L.load()
    D = {"funding": raw["funding"], "h1": {s: L.resample(raw["k15"][s], "1h") for s in L.PAIRS}, "p": {}}
    B = D["h1"]["BTCUSDT"]
    for a in ALTS:
        X = D["h1"][a]
        idx = X.index.intersection(B.index)
        X, Bb = X.loc[idx], B.loc[idx]
        ra, rb = np.log(X["close"]).diff(), np.log(Bb["close"]).diff()
        beta = (ra.rolling(W).cov(rb) / rb.rolling(W).var()).shift(1).clip(0, 3)
        e = ra - beta * rb
        se = e.rolling(W).std().shift(1)
        sb = rb.rolling(W).std().shift(1)
        vr = X["volume"] / X["volume"].rolling(W).median().shift(1)
        D["p"][a] = {"A": X, "B": Bb, "beta": beta, "z": (e / se), "zb": (rb / sb).abs(), "vr": vr}
    return D


def signal(P, h, p, sc=1.0):
    z = P["z"].to_numpy()
    if h == "R3":
        m, H = p
        k = 3.0 * sc
        extra = P["vr"].to_numpy() >= m
    else:
        k, H = p
        k = k * sc
        extra = (P["zb"].to_numpy() < 1) if h == "R2" else np.ones(len(z), bool)
    sig = np.where(z >= k, -1, np.where(z <= -k, 1, 0))
    sig[~np.isfinite(z) | ~extra | ~np.isfinite(P["beta"].to_numpy())] = 0
    sig[P["A"].index < START] = 0
    return sig, int(H)


def sim(D, a, sig, H):
    P = D["p"][a]
    ta = L.trades_from_signals(P["A"], sig, H, D["funding"][a])
    tb = L.trades_from_signals(P["B"], -sig, H, D["funding"]["BTCUSDT"])
    tb = scale(tb, entry_w(P["B"], P["beta"].fillna(0).to_numpy()))
    ta["leg"], tb["leg"] = "A", "B"
    ta["pair"] = tb["pair"] = a
    return pd.concat([ta, tb], ignore_index=True)


def run(D, h, p, sc=1.0):
    return pd.concat([sim(D, a, *signal(D["p"][a], h, p, sc)) for a in ALTS], ignore_index=True)


def per_op(t):
    if t.empty:
        return pd.Series(dtype=float)
    return t.groupby(["pair", "t_in"])["net"].sum()


def stats(t, start, end):
    d = L.daily_series(t, n_pairs=len(ALTS), start=start, end=end)
    ops = t[t["leg"] == "A"] if len(t) else t
    weeks = (d.index[-1] - d.index[0]).days / 7
    po = per_op(t)
    bmean = float(t[t["leg"] == "B"].get("w", pd.Series([0])).mean()) if len(t) else 0.0
    return d, {"trades": int(len(ops)), "ops_week": round(len(ops) / weeks, 2),
               "gross_A_pct": round(float(ops["gross"].mean() * 100), 4) if len(ops) else None,
               "net_op_pct": round(float(po.mean() * 100), 4) if len(po) else None,
               "cost_op_pct": round(L.COST * (1 + bmean) * 100, 4), "beta_mean": round(bmean, 3),
               "win": round(float((po > 0).mean()), 3) if len(po) else None,
               "pnl_pct": round(float(d.sum() * 100), 2), "sharpe": round(L.sharpe(d), 3),
               "maxdd_pct": round(L.max_dd(d) * 100, 2)}


def placebo(D, h, p, real):
    rng = np.random.default_rng(SEED)
    vals = []
    for _ in range(N_PLACEBO):
        parts = []
        for a in ALTS:
            P = D["p"][a]
            sig, H = signal(P, h, p)
            idx = P["A"].index
            isb = np.flatnonzero((idx >= START) & (idx < L.OOS_START) & np.isfinite(P["z"].to_numpy()))
            pos = np.flatnonzero(sig[: isb[-1] + 1])
            new = np.zeros(len(sig), int)
            new[rng.choice(isb, size=len(pos), replace=False)] = sig[pos]
            parts.append(sim(D, a, new, H))
        t = pd.concat(parts, ignore_index=True)
        t = t[t["t_in"] < L.OOS_START]
        vals.append(float(per_op(t).mean()))
    return {"n": N_PLACEBO, "mean_net_op_pct": round(float(np.mean(vals) * 100), 4),
            "p": round((sum(v >= real for v in vals) + 1) / (N_PLACEBO + 1), 4)}


HYP = {"R1": [(3, 4), (3, 12), (4, 4), (4, 12)], "R2": [(3, 4), (3, 12), (4, 4), (4, 12)],
       "R3": [(2, 4), (2, 12), (4, 4), (4, 12)]}


def main():
    D = load()
    e6 = pd.read_csv(R4B.E6, index_col=0, parse_dates=True).iloc[:, 0]
    btc_d = L.resample(L.load()["k15"]["BTCUSDT"], "1D")["close"]
    bull = (btc_d > btc_d.rolling(200).mean()).shift(1).fillna(False)
    end = D["h1"]["BTCUSDT"].index[-1].normalize() - pd.Timedelta("1D")
    res, frozen, fulls = {"n_total": N_TOTAL, "n_round": N_ROUND, "cost_rt_leg": L.COST, "data_end": str(end.date()), "hyp": {}}, {}, {}
    for h, grid in HYP.items():
        rows = []
        for p in grid:
            full = run(D, h, p)
            rows.append({"params": list(p), "_full": full, "_t": full[full["t_in"] < L.OOS_START].reset_index(drop=True)})
        ds = [stats(r["_t"], START, IS_END) for r in rows]
        j = int(np.argmax([x[1]["sharpe"] for x in ds]))
        d, st = ds[j]
        r = {"best": rows[j]["params"], "grid": [{"params": rr["params"], **x[1]} for rr, x in zip(rows, ds)], "is": st}
        wt, segs = R4B.walk_forward(rows, IS_END + pd.Timedelta("1D"), first=START + pd.Timedelta(days=730))
        wd = L.daily_series(wt, n_pairs=len(ALTS), start=START + pd.Timedelta(days=730), end=IS_END)
        r["wf"] = {"sharpe": round(L.sharpe(wd), 3), "pnl_pct": round(float(wd.sum() * 100), 2),
                   "ops": int((wt["leg"] == "A").sum()), "segs": [x["params"] for x in segs]}
        r["dsr_N%d" % N_TOTAL] = A.VD.dsr(d, N_TOTAL)
        r["dsr_N12"] = A.VD.dsr(d, N_ROUND)
        o = e6.reindex(d.index).fillna(0)
        m = (d != 0) | (o != 0)
        r["corr_e6"] = round(float(d[m].corr(o[m])), 3) if m.sum() > 30 else None
        bm = bull.reindex(d.index).fillna(False).astype(bool)
        r["pnl_bull_pct"], r["pnl_bear_pct"] = round(float(d[bm].sum() * 100), 2), round(float(d[~bm].sum() * 100), 2)
        r["x2_pnl_pct"] = round(float(L.daily_series(rows[j]["_t"], n_pairs=len(ALTS), start=START, end=IS_END, cost_mult=2).sum() * 100), 2)
        r["top5_days_share"] = round(float(d.nlargest(5).sum() / d.sum()), 3) if d.sum() > 0 else None
        rob = {}
        for sc in (0.8, 1.2):
            tt = run(D, h, tuple(rows[j]["params"]), sc)
            rob[str(sc)] = stats(tt[tt["t_in"] < L.OOS_START], START, IS_END)[1]
        r["robust_pm20"] = rob
        r["placebo"] = placebo(D, h, tuple(rows[j]["params"]), float(per_op(rows[j]["_t"]).mean()))
        d.to_csv(os.path.join(OUT, f"daily_7F_{h}_IS.csv"), header=["pnl"])
        fulls[h], frozen[h], res["hyp"][h] = rows[j]["_full"], rows[j]["params"], r
        print(h, r["best"], st, r["wf"]["sharpe"], r["placebo"], flush=True)
    json.dump({"frozen_at": pd.Timestamp.now("UTC").isoformat(), "variants": frozen},
              open(os.path.join(OUT, "r7f_IS_frozen.json"), "w"), indent=1)
    for h, full in fulls.items():  # OOS sellado hasta aquí
        oos = full[full["t_in"] >= L.OOS_START]
        res["hyp"][h]["oos"] = stats(oos, L.OOS_START, end)[1] if len(oos) else {"trades": 0}
    json.dump(res, open(os.path.join(OUT, "results_7F.json"), "w"), indent=1, default=str)


if __name__ == "__main__":
    try:
        main()
        open(os.path.join(OUT, "DONE_7F"), "w").write("ok " + pd.Timestamp.now("UTC").isoformat())
    except Exception:  # noqa: BLE001
        open(os.path.join(OUT, "DONE_7F"), "w").write("FAIL\n" + traceback.format_exc())
        raise
