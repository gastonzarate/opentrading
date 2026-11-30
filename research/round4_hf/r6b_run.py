"""Ronda 6B · base y funding entre exchanges: X1-X5 de PREREG_6B_crossvenue.md (20 variantes). @quant.

    ~/.cache/opentrading_round4/venv/bin/python research/round4_hf/r6b_run.py

Requiere r6b_fetch.py. Misma mecánica que r5c_run.py: variante por Sharpe IS (hasta 2026-05-31), escribe
out/r6b_IS_frozen.json y recién entonces calcula el OOS. Salida: out/results_6B.json, out/daily_6B_<id>_IS.csv, out/DONE_6B.
N_TOTAL se pasa por entorno (N_TOTAL=...) para usar el contador global vigente al correr; por defecto 613.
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
R6B = os.path.expanduser("~/.cache/opentrading_round4/r6b")
N_TOTAL, N_ROUND = int(os.environ.get("N_TOTAL", 613)), 20
IS_END = A.IS_END
z = A.z
sig_from = A.sig_from
H = pd.Timedelta("1h")


def _rate8(f):
    """Funding liquidado normalizado a 8 h según el intervalo real entre liquidaciones."""
    f = f[~f.index.duplicated()].sort_index()
    iv = (f.index.to_series().diff().dt.total_seconds() / 3600).clip(1, 8).fillna(8)
    return f * 8 / iv


def _asof(s, idx):
    """Último valor con timestamp <= cierre de la barra (idx + 1 h), etiquetado con la apertura."""
    s = s[~s.index.duplicated()].sort_index()
    v = s.reindex(s.index.union(idx + H)).ffill().reindex(idx + H)
    v.index = idx
    return v


def load():
    raw = L.load()
    D = {"funding": raw["funding"], "h1": {}, "x": {}}
    for s in L.PAIRS:
        h1 = L.resample(raw["k15"][s], "1h")
        D["h1"][s] = h1
        c = s.replace("USDT", "")
        idx = h1.index
        bk = pd.read_pickle(os.path.join(R6B, f"bybit_k1h_{c}.pkl"))["c"]
        bf = pd.read_pickle(os.path.join(R6B, f"bybit_fund_{c}.pkl"))["rate"]
        f = pd.DataFrame(index=idx)
        f["prem"] = h1["close"] / bk.reindex(idx) - 1  # mismas etiquetas de apertura; close de la misma hora
        f["fb"] = _asof(_rate8(raw["funding"][s]), idx)
        f["fy"] = _asof(_rate8(bf), idx)
        hp = os.path.join(R6B, f"hl_fund_{c}.pkl")
        hl = pd.read_pickle(hp) if os.path.exists(hp) else pd.DataFrame()
        if len(hl):
            hr = hl["rate"].rolling(8, min_periods=8).mean() * 8  # 8 h equivalente, últimas 8 liquidaciones
            f["fh"] = _asof(hr, idx)
            f["hprem"] = _asof(hl["premium"], idx)
        else:
            f["fh"] = np.nan
            f["hprem"] = np.nan
        D["x"][s] = f
    return D


# ------------------------------------------------------------------ hipótesis (p = variante, sc = escala ±20 %)
def x1(D, s, p, sc=1.0):
    k, hold = p
    zz = z(D["x"][s]["prem"])
    return sig_from(zz <= -k * sc, zz >= k * sc), hold


def x2(D, s, p, sc=1.0):
    k, hold = p
    f = D["x"][s]
    zz = z(f["fb"] - f["fy"])
    return sig_from(zz <= -k * sc, zz >= k * sc), hold


def x3(D, s, p, sc=1.0):
    k, hold = p
    f = D["x"][s]
    zz = z(f["fh"] - f["fb"])
    return sig_from(zz <= -k * sc, zz >= k * sc), hold


def x4(D, s, p, sc=1.0):
    k, hold = p
    zz = z(D["x"][s]["hprem"])
    return sig_from(zz <= -k * sc, zz >= k * sc), hold


def x5(D, s, p, sc=1.0):
    k, hold = p
    pr = D["x"][s]["prem"]
    zz = z(pr - pr.shift(1))
    return sig_from(zz <= -k * sc, zz >= k * sc), hold


S21, S23 = "2021-04-01", "2023-06-01"
HYP = {
    "X1": (x1, [(2.0, 4), (2.0, 24), (3.0, 4), (3.0, 24)], S21, "h1"),
    "X2": (x2, [(1.5, 24), (1.5, 72), (2.0, 24), (2.0, 72)], S21, "h1"),
    "X3": (x3, [(1.5, 24), (1.5, 72), (2.0, 24), (2.0, 72)], S23, "h1"),
    "X4": (x4, [(2.0, 8), (2.0, 24), (2.5, 8), (2.5, 24)], S23, "h1"),
    "X5": (x5, [(2.5, 1), (2.5, 4), (3.0, 1), (3.0, 4)], S21, "h1"),
}


def main():
    D = load()
    cov = {s: {k: round(float(D["x"][s][k].notna().mean()), 3) for k in D["x"][s].columns} for s in L.PAIRS}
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
            d.to_csv(os.path.join(OUT, f"daily_6B_{h}_IS.csv"), header=["pnl"])
        fulls[h] = rows[j]["_full"]
        frozen[h] = rows[j]["params"]
        res["hyp"][h] = r
        print(h, r["best"], st, r.get("wf"), (r.get(f"dsr_v2_N{N_TOTAL}") or {}).get("dsr"), flush=True)
    json.dump({"frozen_at": pd.Timestamp.now("UTC").isoformat(), "variants": frozen},
              open(os.path.join(OUT, "r6b_IS_frozen.json"), "w"), indent=1)
    # --- OOS (sellado hasta aquí)
    for h, full in fulls.items():
        oos = full[full["t_in"] >= L.OOS_START] if len(full) else full
        res["hyp"][h]["oos"] = A.stats(oos, L.OOS_START, end)[1] if len(oos) else {"trades": 0}
    json.dump(res, open(os.path.join(OUT, "results_6B.json"), "w"), indent=1, default=str)


if __name__ == "__main__":
    try:
        main()
        open(os.path.join(OUT, "DONE_6B"), "w").write("ok " + pd.Timestamp.now("UTC").isoformat())
    except Exception:  # noqa: BLE001
        open(os.path.join(OUT, "DONE_6B"), "w").write("FAIL\n" + traceback.format_exc())
        raise
