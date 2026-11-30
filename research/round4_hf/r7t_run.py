"""Ronda 7T · shocks diarios de la tasa a 2 años de EE. UU. (FRED DGS2) → BTC/ETH: Y1 de PREREG_7T_rates.md (4 variantes). @quant.

    ~/.cache/opentrading_round4/venv/bin/python research/round4_hf/r7t_run.py

Elige variante por Sharpe IS (hasta 2026-05-31), escribe out/r7t_IS_frozen.json y recién entonces calcula el OOS.
Controles (no suman a N): placebo de tiempo (corrimiento circular 7-180 días, 50 réplicas), ±20 % de k y H,
costos ×2, mitades, toro/oso, corr. diaria con la 6. Salida: out/results_7T.json, out/daily_7T_<id>_IS.csv, out/DONE_7T.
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
N_TOTAL, N_ROUND = int(os.environ.get("N_TOTAL", 807)), 4
IS_END = A.IS_END
START = max(L.START, pd.Timestamp("2021-06-01"))
SEED = 20261130


R7P = os.path.expanduser("~/.cache/opentrading_round4/r7p")


PAIRS_T = ("BTCUSDT", "ETHUSDT")
DGS2 = os.path.expanduser("~/.cache/opentrading_round4/r7t/DGS2.csv")


def load():
    raw = L.load()
    y = pd.read_csv(DGS2, index_col=0, parse_dates=True).iloc[:, 0]
    y = pd.to_numeric(y, errors="coerce").dropna()
    dy = y.diff()
    sd = dy.rolling(250, min_periods=120).std().shift(1)  # solo días previos
    D = {"funding": raw["funding"], "h1": {}, "ok": list(PAIRS_T), "F": {}, "dy": dy, "sd": sd}
    for s in PAIRS_T:
        X = pd.read_parquet(os.path.join(R7P, f"{s}_1h.parquet"))
        D["h1"][s] = X.asfreq("1h").ffill()
    return D


def pairs_for(h, D):
    return list(D["ok"])


def signal(D, s, h, p, sc=1.0):
    k, H = p
    H = max(1, int(round(H * sc)))
    X = D["h1"][s]
    ev = D["dy"][(D["dy"].abs() >= k * sc * D["sd"])].dropna()
    a = pd.Series(0, index=X.index)
    # dato del día t (Treasury lo publica ~23:00 UTC de t): decisión al cierre de la barra 11:00 UTC de t+1, entrada 12:00
    for d, v in ev.items():
        ts = d.normalize() + pd.Timedelta("1D") + pd.Timedelta("11h")
        if ts in a.index:
            a[ts] = -int(np.sign(v))
    a = a.to_numpy().astype(int)
    a[X.index < START] = 0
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


G = [(1.5, 24), (1.5, 72), (2.0, 24), (2.0, 72)]
HYP = {"Y1": G}


def main():
    D = load()
    cov = {}
    e6 = pd.read_csv(R4B.E6, index_col=0, parse_dates=True).iloc[:, 0]
    btc_d = L.resample(L.load()["k15"]["BTCUSDT"], "1D")["close"]
    bull = (btc_d > btc_d.rolling(200).mean()).shift(1).fillna(False)
    end = D["h1"]["BTCUSDT"].index[-1].normalize() - pd.Timedelta("1D")
    res = {"n_total": N_TOTAL, "n_round": N_ROUND, "cost_rt": L.COST, "data_end": str(end.date()),
           "pairs": {h: pairs_for(h, D) for h in HYP}, "p_diag": cov, "hyp": {}}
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
        r["dsr_Nround"] = A.VD.dsr(d, N_ROUND)
        o = e6.reindex(d.index).fillna(0)
        m = (d != 0) | (o != 0)
        r["corr_e6"] = round(float(d[m].corr(o[m])), 3) if m.sum() > 30 else None
        bm = bull.reindex(d.index).fillna(False).astype(bool)
        r["pnl_bull_pct"], r["pnl_bear_pct"] = round(float(d[bm].sum() * 100), 2), round(float(d[~bm].sum() * 100), 2)
        r["x2_pnl_pct"] = round(float(L.daily_series(rows[j]["_t"], start=START, end=IS_END, cost_mult=2).sum() * 100), 2)
        half = pd.Timestamp("2023-12-01")
        r["halves_pnl_pct"] = [round(float(d[d.index < half].sum() * 100), 2), round(float(d[d.index >= half].sum() * 100), 2)]
        rob = {}
        for sc in (0.8, 1.2):
            tt = run(D, h, bp, sc)
            rob[str(sc)] = stats(tt[tt["t_in"] < L.OOS_START], START, IS_END)[1]
        r["robust_pm20"] = rob
        ti = pd.to_datetime(rows[j]["_t"]["t_in"]).sort_values()
        r["episodes_is"] = int(1 + (ti.diff() > pd.Timedelta("4h")).sum()) if len(ti) else 0
        r["is_sin_top10_dias_pct"] = round(float(d.sort_values().iloc[:-10].sum() * 100), 2)
        ps = []
        for _ in range(50):
            sh = int(rng.integers(7 * 24, 180 * 24))
            pt = run(D, h, bp, roll=sh)
            ps.append(stats(pt[pt["t_in"] < L.OOS_START], START, IS_END)[1]["sharpe"])
        r["placebo_time"] = {"n": 50, "mean_sharpe": round(float(np.mean(ps)), 3),
                             "p": round(float(np.mean(np.array(ps) >= st["sharpe"])), 3)}
        d.to_csv(os.path.join(OUT, f"daily_7T_{h}_IS.csv"), header=["pnl"])
        fulls[h], frozen[h], res["hyp"][h] = rows[j]["_full"], list(bp), r
        print(h, r["best"], st, "WF", r["wf"]["sharpe"], "placebo", r["placebo_time"], flush=True)
    json.dump({"frozen_at": pd.Timestamp.now("UTC").isoformat(), "variants": frozen},
              open(os.path.join(OUT, "r7t_IS_frozen.json"), "w"), indent=1)
    for h, full in fulls.items():  # OOS sellado hasta aquí
        oos = full[full["t_in"] >= L.OOS_START]
        res["hyp"][h]["oos"] = stats(oos, L.OOS_START, end)[1] if len(oos) else {"trades": 0}
    json.dump(res, open(os.path.join(OUT, "results_7T.json"), "w"), indent=1, default=str)


if __name__ == "__main__":
    try:
        main()
        open(os.path.join(OUT, "DONE_7T"), "w").write("ok " + pd.Timestamp.now("UTC").isoformat())
    except Exception:  # noqa: BLE001
        open(os.path.join(OUT, "DONE_7T"), "w").write("FAIL\n" + traceback.format_exc())
        raise
