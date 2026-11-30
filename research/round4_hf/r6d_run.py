"""Ronda 6D · estacionalidad con mecanismo: S1-S5 de PREREG_6D_seasonal.md (20 variantes + adenda 1). @quant.

    ~/.cache/opentrading_round4/venv/bin/python research/round4_hf/r6d_run.py

Flujos ETF: tablas «all data» de Farside bajadas con el Chrome de la persona a ~/.cache/opentrading_round4/r6d/.
Misma mecánica que r6c_run.py: variante por Sharpe IS (hasta 2026-05-31), escribe out/r6d_IS_frozen.json y recién
entonces calcula el OOS. Placebos (no suman a N): semana desplazada + 50 réplicas con eventos movidos al azar.
Salida: out/results_6D.json, out/daily_6D_<id>_IS.csv, out/DONE_6D. N_TOTAL por entorno; por defecto 653.
"""
import json
import os
import sys
import traceback
from html.parser import HTMLParser

import numpy as np
import pandas as pd
from scipy import stats as SS

import hf_lib as L
import r5a_run as A
import run_round4b as R4B

OUT = A.OUT
ETF_DIR = os.path.expanduser("~/.cache/opentrading_round4/r6d")
N_TOTAL, N_ROUND = int(os.environ.get("N_TOTAL", 653)), 20
N_PLACEBO = int(os.environ.get("N_PLACEBO", 50))
IS_END = A.IS_END
Q = pd.Timedelta("15min")
H = pd.Timedelta("1h")
DAY = pd.Timedelta("1D")
SEED = 20261130


# ------------------------------------------------------------------ datos
class _P(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tables, self.row, self.cell = [], None, None

    def handle_starttag(self, t, a):
        if t == "table":
            self.tables.append([])
        elif t == "tr":
            self.row = []
        elif t in ("td", "th"):
            self.cell = ""

    def handle_endtag(self, t):
        if t in ("td", "th") and self.row is not None and self.cell is not None:
            self.row.append(self.cell.strip())
            self.cell = None
        elif t == "tr" and self.row is not None and self.tables:
            self.tables[-1].append(self.row)
            self.row = None

    def handle_data(self, d):
        if self.cell is not None:
            self.cell += d


def _num(x):
    x = x.replace(",", "").strip()
    if x in ("-", ""):
        return 0.0  # Farside deja vacío el día sin flujo
    return -float(x[1:-1]) if x.startswith("(") else float(x)


def farside(name):
    p = _P()
    p.feed(open(os.path.join(ETF_DIR, f"farside_{name}_all.html"), encoding="utf-8").read())
    tab = max(p.tables, key=len)
    rows = []
    for r in tab[1:]:
        try:
            d = pd.to_datetime(r[0], format="%d %b %Y")
        except ValueError:
            continue
        rows.append((d, _num(r[-1])))
    return pd.Series(dict(rows)).sort_index()


def load():
    raw = L.load()
    D = {"funding": raw["funding"], "m15": {}, "sig": {}, "shift": None}
    for s in L.PAIRS:
        D["m15"][s] = raw["k15"][s]
    D["etf"] = {"BTCUSDT": farside("btc"), "ETHUSDT": farside("eth")}
    end = raw["k15"]["BTCUSDT"].index[-1]
    st = pd.Timestamp("2021-01-01")
    me = pd.date_range(st, end, freq="ME")  # último día del mes
    fr = pd.date_range(st, end, freq="W-FRI")
    lastfri = pd.DatetimeIndex(pd.Series(fr).groupby(fr.to_period("M")).max().values)
    D["anch"] = {"me": me + pd.Timedelta("20h"), "fri8": fr + pd.Timedelta("8h"), "mfri8": lastfri + pd.Timedelta("8h"),
                 "fri0": fr, "d1330": pd.date_range(st, end.normalize(), freq="D") + pd.Timedelta("13h30m")}
    return D


def sigma(D, s, nb):
    k = (s, nb)
    if k not in D["sig"]:
        c = D["m15"][s]["close"]
        D["sig"][k] = c.pct_change(nb).rolling(2880, min_periods=1440).std().shift(1)
    return D["sig"][k]


def anchors(D, key, s=None):
    a = D["anch"][key]
    return D["shift"](key, a) if D["shift"] else a


def _ix(idx, t):
    return idx.get_indexer([t])[0]


def _place(sig, hold, idx, t_in, t_out, side):
    i = _ix(idx, t_in - Q)  # decisión al cierre de la barra anterior a la entrada
    if i < 0 or t_out <= t_in:
        return
    sig[i] = side
    hold[i] = int((t_out - t_in) / Q)


def _z(D, s, t0, nb):
    bars = D["m15"][s]
    idx = bars.index
    i0, i1 = _ix(idx, t0), _ix(idx, t0 + (nb - 1) * Q)
    if i0 < 0 or i1 < 0:
        return None
    r = bars["close"].iat[i1] / bars["open"].iat[i0] - 1
    sg = sigma(D, s, nb).iat[i1]
    return r / sg if sg and np.isfinite(sg) and sg > 0 else None


# ------------------------------------------------------------------ hipótesis (p = variante, sc = escala ±20 %)
def _blank(D, s):
    n = len(D["m15"][s])
    return np.zeros(n, dtype=int), np.zeros(n, dtype=int), D["m15"][s].index


def s1(D, s, p, sc=1.0):
    d_before, x_after = p
    sig, hold, idx = _blank(D, s)
    for T in anchors(D, "me"):
        t_in = T - d_before * DAY
        t_out = (t_in + (T + x_after * DAY - t_in) * sc).floor("15min")
        _place(sig, hold, idx, t_in, t_out, 1)
    return sig, hold


def s2(D, s, p, sc=1.0):
    which, k = p
    sig, hold, idx = _blank(D, s)
    for T in anchors(D, "fri8" if which == "all" else "mfri8"):
        z = _z(D, s, T, 16)
        if z is None:
            continue
        side = 1 if z >= k * sc else (-1 if z <= -k * sc else 0)
        if side:
            _place(sig, hold, idx, T + 4 * H, T + 28 * H, side)
    return sig, hold


def s3(D, s, p, sc=1.0):
    h_in, exit_ = p  # exit_: horas desde el viernes 00:00 (sáb 12:00 = 36; dom 22:00 = 70)
    sig, hold, idx = _blank(D, s)
    for T in anchors(D, "fri0"):
        t_in = T + h_in * H
        t_out = (t_in + (T + exit_ * H - t_in) * sc).floor("15min")
        _place(sig, hold, idx, t_in, t_out, 1)
    return sig, hold


def s4(D, s, p, sc=1.0):
    if s not in D["etf"]:
        return None, 0
    u, exit_h = p  # exit_h: horas desde 00:00 del día d (21 o 24 + 13,5)
    sig, hold, idx = _blank(D, s)
    f = D["etf"][s]
    if D["shift"]:
        f = D["shift"]("etf", f)
    dates = f.index
    for j in range(len(dates) - 1):
        v, d = f.iat[j], dates[j + 1]
        side = 1 if v >= u * sc else (-1 if v <= -u * sc else 0)
        if side:
            _place(sig, hold, idx, d + pd.Timedelta("13h30m"), d + exit_h * H, side)
    return sig, hold


def s5(D, s, p, sc=1.0):
    k, mode = p
    sig, hold, idx = _blank(D, s)
    for T in anchors(D, "d1330"):
        z = _z(D, s, T, 30)
        if z is None:
            continue
        side = 1 if z >= k * sc else (-1 if z <= -k * sc else 0)
        if side:
            _place(sig, hold, idx, T + 10.5 * H, T + 18.5 * H, side if mode == "follow" else -side)
    return sig, hold


S21 = "2021-04-01"
HYP = {
    "S1": (s1, [(1, 2), (1, 4), (2, 2), (2, 4)], S21, "me"),
    "S2": (s2, [("all", 1.0), ("all", 1.5), ("monthly", 1.0), ("monthly", 1.5)], S21, "fri8"),
    "S3": (s3, [(19, 36), (19, 70), (21, 36), (21, 70)], S21, "fri0"),
    "S4": (s4, [(100, 21), (100, 37.5), (300, 21), (300, 37.5)], "2024-01-11", "etf"),
    "S5": (s5, [(1.5, "follow"), (1.5, "fade"), (2.0, "follow"), (2.0, "fade")], S21, "d1330"),
}


# ------------------------------------------------------------------ placebos
def week_shift(key, a):
    return a + 7 * DAY if key != "etf" else a.shift(5)  # S4: flujo de una semana hábil antes


def random_shift(rng):
    memo = {}

    def f(key, a):
        mk = (key, id(a))
        if mk not in memo:
            memo[mk] = _rs(rng, key, a)
        return memo[mk]
    return f


def _rs(rng, key, a):
    if True:
        n = len(a)
        if key == "etf":
            return pd.Series(rng.permutation(a.to_numpy()), index=a.index)
        if key == "me":
            off = rng.integers(7, 13, n) * rng.choice([-1, 1], n) * DAY
        elif key in ("fri8", "mfri8"):
            off = rng.integers(24, 97, n) * rng.choice([-1, 1], n) * H
        elif key == "fri0":
            off = -rng.integers(1, 5, n) * DAY
        else:  # d1330
            off = rng.integers(2, 11, n) * rng.choice([-1, 1], n) * H
        return pd.DatetimeIndex(a + pd.to_timedelta(off)).sort_values()


def _is(t):
    return t[t["t_in"] < L.OOS_START].reset_index(drop=True) if len(t) else t


def main():
    D = load()
    e6 = pd.read_csv(R4B.E6, index_col=0, parse_dates=True).iloc[:, 0]
    btc_d = L.resample(D["m15"]["BTCUSDT"], "1D")["close"]
    bull = (btc_d > btc_d.rolling(200).mean()).shift(1).fillna(False)
    end = D["m15"]["BTCUSDT"].index[-1].normalize() - DAY
    only = sys.argv[1:] or list(HYP)
    res = {"n_total": N_TOTAL, "cost_rt": L.COST, "data_end": str(end.date()), "n_placebo": N_PLACEBO,
           "etf_rows": {k: [int(len(v)), str(v.index[0].date()), str(v.index[-1].date())] for k, v in D["etf"].items()},
           "hyp": {}}
    frozen, fulls = {}, {}
    for h in only:
        fn, grid, start, key = HYP[h]
        start = pd.Timestamp(start)
        rows = []
        for p in grid:
            full = A.run_variant(D, fn, p, "m15", start)
            rows.append({"params": list(p), "_full": full, "_t": _is(full)})
        ds = [A.stats(r["_t"], start, IS_END) if len(r["_t"]) else (None, {"trades": 0, "sharpe": -9}) for r in rows]
        j = int(np.argmax([x[1]["sharpe"] for x in ds]))
        d, st = ds[j]
        r = {"best": rows[j]["params"], "grid": [{"params": rr["params"], **x[1]} for rr, x in zip(rows, ds)], "is": st}
        if d is not None:
            ok_rows = [rr for rr in rows if len(rr["_t"])]
            wt, segs = R4B.walk_forward(ok_rows, IS_END + DAY, first=start + pd.Timedelta(days=730))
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
            tot = float(d.sum())
            r["top5_days_pct"] = round(float(d.nlargest(5).sum() * 100), 2)
            r["top5_share"] = round(float(d.nlargest(5).sum() / tot), 3) if tot > 0 else None
            r["pnl_by_year_pct"] = {int(y): round(float(v * 100), 2) for y, v in d.groupby(d.index.year).sum().items()}
            t_ev = rows[j]["_t"]
            r["t_stat_net"] = round(float(SS.ttest_1samp(t_ev["net"], 0).statistic), 2) if len(t_ev) > 2 else None
            rob = {}
            for sc in (0.8, 1.2):
                tt = _is(A.run_variant(D, fn, tuple(rows[j]["params"]), "m15", start, sc))
                rob[str(sc)] = A.stats(tt, start, IS_END)[1] if len(tt) else {"trades": 0}
            r["robust_pm20"] = rob
            # placebo 1: una semana desplazada (Welch)
            D["shift"] = week_shift
            tp = _is(A.run_variant(D, fn, tuple(rows[j]["params"]), "m15", start))
            if len(tp) > 2 and len(t_ev) > 2:
                w = SS.ttest_ind(t_ev["net"], tp["net"], equal_var=False, alternative="greater")
                r["placebo_week"] = {"trades": int(len(tp)), "net_pct": round(float(tp["net"].mean() * 100), 4),
                                     "p_event_gt_placebo": round(float(w.pvalue), 4)}
            else:
                r["placebo_week"] = {"trades": int(len(tp))}
            # placebo 2: eventos movidos al azar (adenda 1)
            rng = np.random.default_rng(SEED)
            pm = []
            for _ in range(N_PLACEBO):
                D["shift"] = random_shift(rng)
                tp = _is(A.run_variant(D, fn, tuple(rows[j]["params"]), "m15", start))
                pm.append(float(tp["net"].mean()) if len(tp) else np.nan)
            D["shift"] = None
            pm = np.array([x for x in pm if np.isfinite(x)])
            real = float(t_ev["net"].mean())
            r["placebo_random"] = {"reps": int(len(pm)), "net_pct_mean": round(float(pm.mean() * 100), 4),
                                   "net_pct_p95": round(float(np.percentile(pm, 95) * 100), 4),
                                   "p": round(float(((pm >= real).sum() + 1) / (len(pm) + 1)), 4)}
            d.to_csv(os.path.join(OUT, f"daily_6D_{h}_IS.csv"), header=["pnl"])
        fulls[h] = rows[j]["_full"]
        frozen[h] = rows[j]["params"]
        res["hyp"][h] = r
        print(h, r["best"], st, r.get("wf"), (r.get(f"dsr_v2_N{N_TOTAL}") or {}).get("dsr"),
              r.get("placebo_week"), r.get("placebo_random"), r.get("top5_share"), flush=True)
    json.dump({"frozen_at": pd.Timestamp.now("UTC").isoformat(), "variants": frozen},
              open(os.path.join(OUT, "r6d_IS_frozen.json"), "w"), indent=1)
    # --- OOS (sellado hasta aquí)
    for h, full in fulls.items():
        oos = full[full["t_in"] >= L.OOS_START] if len(full) else full
        res["hyp"][h]["oos"] = A.stats(oos, L.OOS_START, end)[1] if len(oos) else {"trades": 0}
    json.dump(res, open(os.path.join(OUT, "results_6D.json"), "w"), indent=1, default=str)


if __name__ == "__main__":
    try:
        main()
        open(os.path.join(OUT, "DONE_6D"), "w").write("ok " + pd.Timestamp.now("UTC").isoformat())
    except Exception:  # noqa: BLE001
        open(os.path.join(OUT, "DONE_6D"), "w").write("FAIL\n" + traceback.format_exc())
        raise
