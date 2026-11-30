"""Ronda 5A (T-40) · microestructura: M1-M8 de PREREG_5A.md (32 variantes, N acumulado 542). @quant.

    ~/.cache/opentrading_round4/venv/bin/python research/round4_hf/r5a_run.py

Requiere r5a_fetch.py. Elige variante por Sharpe IS (hasta 2026-05-31), escribe out/r5a_IS_frozen.json y recién
entonces calcula el OOS (desde 2026-06-01). Salida: out/results_5A.json, out/daily_5A_<id>.csv, out/DONE_5A.
"""
import importlib.util
import json
import os
import traceback

import numpy as np
import pandas as pd

import hf_lib as L
import run_round4 as R4
import run_round4b as R4B

OUT = R4.OUT
R5A = os.path.expanduser("~/.cache/opentrading_round4/r5a")
N_TOTAL = 542
IS_END = L.OOS_START - pd.Timedelta("1D")
ZW = 720  # 30 días de barras 1 h

_spec = importlib.util.spec_from_file_location(
    "vdsr", "/Users/gaston/Documents/Code/opentrading/research/validation/dsr.py")
VD = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(VD)


def z(x, w=ZW):
    return (x - x.rolling(w, min_periods=w // 3).mean()) / x.rolling(w, min_periods=w // 3).std()


def right_last(s, rule):
    """Valor vigente al cierre de cada barra, etiquetado con la apertura (como las klines)."""
    o = s.resample(rule, label="right", closed="right").last()
    o.index = o.index - pd.Timedelta(rule)
    return o


def load():
    raw = L.load()
    D = {"funding": raw["funding"], "h1": {}, "m15": {}, "dep": {}, "met1": {}, "met15": {}, "spot": {}}
    for s in L.PAIRS:
        h1 = L.resample(raw["k15"][s], "1h")
        D["h1"][s] = h1
        D["m15"][s] = raw["k15"][s]
        dep = pd.read_pickle(os.path.join(R5A, f"depth_{s}.pkl"))
        agg = {c: "mean" for c in dep.columns if c.startswith("d")}
        agg["tot1_min"] = "min"
        D["dep"][s] = dep.resample("1h").agg(agg).reindex(h1.index)
        met = pd.read_pickle(os.path.join(R5A, f"metrics_{s}.pkl")).astype(float)
        D["met1"][s] = right_last(met, "1h").reindex(h1.index)
        D["met15"][s] = right_last(met["sum_open_interest"], "15min").reindex(D["m15"][s].index)
        sp = pd.read_pickle(os.path.join(R5A, f"spot_{s}.pkl"))
        D["spot"][s] = sp.resample("1h").agg({"volume": "sum", "taker_buy": "sum"}).reindex(h1.index)
    return D


def sig_from(long_c, short_c):
    return np.where(long_c.fillna(False), 1, np.where(short_c.fillna(False), -1, 0))


# ------------------------------------------------------------------ hipótesis (p = variante, s = escala ±20 %)
def m1(D, s, p, sc=1.0):
    band, k = p
    d = D["dep"][s]
    b, a = d.get(f"d-{band:.1f}"), d.get(f"d+{band:.1f}")
    if b is None:
        return None, 4
    zz = z((b - a) / (b + a))
    return sig_from(zz >= k * sc, zz <= -k * sc), 4


def m2(D, s, p, sc=1.0):
    k, hold = p
    d, c = D["dep"][s], D["h1"][s]["close"]
    obi = (d["d-1.0"] - d["d+1.0"]) / (d["d-1.0"] + d["d+1.0"])
    zz = z(obi - obi.shift(4))
    r4 = c / c.shift(4) - 1
    quiet = r4.abs() < 0.5 * sc * r4.rolling(ZW, min_periods=ZW // 3).std()
    return sig_from((zz >= k * sc) & quiet, (zz <= -k * sc) & quiet), hold


def m3(D, s, p, sc=1.0):
    q, mode = p
    d, h = D["dep"][s], D["h1"][s]
    thin = d["tot1_min"] < d["tot1_min"].rolling(ZW, min_periods=ZW // 3).quantile(min(0.99, q * sc))
    r1 = h["close"] / h["open"] - 1
    sgn = 1 if mode == "mom" else -1
    return sig_from(thin & (sgn * r1 > 0), thin & (sgn * r1 < 0)), 4


def m4(D, s, p, sc=1.0):
    k, lag = p
    m = D["met1"][s]
    zt = z(m["sum_toptrader_long_short_ratio"] - m["sum_toptrader_long_short_ratio"].shift(lag))
    za = z(m["count_long_short_ratio"] - m["count_long_short_ratio"].shift(lag))
    k = k * sc
    return sig_from((zt >= k) & (za <= -k), (zt <= -k) & (za >= k)), 8


def m5(D, s, p, sc=1.0):
    k, hold = p
    sp, h = D["spot"][s], D["h1"][s]
    rs = sp["taker_buy"].rolling(4).sum() / sp["volume"].rolling(4).sum()
    rp = h["taker_buy"].rolling(4).sum() / h["volume"].rolling(4).sum()
    zz = z(rs - rp)
    return sig_from(zz >= k * sc, zz <= -k * sc), hold


def m6(D, s, p, sc=1.0):
    w, k = p
    h = D["h1"][s]
    delta = (2 * h["taker_buy"] - h["volume"]).rolling(w).sum() / h["volume"].rolling(w).sum()
    zz = z(delta)
    rw = h["close"] / h["close"].shift(w) - 1
    k = k * sc
    return sig_from((zz <= -k) & (rw >= 0), (zz >= k) & (rw <= 0)), 4


def m7(D, s, p, sc=1.0):
    x, y = p
    b, oi = D["m15"][s], D["met15"][s]
    doi = oi / oi.shift(1) - 1
    r = b["close"] / b["open"] - 1
    sd = r.rolling(2880, min_periods=960).std()
    casc = doi <= -x * sc
    return sig_from(casc & (r <= -y * sc * sd), casc & (r >= y * sc * sd)), 16


def m8(D, s, p, sc=1.0):
    r, both = p
    d, h = D["dep"][s], D["h1"][s]
    ret = h["close"] / h["open"] - 1
    sd = ret.rolling(ZW, min_periods=ZW // 3).std()
    shock = ret.shift(1)
    big = shock.abs() >= 3 * sc * sd.shift(1)
    down, up = big & (shock < 0), big & (shock > 0)
    bid_ok = d["d-1.0"] >= r * sc * d["d-1.0"].shift(2)
    ask_ok = d["d+1.0"] >= r * sc * d["d+1.0"].shift(2)
    lc, sc_ = down & bid_ok, up & ask_ok
    if both:
        lc, sc_ = lc | (up & ~ask_ok), sc_ | (down & ~bid_ok)
    return sig_from(lc, sc_), 4


HYP = {
    "M1": (m1, [(0.2, 2.0), (0.2, 2.5), (1.0, 2.0), (1.0, 2.5)], "2023-01-01", "h1"),
    "M2": (m2, [(2.0, 4), (2.0, 12), (2.5, 4), (2.5, 12)], "2023-01-01", "h1"),
    "M3": (m3, [(0.05, "mom"), (0.05, "rev"), (0.10, "mom"), (0.10, "rev")], "2023-01-01", "h1"),
    "M4": (m4, [(1.0, 24), (1.0, 72), (1.5, 24), (1.5, 72)], "2021-01-01", "h1"),
    "M5": (m5, [(2.0, 4), (2.0, 12), (2.5, 4), (2.5, 12)], "2021-01-01", "h1"),
    "M6": (m6, [(4, 2.0), (4, 2.5), (12, 2.0), (12, 2.5)], "2021-01-01", "h1"),
    "M7": (m7, [(0.015, 3), (0.015, 5), (0.03, 3), (0.03, 5)], "2021-01-01", "m15"),
    "M8": (m8, [(0.8, False), (0.8, True), (1.0, False), (1.0, True)], "2023-01-01", "h1"),
}


def run_variant(D, fn, p, tf, start, sc=1.0):
    parts = []
    for s in L.PAIRS:
        sig, hold = fn(D, s, p, sc)
        if sig is None:
            continue
        bars = D[tf][s]
        sig = np.where(bars.index >= start, sig, 0)
        t = L.trades_from_signals(bars, sig, hold, D["funding"][s])
        t["pair"] = s
        parts.append(t)
    t = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()
    return t


def stats(t, start, end):
    d = L.daily_series(t, start=start, end=end)
    weeks = (d.index[-1] - d.index[0]).days / 7
    mid = start + (end - start) / 2
    return d, {"trades": int(len(t)), "ops_week": round(len(t) / weeks, 2),
               "gross_pct": round(float(t["gross"].mean() * 100), 4) if len(t) else None,
               "net_pct": round(float(t["net"].mean() * 100), 4) if len(t) else None,
               "pnl_pct": round(float(d.sum() * 100), 2), "sharpe": round(L.sharpe(d), 3),
               "maxdd_pct": round(L.max_dd(d) * 100, 2),
               "h1_pnl": round(float(d[d.index < mid].sum() * 100), 2),
               "h2_pnl": round(float(d[d.index >= mid].sum() * 100), 2)}


def main():
    D = load()
    e6 = pd.read_csv(R4B.E6, index_col=0, parse_dates=True).iloc[:, 0]
    btc_d = L.resample(D["m15"]["BTCUSDT"], "1D")["close"]
    bull = (btc_d > btc_d.rolling(200).mean()).shift(1).fillna(False)
    end = D["h1"]["BTCUSDT"].index[-1].normalize() - pd.Timedelta("1D")
    res, frozen, fulls = {"n_total": N_TOTAL, "cost_rt": L.COST, "data_end": str(end.date()), "hyp": {}}, {}, {}
    for h, (fn, grid, start, tf) in HYP.items():
        start = pd.Timestamp(start)
        rows = []
        for p in grid:
            full = run_variant(D, fn, p, tf, start)
            it = full[full["t_in"] < L.OOS_START].reset_index(drop=True) if len(full) else full
            rows.append({"params": list(p), "_full": full, "_t": it})
        ds = [stats(r["_t"], start, IS_END) if len(r["_t"]) else (None, {"trades": 0, "sharpe": -9}) for r in rows]
        sh = [x[1]["sharpe"] for x in ds]
        j = int(np.argmax(sh))
        d, st = ds[j]
        r = {"best": rows[j]["params"], "grid": [{"params": rr["params"], **x[1]} for rr, x in zip(rows, ds)], "is": st}
        if d is not None:
            ok_rows = [rr for rr in rows if len(rr["_t"])]
            wt, segs = R4B.walk_forward(ok_rows, IS_END + pd.Timedelta("1D"), first=start + pd.Timedelta(days=730))
            wd = L.daily_series(wt, start=start + pd.Timedelta(days=730), end=IS_END)
            r["wf"] = {"sharpe": round(L.sharpe(wd), 3), "pnl_pct": round(float(wd.sum() * 100), 2),
                       "trades": int(len(wt)), "segs": [x["params"] for x in segs]}
            r["dsr_v2_N542"] = VD.dsr(d, N_TOTAL)
            r["dsr_v2_N32"] = VD.dsr(d, 32)
            o = e6.reindex(d.index).fillna(0)
            m = (d != 0) | (o != 0)
            r["corr_e6"] = round(float(d[m].corr(o[m])), 3) if m.sum() > 30 else None
            bm = bull.reindex(d.index).fillna(False).astype(bool)
            r["pnl_bull_pct"], r["pnl_bear_pct"] = round(float(d[bm].sum() * 100), 2), round(float(d[~bm].sum() * 100), 2)
            r["x2_pnl_pct"] = round(float(L.daily_series(rows[j]["_t"], start=start, end=IS_END, cost_mult=2).sum() * 100), 2)
            rob = {}
            for sc in (0.8, 1.2):
                tt = run_variant(D, fn, tuple(rows[j]["params"]), tf, start, sc)
                tt = tt[tt["t_in"] < L.OOS_START] if len(tt) else tt
                rob[str(sc)] = stats(tt, start, IS_END)[1] if len(tt) else {"trades": 0}
            r["robust_pm20"] = rob
            d.to_csv(os.path.join(OUT, f"daily_5A_{h}_IS.csv"), header=["pnl"])
        fulls[h] = rows[j]["_full"]
        frozen[h] = rows[j]["params"]
        res["hyp"][h] = r
        print(h, r["best"], st, r.get("wf"), r.get("dsr_v2_N542", {}).get("dsr") if isinstance(r.get("dsr_v2_N542"), dict) else None, flush=True)
    json.dump({"frozen_at": pd.Timestamp.now("UTC").isoformat(), "variants": frozen},
              open(os.path.join(OUT, "r5a_IS_frozen.json"), "w"), indent=1)
    # --- OOS (sellado hasta aquí)
    for h, full in fulls.items():
        oos = full[full["t_in"] >= L.OOS_START] if len(full) else full
        if len(oos):
            do, so = stats(oos, L.OOS_START, end)
            res["hyp"][h]["oos"] = so
        else:
            res["hyp"][h]["oos"] = {"trades": 0}
    json.dump(res, open(os.path.join(OUT, "results_5A.json"), "w"), indent=1, default=str)


if __name__ == "__main__":
    try:
        main()
        open(os.path.join(OUT, "DONE_5A"), "w").write("ok " + pd.Timestamp.now("UTC").isoformat())
    except Exception:  # noqa: BLE001
        open(os.path.join(OUT, "DONE_5A"), "w").write("FAIL\n" + traceback.format_exc())
        raise
