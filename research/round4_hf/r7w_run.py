"""Ronda 7W · listado spot (Upbit KRW / Binance) de monedas con perp USDT-M: L1 de PREREG_7W_spotlist.md (4 variantes). @quant.

    ~/.cache/opentrading_round4/venv/bin/python research/round4_hf/r7w_run.py

Datos de ~/.cache/opentrading_round4/r7w (r7w_fetch_upbit.py, r7w_fetch_binance.py, r7w_fetch.py).
Elige variante por Sharpe diario IS (hasta 2026-05-31), escribe out/r7w_IS_frozen.json y recién entonces calcula el OOS.
Controles (no suman a N): WF 730/182 sobre las 4 variantes, placebo de tiempo (50 corrimientos −7 a −180 días), ±20 % de H,
costos ×2, mitades, IS sin los 10 mejores episodios, corr. diaria con la 6. Salida: out/results_7W.json.
"""
import glob
import json
import os

import numpy as np
import pandas as pd

from neff import dsr_v11

D7 = os.path.expanduser("~/.cache/opentrading_round4/r7w")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
E6 = "/Users/gaston/Documents/Code/opentrading/research/validation/out/exploit6_daily_returns.csv"
N_TOTAL, N_ROUND = int(os.environ.get("N_TOTAL", 827)), 4
IS0, IS_END, OOS0, END = pd.Timestamp("2021-01-01"), pd.Timestamp("2026-05-31 23:59"), pd.Timestamp("2026-06-01"), pd.Timestamp("2026-11-30")
COST, SEED, H0 = 0.0014, 20261130, 24
GRID = [(src, side) for src in ("upbit", "binance") for side in (-1, 1)]  # -1 = revertir (corto), +1 = seguir (largo)


def load():
    K, F = {}, {}
    for fn in glob.glob(os.path.join(D7, "k", "k_*.csv")):
        s = os.path.basename(fn).split("_")[1]
        x = pd.read_csv(fn, header=None)
        if not str(x.iloc[0, 0]).isdigit():
            x = x.iloc[1:]
        x = x.iloc[:, :5].astype(float)
        t = pd.to_datetime(x[0].astype("int64"), unit="ms")
        K.setdefault(s, []).append(pd.DataFrame({"o": x[1].values, "c": x[4].values}, index=t))
    K = {s: pd.concat(v).sort_index().loc[lambda d: ~d.index.duplicated()] for s, v in K.items()}
    for fn in glob.glob(os.path.join(D7, "k", "f_*.csv")):
        s = os.path.basename(fn).split("_")[1]
        x = pd.read_csv(fn)
        F.setdefault(s, []).append(pd.Series(x.iloc[:, 2].astype(float).values, index=pd.to_datetime(x.iloc[:, 0].astype("int64"), unit="ms")))
    F = {s: pd.concat(v).sort_index() for s, v in F.items()}
    ev = json.load(open(os.path.join(D7, "events.json")))
    return K, F, ev


def episode(K, F, syms, t0, H, side, cost, t_real):
    rets = []
    for s in syms:
        X = K.get(s)
        if X is None or len(X) == 0:
            continue
        if (t_real - pd.Timedelta("24h")).floor("1h") not in X.index:  # el perp ya cotizaba 24 h antes del anuncio real
            continue
        ent = t0.ceil("1h")
        ext = ent + pd.Timedelta(hours=H)
        if ent not in X.index or ext > X.index[-1]:
            continue
        sub = X.loc[ent:ext]
        if len(sub) < 2:
            continue
        r = side * (sub["c"].iloc[-2] / sub["o"].iloc[0] - 1)  # sale al cierre de la barra que termina en ext
        f = F.get(s)
        fund = -side * float(f.loc[ent:ext - pd.Timedelta("1s")].sum()) if f is not None else 0.0
        rets.append(r + fund - cost)
    return (float(np.mean(rets)), ext) if rets else None


def trades(K, F, ev, src, side, H=H0, cost=COST, shift=None):
    out = []
    for e in ev:
        if e["src"] != src:
            continue
        tr = pd.Timestamp(e["ts"], unit="ms")
        t0 = tr - pd.Timedelta(days=shift) if shift is not None else tr
        r = episode(K, F, e["syms"], t0, H, side, cost, t0)
        if r:
            out.append((t0, r[1], r[0]))
    return pd.DataFrame(out, columns=["t0", "exit", "ret"])


def daily(t, a, b):
    idx = pd.date_range(a.normalize(), b.normalize(), freq="1D")
    d = pd.Series(0.0, index=idx)
    t = t[(t.t0 >= a) & (t.t0 <= b)]
    for _, r in t.iterrows():
        k = r["exit"].normalize()
        if k in d.index:
            d[k] += 0.5 * r["ret"]  # 1/2 capital por episodio
    return d


def stats(t, a, b):
    d = daily(t, a, b)
    tt = t[(t.t0 >= a) & (t.t0 <= b)]
    sr = float(d.mean() / d.std() * np.sqrt(365)) if d.std() > 0 else 0.0
    eq = (1 + d).cumprod()
    return dict(trades=int(len(tt)), ops_week=round(len(tt) / ((b - a).days / 7), 3),
                net_pct=round(100 * tt.ret.mean(), 3) if len(tt) else None,
                gross_pct=round(100 * (tt.ret.mean() + COST), 3) if len(tt) else None,
                win=round(float((tt.ret > 0).mean()), 3) if len(tt) else None,
                pnl_pct=round(100 * float(eq.iloc[-1] - 1), 2), sharpe=round(sr, 3),
                maxdd_pct=round(100 * float((eq / eq.cummax() - 1).min()), 2)), d


def walk_forward(T):
    """Cada 182 días elige la variante con mejor Sharpe diario en los 730 previos (todo el período, IS+OOS)."""
    D = {k: daily(v, IS0, END) for k, v in T.items()}
    cur, parts, picks = IS0 + pd.Timedelta(days=730), [], []
    while cur < END:
        nxt = min(cur + pd.Timedelta(days=182), END)
        tr = {k: d.loc[cur - pd.Timedelta(days=730):cur - pd.Timedelta(days=1)] for k, d in D.items()}
        k = max(tr, key=lambda k: tr[k].mean() / tr[k].std() if tr[k].std() > 0 else -9)
        parts.append(D[k].loc[cur:nxt - pd.Timedelta(days=1)]); picks.append([str(cur.date()), list(k)])
        cur = nxt
    w = pd.concat(parts)
    eq = (1 + w).cumprod()
    return dict(sharpe=round(float(w.mean() / w.std() * np.sqrt(365)), 3) if w.std() > 0 else 0.0,
                pnl_pct=round(100 * float(eq.iloc[-1] - 1), 2), maxdd_pct=round(100 * float((eq / eq.cummax() - 1).min()), 2), picks=picks)


def main():
    K, F, ev = load()
    res = {"n_total": N_TOTAL, "n_round": N_ROUND, "cost_rt": COST, "symbols_with_klines": len(K),
           "events": {s: sum(e["src"] == s for e in ev) for s in ("upbit", "binance")}, "grid": []}
    T = {g: trades(K, F, ev, *g) for g in GRID}
    best, bsr = None, -9
    for g in GRID:
        s, _ = stats(T[g], IS0, IS_END)
        res["grid"].append({"params": list(g), **s})
        if s["trades"] >= 5 and s["sharpe"] > bsr:
            best, bsr = g, s["sharpe"]
    res["best"] = best
    t = T[best]
    s, d = stats(t, IS0, IS_END)
    res["is"] = s
    json.dump({"best": best, "is": s}, open(os.path.join(OUT, "r7w_IS_frozen.json"), "w"), indent=1)
    res["dsr_Ntotal"] = round(dsr_v11(d, N_TOTAL), 4)
    res["dsr_Nround"] = round(dsr_v11(d, N_ROUND), 4)
    ti = t[(t.t0 >= IS0) & (t.t0 <= IS_END)].sort_values("ret")
    res["is_ex_top10_net_pct"] = round(100 * ti.ret.iloc[:-10].mean(), 3) if len(ti) > 10 else None
    res["robust"] = {f"H{h}": stats(trades(K, F, ev, *best, H=h), IS0, IS_END)[0] for h in (19, 29)}
    res["cost_x2"] = stats(trades(K, F, ev, *best, cost=2 * COST), IS0, IS_END)[0]
    mid = IS0 + (IS_END - IS0) / 2
    res["halves"] = [stats(t, IS0, mid)[0], stats(t, mid, IS_END)[0]]
    res["wf_730_182"] = walk_forward(T)
    rng = np.random.default_rng(SEED)
    pl = []
    for sh in rng.integers(7, 181, 50):
        tp = trades(K, F, ev, *best, shift=int(sh))
        pl.append(stats(tp, IS0, IS_END)[0]["sharpe"] if len(tp) else 0.0)
    res["placebo"] = {"sharpe_mean": round(float(np.mean(pl)), 3), "p": round(float((np.array(pl) >= s["sharpe"]).mean()), 3)}
    try:
        e6 = pd.read_csv(E6, index_col=0, parse_dates=True).iloc[:, 0]
        j = pd.concat([d, e6], axis=1, join="inner")
        res["corr_e6"] = round(float(j.corr().iloc[0, 1]), 3)
    except Exception as ex:
        res["corr_e6"] = str(ex)
    res["oos"] = stats(t, OOS0, END)[0]
    json.dump(res, open(os.path.join(OUT, "results_7W.json"), "w"), indent=1, default=str)
    print(json.dumps(res, indent=1, default=str))


if __name__ == "__main__":
    main()
