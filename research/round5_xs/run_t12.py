"""T-12 · X7 (y X2 de control) sin sesgo de supervivencia. Ver addendum T-12 en PREREG.md (commit fb99590, antes de correr).

Uso: ~/.cache/opentrading_round4/venv/bin/python research/round5_xs/run_t12.py
Lee ~/.cache/opentrading_round5/allperps_daily.pkl (fetch_delisted.py) y la caché 4c (pool 40) para el control.
Salida: research/round5_xs/out_t12/results.json, daily_*.csv, DONE.
"""
import json
import os
import pickle
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import run_round5 as rr  # noqa: E402

OUT = os.path.join(HERE, "out_t12")
ALL = os.path.expanduser("~/.cache/opentrading_round5/allperps_daily.pkl")
END = pd.Timestamp("2026-10-31")
N_ACUM = 288


def load_all():
    D = pickle.load(open(ALL, "rb"))
    days = pd.date_range(rr.START, END, freq="D")
    C = D["close"].reindex(days)
    Q = D["qvol"].reindex(days).fillna(0.0)
    fund = {}
    for s, f in D["funding"].items():
        f = f.copy()
        f.index = f.index - pd.Timedelta("1ns")
        fund[s] = f.resample("1D").sum()
    F = pd.DataFrame(fund).reindex(days).reindex(columns=C.columns).fillna(0.0)
    first = D["first"]
    months = pd.date_range(rr.START, END + pd.offsets.MonthBegin(1), freq="MS")
    mem = pd.DataFrame(False, index=months, columns=C.columns)
    for m in months:
        win = Q[(Q.index >= m - pd.Timedelta(days=90)) & (Q.index < m)].sum()
        elig = [s for s in C.columns if first[s] is not None and first[s] <= m - pd.Timedelta(days=180)]
        mem.loc[m, win[elig].nlargest(25).index] = True
    U = mem.reindex(days, method="ffill").fillna(False).astype(bool)
    R = C.pct_change(fill_method=None)
    return {"C": C, "R": R, "F": F, "U": U, "fetched_at": D.get("fetched_at"), "days": days, "mem": mem}


def cut(M):
    M = dict(M)
    for k in ("C", "R", "F", "U"):
        M[k] = M[k][M[k].index <= END]
    M["days"] = M["C"].index
    return M


def zs_u(x, ok):
    x = x.where(ok)
    return x.sub(x.mean(axis=1), axis=0).div(x.std(axis=1), axis=0)


def score_x7_u(M):
    F7 = M["F"].rolling(7, min_periods=7).mean()
    M7 = M["C"] / M["C"].shift(7) - 1
    ok = M["U"] & F7.notna() & M7.notna() & M["C"].notna() & M["R"].notna()
    return zs_u(F7, ok) - zs_u(M7, ok)


def backtest(M, W, cost_mult=1.0):
    bt = rr.backtest(M, W, cost_mult)
    Wp = W.shift(1).fillna(0.0)
    F = M["F"]
    bt["fund_long"] = -(Wp.clip(lower=0) * F).sum(axis=1)
    bt["fund_short"] = -(Wp.clip(upper=0) * F).sum(axis=1)
    return bt


def legs(x):
    lo = x["long"].sum() + x["fund_long"].sum()
    sh = x["short"].sum() + x["fund_short"].sum()
    tot = lo + sh
    return {"long_contrib_pct": round(lo * 100, 2), "short_contrib_pct": round(sh * 100, 2),
            "fund_long_pct": round(x["fund_long"].sum() * 100, 2), "fund_short_pct": round(x["fund_short"].sum() * 100, 2),
            "short_share": round(sh / tot, 3) if tot > 0 else None}


def summ(bt, a, b):
    s = rr.summ(bt, a, b)
    s.update(legs(bt[(bt.index >= a) & (bt.index <= b)]))
    return s


def evaluate(M, name, hid, grid, chosen, scorer, ex6, cache):
    def bt_of(p, cm=1.0):
        key = (name, hid, p["L"], p["R"], p["k"], cm)
        if key not in cache:
            S = scorer(M, p)
            cache[key] = backtest(M, rr.weights(M, S, p["R"], p["k"]), cm)
        return cache[key]
    bt = bt_of(chosen)
    mid = rr.START + (rr.IS_END - rr.START) / 2
    wfs, segs = rr.wf([bt_of(q) for q in grid], END)
    wf2, _ = rr.wf([bt_of(q, 2.0) for q in grid], END)
    is_ = bt[(bt.index >= rr.START) & (bt.index <= rr.IS_END)]
    both = pd.concat([is_["pnl"], ex6], axis=1, join="inner").dropna()
    both = both[(both.iloc[:, 0] != 0) | (both.iloc[:, 1] != 0)]
    univ_n = M["U"].sum(axis=1)
    out = {
        "chosen": chosen, "grid_is": [{"params": q, "is": rr.summ(bt_of(q), rr.START, rr.IS_END)} for q in grid],
        "is": summ(bt, rr.START, rr.IS_END), "h1": summ(bt, rr.START, mid), "h2": summ(bt, mid + pd.Timedelta("1D"), rr.IS_END),
        "oos": summ(bt, rr.OOS_START, END), "wf": summ(wfs, rr.WF_FIRST, END), "wf_segments": segs,
        "wf_cost_x2": summ(wf2, rr.WF_FIRST, END),
        "years": {str(y): round(g["pnl"].sum() * 100, 2) for y, g in bt.groupby(bt.index.year)},
        "corr_exploit6": round(float(both.corr().iloc[0, 1]), 3) if len(both) > 30 else None,
        "univ_min": int(univ_n[univ_n.index >= rr.START].min()),
    }
    bt.to_csv(os.path.join(OUT, f"daily_{name}_{hid}.csv"))
    print("==", name, hid, json.dumps({k: out[k] for k in ("is", "wf", "oos", "wf_cost_x2")}), flush=True)
    return out


def main():
    os.makedirs(OUT, exist_ok=True)
    ex6 = pd.read_csv(rr.EX6, parse_dates=["t"]).set_index("t")["ret"]
    old = cut(rr.load())
    new = load_all()
    gX7, gX2 = rr.GRID["X7"], rr.GRID["X2"]
    c7, c2 = dict(L=7, R=1, k=5), dict(L=7, R=1, k=5)
    s_pool = lambda M, p: rr.score(M, "X7", 7)  # noqa: E731  z sobre el pool (T-9)
    s_univ = lambda M, p: score_x7_u(M)  # noqa: E731  z sobre el universo (ficha)
    s_x2 = lambda M, p: rr.score(M, "X2", p["L"])  # noqa: E731
    cache, res = {}, {"end": str(END.date()), "fetched_at": new["fetched_at"], "n_acum": N_ACUM, "runs": {}}
    res["runs"]["pool40_X7_zpool"] = evaluate(old, "pool40", "X7zpool", gX7, c7, s_pool, ex6, cache)
    res["runs"]["pool40_X7_zuniv"] = evaluate(old, "pool40", "X7zuniv", gX7, c7, s_univ, ex6, cache)
    res["runs"]["pool40_X2"] = evaluate(old, "pool40", "X2", gX2, c2, s_x2, ex6, cache)
    res["runs"]["all_X7_zuniv"] = evaluate(new, "all", "X7zuniv", gX7, c7, s_univ, ex6, cache)
    res["runs"]["all_X2"] = evaluate(new, "all", "X2", gX2, c2, s_x2, ex6, cache)
    # composición del universo: cuántos miembros-mes son hoy deslistados y cuántos no estaban en el pool 40
    D = pickle.load(open(ALL, "rb"))
    mem = new["mem"][new["mem"].index <= END]
    pool40 = set(old["C"].columns)
    dl = {s for s, t in D["last"].items() if t is not None and t < END - pd.Timedelta(days=3)}
    cells = [(m, s) for m in mem.index for s in mem.columns[mem.loc[m]]]
    res["universe"] = {"member_months": len(cells), "delisted_member_months": sum(s in dl for _, s in cells),
                       "outside_pool40_member_months": sum(s not in pool40 for _, s in cells),
                       "distinct_symbols": len({s for _, s in cells}),
                       "distinct_delisted": sorted({s for _, s in cells if s in dl})}
    # rr.weights/backtest: control de régimen
    json.dump(res, open(os.path.join(OUT, "results.json"), "w"), indent=1, default=str)
    open(os.path.join(OUT, "DONE"), "w").write("ok\n")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # noqa: BLE001
        os.makedirs(OUT, exist_ok=True)
        open(os.path.join(OUT, "DONE"), "w").write(f"FAIL {e!r}\n")
        raise
