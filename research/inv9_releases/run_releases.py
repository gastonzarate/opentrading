"""Inv #9 · familia Investigación 10 · releases de nodo → largo perp cubierto con β·BTC. Reglas en PREREG_INV9_releases.md
(commit e4c1326). Métricas (sharpe, max_dd, dsr, wf, halves) copiadas sin cambios de Inv #4/#8.

Uso: ~/.cache/opentrading_round4/venv/bin/python research/inv9_releases/run_releases.py
"""
import json
import math
import os
import pickle
import re
from statistics import NormalDist

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.environ.get("INV9_DATA", os.path.expanduser("~/.cache/opentrading_inv9/data"))
ALL = os.path.expanduser("~/.cache/opentrading_round5/allperps_daily.pkl")
OOS, END = pd.Timestamp("2026-06-01"), pd.Timestamp("2026-10-31")
IS_END = OOS - pd.Timedelta("1D")
N_VIGENTE = 877
RT = 0.0014
REPS = int(os.environ.get("INV9_REPS", "200"))
VARIANTS = [(k, H) for k in ("mayor", "menor") for H in (3, 10)]
VER = re.compile(r"(\d+)\.(\d+)(?:\.(\d+))?")
rng = np.random.default_rng(29)
LIVE = {}


def load():
    D = pickle.load(open(ALL, "rb"))
    syms = sorted(f[:-5] for f in os.listdir(os.path.join(DATA, "releases")) if f.endswith(".json"))
    syms = [s for s in syms if s in D["close"].columns]
    C = D["close"][sorted(set(syms) | {"BTCUSDT"})]
    C = C[(C.index >= "2019-09-01") & (C.index <= END)]
    R = C.pct_change(fill_method=None)
    fund = {}
    for s in C.columns:
        f = D["funding"][s].copy()
        f.index = f.index - pd.Timedelta("1ns")
        fund[s] = f.resample("1D").sum()
    F = pd.DataFrame(fund).reindex(R.index).fillna(0.0)
    b = R["BTCUSDT"]
    beta = pd.DataFrame({s: (R[s].rolling(90, min_periods=60).cov(b) / b.rolling(90, min_periods=60).var())
                         for s in syms}).clip(0, 3)
    beta = beta.fillna(1.0)
    beta["BTCUSDT"] = 0.0
    ev = {}
    for s in syms:
        days = {}
        for tag, name, pub, pre, draft in json.load(open(os.path.join(DATA, "releases", f"{s}.json"))):
            if draft or pre or not pub:
                continue
            m = VER.search(tag or "")
            if not m:
                continue
            k = "mayor" if int(m.group(3) or 0) == 0 else "menor"
            d = pd.Timestamp(pub[:10])
            days[d] = "mayor" if days.get(d) == "mayor" or k == "mayor" else "menor"
        ev[s] = days
    return R, F, beta, ev, syms


def trade_series(R, F, beta, s, d, H):
    """Serie diaria (índice d+1..d+H) de pnl de un trade; None si faltan datos."""
    i = R.index.get_indexer([d])[0]
    if i < 0 or i + H >= len(R.index):
        return None
    idx = R.index[i + 1:i + 1 + H]
    rt = R[s].iloc[i + 1:i + 1 + H]
    if rt.isna().any() or pd.isna(R[s].iloc[i]):
        return None
    bt = float(beta[s].iloc[i])
    g = rt.values - bt * R["BTCUSDT"].iloc[i + 1:i + 1 + H].fillna(0).values
    f = -F[s].iloc[i + 1:i + 1 + H].values + bt * F["BTCUSDT"].iloc[i + 1:i + 1 + H].values
    c = np.zeros(H)
    c[0] += RT / 2 * (1 + bt)
    c[-1] += RT / 2 * (1 + bt)
    return pd.DataFrame({"gross": g, "fund": f, "cost": c}, index=idx)


NP = {}


def fast_mean(R, F, beta, events, H):
    """Neto medio por trade, misma regla que simulate (sin solapamiento por token), en numpy para el placebo."""
    if not NP:
        NP["ix"] = {d: i for i, d in enumerate(R.index)}
        NP["col"] = {c: j for j, c in enumerate(R.columns)}
        NP["R"], NP["F"] = R.values, F[R.columns].values
        NP["B"] = beta.reindex(columns=R.columns).fillna(0.0).values
        NP["b"] = NP["col"]["BTCUSDT"]
    Rv, Fv, Bv, b = NP["R"], NP["F"], NP["B"], NP["b"]
    out, busy = [], {}
    for s, d in sorted(events, key=lambda x: (x[1], x[0])):
        if busy.get(s, pd.Timestamp.min) > d:
            continue
        i, j = NP["ix"].get(d, -1), NP["col"][s]
        if i < 0 or i + H >= len(Rv):
            continue
        rt = Rv[i + 1:i + 1 + H, j]
        if np.isnan(rt).any() or np.isnan(Rv[i, j]):
            continue
        bt = Bv[i, j]
        g = rt.sum() - bt * np.nan_to_num(Rv[i + 1:i + 1 + H, b]).sum()
        f = -Fv[i + 1:i + 1 + H, j].sum() + bt * Fv[i + 1:i + 1 + H, b].sum()
        out.append(g + f - RT * (1 + bt))
        busy[s] = d + pd.Timedelta(days=H)
    return float(np.mean(out))


def simulate(R, F, beta, events, H, cost_mult=1.0):
    """events: lista (sym, día) ordenada; sin solapamiento por token."""
    trades, busy = [], {}
    for s, d in sorted(events, key=lambda x: (x[1], x[0])):
        if busy.get(s, pd.Timestamp.min) > d:
            continue
        t = trade_series(R, F, beta, s, d, H)
        if t is None:
            continue
        t["cost"] *= cost_mult
        t["pnl"] = t["gross"] + t["fund"] - t["cost"]
        busy[s] = d + pd.Timedelta(days=H)
        trades.append((s, d, t))
    return trades


def daily(trades):
    if not trades:
        return pd.DataFrame(columns=["pnl", "gross", "fund", "cost", "op"])
    big = pd.concat([t.assign(_k=j) for j, (_, _, t) in enumerate(trades)])
    g = big.groupby(level=0)
    n = g["_k"].count()
    out = g[["pnl", "gross", "fund", "cost"]].sum().div(n, axis=0)
    op = pd.Series(0.0, index=out.index)
    for _, d, t in trades:
        op[t.index[0]] += 1
    out["op"] = op
    return out


def per_trade(trades):
    return pd.DataFrame([{"sym": s, "day": d, "pnl": t["pnl"].sum(), "gross": t["gross"].sum(),
                          "fund": t["fund"].sum()} for s, d, t in trades])


# ----------------------------------------------------------------------------- métricas (Inv #4, sin cambios)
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
    R, F, beta, ev, syms = load()
    first = {s: R[s].first_valid_index() for s in syms}
    res = {"n_vigente": N_VIGENTE, "tokens": len(syms), "variants": {}}
    series, srs = {}, []
    for k, H in VARIANTS:
        name = f"{k}_H{H}"
        evs = [(s, d) for s in syms for d, c in ev[s].items() if c == k and d >= first[s] and d <= END]
        tr = simulate(R, F, beta, evs, H)
        is_tr = [x for x in tr if x[1] <= IS_END - pd.Timedelta(days=H)]
        oos_tr = [x for x in tr if x[1] >= OOS]
        dly = daily(tr)
        series[name] = dly
        dis = daily(is_tr)
        pt = per_trade(is_tr)
        real = float(pt["pnl"].mean())
        pl = []
        for _ in range(REPS):
            fake = []
            for s, d in [(s, d) for s, d in evs if d <= IS_END - pd.Timedelta(days=H)]:
                live = LIVE.setdefault((s, H), R.index[(R.index >= first[s]) & (R.index <= IS_END - pd.Timedelta(days=H))])
                fake.append((s, live[rng.integers(len(live))]))
            pl.append(fast_mean(R, F, beta, fake, H))
        top = pt["pnl"].sort_values(ascending=False)
        x2 = per_trade([x for x in simulate(R, F, beta, evs, H, 2.0) if x[1] <= IS_END - pd.Timedelta(days=H)])
        sr = sharpe(dis["pnl"])
        srs.append(sr)
        res["variants"][name] = {
            "trades_IS": len(pt), "tokens_IS": int(pt["sym"].nunique()),
            "ops_week_IS": round(len(pt) / ((IS_END - pt["day"].min()).days / 7), 2),
            "gross_per_trade_pct": round(pt["gross"].mean() * 100, 3), "net_per_trade_pct": round(real * 100, 3),
            "funding_per_trade_pct": round(pt["fund"].mean() * 100, 3), "hit": round(float((pt["pnl"] > 0).mean()), 3),
            "sharpe_IS": round(sr, 3), "maxdd_IS_pct": round(max_dd(dis["pnl"]) * 100, 2),
            "halves_daily_sum_pct": halves(dis["pnl"]),
            "net_per_trade_sin_top10_pct": round(top.iloc[10:].mean() * 100, 3),
            "net_per_trade_x2cost_pct": round(x2["pnl"].mean() * 100, 3),
            "placebo_p": round(float(np.mean([p >= real for p in pl])), 3),
            "placebo_mean_pct": round(float(np.mean(pl)) * 100, 3),
            "trades_OOS_sealed": len(oos_tr)}
        print(name, json.dumps(res["variants"][name]), flush=True)
    names = list(series)
    start = min(s.index[0] for s in series.values()) + pd.Timedelta(days=730)
    w, segs = wf([series[n] for n in names], start)
    wis = w[w.index <= IS_END]
    res["wf"] = {"sharpe_IS": round(sharpe(wis["pnl"]), 3), "sum_IS_pct": round(wis["pnl"].sum() * 100, 2),
                 "segments": [{**s, "variant": names[s["variant"]]} for s in segs]}
    best = names[int(np.argmax(srs))]
    sd = float(np.std(srs, ddof=1))
    bis = series[best][series[best].index <= IS_END]["pnl"]
    res["best"] = best
    res["dsr"] = round(dsr(bis, max(sd, 0.5), N_VIGENTE), 4)
    # OOS sellado: se mira una vez, sólo la elegida.
    k, H = best.split("_H")
    H = int(H)
    evs = [(s, d) for s in syms for d, c in ev[s].items() if c == k and d >= OOS and d <= END - pd.Timedelta(days=H)]
    ot = per_trade(simulate(R, F, beta, evs, H))
    res["oos"] = {"variant": best, "trades": len(ot),
                  "net_per_trade_pct": round(float(ot["pnl"].mean()) * 100, 3) if len(ot) else None,
                  "gross_per_trade_pct": round(float(ot["gross"].mean()) * 100, 3) if len(ot) else None}
    print("WF", json.dumps(res["wf"]["sharpe_IS"]), res["wf"]["sum_IS_pct"], "best", best, "DSR", res["dsr"],
          "OOS", json.dumps(res["oos"]))
    os.makedirs(os.path.join(HERE, "out"), exist_ok=True)
    json.dump(res, open(os.path.join(HERE, "out", "results_INV9.json"), "w"), indent=1, ensure_ascii=False, default=str)


if __name__ == "__main__":
    main()
