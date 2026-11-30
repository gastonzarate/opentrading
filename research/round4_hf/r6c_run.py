"""Ronda 6C · eventos macro CPI / NFP / FOMC: E1-E5 de PREREG_6C_macro.md (20 variantes). @quant.

    ~/.cache/opentrading_round4/venv/bin/python research/round4_hf/r6c_run.py

Calendarios en caché (~/.cache/opentrading-research/data): ALFRED (PAYEMS, CPIAUCNS) y fed/fomc. Misma mecánica que
r6b_run.py: variante por Sharpe IS (hasta 2026-05-31), escribe out/r6c_IS_frozen.json y recién entonces calcula el OOS.
Control placebo (no suma a N): la variante elegida a la misma hora en días hábiles sin evento.
Salida: out/results_6C.json, out/daily_6C_<id>_IS.csv, out/DONE_6C. N_TOTAL por entorno; por defecto 633.
"""
import json
import os
import traceback

import numpy as np
import pandas as pd
from scipy import stats as SS

import hf_lib as L
import r5a_run as A
import run_round4b as R4B

OUT = A.OUT
CAL = os.path.expanduser("~/.cache/opentrading-research/data")
N_TOTAL, N_ROUND = int(os.environ.get("N_TOTAL", 633)), 20
IS_END = A.IS_END
Q = pd.Timedelta("15min")
ET = "America/New_York"
ALTS = ("ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT", "DOGEUSDT")


def _dedupe(d, kind):
    """Igual que round3 macro_cal.dedupe_month: NFP viernes primero; CPI la última vintage del mes."""
    g = pd.DataFrame({"d": pd.to_datetime(d)})
    g = g[g["d"].dt.dayofweek < 5]
    g["m"] = g["d"].dt.to_period("M")
    if kind == "nfp":
        g["fri"] = g["d"].dt.dayofweek == 4
        out = g.sort_values(["m", "fri", "d"], ascending=[True, False, True]).groupby("m").head(1)["d"]
    else:
        out = g.sort_values(["m", "d"]).groupby("m").tail(1)["d"]
    return sorted(out)


def _at_0830(days):
    t = (pd.DatetimeIndex(days) + pd.Timedelta("8h30m")).tz_localize(ET).tz_convert("UTC").tz_localize(None)
    return pd.DatetimeIndex(t)


def calendars():
    nfp = _dedupe(pd.read_parquet(os.path.join(CAL, "alfred_cal/PAYEMS.parquet"))["date"], "nfp")
    cpi = _dedupe(pd.read_parquet(os.path.join(CAL, "alfred_cal/CPIAUCNS.parquet"))["date"], "cpi")
    f = pd.read_parquet(os.path.join(CAL, "fed/fomc/meetings-from-2017.parquet"))
    f = f[(f["kind"] == "scheduled") & f["announce_at"].notna()]
    fomc = pd.DatetimeIndex(pd.to_datetime(f["announce_at"]).dt.tz_convert("UTC").dt.tz_localize(None))
    ev = {"nfp": _at_0830(nfp), "cpi": _at_0830(cpi), "fomc": fomc}
    ev = {k: v[(v >= pd.Timestamp("2021-01-01")) & (v <= pd.Timestamp.now())] for k, v in ev.items()}
    ev["all"] = ev["nfp"].union(ev["cpi"]).union(ev["fomc"])
    # placebo: días hábiles sin evento del mismo tipo, a la misma hora
    bd = pd.bdate_range("2021-01-01", pd.Timestamp.now().normalize())
    ev_days = set(ev["nfp"].normalize()) | set(ev["cpi"].normalize())
    pl_0830 = _at_0830([d for d in bd if d not in ev_days and d not in set(ev["fomc"].normalize())])
    fd = set(ev["fomc"].normalize())
    wed = [d for d in bd if d.dayofweek == 2 and d not in fd and d not in ev_days]
    pl_f = pd.DatetimeIndex((pd.DatetimeIndex(wed) + pd.Timedelta("14h")).tz_localize(ET).tz_convert("UTC").tz_localize(None))
    ev["placebo"] = {"nfp": pl_0830, "cpi": pl_0830, "all": pl_0830, "fomc": pl_f}
    return ev


def load():
    raw = L.load()
    D = {"funding": raw["funding"], "m15": {}, "sig30": {}}
    for s in L.PAIRS:
        k = raw["k15"][s]
        D["m15"][s] = k
        D["sig30"][s] = k["close"].pct_change(2).rolling(2880, min_periods=1440).std().shift(1)
    D["ev"] = calendars()
    D["placebo"] = False
    return D


def _events(D, kind):
    return D["ev"]["placebo"][kind] if D["placebo"] else D["ev"][kind]


def _jump(D, s, T, w):
    """(i1, J, z): i1 = índice de la última barra de la ventana (decisión a su cierre)."""
    bars = D["m15"][s]
    idx = bars.index
    i0, i1 = idx.get_indexer([T, T + w - Q])
    if i0 < 0 or i1 < 0:
        return None
    J = bars["close"].iat[i1] / bars["open"].iat[i0] - 1
    sg = D["sig30"][s].iat[i0]
    return i1, J, (J / sg if sg and np.isfinite(sg) and sg > 0 else np.nan)


def _hb(hours, sc=1.0):
    return max(1, int(round(hours * 4 * sc)))


# ------------------------------------------------------------------ hipótesis (p = variante, sc = escala ±20 %)
def e1(D, s, p, sc=1.0):
    k, hold = p
    sig = np.zeros(len(D["m15"][s]), dtype=int)
    for T in _events(D, "nfp"):
        r = _jump(D, s, T, 2 * Q)
        if r and np.isfinite(r[2]):
            if r[2] >= k * sc:
                sig[r[0]] = -1
            elif r[2] <= -k * sc:
                sig[r[0]] = 1
    return sig, _hb(hold)


def e2(D, s, p, sc=1.0):
    wmin, hold = p
    sig = np.zeros(len(D["m15"][s]), dtype=int)
    for T in _events(D, "fomc"):
        r = _jump(D, s, T, pd.Timedelta(minutes=wmin))
        if r and r[1] != 0:
            sig[r[0]] = 1 if r[1] > 0 else -1
    return sig, _hb(hold, sc)  # sin umbral: ±20 % sobre la salida


def e3(D, s, p, sc=1.0):
    h_in, exit_off = p  # horas antes de T; salida relativa a T en minutos
    bars = D["m15"][s]
    idx = bars.index
    n = len(bars)
    sig = np.zeros(n, dtype=int)
    hold = np.zeros(n, dtype=int)
    for T in _events(D, "cpi"):
        te = (T - pd.Timedelta(hours=h_in * sc)).floor("15min")
        x = T + pd.Timedelta(minutes=exit_off)
        i = idx.get_indexer([te - Q])[0]
        if i < 0:
            continue
        sig[i] = 1
        hold[i] = int((x - te) / Q)
    return sig, hold


def e4(D, s, p, sc=1.0):
    k, hold = p
    sig = np.zeros(len(D["m15"][s]), dtype=int)
    kk = k * sc
    for T in _events(D, "cpi"):
        r = _jump(D, s, T, Q)
        if r and np.isfinite(r[2]) and r[1] != 0:
            if k == 0:
                sig[r[0]] = 1 if r[1] > 0 else -1
            elif r[2] >= kk:
                sig[r[0]] = 1
            elif r[2] <= -kk:
                sig[r[0]] = -1
    return sig, _hb(hold, sc if k == 0 else 1.0)  # k = 0: ±20 % sobre la salida


def e5(D, s, p, sc=1.0):
    if s not in ALTS:
        return None, 0
    k, hold = p
    sig = np.zeros(len(D["m15"][s]), dtype=int)
    for T in _events(D, "all"):
        rb, ra = _jump(D, "BTCUSDT", T, 2 * Q), _jump(D, s, T, 2 * Q)
        if not rb or not ra or not np.isfinite(rb[2]) or not np.isfinite(ra[2]):
            continue
        zb = rb[2]
        if abs(zb) >= k * sc:
            side = 1 if zb > 0 else -1
            if side * ra[2] < abs(zb) / 2:
                sig[ra[0]] = side
    return sig, _hb(hold)


S21 = "2021-04-01"
HYP = {
    "E1": (e1, [(1.0, 4), (1.0, 8), (2.0, 4), (2.0, 8)], S21, "m15", "nfp"),
    "E2": (e2, [(30, 4), (30, 24), (60, 4), (60, 24)], S21, "m15", "fomc"),
    "E3": (e3, [(24, -15), (24, 120), (8, -15), (8, 120)], S21, "m15", "cpi"),
    "E4": (e4, [(0.0, 24), (0.0, 48), (1.5, 24), (1.5, 48)], S21, "m15", "cpi"),
    "E5": (e5, [(1.5, 1), (1.5, 4), (2.5, 1), (2.5, 4)], S21, "m15", "all"),
}


def main():
    D = load()
    cal = {k: int(len(v)) for k, v in D["ev"].items() if k != "placebo"}
    print("eventos", cal, flush=True)
    e6 = pd.read_csv(R4B.E6, index_col=0, parse_dates=True).iloc[:, 0]
    btc_d = L.resample(D["m15"]["BTCUSDT"], "1D")["close"]
    bull = (btc_d > btc_d.rolling(200).mean()).shift(1).fillna(False)
    end = D["m15"]["BTCUSDT"].index[-1].normalize() - pd.Timedelta("1D")
    res = {"n_total": N_TOTAL, "cost_rt": L.COST, "data_end": str(end.date()), "events": cal, "hyp": {}}
    frozen, fulls = {}, {}
    for h, (fn, grid, start, tf, kind) in HYP.items():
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
            t_ev = rows[j]["_t"]
            r["t_stat_net"] = round(float(SS.ttest_1samp(t_ev["net"], 0).statistic), 2) if len(t_ev) > 2 else None
            rob = {}
            for sc in (0.8, 1.2):
                tt = A.run_variant(D, fn, tuple(rows[j]["params"]), tf, start, sc)
                tt = tt[tt["t_in"] < L.OOS_START] if len(tt) else tt
                rob[str(sc)] = A.stats(tt, start, IS_END)[1] if len(tt) else {"trades": 0}
            r["robust_pm20"] = rob
            # placebo (no suma a N)
            D["placebo"] = True
            tp = A.run_variant(D, fn, tuple(rows[j]["params"]), tf, start)
            D["placebo"] = False
            tp = tp[tp["t_in"] < L.OOS_START] if len(tp) else tp
            if len(tp) > 2 and len(t_ev) > 2:
                w = SS.ttest_ind(t_ev["net"], tp["net"], equal_var=False, alternative="greater")
                r["placebo"] = {"trades": int(len(tp)), "net_pct": round(float(tp["net"].mean() * 100), 4),
                                "p_event_gt_placebo": round(float(w.pvalue), 4)}
            else:
                r["placebo"] = {"trades": int(len(tp))}
            d.to_csv(os.path.join(OUT, f"daily_6C_{h}_IS.csv"), header=["pnl"])
        fulls[h] = rows[j]["_full"]
        frozen[h] = rows[j]["params"]
        res["hyp"][h] = r
        print(h, r["best"], st, r.get("wf"), (r.get(f"dsr_v2_N{N_TOTAL}") or {}).get("dsr"), r.get("placebo"), flush=True)
    json.dump({"frozen_at": pd.Timestamp.now("UTC").isoformat(), "variants": frozen},
              open(os.path.join(OUT, "r6c_IS_frozen.json"), "w"), indent=1)
    # --- OOS (sellado hasta aquí)
    for h, full in fulls.items():
        oos = full[full["t_in"] >= L.OOS_START] if len(full) else full
        res["hyp"][h]["oos"] = A.stats(oos, L.OOS_START, end)[1] if len(oos) else {"trades": 0}
    json.dump(res, open(os.path.join(OUT, "results_6C.json"), "w"), indent=1, default=str)


if __name__ == "__main__":
    try:
        main()
        open(os.path.join(OUT, "DONE_6C"), "w").write("ok " + pd.Timestamp.now("UTC").isoformat())
    except Exception:  # noqa: BLE001
        open(os.path.join(OUT, "DONE_6C"), "w").write("FAIL\n" + traceback.format_exc())
        raise
