"""Ronda 7H · imán del mapa estimado de liquidaciones: K1-K2 de PREREG_7H_liqmap.md (8 variantes). @quant.

    ~/.cache/opentrading_round4/venv/bin/python research/round4_hf/r7h_run.py

Elige variante por Sharpe IS (hasta 2026-05-31), escribe out/r7h_IS_frozen.json y recién entonces calcula el OOS.
Controles (no suman a N): placebo de dirección (50 réplicas) y ±20 % de dominancia y H. Salida: out/results_7H.json,
out/daily_7H_<id>_IS.csv, out/DONE_7H.
"""
import json
import math
import os
import traceback

import numpy as np
import pandas as pd

import hf_lib as L
import r5a_run as A
import run_round4b as R4B

OUT = A.OUT
R5A = os.path.expanduser("~/.cache/opentrading_round4/r5a")
N_TOTAL, N_ROUND = int(os.environ.get("N_TOTAL", 691)), 8
N_PLACEBO = 50
IS_END = A.IS_END
SEED = 20261130
BIN = math.log(1.0025)
K_DECAY = math.log(2) / (7 * 24)
BAND = 0.02
W = 720


def load():
    raw = L.load()
    D = {"funding": raw["funding"], "h1": {}, "oi": {}}
    for s in L.PAIRS:
        X = L.resample(raw["k15"][s], "1h")
        oi = pd.read_pickle(os.path.join(R5A, f"metrics_{s}.pkl"))["sum_open_interest"].astype(float)
        oi = oi.where(oi > 0)  # filas con OI 0 = hueco de datos, no posición
        oi = oi.resample("1h", label="left", closed="left").last().reindex(X.index)
        first = oi.first_valid_index()
        D["h1"][s], D["oi"][s] = X.loc[first:], oi.loc[first:].ffill()
    return D


def near_mass(X, oi, lam, taker):
    """A (cortos a liquidar en (c, c·1,02]) y B (largos en [c·0,98, c)), en contratos con decaimiento."""
    c, hi, lo = (X[k].to_numpy() for k in ("close", "high", "low"))
    o = oi.to_numpy()
    f = (X["taker_buy"] / X["volume"]).clip(0, 1).fillna(0.5).to_numpy() if taker else np.full(len(c), 0.5)
    lc = np.log(c)
    base = int(np.floor((np.nanmin(np.log(lo)) - 0.1) / BIN)) - int(1 / BIN * 1.2 / lam) - 2
    nb = int(np.ceil((np.nanmax(np.log(hi)) + 0.1) / BIN)) - base + int(1 / BIN * 1.2 / lam) + 4
    mL, mS = np.zeros(nb), np.zeros(nb)
    b = lambda lp: int(np.floor(lp / BIN)) - base  # noqa: E731
    dlo, dhi = math.log(1 - 1 / lam), math.log(1 + 1 / lam)
    bw = int(round(math.log(1 + BAND) / BIN))
    Aa, Bb = np.zeros(len(c)), np.zeros(len(c))
    for i in range(1, len(c)):
        g = math.exp(K_DECAY * i)
        i0, i1 = b(math.log(lo[i])), b(math.log(hi[i]))
        mL[i0:i1 + 1] = 0.0
        mS[i0:i1 + 1] = 0.0
        d = o[i] - o[i - 1]
        if d > 0 and np.isfinite(d):
            mL[b(lc[i] + dlo)] += f[i] * d * g
            mS[b(lc[i] + dhi)] += (1 - f[i]) * d * g
        k = b(lc[i])
        Aa[i] = mS[k + 1:k + 1 + bw].sum() / g
        Bb[i] = mL[max(0, k - bw):k].sum() / g
    return Aa, Bb


def signal(X, oi, AB, H, dom=0.5, sc_h=1.0):
    Aa, Bb = AB
    tot = (Aa + Bb) / oi.to_numpy()
    q = pd.Series(tot, index=X.index).rolling(W).quantile(0.9).shift(1).to_numpy()
    imb = np.where(Aa + Bb > 0, (Aa - Bb) / np.maximum(Aa + Bb, 1e-12), 0)
    hot = np.isfinite(q) & (tot >= q) & (tot > 0)
    sig = np.where(hot & (imb >= dom), 1, np.where(hot & (imb <= -dom), -1, 0))
    return sig, max(1, int(round(H * sc_h)))


def run(D, maps, h, p, dom=0.5, sc_h=1.0, rng=None):
    lam, H = p
    parts = []
    for s in L.PAIRS:
        X = D["h1"][s]
        sig, HH = signal(X, D["oi"][s], maps[(s, h, lam)], H, dom, sc_h)
        if rng is not None:
            sig = np.where(sig != 0, rng.choice([-1, 1], size=len(sig)), 0)
        t = L.trades_from_signals(X, sig, HH, D["funding"][s])
        t["pair"] = s
        parts.append(t)
    return pd.concat(parts, ignore_index=True)


def stats(t, start, end):
    d = L.daily_series(t, start=start, end=end)
    weeks = (d.index[-1] - d.index[0]).days / 7
    return d, {"trades": int(len(t)), "ops_week": round(len(t) / weeks, 2),
               "gross_pct": round(float(t["gross"].mean() * 100), 4) if len(t) else None,
               "net_pct": round(float(t["net"].mean() * 100), 4) if len(t) else None,
               "win": round(float((t["net"] > 0).mean()), 3) if len(t) else None,
               "pnl_pct": round(float(d.sum() * 100), 2), "sharpe": round(L.sharpe(d), 3),
               "maxdd_pct": round(L.max_dd(d) * 100, 2)}


HYP = {"K1": [(10, 4), (10, 12), (25, 4), (25, 12)], "K2": [(10, 4), (10, 12), (25, 4), (25, 12)]}


def main():
    D = load()
    START = min(x.index[0] for x in D["h1"].values()).normalize()
    maps = {}
    for s in L.PAIRS:
        for h in HYP:
            for lam in (10, 25):
                maps[(s, h, lam)] = near_mass(D["h1"][s], D["oi"][s], lam, taker=(h == "K2"))
        print("map", s, flush=True)
    e6 = pd.read_csv(R4B.E6, index_col=0, parse_dates=True).iloc[:, 0]
    btc_d = L.resample(L.load()["k15"]["BTCUSDT"], "1D")["close"]
    bull = (btc_d > btc_d.rolling(200).mean()).shift(1).fillna(False)
    end = D["h1"]["BTCUSDT"].index[-1].normalize() - pd.Timedelta("1D")
    res, frozen, fulls = {"n_total": N_TOTAL, "n_round": N_ROUND, "cost_rt": L.COST, "start": str(START.date()),
                          "data_end": str(end.date()), "hyp": {}}, {}, {}
    for h, grid in HYP.items():
        rows = []
        for p in grid:
            full = run(D, maps, h, p)
            rows.append({"params": list(p), "_full": full, "_t": full[full["t_in"] < L.OOS_START].reset_index(drop=True)})
        ds = [stats(r["_t"], START, IS_END) for r in rows]
        j = int(np.argmax([x[1]["sharpe"] for x in ds]))
        d, st = ds[j]
        bp = tuple(rows[j]["params"])
        r = {"best": list(bp), "grid": [{"params": rr["params"], **x[1]} for rr, x in zip(rows, ds)], "is": st}
        wf0 = pd.Timestamp("2023-01-01")
        wt, segs = R4B.walk_forward(rows, IS_END + pd.Timedelta("1D"), first=wf0)
        wd = L.daily_series(wt, start=wf0, end=IS_END)
        r["wf"] = {"sharpe": round(L.sharpe(wd), 3), "pnl_pct": round(float(wd.sum() * 100), 2),
                   "ops": int(len(wt)), "segs": [x["params"] for x in segs]}
        r["dsr_N%d" % N_TOTAL] = A.VD.dsr(d, N_TOTAL)
        o = e6.reindex(d.index).fillna(0)
        m = (d != 0) | (o != 0)
        r["corr_e6"] = round(float(d[m].corr(o[m])), 3) if m.sum() > 30 else None
        bm = bull.reindex(d.index).fillna(False).astype(bool)
        r["pnl_bull_pct"], r["pnl_bear_pct"] = round(float(d[bm].sum() * 100), 2), round(float(d[~bm].sum() * 100), 2)
        r["x2_pnl_pct"] = round(float(L.daily_series(rows[j]["_t"], start=START, end=IS_END, cost_mult=2).sum() * 100), 2)
        mid = START + (IS_END - START) / 2
        r["halves_pnl_pct"] = [round(float(d[d.index < mid].sum() * 100), 2), round(float(d[d.index >= mid].sum() * 100), 2)]
        rob = {}
        for k, kw in {"dom0.4": {"dom": 0.4}, "dom0.6": {"dom": 0.6}, "H0.8": {"sc_h": 0.8}, "H1.2": {"sc_h": 1.2}}.items():
            tt = run(D, maps, h, bp, **kw)
            rob[k] = stats(tt[tt["t_in"] < L.OOS_START], START, IS_END)[1]
        r["robust_pm20"] = rob
        rng = np.random.default_rng(SEED)
        real = float(rows[j]["_t"]["net"].mean())
        vals = []
        for _ in range(N_PLACEBO):
            pt = run(D, maps, h, bp, rng=rng)
            vals.append(float(pt[pt["t_in"] < L.OOS_START]["net"].mean()))
        r["placebo_dir"] = {"n": N_PLACEBO, "mean_net_pct": round(float(np.mean(vals) * 100), 4),
                            "p": round((sum(v >= real for v in vals) + 1) / (N_PLACEBO + 1), 4)}
        d.to_csv(os.path.join(OUT, f"daily_7H_{h}_IS.csv"), header=["pnl"])
        fulls[h], frozen[h], res["hyp"][h] = rows[j]["_full"], list(bp), r
        print(h, r["best"], st, "WF", r["wf"]["sharpe"], "placebo", r["placebo_dir"], flush=True)
    json.dump({"frozen_at": pd.Timestamp.now("UTC").isoformat(), "variants": frozen},
              open(os.path.join(OUT, "r7h_IS_frozen.json"), "w"), indent=1)
    for h, full in fulls.items():  # OOS sellado hasta aquí
        oos = full[full["t_in"] >= L.OOS_START]
        res["hyp"][h]["oos"] = stats(oos, L.OOS_START, end)[1] if len(oos) else {"trades": 0}
    json.dump(res, open(os.path.join(OUT, "results_7H.json"), "w"), indent=1, default=str)


if __name__ == "__main__":
    try:
        main()
        open(os.path.join(OUT, "DONE_7H"), "w").write("ok " + pd.Timestamp.now("UTC").isoformat())
    except Exception:  # noqa: BLE001
        open(os.path.join(OUT, "DONE_7H"), "w").write("FAIL\n" + traceback.format_exc())
        raise
