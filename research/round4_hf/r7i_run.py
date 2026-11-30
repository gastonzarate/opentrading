"""Ronda 7I · margen de Bitfinex: B1-B3 de PREREG_7I_bitfinex.md (12 variantes). @quant.

    ~/.cache/opentrading_round4/venv/bin/python research/round4_hf/r7i_run.py

Elige variante por Sharpe IS (hasta 2026-05-31), escribe out/r7i_IS_frozen.json y recién entonces calcula el OOS.
Controles (no suman a N): placebo de tiempo (corrimiento circular 7-180 días, 50 réplicas), ±20 % de k/q y H,
costos ×2. Salida: out/results_7I.json, out/daily_7I_<id>_IS.csv, out/DONE_7I.
"""
import json
import os
import traceback

import numpy as np
import pandas as pd

import hf_lib as L
import r5a_run as A
import run_round4b as R4B

OUT = A.OUT
N_TOTAL, N_ROUND = int(os.environ.get("N_TOTAL", 703)), 12
IS_END = A.IS_END
START = max(L.START, pd.Timestamp("2021-03-01"))
R7I = os.path.expanduser("~/.cache/opentrading_round4/r7i")
BFX = {"BTCUSDT": "BTCUSD", "ETHUSDT": "ETHUSD", "SOLUSDT": "SOLUSD", "XRPUSDT": "XRPUSD", "DOGEUSDT": "DOGEUSD"}
B3_PAIRS = ("BTCUSDT", "ETHUSDT")
SEED = 20261130


def _z(x, w=720):
    m = x.rolling(w, min_periods=w // 2).mean()
    s = x.rolling(w, min_periods=w // 2).std()
    return (x - m) / s


def _naive(x):
    x.index = x.index.tz_convert("UTC").tz_localize(None) if x.index.tz is not None else x.index
    return x


def load():
    raw = L.load()
    D = {"funding": raw["funding"], "h1": {s: L.resample(raw["k15"][s], "1h") for s in L.PAIRS}, "pos": {}}
    for s, b in BFX.items():
        fl, fs = os.path.join(R7I, f"pos_{b}_long.pkl"), os.path.join(R7I, f"pos_{b}_short.pkl")
        if os.path.exists(fl) and os.path.exists(fs):
            idx = D["h1"][s].index
            lo = _naive(pd.read_pickle(fl)["size"].astype(float)).resample("1h").last().reindex(idx).ffill(limit=3)
            sh = _naive(pd.read_pickle(fs)["size"].astype(float)).resample("1h").last().reindex(idx).ffill(limit=3)
            D["pos"][s] = (lo.where(lo > 0), sh.where(sh > 0))
    u = _naive(pd.read_pickle(os.path.join(R7I, "fstat_fUSD.pkl"))["amount_used"].astype(float))
    D["usd"] = u.where(u > 0).resample("1h").last()
    return D


def pairs_for(h, D):
    return [s for s in (B3_PAIRS if h == "B3" else BFX) if h == "B3" or s in D["pos"]]


def signal(D, s, h, p, sc=1.0):
    k, H = p
    H = max(1, int(round(H * sc)))
    idx = D["h1"][s].index
    sig = pd.Series(0, index=idx)
    if h == "B1":
        lo, sh = D["pos"][s]
        F = _z(np.log(lo / lo.shift(24))) - _z(np.log(sh / sh.shift(24)))
        kk = k * sc
        sig[F >= kk] = 1
        sig[F <= -kk] = -1
    elif h == "B2":
        lo, sh = D["pos"][s]
        q = min(99.5, k * sc) / 100
        ps = sh.rolling(2160, min_periods=1080).rank(pct=True)
        pl = lo.rolling(2160, min_periods=1080).rank(pct=True)
        lg = (ps >= q) & (sh < sh.shift(6))
        st = (pl >= q) & (lo < lo.shift(6))
        sig[lg & ~st] = 1
        sig[st & ~lg] = -1
    else:
        u = D["usd"].reindex(idx).ffill(limit=3)
        z = _z(np.log(u / u.shift(24)))
        kk = k * sc
        sig[z >= kk] = 1
        sig[z <= -kk] = -1
    a = sig.to_numpy().astype(int)
    a[idx < START] = 0
    return a, H


def run(D, h, p, sc=1.0, roll=None):
    parts = []
    for s in pairs_for(h, D):
        X = D["h1"][s]
        sig, H = signal(D, s, h, p, sc)
        if roll is not None:
            m = X.index >= START
            sig = sig.copy()
            sig[m] = np.roll(sig[m], roll)
        t = L.trades_from_signals(X, sig, H, D["funding"][s])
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


HYP = {"B1": [(2, 12), (2, 24), (3, 12), (3, 24)],
       "B2": [(90, 12), (90, 24), (97, 12), (97, 24)],
       "B3": [(2, 12), (2, 24), (3, 12), (3, 24)]}


def main():
    D = load()
    print("pares con margen:", list(D["pos"]), flush=True)
    e6 = pd.read_csv(R4B.E6, index_col=0, parse_dates=True).iloc[:, 0]
    btc_d = L.resample(L.load()["k15"]["BTCUSDT"], "1D")["close"]
    bull = (btc_d > btc_d.rolling(200).mean()).shift(1).fillna(False)
    end = D["h1"]["BTCUSDT"].index[-1].normalize() - pd.Timedelta("1D")
    res = {"n_total": N_TOTAL, "n_round": N_ROUND, "cost_rt": L.COST, "data_end": str(end.date()),
           "pairs": {h: pairs_for(h, D) for h in HYP}, "hyp": {}}
    frozen, fulls = {}, {}
    rng = np.random.default_rng(SEED)
    for h, grid in HYP.items():
        rows = []
        for p in grid:
            full = run(D, h, p)
            rows.append({"params": list(p), "_full": full, "_t": full[full["t_in"] < L.OOS_START].reset_index(drop=True)})
        ds = [stats(r["_t"], START, IS_END) for r in rows]
        j = int(np.argmax([x[1]["sharpe"] for x in ds]))
        d, st = ds[j]
        bp = tuple(rows[j]["params"])
        r = {"best": list(bp), "grid": [{"params": rr["params"], **x[1]} for rr, x in zip(rows, ds)], "is": st}
        wt, segs = R4B.walk_forward(rows, IS_END + pd.Timedelta("1D"))
        wd = L.daily_series(wt, start=pd.Timestamp("2022-01-01"), end=IS_END)
        r["wf"] = {"sharpe": round(L.sharpe(wd), 3), "pnl_pct": round(float(wd.sum() * 100), 2),
                   "ops": int(len(wt)), "segs": [x["params"] for x in segs]}
        r["dsr_N%d" % N_TOTAL] = A.VD.dsr(d, N_TOTAL)
        r["dsr_N12"] = A.VD.dsr(d, N_ROUND)
        o = e6.reindex(d.index).fillna(0)
        m = (d != 0) | (o != 0)
        r["corr_e6"] = round(float(d[m].corr(o[m])), 3) if m.sum() > 30 else None
        bm = bull.reindex(d.index).fillna(False).astype(bool)
        r["pnl_bull_pct"], r["pnl_bear_pct"] = round(float(d[bm].sum() * 100), 2), round(float(d[~bm].sum() * 100), 2)
        r["x2_pnl_pct"] = round(float(L.daily_series(rows[j]["_t"], start=START, end=IS_END, cost_mult=2).sum() * 100), 2)
        half = pd.Timestamp("2023-10-15")
        r["halves_pnl_pct"] = [round(float(d[d.index < half].sum() * 100), 2), round(float(d[d.index >= half].sum() * 100), 2)]
        rob = {}
        for sc in (0.8, 1.2):
            tt = run(D, h, bp, sc)
            rob[str(sc)] = stats(tt[tt["t_in"] < L.OOS_START], START, IS_END)[1]
        r["robust_pm20"] = rob
        ps = []
        for _ in range(50):
            sh = int(rng.integers(7 * 24, 180 * 24))
            pt = run(D, h, bp, roll=sh)
            ps.append(stats(pt[pt["t_in"] < L.OOS_START], START, IS_END)[1]["sharpe"])
        r["placebo_time"] = {"n": 50, "mean_sharpe": round(float(np.mean(ps)), 3),
                             "p": round(float(np.mean(np.array(ps) >= st["sharpe"])), 3)}
        d.to_csv(os.path.join(OUT, f"daily_7I_{h}_IS.csv"), header=["pnl"])
        fulls[h], frozen[h], res["hyp"][h] = rows[j]["_full"], list(bp), r
        print(h, r["best"], st, "WF", r["wf"]["sharpe"], "placebo", r["placebo_time"], flush=True)
    json.dump({"frozen_at": pd.Timestamp.now("UTC").isoformat(), "variants": frozen},
              open(os.path.join(OUT, "r7i_IS_frozen.json"), "w"), indent=1)
    for h, full in fulls.items():  # OOS sellado hasta aquí
        oos = full[full["t_in"] >= L.OOS_START]
        res["hyp"][h]["oos"] = stats(oos, L.OOS_START, end)[1] if len(oos) else {"trades": 0}
    json.dump(res, open(os.path.join(OUT, "results_7I.json"), "w"), indent=1, default=str)


if __name__ == "__main__":
    try:
        main()
        open(os.path.join(OUT, "DONE_7I"), "w").write("ok " + pd.Timestamp.now("UTC").isoformat())
    except Exception:  # noqa: BLE001
        open(os.path.join(OUT, "DONE_7I"), "w").write("FAIL\n" + traceback.format_exc())
        raise
