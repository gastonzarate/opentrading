"""Ronda 7R · reversión tras la ventana del fixing BRR (15-16 h Londres): R1 de PREREG_7R_brrfix.md (4 variantes). @quant.

    ~/.cache/opentrading_round4/venv/bin/python research/round4_hf/r7r_run.py

Elige por Sharpe IS, congela en out/r7r_IS_frozen.json y recién entonces calcula el OOS.
Controles: pre-ETF en BTC, placebo de hora (23 horas), ±20 %, costos ×2, mitades, toro/oso, corr. con la 6.
Salida: out/results_7R.json, out/daily_7R_R1_IS.csv, out/DONE_7R.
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
N_TOTAL, N_ROUND = int(os.environ.get("N_TOTAL", 799)), 4
IS_END = A.IS_END
R7P = os.path.expanduser("~/.cache/opentrading_round4/r7p")
PAIRS = {"BTCUSDT": pd.Timestamp("2024-01-11"), "ETHUSDT": pd.Timestamp("2024-07-23")}
START = pd.Timestamp("2024-01-11")
PRE = (pd.Timestamp("2021-06-01"), pd.Timestamp("2024-01-10"))
G = [(1.0, 4), (1.0, 12), (1.5, 4), (1.5, 12)]


def load():
    raw = L.load()
    D = {"funding": raw["funding"], "h1": {}, "F": {}}
    for s in PAIRS:
        X = pd.read_parquet(os.path.join(R7P, f"{s}_1h.parquet")).asfreq("1h").ffill()
        r = X["close"] / X["open"] - 1
        lon = X.index.tz_localize("UTC").tz_convert("Europe/London")
        D["h1"][s] = X
        D["F"][s] = pd.DataFrame({"r": r, "sd": r.rolling(720, min_periods=240).std(),
                                  "lh": lon.hour, "wd": lon.dayofweek}, index=X.index)
    return D


def signal(D, s, p, sc=1.0, hour=15, window=None):
    k, H = p
    H = max(1, int(round(H * sc)))
    F = D["F"][s]
    ev = (F["lh"] == hour) & (F["wd"] < 5) & (F["r"].abs() >= k * sc * F["sd"])
    a = (-np.sign(F["r"])).where(ev, 0).fillna(0).to_numpy().astype(int)
    lo, hi = window if window else (PAIRS[s], None)
    a[F.index < lo] = 0
    if hi is not None:
        a[F.index > hi] = 0
    return a, H


def run(D, p, sc=1.0, hour=15, pairs=None, window=None):
    parts = []
    for s in (pairs or PAIRS):
        sig, H = signal(D, s, p, sc, hour, window)
        t = L.trades_from_signals(D["h1"][s], sig, H, D["funding"][s])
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


def isx(t):
    return t[t["t_in"] < L.OOS_START].reset_index(drop=True)


def main():
    D = load()
    e6 = pd.read_csv(R4B.E6, index_col=0, parse_dates=True).iloc[:, 0]
    btc_d = L.resample(L.load()["k15"]["BTCUSDT"], "1D")["close"]
    bull = (btc_d > btc_d.rolling(200).mean()).shift(1).fillna(False)
    end = D["h1"]["BTCUSDT"].index[-1].normalize() - pd.Timedelta("1D")
    rows = []
    for p in G:
        full = run(D, p)
        rows.append({"params": list(p), "_full": full, "_t": isx(full)})
    ds = [stats(r["_t"], START, IS_END) for r in rows]
    j = int(np.argmax([x[1]["sharpe"] for x in ds]))
    d, st = ds[j]
    bp = tuple(rows[j]["params"])
    r = {"best": list(bp), "grid": [{"params": rr["params"], **x[1]} for rr, x in zip(rows, ds)], "is": st}
    json.dump({"frozen_at": pd.Timestamp.now("UTC").isoformat(), "R1": list(bp)},
              open(os.path.join(OUT, "r7r_IS_frozen.json"), "w"), indent=1)
    try:
        wt, segs = R4B.walk_forward(rows, IS_END + pd.Timedelta("1D"))
        wd = L.daily_series(wt, start=START + pd.Timedelta("730D"), end=IS_END)
        r["wf"] = {"sharpe": round(L.sharpe(wd), 3), "pnl_pct": round(float(wd.sum() * 100), 2),
                   "ops": int(len(wt)), "segs": [x["params"] for x in segs]}
    except Exception as e:  # noqa: BLE001
        r["wf"] = {"error": repr(e)}
    r["dsr_N%d" % N_TOTAL] = A.VD.dsr(d, N_TOTAL)
    r["dsr_Nround"] = A.VD.dsr(d, N_ROUND)
    o = e6.reindex(d.index).fillna(0)
    m = (d != 0) | (o != 0)
    r["corr_e6"] = round(float(d[m].corr(o[m])), 3) if m.sum() > 30 else None
    bm = bull.reindex(d.index).fillna(False).astype(bool)
    r["pnl_bull_pct"], r["pnl_bear_pct"] = round(float(d[bm].sum() * 100), 2), round(float(d[~bm].sum() * 100), 2)
    r["x2_pnl_pct"] = round(float(L.daily_series(rows[j]["_t"], start=START, end=IS_END, cost_mult=2).sum() * 100), 2)
    half = pd.Timestamp("2025-03-01")
    r["halves_pnl_pct"] = [round(float(d[d.index < half].sum() * 100), 2), round(float(d[d.index >= half].sum() * 100), 2)]
    r["robust_pm20"] = {str(sc): stats(isx(run(D, bp, sc)), START, IS_END)[1] for sc in (0.8, 1.2)}
    r["is_sin_top10_dias_pct"] = round(float(d.sort_values().iloc[:-10].sum() * 100), 2)
    r["pre_etf_btc"] = stats(run(D, bp, pairs=["BTCUSDT"], window=PRE), PRE[0], PRE[1])[1]
    hs = {h: stats(isx(run(D, bp, hour=h)), START, IS_END)[1]["sharpe"] for h in range(24) if h != 15}
    r["placebo_hour"] = {"sharpes": hs, "mean": round(float(np.mean(list(hs.values()))), 3),
                         "p": round(float(np.mean(np.array(list(hs.values())) >= st["sharpe"])), 3)}
    d.to_csv(os.path.join(OUT, "daily_7R_R1_IS.csv"), header=["pnl"])
    oos = rows[j]["_full"][rows[j]["_full"]["t_in"] >= L.OOS_START]  # OOS sellado hasta aquí
    r["oos"] = stats(oos, L.OOS_START, end)[1] if len(oos) else {"trades": 0}
    res = {"n_total": N_TOTAL, "n_round": N_ROUND, "cost_rt": L.COST, "data_end": str(end.date()), "hyp": {"R1": r}}
    json.dump(res, open(os.path.join(OUT, "results_7R.json"), "w"), indent=1, default=str)
    print(json.dumps(r, default=str)[:3000], flush=True)


if __name__ == "__main__":
    try:
        main()
        open(os.path.join(OUT, "DONE_7R"), "w").write("ok " + pd.Timestamp.now("UTC").isoformat())
    except Exception:  # noqa: BLE001
        open(os.path.join(OUT, "DONE_7R"), "w").write("FAIL\n" + traceback.format_exc())
        raise
