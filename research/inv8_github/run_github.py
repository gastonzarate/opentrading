"""Familia Investigación #8 · D1-D2 actividad de GitHub en sección cruzada. Reglas en PREREG_INV8_github.md (commit e1e01bd).

Uso: ~/.cache/opentrading_round4/venv/bin/python research/inv8_github/run_github.py
Lee $INV8_DATA/land (fetch_github.py) y ~/.cache/opentrading_round5/allperps_daily.pkl. Simulación, métricas, WF y DSR: las
mismas funciones de Inv #4 (research/inv4_attention/run_attention.py, copiadas sin cambios abajo de «métricas»).
Convención: la posición en el índice d (domingo) se toma al cierre de d y gana R de d+1. En d se usan aterrizajes con
fecha ≤ d + 1 d − 7 d (retraso de seguridad de 7 días).
Promedio previo de autores: media de los autores únicos de los bloques de 4 semanas que se deslizan semana a semana dentro de
las W semanas previas (para aterrizajes equivale a total × 4 / W).
"""
import json
import math
import os
import pickle
from statistics import NormalDist

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
DATA = os.environ.get("INV8_DATA", os.path.expanduser("~/.cache/opentrading_inv8/data"))
ALL = os.path.expanduser("~/.cache/opentrading_round5/allperps_daily.pkl")
OOS, END = pd.Timestamp("2026-06-01"), pd.Timestamp("2026-10-31")
IS_END = OOS - pd.Timedelta("1D")
N_VIGENTE = int(os.environ.get("INV8_N", "867"))
RT = 0.0014
MIN_COINS = 10
Q = 1 / 3
BIG = 500
REPS = int(os.environ.get("INV8_REPS", "200"))
VARIANTS = [(m, H) for m in ("D1", "D2") for H in (1, 4)]
WEEK = 7 * 86400
rng = np.random.default_rng(17)


def load():
    D = pickle.load(open(ALL, "rb"))
    syms = sorted(f[:-5] for f in os.listdir(os.path.join(DATA, "land")) if f.endswith(".json"))
    syms = [s for s in syms if s in D["close"].columns]
    C = D["close"][syms]
    C = C[(C.index >= "2020-01-01") & (C.index <= END)]
    R = C.pct_change(fill_method=None)
    fund = {}
    for s in syms:
        f = D["funding"][s].copy()
        f.index = f.index - pd.Timedelta("1ns")
        fund[s] = f.resample("1D").sum()
    F = pd.DataFrame(fund).reindex(R.index).fillna(0.0)
    LAND = {s: json.load(open(os.path.join(DATA, "land", f"{s}.json"))) for s in syms}
    rb = D["close"]["BTCUSDT"].reindex(R.index).pct_change(fill_method=None)
    return R, F, LAND, rb


def activity(LAND, R, W):
    """a[metric] en cada domingo: DataFrame índice = domingos, columnas = tokens."""
    suns = R.index[R.index.day_of_week == 6]
    out = {"D1": {}, "D2": {}}
    for s, rows in LAND.items():
        ts = np.array([r[0] for r in rows], dtype=np.int64)
        n = np.array([1 for r in rows])
        au = [set() if r[1] > BIG else set(r[2]) for r in rows]
        o = np.argsort(ts, kind="stable")
        ts, au = ts[o], [au[i] for i in o]
        a1, a2 = {}, {}
        for d in suns:
            cut = int((d + pd.Timedelta("1D")).timestamp()) - WEEK
            if len(ts) == 0 or ts[0] > cut - 30 * WEEK:
                continue

            def cnt(a, b):
                return int(np.searchsorted(ts, b, "right") - np.searchsorted(ts, a, "right"))

            def uniq(a, b):
                i, j = np.searchsorted(ts, a, "right"), np.searchsorted(ts, b, "right")
                return len(set().union(*au[i:j])) if j > i else 0

            rec_n, rec_a = cnt(cut - 4 * WEEK, cut), uniq(cut - 4 * WEEK, cut)
            p0 = cut - 4 * WEEK
            prev_n = cnt(p0 - W * WEEK, p0) * 4 / W
            blocks = [uniq(p0 - (k + 4) * WEEK, p0 - k * WEEK) for k in range(0, W - 3)]
            prev_a = float(np.mean(blocks))
            a1[d] = math.log1p(rec_n) - math.log1p(prev_n)
            a2[d] = math.log1p(rec_a) - math.log1p(prev_a)
        out["D1"][s], out["D2"][s] = pd.Series(a1, dtype=float), pd.Series(a2, dtype=float)
    return {m: pd.DataFrame(v).reindex(suns) for m, v in out.items()}


def weights(A, R, H, shuffle=False):
    alive = R.notna() & R.shift(-1).notna()
    rows, k = {}, 0
    for d in A.index:
        if d not in R.index:
            continue
        if k % H == 0:
            a = A.loc[d][alive.loc[d].reindex(A.columns).fillna(False)].dropna()
            cur = pd.Series(0.0, index=R.columns)
            if len(a) >= MIN_COINS:
                if shuffle:
                    a = pd.Series(rng.permutation(a.values), index=a.index)
                n = max(1, int(round(len(a) * Q)))
                r = a.sort_values(kind="stable")
                cur[r.index[-n:]] = 0.5 / n  # mayor aceleración: largo
                cur[r.index[:n]] = -0.5 / n  # menor: corto
            rows[d] = cur
        k += 1
    Wt = pd.DataFrame(rows).T.reindex(R.index).ffill().fillna(0.0)
    return Wt.where(alive, 0.0)  # token sin precio al día siguiente: se cierra


def bt_of(A, R, F, H, cost_mult=1.0, shuffle=False):
    Wt = weights(A, R, H, shuffle)
    bt = run_w(Wt, R, F, cost_mult)
    ch = (Wt.diff().abs().sum(axis=1) > 1e-12) & (Wt.abs().sum(axis=1) > 0) & (Wt.index.day_of_week == 6)
    bt["op"] = ch.shift(1, fill_value=False).astype(float)
    return bt, Wt


# ----------------------------------------------------------------------------- métricas (Inv #4)
def run_w(W, R, F, cost_mult=1.0):
    held = W.shift(1).fillna(0.0)
    Rz = R.fillna(0.0)
    gross = (held * Rz).sum(axis=1)
    fund = -(held * F).sum(axis=1)
    cost = (W.diff().abs().fillna(W.abs())).sum(axis=1).shift(1).fillna(0.0) * RT / 2 * cost_mult
    return pd.DataFrame({"pnl": gross + fund - cost, "gross": gross, "fund": fund, "cost": cost})


def sharpe(d):
    sd = d.std()
    return float(d.mean() / sd * math.sqrt(365)) if sd > 0 else 0.0


def max_dd(d):
    eq = (1 + d).cumprod()
    return float((eq / eq.cummax() - 1).min())


def dsr(d, sr_std_ann, n):
    d = d[d.index >= d.ne(0).idxmax()] if d.ne(0).any() else d
    T = len(d)
    if T < 30 or d.std() == 0:
        return 0.0
    sr = d.mean() / d.std()
    sr_std = sr_std_ann / math.sqrt(365)
    g3 = float(((d - d.mean()) ** 3).mean() / d.std() ** 3)
    g4 = float(((d - d.mean()) ** 4).mean() / d.std() ** 4)
    emc, nd = 0.5772156649, NormalDist()
    sr0 = sr_std * ((1 - emc) * nd.inv_cdf(1 - 1 / n) + emc * nd.inv_cdf(1 - 1 / (n * math.e)))
    den = math.sqrt(max(1e-12, 1 - g3 * sr + (g4 - 1) / 4 * sr ** 2))
    return float(nd.cdf((sr - sr0) * math.sqrt(T - 1) / den))


def summ(bt, a, b):
    x = bt[(bt.index >= a) & (bt.index <= b)]
    d = x["pnl"]
    ops = int(x["op"].sum())
    return {"ops": ops, "ops_week": round(ops / max(1e-9, len(x) / 7), 2), "pnl_pct": round(d.sum() * 100, 2),
            "net_per_trade_pct": round(d.sum() * 100 / max(1, ops), 3), "gross_pct": round(x["gross"].sum() * 100, 2),
            "gross_per_trade_pct": round(x["gross"].sum() * 100 / max(1, ops), 3),
            "sharpe": round(sharpe(d), 3), "maxdd_pct": round(max_dd(d) * 100, 2),
            "funding_pct": round(x["fund"].sum() * 100, 2), "cost_pct": round(x["cost"].sum() * 100, 2)}


def wf(series, first, train=730, test=182):
    parts, segs, s0 = [], [], first
    while s0 <= END:
        s1 = min(s0 + pd.Timedelta(days=test), END + pd.Timedelta("1D"))
        a = s0 - pd.Timedelta(days=train)
        sc = [sharpe(s[(s.index >= a) & (s.index < s0)]["pnl"]) for s in series]
        j = int(np.argmax(sc))
        parts.append(series[j][(series[j].index >= s0) & (series[j].index < s1)])
        segs.append({"start": str(s0.date()), "variant": j})
        s0 = s1
    return pd.concat(parts), segs


def halves(d):
    m = d.index[len(d) // 2]
    return [round(float(d[d.index < m].sum()) * 100, 2), round(float(d[d.index >= m].sum()) * 100, 2)]


def main():
    os.makedirs(OUT, exist_ok=True)
    R, F, LAND, rb = load()
    A = {W: activity(LAND, R, W) for W in (21, 26, 31)}
    res = {"n_vigente": N_VIGENTE, "tokens": len(LAND), "variants": {}}
    bts, starts = {}, {}
    for m, H in VARIANTS:
        name = f"{m}_H{H}"
        bt, Wt = bt_of(A[26][m], R, F, H)
        start = Wt.index[(Wt.abs().sum(axis=1) > 0).values.argmax()]
        starts[name], bts[name] = start, bt
        isb = bt.loc[start:IS_END]
        per = isb["pnl"].groupby((isb["op"] > 0).cumsum()).sum()
        real = sharpe(isb["pnl"])
        pl = [sharpe(bt_of(A[26][m], R, F, H, shuffle=True)[0].loc[start:IS_END, "pnl"]) for _ in range(REPS)]
        x = isb["pnl"]
        y = rb.reindex(x.index).fillna(0.0)
        beta = float(np.cov(x, y)[0, 1] / np.var(y, ddof=1))
        res["variants"][name] = {
            "IS": summ(bt, start, IS_END), "OOS": summ(bt, OOS, END), "is_start": str(start.date()),
            "n_tokens_mean_IS": round(float((Wt.loc[start:IS_END].abs() > 0).sum(axis=1).mean()), 1),
            "cost2_IS": summ(bt_of(A[26][m], R, F, H, 2.0)[0], start, IS_END)["pnl_pct"],
            "rob_W21": summ(bt_of(A[21][m], R, F, H)[0], start, IS_END)["sharpe"],
            "rob_W31": summ(bt_of(A[31][m], R, F, H)[0], start, IS_END)["sharpe"],
            "sin_top10_IS_pct": round(float(per.sort_values().iloc[:-10].sum()) * 100, 2),
            "halves_IS_pct": halves(isb["pnl"]), "beta_btc_IS": round(beta, 3),
            "placebo_p": round(float(np.mean([p >= real for p in pl])), 3),
        }
        print(name, res["variants"][name], flush=True)
    sd = float(np.std([v["IS"]["sharpe"] for v in res["variants"].values()], ddof=1))
    res["sr_std_ann_IS"] = round(sd, 3)
    for name, bt in bts.items():
        res["variants"][name]["dsr"] = round(dsr(bt.loc[starts[name]:END, "pnl"], sd, N_VIGENTE), 4)
    first = max(starts.values()) + pd.Timedelta(days=730)
    names = list(bts)
    w, segs = wf([bts[n] for n in names], first)
    res["wf"] = {"variants": names, "sharpe": round(sharpe(w["pnl"]), 3), "pnl_pct": round(w["pnl"].sum() * 100, 2),
                 "segments": segs}
    json.dump(res, open(os.path.join(OUT, "results_INV8.json"), "w"), indent=1)
    open(os.path.join(OUT, "DONE"), "w").write("ok")
    print(json.dumps(res, indent=1)[:3000])


if __name__ == "__main__":
    main()
