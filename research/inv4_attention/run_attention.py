"""Familia Investigación #4 · W1-W2 atención minorista (vistas de Wikipedia). Reglas en PREREG_INV4_attention.md (commit b0c4a7d).

Uso: ~/.cache/opentrading_round4/venv/bin/python research/inv4_attention/run_attention.py
Lee $INV4_DATA/wiki (fetch_wiki_pageviews.py) y ~/.cache/opentrading_round5/allperps_daily.pkl.
Salida: research/inv4_attention/out/results.json y DONE.
Convención de índice (igual que Inv #3): la posición en el índice d se toma al cierre de d y gana R de d+1.
Vistas del día t se usan al cierre de t+1 (posición en índice t+1).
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
DATA = os.environ.get("INV4_DATA", os.path.expanduser("~/.cache/opentrading_inv4/data"))
ALL = os.path.expanduser("~/.cache/opentrading_round5/allperps_daily.pkl")
OOS, END = pd.Timestamp("2026-06-01"), pd.Timestamp("2026-10-31")
IS_END = OOS - pd.Timedelta("1D")
N_VIGENTE = 823  # vigente al correr (n-vigente-dsr.md, 2026-11-30 05:55 UTC); el PREREG dice "DSR v2 con N vigente"
RT = 0.0014
BASE = 90
MIN_COINS = 10
W2_NOTIONAL = 0.2
REPS = int(os.environ.get("INV4_REPS", "200"))  # solo para pruebas de humo; la corrida usa 200
VARIANTS = {"W1": [(L, q) for L in (3, 7) for q in (0.2, 1 / 3)], "W2": [(k, H) for k in (3, 5) for H in (3, 7)]}
rng = np.random.default_rng(13)


# ----------------------------------------------------------------------------- datos
def load():
    D = pickle.load(open(ALL, "rb"))
    syms = [f[:-5] for f in sorted(os.listdir(os.path.join(DATA, "wiki"))) if f.endswith(".json")]
    syms = [s for s in syms if s in D["close"].columns]
    C = D["close"][syms]
    C = C[(C.index >= "2019-09-01") & (C.index <= END)]
    R = C.pct_change(fill_method=None)
    fund = {}
    for s in syms:
        f = D["funding"][s].copy()
        f.index = f.index - pd.Timedelta("1ns")
        fund[s] = f.resample("1D").sum()
    F = pd.DataFrame(fund).reindex(R.index).fillna(0.0)
    V = {}
    for s in syms:
        v = json.load(open(os.path.join(DATA, "wiki", f"{s}.json")))
        if v:
            V[s] = pd.Series({pd.Timestamp(k): x for k, x in v.items()}, dtype=float)
    V = pd.DataFrame(V).reindex(R.index)
    V[V <= 0] = np.nan
    return R, F, V


# ----------------------------------------------------------------------------- señales (pesos por día)
def abnormal(V, L):
    m = V.rolling(L, min_periods=L).mean()
    base = V.shift(L).rolling(BASE, min_periods=BASE).median()
    return np.log(m / base)


def w1_weights(V, R, L, q, shuffle=False):
    A = abnormal(V, L).shift(1)  # vistas hasta t-1 → índice t (margen 24 h)
    alive = R.notna() & R.shift(-1).notna()
    W = pd.DataFrame(0.0, index=R.index, columns=R.columns)
    cur = pd.Series(0.0, index=R.columns)
    for d in R.index:
        if d.dayofweek == 6:  # cierre del domingo = 00:00 UTC del lunes; A con vistas hasta el sábado
            a = A.loc[d][alive.loc[d]].dropna()
            cur = pd.Series(0.0, index=R.columns)
            if len(a) >= MIN_COINS:
                if shuffle:
                    a = pd.Series(rng.permutation(a.values), index=a.index)
                n = max(1, int(round(len(a) * q)))
                r = a.sort_values()
                cur[r.index[:n]] = 0.5 / n  # menor atención: largo
                cur[r.index[-n:]] = -0.5 / n  # mayor atención: corto
        W.loc[d] = cur
    return W


def w2_events(V, R, k):
    lv = np.log(V)
    mu = lv.shift(1).rolling(BASE, min_periods=BASE).mean()
    sd = lv.shift(1).rolling(BASE, min_periods=BASE).std()
    z = (lv - mu) / sd
    ev = (z >= k) & (R > 0)
    ev = ev.shift(1, fill_value=False)  # vistas de t → posición en índice t+1
    if "BTCUSDT" in ev.columns:
        ev["BTCUSDT"] = False
    return ev & R.notna()


def w2_weights(ev, R, H):
    """Por moneda: corto 0,2 de la moneda y largo β·0,2 de BTC; sin apilar."""
    rb = R["BTCUSDT"]
    beta = (R.rolling(60, min_periods=40).cov(rb).div(rb.rolling(60, min_periods=40).var(), axis=0)).clip(0, 3).fillna(1.0)
    Wc, Wh, tid = {}, {}, {}
    idx = R.index
    for s in ev.columns:
        e = ev[s].values
        if not e.any():
            continue
        wc, wh, t = np.zeros(len(idx)), np.zeros(len(idx)), np.full(len(idx), -1)
        exit_i, cur_t, b = -1, -1, 1.0
        for i in range(len(idx)):
            if e[i]:
                if i > exit_i:
                    cur_t += 1
                    b = float(beta[s].iloc[i])
                exit_i = i + H - 1
            if i <= exit_i:
                wc[i], wh[i], t[i] = -W2_NOTIONAL, b * W2_NOTIONAL, cur_t
        Wc[s], Wh[s], tid[s] = pd.Series(wc, idx), pd.Series(wh, idx), pd.Series(t, idx)
    return Wc, Wh, tid


# ----------------------------------------------------------------------------- simulación
def run_w(W, R, F, cost_mult=1.0):
    held = W.shift(1).fillna(0.0)
    Rz = R.fillna(0.0)
    gross = (held * Rz).sum(axis=1)
    fund = -(held * F).sum(axis=1)
    cost = (W.diff().abs().fillna(W.abs())).sum(axis=1).shift(1).fillna(0.0) * RT / 2 * cost_mult
    return pd.DataFrame({"pnl": gross + fund - cost, "gross": gross, "fund": fund, "cost": cost})


def w1_bt(V, R, F, L, q, cost_mult=1.0, shuffle=False):
    W = w1_weights(V, R, L, q, shuffle)
    bt = run_w(W, R, F, cost_mult)
    reb = pd.Series((W.index.dayofweek == 6) & (W.abs().sum(axis=1) > 0), index=W.index).shift(1, fill_value=False)
    bt["op"] = reb.astype(float)
    return bt, W


def w2_bt(ev, R, F, H, cost_mult=1.0, with_trades=True):
    Wc, Wh, tid = w2_weights(ev, R, H)
    W = pd.DataFrame(0.0, index=R.index, columns=R.columns)
    trades = {}
    for s in Wc:
        W[s] += Wc[s]
        W["BTCUSDT"] += Wh[s]
        if not with_trades:
            continue
        one = pd.DataFrame(0.0, index=R.index, columns=R.columns)
        one[s] = Wc[s]
        one["BTCUSDT"] = Wh[s]
        p = run_w(one, R, F, cost_mult)["pnl"]
        t = tid[s].shift(1).fillna(-1)
        g = p[t >= 0].groupby(t[t >= 0]).sum()
        for k_, v in g.items():
            start = t[t == k_].index[0]
            trades[(s, int(k_))] = (start, float(v))
    bt = run_w(W, R, F, cost_mult)
    ent = pd.Series(0.0, index=R.index)
    for s in tid:  # entradas: primer día con posición de cada trade (índice ya desplazado)
        t = tid[s].shift(1).fillna(-1)
        ent[(t >= 0) & (t != t.shift(1))] += 1
    bt["op"] = ent
    return bt, trades


# ----------------------------------------------------------------------------- métricas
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
    R, F, V = load()
    res = {"n_vigente": N_VIGENTE, "coins": int(V.notna().any().sum()), "variants": {}}
    bts, starts = {}, {}
    for L, q in VARIANTS["W1"]:
        name = f"W1_L{L}_q{round(q, 2)}"
        bt, W = w1_bt(V, R, F, L, q)
        start = W.index[(W.abs().sum(axis=1) > 0).values.argmax()]
        starts[name] = start
        bts[name] = bt
        isb = bt.loc[start:IS_END]
        weekly = isb["pnl"].groupby((isb["op"] > 0).cumsum()).sum()
        pl = [sharpe(w1_bt(V, R, F, L, q, shuffle=True)[0].loc[start:IS_END, "pnl"]) for _ in range(REPS)]
        real = sharpe(isb["pnl"])
        res["variants"][name] = {
            "IS": summ(bt, start, IS_END), "OOS": summ(bt, OOS, END), "is_start": str(start.date()),
            "cost2_IS": summ(w1_bt(V, R, F, L, q, 2.0)[0], start, IS_END)["pnl_pct"],
            "rob_L-20": summ(w1_bt(V, R, F, max(1, round(L * 0.8)), q)[0], start, IS_END)["sharpe"],
            "rob_L+20": summ(w1_bt(V, R, F, round(L * 1.2) if round(L * 1.2) != L else L + 1, q)[0], start, IS_END)["sharpe"],
            "sin_top10_IS_pct": round(float(weekly.sort_values().iloc[:-10].sum()) * 100, 2),
            "halves_IS_pct": halves(isb["pnl"]),
            "placebo_p": round(float(np.mean([p >= real for p in pl])), 3),
        }
    for k, H in VARIANTS["W2"]:
        name = f"W2_k{k}_H{H}"
        ev = w2_events(V, R, k)
        bt, trades = w2_bt(ev, R, F, H)
        start = bt.index[(bt["op"] > 0).values.argmax()]
        starts[name] = start
        bts[name] = bt
        isb = bt.loc[start:IS_END]
        tp = pd.Series([v for st, v in trades.values() if st <= IS_END])
        real = sharpe(isb["pnl"])
        better = 0
        for _ in range(REPS):
            pe = pd.DataFrame(False, index=ev.index, columns=ev.columns)
            for s in ev.columns:
                n = int(ev[s].loc[:IS_END].sum())
                if n == 0:
                    continue
                pool = R.index[(R.index >= start) & (R.index <= IS_END) & R[s].notna().values]
                if len(pool) >= n:
                    pe.loc[rng.choice(pool, n, replace=False), s] = True
            better += sharpe(w2_bt(pe, R, F, H, with_trades=False)[0].loc[start:IS_END, "pnl"]) >= real
        res["variants"][name] = {
            "IS": summ(bt, start, IS_END), "OOS": summ(bt, OOS, END), "is_start": str(start.date()),
            "cost2_IS": summ(w2_bt(ev, R, F, H, 2.0, with_trades=False)[0], start, IS_END)["pnl_pct"],
            "rob_k-20": summ(w2_bt(w2_events(V, R, k * 0.8), R, F, H, with_trades=False)[0], start, IS_END)["sharpe"],
            "rob_k+20": summ(w2_bt(w2_events(V, R, k * 1.2), R, F, H, with_trades=False)[0], start, IS_END)["sharpe"],
            "sin_top10_IS_pct": round(float(tp.sort_values().iloc[:-10].sum()) * 100, 2) if len(tp) > 10 else None,
            "halves_IS_pct": halves(isb["pnl"]),
            "placebo_p": round(better / REPS, 3),
        }
    sr_is = [v["IS"]["sharpe"] for v in res["variants"].values()]
    sd = float(np.std(sr_is, ddof=1))
    res["sr_std_ann_IS"] = round(sd, 3)
    for name, bt in bts.items():
        res["variants"][name]["dsr"] = round(dsr(bt.loc[starts[name]:END, "pnl"], sd, N_VIGENTE), 4)
    res["wf"] = {}
    for h in VARIANTS:
        names = [n for n in bts if n.startswith(h)]
        first = max(starts[n] for n in names) + pd.Timedelta(days=730)
        w, segs = wf([bts[n] for n in names], first)
        res["wf"][h] = {"variants": names, "sharpe": round(sharpe(w["pnl"]), 3),
                        "pnl_pct": round(w["pnl"].sum() * 100, 2), "segments": segs}
    json.dump(res, open(os.path.join(OUT, "results.json"), "w"), indent=1)
    open(os.path.join(OUT, "DONE"), "w").write("ok")
    print(json.dumps(res, indent=1)[:4000])


if __name__ == "__main__":
    main()
