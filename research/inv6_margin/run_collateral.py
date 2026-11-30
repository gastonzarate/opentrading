"""Inv #6 · recortes del ratio de colateral de Binance → corto en el perp. C1 (sin cubrir) y C2 (cubierto contra BTC con β 30 d),
grilla t0 ∈ {publicación, hora efectiva} × H ∈ {24, 72} (PREREG_INV6_collateral.md). @investigacion.

    ~/.cache/opentrading_round4/venv/bin/python research/inv6_margin/run_collateral.py

Elige por Sharpe diario IS (hasta 2026-05-31) entre las 8, escribe out/inv6_IS_frozen.json y recién entonces calcula el OOS.
Controles (no suman a N): ±20 % de H, costos ×2, mitades, WF, placebo de tiempo (200 corrimientos −7 a −180 días), IS sin los
10 mejores episodios, regímenes SMA200 de BTC, corr. diaria con la 6. Salida: out/results_INV6.json.
"""
import glob
import json
import math
import os
from statistics import NormalDist

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
D, OUT = os.path.join(HERE, "data"), os.path.join(HERE, "out")
E6 = "/Users/gaston/Documents/Code/opentrading/research/validation/out/exploit6_daily_returns.csv"
N_VIGENTE = int(os.environ.get("N_VIGENTE", 851))
IS_END, OOS0, END = pd.Timestamp("2026-05-31 23:59"), pd.Timestamp("2026-06-01"), pd.Timestamp("2026-11-30")
COST, SEED = 0.0014, 20261130
GRID = [(h, t, H) for h in ("C1", "C2") for t in ("pub", "eff") for H in (24, 72)]


def load():
    K, F = {}, {}
    for fn in glob.glob(os.path.join(D, "k", "k_*.csv")):
        s = os.path.basename(fn).split("_")[1]
        x = pd.read_csv(fn, header=None)
        if not str(x.iloc[0, 0]).isdigit():
            x = x.iloc[1:]
        x = x.iloc[:, :5].astype(float)
        ts = x[0].astype("int64")
        ts = np.where(ts > 1e14, ts // 1000, ts)  # algunos diarios recientes vienen en microsegundos
        K.setdefault(s, []).append(pd.DataFrame({"o": x[1].values, "c": x[4].values}, index=pd.to_datetime(ts, unit="ms")))
    K = {s: pd.concat(v).sort_index().loc[lambda d: ~d.index.duplicated()] for s, v in K.items()}
    for fn in glob.glob(os.path.join(D, "k", "f_*.csv")):
        s = os.path.basename(fn).split("_")[1]
        x = pd.read_csv(fn)
        F.setdefault(s, []).append(pd.Series(x.iloc[:, 2].astype(float).values, index=pd.to_datetime(x.iloc[:, 0].astype("int64"), unit="ms")))
    F = {s: pd.concat(v).sort_index() for s, v in F.items()}
    return K, F, json.load(open(os.path.join(D, "events.json")))


def leg(K, F, s, ent, H, side):
    X = K.get(s)
    if X is None or ent not in X.index:
        return None
    ext = min(ent + pd.Timedelta(hours=H), X.index[-1])
    sub = X.loc[ent:ext]
    if len(sub) < 2:
        return None
    r = side * (sub["c"].iloc[-1] / sub["o"].iloc[0] - 1)
    f = F.get(s)
    fund = -side * float(f.loc[ent:ext].sum()) if f is not None else 0.0  # el corto cobra funding positivo
    return r + fund, ext


def beta(K, s, ent):
    a, b = K.get(s), K.get("BTCUSDT")
    if a is None or b is None:
        return 1.0
    w = pd.concat([a["c"].loc[ent - pd.Timedelta(days=30):ent - pd.Timedelta(hours=1)].pct_change(),
                   b["c"].loc[ent - pd.Timedelta(days=30):ent - pd.Timedelta(hours=1)].pct_change()], axis=1).dropna()
    if len(w) < 200 or w.iloc[:, 1].var() == 0:
        return 1.0
    return float(np.clip(w.cov().iloc[0, 1] / w.iloc[:, 1].var(), 0, 3))


def episode(K, F, syms, t0, H, hyp, cost):
    ent = t0.ceil("1h")
    rets, ext = [], None
    for s in syms:
        x = leg(K, F, s, ent, H, -1)
        if x is None:
            continue
        r, ext = x[0] - cost, x[1]
        if hyp == "C2":
            b = beta(K, s, ent)
            y = leg(K, F, "BTCUSDT", ent, H, +1)
            if y is None:
                continue
            r = (r + b * (y[0] - cost)) / (1 + b)  # nocional total 1: corto 1/(1+β), largo β/(1+β)
        rets.append(r)
    return (float(np.mean(rets)), ext) if rets else None


def trades(K, F, ev, hyp, tsel, H, cost=COST, shift=0):
    out = []
    for e in ev:
        ts = e["eff"] if tsel == "eff" and e.get("eff") else e["ts"]
        t0 = pd.Timestamp(ts, unit="ms") - pd.Timedelta(days=shift)
        r = episode(K, F, e["syms"], t0, H, hyp, cost)
        if r:
            out.append((pd.Timestamp(e["ts"], unit="ms"), t0, r[1], r[0]))
    return pd.DataFrame(out, columns=["pub", "t0", "exit", "ret"])


def daily(t, a, b):
    d = pd.Series(0.0, index=pd.date_range(a.normalize(), b.normalize(), freq="1D"))
    for _, r in t[(t.pub >= a) & (t.pub <= b)].iterrows():
        k = r["exit"].normalize()
        if k in d.index:
            d[k] += 0.5 * r["ret"]  # 1/2 capital por episodio (episodios simultáneos repartidos)
    return d


def sharpe(d):
    return float(d.mean() / d.std() * np.sqrt(365)) if len(d) > 2 and d.std() > 0 else 0.0


def stats(t, a, b):
    d = daily(t, a, b)
    tt = t[(t.pub >= a) & (t.pub <= b)]
    eq = (1 + d).cumprod()
    return dict(trades=int(len(tt)), ops_week=round(len(tt) / max(1, (b - a).days / 7), 3),
                net_pct=round(100 * tt.ret.mean(), 3) if len(tt) else None,
                gross_pct=round(100 * (tt.ret.mean() + COST), 3) if len(tt) else None,
                win=round(float((tt.ret > 0).mean()), 3) if len(tt) else None,
                pnl_pct=round(100 * float(eq.iloc[-1] - 1), 2), sharpe=round(sharpe(d), 3),
                maxdd_pct=round(100 * float((eq / eq.cummax() - 1).min()), 2)), d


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
    return float(nd.cdf((sr - sr0) * math.sqrt(T - 1) / math.sqrt(max(1e-12, 1 - g3 * sr + (g4 - 1) / 4 * sr ** 2))))


def main():
    os.makedirs(OUT, exist_ok=True)
    K, F, ev = load()
    ev = [e for e in ev if any(s in K for s in e["syms"])]
    IS0 = pd.Timestamp(ev[0]["ts"], unit="ms").normalize() if ev else IS_END
    res = {"n_vigente": N_VIGENTE, "cost_rt": COST, "events_with_perp": len(ev), "is_start": str(IS0.date()),
           "events_is": sum(pd.Timestamp(e["ts"], unit="ms") <= IS_END for e in ev), "grid": []}
    if res["events_is"] < 30:
        res["verdict"] = "sin datos (< 30 episodios con recorte y perp en IS)"
        json.dump(res, open(os.path.join(OUT, "results_INV6.json"), "w"), indent=1)
        print(json.dumps(res, indent=1)); return
    T, srs = {}, []
    for g in GRID:
        T[g] = trades(K, F, ev, *g)
        s, _ = stats(T[g], IS0, IS_END)
        res["grid"].append({"params": list(g), **s}); srs.append(s["sharpe"])
    best = max(GRID, key=lambda g: stats(T[g], IS0, IS_END)[0]["sharpe"])
    hyp, tsel, H = best
    t = T[best]
    s, d = stats(t, IS0, IS_END)
    res["best"], res["is"] = list(best), s
    json.dump({"best": list(best), "is": s}, open(os.path.join(OUT, "inv6_IS_frozen.json"), "w"), indent=1)
    res["dsr"] = round(dsr(d, float(np.std(srs)), N_VIGENTE), 4)
    ti = t[(t.pub >= IS0) & (t.pub <= IS_END)].sort_values("ret")
    res["is_ex_top10_net_pct"] = round(100 * ti.ret.iloc[:-10].mean(), 3) if len(ti) > 10 else None
    res["is_ex_top2_pnl_pct"] = round(100 * 0.5 * ti.ret.iloc[:-2].sum(), 2) if len(ti) > 2 else None
    res["robust"] = {f"H{h}": stats(trades(K, F, ev, hyp, tsel, h), IS0, IS_END)[0] for h in (round(H * 0.8), round(H * 1.2))}
    res["cost_x2"] = stats(trades(K, F, ev, hyp, tsel, H, cost=2 * COST), IS0, IS_END)[0]
    mid = IS0 + (IS_END - IS0) / 2
    res["halves"] = [stats(t, IS0, mid)[0], stats(t, mid, IS_END)[0]]
    span = (IS_END - IS0).days
    tr, te = (730, 182) if span >= 912 else (365, 91)
    res["wf_windows"] = [tr, te]
    parts, s0 = [], IS0 + pd.Timedelta(days=tr)
    while s0 < IS_END:
        s1 = min(s0 + pd.Timedelta(days=te), IS_END)
        g = max(GRID, key=lambda g: stats(T[g], s0 - pd.Timedelta(days=tr), s0)[0]["sharpe"])
        parts.append(daily(T[g], s0, s1)); s0 = s1 + pd.Timedelta("1D")
    w = pd.concat(parts) if parts else pd.Series(dtype=float)
    res["wf"] = {"sharpe": round(sharpe(w), 3), "pnl_pct": round(100 * float((1 + w).prod() - 1), 2) if len(w) else None}
    rng = np.random.default_rng(SEED)
    pl = [stats(trades(K, F, ev, hyp, tsel, H, shift=int(sh)), IS0, IS_END)[0]["sharpe"] for sh in rng.integers(7, 181, 200)]
    res["placebo"] = {"sharpe_mean": round(float(np.mean(pl)), 3), "p": round(float((np.array(pl) >= s["sharpe"]).mean()), 3)}
    b = K["BTCUSDT"]["c"].resample("1D").last()
    bull = (b > b.rolling(200).mean()).reindex(ti.pub.dt.normalize().values).values
    res["regimes"] = {"bull_net_pct": round(100 * ti.ret[bull == True].mean(), 3) if (bull == True).any() else None,
                      "bear_net_pct": round(100 * ti.ret[bull == False].mean(), 3) if (bull == False).any() else None,
                      "by_year": {int(y): round(100 * g.ret.mean(), 3) for y, g in ti.groupby(ti.pub.dt.year)}}
    try:
        e6 = pd.read_csv(E6, index_col=0, parse_dates=True).iloc[:, 0]
        res["corr_e6"] = round(float(pd.concat([d, e6], axis=1, join="inner").corr().iloc[0, 1]), 3)
    except Exception as ex:
        res["corr_e6"] = str(ex)
    res["oos"] = stats(t, OOS0, END)[0]
    json.dump(res, open(os.path.join(OUT, "results_INV6.json"), "w"), indent=1, default=str)
    print(json.dumps(res, indent=1, default=str))


if __name__ == "__main__":
    main()
