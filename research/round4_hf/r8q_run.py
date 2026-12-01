"""Ronda 8Q · carga de OI con precio quieto → seguir la primera ruptura del rango de 24 h (PREREG_8Q_oiload.md, 4 variantes). @quant.

    N_TOTAL=965 ~/.cache/opentrading_round4/venv/bin/python research/round4_hf/r8q_run.py

Primero el filtro de repetida (Jaccard de (par, día) de entradas IS contra 7Q elegida); si ≥ 0,5 se corta.
Elige variante por Sharpe IS (hasta 2026-05-31), escribe out/r8q_IS_frozen.json y recién entonces calcula el OOS.
Salida: out/results_8Q.json, out/daily_8Q_V1_IS.csv, out/DONE_8Q.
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
N_TOTAL, N_ROUND = int(os.environ.get("N_TOTAL", 965)), 4
IS_END = A.IS_END
START = max(L.START, pd.Timestamp("2021-06-01"))
SEED = 20261201
R5A = os.path.expanduser("~/.cache/opentrading_round4/r5a")
F1 = os.path.join(OUT, "daily_8_F1.csv")


def load():
    raw = L.load()
    D = {"funding": raw["funding"], "h1": {s: L.resample(raw["k15"][s], "1h") for s in L.PAIRS},
         "ok": list(L.PAIRS), "F": {}}
    for s in L.PAIRS:
        X = D["h1"][s]
        met = pd.read_pickle(os.path.join(R5A, f"metrics_{s}.pkl")).astype(float)
        oi = A.right_last(met["sum_open_interest"], "1h").reindex(X.index)
        loi = np.log(oi.where(oi > 0))  # OI 0 = dato faltante
        r24 = np.log(X["close"]).diff(24)
        D["F"][s] = pd.DataFrame({"zoi": A.z(loi.diff(24), 720), "r24": r24,
                                  "sd24": r24.rolling(720, min_periods=240).std(),
                                  "hi": X["high"].rolling(24).max(), "lo": X["low"].rolling(24).min(),
                                  "c": X["close"]})
    return D


_CACHE = {}


def raw_signal(D, s, k):
    key = (s, round(k, 4))
    if key in _CACHE:
        return _CACHE[key]
    F = D["F"][s]
    cond = ((F["zoi"] >= k) & (F["r24"].abs() <= 0.5 * F["sd24"])).to_numpy().copy()
    cond[F.index < START] = False
    hi, lo, c = F["hi"].to_numpy(), F["lo"].to_numpy(), F["c"].to_numpy()
    a = np.zeros(len(F), dtype=int)
    last = -10 ** 9
    for i in np.flatnonzero(cond):
        if i - last < 24:
            continue
        last = i
        for j in range(i + 1, min(i + 25, len(F))):
            if c[j] > hi[i]:
                a[j] = 1
                break
            if c[j] < lo[i]:
                a[j] = -1
                break
    _CACHE[key] = a
    return a


def run(D, h, p, sc=1.0, roll=None, sk=None, sh=None):
    k, H = p
    k = k * (sk if sk is not None else sc)
    H = max(1, int(round(H * (sh if sh is not None else sc))))
    parts = []
    for s in D["ok"]:
        X = D["h1"][s]
        sig = raw_signal(D, s, k)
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


def keyset(t):
    return set(zip(t["pair"], pd.to_datetime(t["t_in"]).dt.normalize()))


def jaccard_7q(D, t8):
    import r7q_run as Q
    DQ = Q.load()
    tq = Q.run(DQ, "V1", (0.10, 24))
    tq = tq[tq["t_in"] < L.OOS_START]
    a, b = keyset(t8), keyset(tq)
    return {"jaccard": round(len(a & b) / max(1, len(a | b)), 3), "n_8q": len(a), "n_7q": len(b),
            "inter": len(a & b), "share_8q_in_7q": round(len(a & b) / max(1, len(a)), 3)}


G = [(1.5, 12), (1.5, 24), (2.0, 12), (2.0, 24)]


def main():
    D = load()
    res = {"n_total": N_TOTAL, "n_round": N_ROUND, "cost_rt": L.COST, "hyp": {}}
    # 1) días independientes y filtro de repetida, antes de mirar retornos
    pre = {}
    for k in (1.5, 2.0):
        t = run(D, "V1", (k, 24))
        t = t[t["t_in"] < L.OOS_START]
        days = pd.to_datetime(t["t_in"]).dt.normalize()
        pre[str(k)] = {"entries_IS": int(len(t)), "independent_days": int(days.nunique()),
                       "by_pair": t["pair"].value_counts().to_dict()}
    t2 = run(D, "V1", (2.0, 24))
    pre["jaccard_7Q_k2_H24"] = jaccard_7q(D, t2[t2["t_in"] < L.OOS_START])
    res["pre"] = pre
    print("PRE", json.dumps(pre, default=str), flush=True)
    if pre["jaccard_7Q_k2_H24"]["jaccard"] >= 0.5:
        res["verdict"] = "repetida (Jaccard ≥ 0,5 con 7Q)"
        json.dump(res, open(os.path.join(OUT, "results_8Q.json"), "w"), indent=1, default=str)
        return
    e6 = pd.read_csv(R4B.E6, index_col=0, parse_dates=True).iloc[:, 0]
    f1 = pd.read_csv(F1, index_col=0, parse_dates=True).iloc[:, 0]
    btc_d = L.resample(L.load()["k15"]["BTCUSDT"], "1D")["close"]
    bull = (btc_d > btc_d.rolling(200).mean()).shift(1).fillna(False)
    end = D["h1"]["BTCUSDT"].index[-1].normalize() - pd.Timedelta("1D")
    rng = np.random.default_rng(SEED)
    h = "V1"
    rows = []
    for p in G:
        full = run(D, h, p)
        rows.append({"params": list(p), "_full": full, "_t": full[full["t_in"] < L.OOS_START].reset_index(drop=True)})
    ds = [stats(r["_t"], START, IS_END) for r in rows]
    j = int(np.argmax([x[1]["sharpe"] for x in ds]))
    d, st = ds[j]
    bp = tuple(rows[j]["params"])
    r = {"best": list(bp), "grid": [{"params": rr["params"], **x[1]} for rr, x in zip(rows, ds)], "is": st}
    t = rows[j]["_t"]
    r["episodes_IS"] = int(pd.to_datetime(t["t_in"]).dt.normalize().nunique())
    wt, segs = R4B.walk_forward(rows, IS_END + pd.Timedelta("1D"))
    wd = L.daily_series(wt, start=pd.Timestamp("2022-01-01"), end=IS_END)
    r["wf"] = {"sharpe": round(L.sharpe(wd), 3), "pnl_pct": round(float(wd.sum() * 100), 2),
               "ops": int(len(wt)), "segs": [x["params"] for x in segs]}
    r["dsr_N%d" % N_TOTAL] = A.VD.dsr(d, N_TOTAL)
    r["dsr_Nround"] = A.VD.dsr(d, N_ROUND)
    for name, ser in (("corr_e6", e6), ("corr_f1", f1)):
        o = ser.reindex(d.index).fillna(0)
        m = (d != 0) | (o != 0)
        r[name] = round(float(d[m].corr(o[m])), 3) if m.sum() > 30 else None
    bm = bull.reindex(d.index).fillna(False).astype(bool)
    r["pnl_bull_pct"], r["pnl_bear_pct"] = round(float(d[bm].sum() * 100), 2), round(float(d[~bm].sum() * 100), 2)
    r["x2_pnl_pct"] = round(float(L.daily_series(t, start=START, end=IS_END, cost_mult=2).sum() * 100), 2)
    half = pd.Timestamp("2023-12-01")
    r["halves_pnl_pct"] = [round(float(d[d.index < half].sum() * 100), 2), round(float(d[d.index >= half].sum() * 100), 2)]
    c25 = pd.Timestamp("2025-01-01")
    r["pre2025_vs_2025_26_pct"] = [round(float(d[d.index < c25].sum() * 100), 2), round(float(d[d.index >= c25].sum() * 100), 2)]
    r["is_sin_top10_dias_pct"] = round(float(d.sort_values().iloc[:-10].sum() * 100), 2)
    rob = {}
    for nm, kw in (("k0.8", {"sk": 0.8, "sh": 1.0}), ("k1.2", {"sk": 1.2, "sh": 1.0}),
                   ("H0.8", {"sk": 1.0, "sh": 0.8}), ("H1.2", {"sk": 1.0, "sh": 1.2})):
        tt = run(D, h, bp, **kw)
        rob[nm] = stats(tt[tt["t_in"] < L.OOS_START], START, IS_END)[1]
    r["robust_pm20"] = rob
    ps = []
    for _ in range(50):
        sh = int(rng.integers(7 * 24, 180 * 24))
        pt = run(D, h, bp, roll=sh)
        ps.append(stats(pt[pt["t_in"] < L.OOS_START], START, IS_END)[1]["sharpe"])
    r["placebo_time"] = {"n": 50, "mean_sharpe": round(float(np.mean(ps)), 3),
                         "p": round((float(np.sum(np.array(ps) >= st["sharpe"])) + 1) / 51, 3)}
    d.to_csv(os.path.join(OUT, "daily_8Q_V1_IS.csv"), header=["pnl"])
    res["hyp"][h] = r
    print(h, r["best"], st, "WF", r["wf"]["sharpe"], "placebo", r["placebo_time"], flush=True)
    json.dump({"frozen_at": pd.Timestamp.now("UTC").isoformat(), "variants": {h: list(bp)}},
              open(os.path.join(OUT, "r8q_IS_frozen.json"), "w"), indent=1)
    full = rows[j]["_full"]  # OOS sellado hasta aquí
    oos = full[full["t_in"] >= L.OOS_START]
    r["oos"] = stats(oos, L.OOS_START, end)[1] if len(oos) else {"trades": 0}
    json.dump(res, open(os.path.join(OUT, "results_8Q.json"), "w"), indent=1, default=str)


if __name__ == "__main__":
    try:
        main()
        open(os.path.join(OUT, "DONE_8Q"), "w").write("ok " + pd.Timestamp.now("UTC").isoformat())
    except Exception:  # noqa: BLE001
        open(os.path.join(OUT, "DONE_8Q"), "w").write("FAIL\n" + traceback.format_exc())
        raise
