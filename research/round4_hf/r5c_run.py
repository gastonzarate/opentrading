"""Ronda 5C · opciones de Deribit: D1-D6 de PREREG_5C_deribit.md (24 variantes, N acumulado 633). @quant.

    ~/.cache/opentrading_round4/venv/bin/python research/round4_hf/r5c_run.py

Requiere r5c_fetch.py. Misma mecánica que r5a_run.py: variante por Sharpe IS (hasta 2026-05-31), escribe
out/r5c_IS_frozen.json y recién entonces calcula el OOS. Salida: out/results_5C.json, out/daily_5C_<id>_IS.csv, out/DONE_5C.
"""
import json
import os
import traceback

import numpy as np
import pandas as pd
from scipy.stats import norm

import hf_lib as L
import r5a_run as A
import run_round4b as R4B

OUT = A.OUT
R5C = os.path.expanduser("~/.cache/opentrading_round4/r5c")
N_TOTAL, N_ROUND = 633, 24  # 569 + 20 (6B) + 24 (5C) + 20 (6C, corrida antes)
IS_END = A.IS_END
z = A.z
sig_from = A.sig_from
CUR_OF = {"BTCUSDT": "BTC", "ETHUSDT": "ETH"}  # el resto usa BTC


def _feat(cur, idx):
    o = pd.read_pickle(os.path.join(R5C, f"opt_{cur}.pkl")).drop_duplicates()
    p = o["inst"].str.split("-", expand=True)
    o["K"] = p[2].astype(float)
    o["call"] = p[3] == "C"
    exp = pd.to_datetime(p[1], format="%d%b%y") + pd.Timedelta(hours=8)
    t = pd.to_datetime(o["ts"], unit="ms")
    o["T"] = (exp - t).dt.total_seconds() / (365 * 86400)
    o = o[(o["T"] > 0.5 / 365) & (o["iv"] > 1) & (o["iv"] < 400)].copy()
    sig = o["iv"] / 100
    d1 = (np.log(o["idx"] / o["K"]) + 0.5 * sig ** 2 * o["T"]) / (sig * np.sqrt(o["T"]))
    o["delta"] = np.where(o["call"], norm.cdf(d1), norm.cdf(d1) - 1)
    o["days"] = o["T"] * 365
    o["h"] = pd.to_datetime(o["ts"], unit="ms").dt.floor("h")
    prem = o["price"] * o["amount"] * o["idx"]
    o["flow"] = prem * np.where(o["buy"], 1, -1) * np.where(o["call"], 1, -1)
    ad = o["delta"].abs()

    def med(mask, min_n=3):
        g = o[mask].groupby("h")["iv"]
        m, n = g.median(), g.size()
        return m[n >= min_n]

    atm30 = med((ad >= 0.4) & (ad <= 0.6) & o["days"].between(20, 45))
    atm_s = med((ad >= 0.4) & (ad <= 0.6) & o["days"].between(1, 10))
    c25 = med(o["call"] & o["delta"].between(0.15, 0.35) & o["days"].between(14, 60))
    p25 = med(~o["call"] & o["delta"].between(-0.35, -0.15) & o["days"].between(14, 60))
    f = pd.DataFrame({"atm30": atm30, "atm_s": atm_s, "c25": c25, "p25": p25}).reindex(idx).ffill(limit=6)
    f["rr25"] = f["c25"] - f["p25"]
    f["term"] = f["atm_s"] - f["atm30"]
    f["flow"] = o.groupby("h")["flow"].sum().reindex(idx).fillna(0)
    dv = pd.read_pickle(os.path.join(R5C, f"dvol_{cur}.pkl"))["dvol"]
    f["dvol"] = dv[~dv.index.duplicated()].reindex(idx).ffill(limit=6)
    return f


def load():
    raw = L.load()
    D = {"funding": raw["funding"], "h1": {}, "opt": {}}
    for s in L.PAIRS:
        D["h1"][s] = L.resample(raw["k15"][s], "1h")
    for cur, s in (("BTC", "BTCUSDT"), ("ETH", "ETHUSDT")):
        D["opt"][cur] = _feat(cur, D["h1"][s].index)
    return D


def F(D, s):
    f = D["opt"][CUR_OF.get(s, "BTC")].reindex(D["h1"][s].index)
    return f


# ------------------------------------------------------------------ hipótesis (p = variante, sc = escala ±20 %)
def d1(D, s, p, sc=1.0):
    k, hold = p
    c = D["h1"][s]["close"]
    rv = np.log(c).diff().rolling(168, min_periods=120).std() * np.sqrt(8760) * 100
    zz = z(F(D, s)["dvol"] - rv)
    return sig_from(zz >= k * sc, zz <= -k * sc), hold


def d2(D, s, p, sc=1.0):
    k, hold = p
    dv = F(D, s)["dvol"]
    zz = z(dv - dv.shift(24))
    return sig_from(zz >= k * sc, pd.Series(False, index=zz.index)), hold


def d3(D, s, p, sc=1.0):
    k, mode = p
    zz = z(F(D, s)["rr25"])
    up, dn = zz >= k * sc, zz <= -k * sc
    return (sig_from(up, dn) if mode == "follow" else sig_from(dn, up)), 24


def d4(D, s, p, sc=1.0):
    k, hold = p
    rr = F(D, s)["rr25"]
    zz = z(rr - rr.shift(24))
    return sig_from(zz >= k * sc, zz <= -k * sc), hold


def d5(D, s, p, sc=1.0):
    k, hold = p
    zz = z(F(D, s)["term"])
    return sig_from(zz >= k * sc, zz <= -k * sc), hold


def d6(D, s, p, sc=1.0):
    k, hold = p
    zz = z(F(D, s)["flow"].rolling(4).sum())
    return sig_from(zz >= k * sc, zz <= -k * sc), hold


START = "2021-04-01"
HYP = {
    "D1": (d1, [(1.5, 24), (1.5, 72), (2.0, 24), (2.0, 72)], START, "h1"),
    "D2": (d2, [(2.0, 24), (2.0, 72), (2.5, 24), (2.5, 72)], START, "h1"),
    "D3": (d3, [(1.5, "follow"), (1.5, "contra"), (2.0, "follow"), (2.0, "contra")], START, "h1"),
    "D4": (d4, [(1.5, 12), (1.5, 24), (2.0, 12), (2.0, 24)], START, "h1"),
    "D5": (d5, [(1.5, 24), (1.5, 72), (2.0, 24), (2.0, 72)], START, "h1"),
    "D6": (d6, [(2.0, 4), (2.0, 12), (2.5, 4), (2.5, 12)], START, "h1"),
}


def main():
    D = load()
    cov = {c: {k: round(float(D["opt"][c][k].notna().mean()), 3) for k in ("atm30", "atm_s", "rr25", "dvol")} for c in D["opt"]}
    print("cobertura", cov, flush=True)
    e6 = pd.read_csv(R4B.E6, index_col=0, parse_dates=True).iloc[:, 0]
    btc_d = L.resample(L.load()["k15"]["BTCUSDT"], "1D")["close"]
    bull = (btc_d > btc_d.rolling(200).mean()).shift(1).fillna(False)
    end = D["h1"]["BTCUSDT"].index[-1].normalize() - pd.Timedelta("1D")
    res = {"n_total": N_TOTAL, "cost_rt": L.COST, "data_end": str(end.date()), "coverage": cov, "hyp": {}}
    frozen, fulls = {}, {}
    for h, (fn, grid, start, tf) in HYP.items():
        start = pd.Timestamp(start)
        rows = []
        for p in grid:
            full = A.run_variant(D, fn, p, tf, start)
            it = full[full["t_in"] < L.OOS_START].reset_index(drop=True) if len(full) else full
            rows.append({"params": list(p), "_full": full, "_t": it})
        ds = [A.stats(r["_t"], start, IS_END) if len(r["_t"]) else (None, {"trades": 0, "sharpe": -9}) for r in rows]
        j = int(np.argmax([x[1]["sharpe"] for x in ds]))
        d, st = ds[j]
        r = {"best": rows[j]["params"], "grid": [{"params": rr["params"], **x[1]} for rr, x in zip(rows, ds)], "is": st}
        if d is not None:
            ok_rows = [rr for rr in rows if len(rr["_t"])]
            wt, segs = R4B.walk_forward(ok_rows, IS_END + pd.Timedelta("1D"), first=start + pd.Timedelta(days=730))
            wd = L.daily_series(wt, start=start + pd.Timedelta(days=730), end=IS_END)
            r["wf"] = {"sharpe": round(L.sharpe(wd), 3), "pnl_pct": round(float(wd.sum() * 100), 2),
                       "trades": int(len(wt)), "segs": [x["params"] for x in segs]}
            r[f"dsr_v2_N{N_TOTAL}"] = A.VD.dsr(d, N_TOTAL)
            r[f"dsr_v2_N{N_ROUND}"] = A.VD.dsr(d, N_ROUND)
            o = e6.reindex(d.index).fillna(0)
            m = (d != 0) | (o != 0)
            r["corr_e6"] = round(float(d[m].corr(o[m])), 3) if m.sum() > 30 else None
            bm = bull.reindex(d.index).fillna(False).astype(bool)
            r["pnl_bull_pct"], r["pnl_bear_pct"] = round(float(d[bm].sum() * 100), 2), round(float(d[~bm].sum() * 100), 2)
            r["x2_pnl_pct"] = round(float(L.daily_series(rows[j]["_t"], start=start, end=IS_END, cost_mult=2).sum() * 100), 2)
            r["top5_days_pct"] = round(float(d.nlargest(5).sum() * 100), 2)
            r["pnl_by_year_pct"] = {int(y): round(float(v * 100), 2) for y, v in d.groupby(d.index.year).sum().items()}
            rob = {}
            for sc in (0.8, 1.2):
                tt = A.run_variant(D, fn, tuple(rows[j]["params"]), tf, start, sc)
                tt = tt[tt["t_in"] < L.OOS_START] if len(tt) else tt
                rob[str(sc)] = A.stats(tt, start, IS_END)[1] if len(tt) else {"trades": 0}
            r["robust_pm20"] = rob
            d.to_csv(os.path.join(OUT, f"daily_5C_{h}_IS.csv"), header=["pnl"])
        fulls[h] = rows[j]["_full"]
        frozen[h] = rows[j]["params"]
        res["hyp"][h] = r
        print(h, r["best"], st, r.get("wf"), (r.get(f"dsr_v2_N{N_TOTAL}") or {}).get("dsr"), flush=True)
    json.dump({"frozen_at": pd.Timestamp.now("UTC").isoformat(), "variants": frozen},
              open(os.path.join(OUT, "r5c_IS_frozen.json"), "w"), indent=1)
    # --- OOS (sellado hasta aquí)
    for h, full in fulls.items():
        oos = full[full["t_in"] >= L.OOS_START] if len(full) else full
        res["hyp"][h]["oos"] = A.stats(oos, L.OOS_START, end)[1] if len(oos) else {"trades": 0}
    json.dump(res, open(os.path.join(OUT, "results_5C.json"), "w"), indent=1, default=str)


if __name__ == "__main__":
    try:
        main()
        open(os.path.join(OUT, "DONE_5C"), "w").write("ok " + pd.Timestamp.now("UTC").isoformat())
    except Exception:  # noqa: BLE001
        open(os.path.join(OUT, "DONE_5C"), "w").write("FAIL\n" + traceback.format_exc())
        raise
