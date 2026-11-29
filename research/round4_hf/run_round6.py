"""Ronda 6 HF — R6a-R6e, señales que disparan con BTC bajo SMA200 (PREREG_6.md, N acumulado 430). @quant, T-16.

    python research/round4_hf/run_round6.py

Usa la caché de la ronda 4 (6 pares, klines 15m, funding, OI Bybit). Salida: out/results_6.json,
out/R6*_daily.csv, out/DONE_6 (también si falla, con el traceback).
"""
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

OUT = R4.OUT
N_TOTAL = 430
X7_CSV = os.environ.get("X7_CSV", "/Users/gaston/orca/workspaces/opentrading/round5-xs/research/round5_xs/out/daily_X7.csv")


def bear_filter(b, sig, bear):
    ok = bear.reindex(b.index.normalize()).fillna(False).to_numpy()
    return np.where(ok, sig, 0)


def r6a(D, bear):
    for s in L.PAIRS:
        b = D["h1"][s]
        _, z = R4.zret(b, 168)
        yield s, b, bear_filter(b, np.where(z >= 3.5, -1, 0), bear), 24


def r6b(D, bear):
    for s in L.PAIRS:
        b = D["h1"][s]
        lo7 = b["low"].rolling(168).min().shift(1)
        yield s, b, bear_filter(b, np.where(b["close"] < lo7, -1, 0), bear), 24


def r6c(D, bear):
    for s in L.PAIRS:
        b = D["h1"][s]
        oi = D["oi"].get(s, pd.Series(dtype=float))
        if not len(oi):
            continue
        oi = oi[~oi.index.duplicated()].sort_index().reindex(b.index)  # snapshot a la apertura de la barra: conocido al cierre
        doi = oi / oi.shift(4) - 1
        r4 = b["close"] / b["close"].shift(4) - 1
        yield s, b, bear_filter(b, np.where((doi >= 0.03) & (r4 <= -0.02), -1, 0), bear), 12


def r6d(D, bear):
    for s in L.PAIRS:
        b = D["h1"][s]
        imb = b["taker_buy"].rolling(4).sum() / b["volume"].rolling(4).sum()
        z = (imb - imb.rolling(720).mean().shift(1)) / imb.rolling(720).std().shift(1)
        yield s, b, np.where(z <= -2.5, -1, np.where(z >= 2.5, 1, 0)), 12


def run(gen, D):
    parts = []
    for s, b, sig, hold in gen:
        t = L.trades_from_signals(b, sig, hold, D["funding"][s])
        if len(t):
            t["sym"] = s
            parts.append(t)
    if not parts:
        return pd.DataFrame(columns=["t_in", "t_out", "side", "gross", "funding", "net", "legs", "sym"])
    return pd.concat(parts, ignore_index=True).sort_values("t_in").reset_index(drop=True)


def main():
    raw = L.load()
    D = {"funding": raw["funding"], "oi": raw["oi"], "h1": {s: L.resample(raw["k15"][s], "1h") for s in L.PAIRS}}
    btc_d = L.resample(raw["k15"]["BTCUSDT"], "1D")
    bull = R4B.bull_by_day(btc_d)
    sma = btc_d["close"].rolling(200).mean()
    bear = (btc_d["close"] < sma).shift(1).fillna(False).astype(bool)
    e6 = pd.read_csv(R4B.E6, index_col=0, parse_dates=True).iloc[:, 0]
    x7 = pd.read_csv(X7_CSV, index_col=0, parse_dates=True)["pnl"]
    h20 = pd.read_csv(os.path.join(OUT, "H20_daily.csv"), index_col=0, parse_dates=True).iloc[:, 0]

    T = {"R6a": run(r6a(D, bear), D), "R6b": run(r6b(D, bear), D), "R6c": run(r6c(D, bear), D), "R6d": run(r6d(D, bear), D)}
    for t in T.values():
        t["pw"] = 1 / 6
    S = {k: (R5.ds(t, 6), R5.ds(t, 6, 2.0)) for k, t in T.items()}
    S["R6e"] = (sum(S[k][0] for k in ("R6a", "R6b", "R6d")) / 3, sum(S[k][1] for k in ("R6a", "R6b", "R6d")) / 3)
    T["R6e"] = pd.concat([T[k].assign(pw=T[k]["pw"] / 3) for k in ("R6a", "R6b", "R6d")], ignore_index=True)

    end = S["R6a"][0].index[-1]
    last90 = end - pd.Timedelta("90D")
    bear_now = bool(bear.iloc[-1])
    res = {"n_total": N_TOTAL, "end": str(end.date()), "bear_today": bear_now,
           "bear_days_is": int(bear[(bear.index >= L.START) & (bear.index <= R5.IS_END)].sum()), "hyp": {}}
    for k, (d, dc) in S.items():
        t = T[k]
        r = R5.report(k, d, dc, t, None, bull, e6)
        t90 = t[t["t_in"] >= last90]
        r["last90"] = {"trades": int(len(t90)), "ops_week": round(len(t90) / (90 / 7), 2),
                       "mean_net_pct": round(float(t90["net"].mean() * 100), 3) if len(t90) else None,
                       "pnl_pct": round(float(d[d.index > last90].sum() * 100), 2)}
        r["ops_week_all"] = round(len(t) / ((end - L.START).days / 7), 2)
        r["short_share"] = round(float((t["side"] < 0).mean()), 3) if len(t) else None
        for nm, o in (("x7", x7), ("exploit6", e6), ("h20", h20)):
            o = o.reindex(d.index).fillna(0)
            m = (d.index >= o[o != 0].index.min()) if (o != 0).any() else slice(None)
            r[f"corr_{nm}"] = round(float(d[m].corr(o[m])), 3)
        r["dsr_v2_n430"] = round(NE.dsr_v11(r["_d_is"], N_TOTAL), 3)
        res["hyp"][k] = r
        d.to_csv(os.path.join(OUT, f"{k}_daily.csv"), header=["ret"])
        print(k, r["is"], r["wf_full"], r["last90"], flush=True)

    M = pd.read_pickle(os.path.join(OUT, "neff_daily_is.pkl"))
    for f in ("H19", "H20", "H21"):
        dd = pd.read_csv(os.path.join(OUT, f"{f}_daily.csv"), index_col=0, parse_dates=True).iloc[:, 0]
        M[f"5hf|{f}"] = dd.reindex(M.index).fillna(0.0)
    for k, r in res["hyp"].items():
        M[f"6|{k}"] = r["_d_is"].reindex(M.index).fillna(0.0)
    C = M.corr().fillna(0.0)
    n_cmp = int(len(set(NE.clusters(C, "complete"))))
    res["n_eff_complete_hf_145"] = n_cmp
    res["sr0_annual"] = {str(n): round(NE.sr0_daily(len(M), n) * math.sqrt(365), 3) for n in (N_TOTAL, n_cmp)}
    for r in res["hyp"].values():
        d = r.pop("_d_is")
        r["dsr_neff_hf_ref"] = round(NE.dsr_v11(d, n_cmp), 3)
        r.pop("dsr_n140", None)
    json.dump(res, open(os.path.join(OUT, "results_6.json"), "w"), indent=1, default=str)
    print(json.dumps(res, indent=1, default=str))


if __name__ == "__main__":
    try:
        main()
        open(os.path.join(OUT, "DONE_6"), "w").write("ok " + pd.Timestamp.now("UTC").isoformat())
    except Exception:  # noqa: BLE001
        open(os.path.join(OUT, "DONE_6"), "w").write("FAIL\n" + traceback.format_exc())
        raise
