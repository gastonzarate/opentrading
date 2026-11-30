"""Ronda 7V · anuncios de deslistado de Binance → corto en el perp USDT-M: D1 de PREREG_7V_delist.md (4 variantes). @quant.

    ~/.cache/opentrading_round4/venv/bin/python research/round4_hf/r7v_run.py

Datos de ~/.cache/opentrading_round4/r7v (fetch.py: anuncios catálogo 161 + klines 1 h y funding de data.binance.vision).
Elige variante por Sharpe diario IS (hasta 2026-05-31), escribe out/r7v_IS_frozen.json y recién entonces calcula el OOS.
Controles (no suman a N): placebo de tiempo (50 corrimientos −7 a −180 días), ±20 % de H, costos ×2, mitades,
IS sin los 10 mejores episodios, corr. diaria con la 6. Salida: out/results_7V.json.
"""
import glob
import json
import os

import numpy as np
import pandas as pd

from neff import dsr_v11

D7 = os.path.expanduser("~/.cache/opentrading_round4/r7v")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
E6 = "/Users/gaston/Documents/Code/opentrading/research/validation/out/exploit6_daily_returns.csv"
N_TOTAL, N_ROUND = int(os.environ.get("N_TOTAL", 823)), 4
IS0, IS_END, OOS0 = pd.Timestamp("2021-01-01"), pd.Timestamp("2026-05-31 23:59"), pd.Timestamp("2026-06-01")
COST, SEED = 0.0014, 20261130
GRID = [(u, H) for u in ("fut", "spot") for H in (24, 72)]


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


def episode(K, F, syms, t0, H, cost):
    rets = []
    for s in syms:
        X = K.get(s)
        if X is None or len(X) == 0:
            continue
        ent = t0.ceil("1h")
        if ent not in X.index or ent > X.index[-1] - pd.Timedelta("2h"):
            continue
        ext = min(ent + pd.Timedelta(hours=H), X.index[-1] - pd.Timedelta("2h"))
        sub = X.loc[ent:ext]
        if len(sub) < 2:
            continue
        r = -(sub["c"].iloc[-1] / sub["o"].iloc[0] - 1)
        f = F.get(s)
        fund = float(f.loc[ent:ext].sum()) if f is not None else 0.0  # corto cobra funding positivo, paga negativo
        rets.append(r + fund - cost)
    return (float(np.mean(rets)), ext) if rets else None


def trades(K, F, ev, u, H, cost=COST, shift=None):
    out = []
    for e in ev:
        if e["kind"] != u:
            continue
        t0 = pd.Timestamp(e["ts"], unit="ms")
        if shift is not None:
            t0 = t0 - pd.Timedelta(days=shift)
        r = episode(K, F, e["syms"], t0, H, cost)
        if r:
            out.append((t0, r[1], r[0]))
    return pd.DataFrame(out, columns=["t0", "exit", "ret"])


def daily(t, a, b):
    idx = pd.date_range(a.normalize(), b.normalize(), freq="1D")
    d = pd.Series(0.0, index=idx)
    t = t[(t.t0 >= a) & (t.t0 <= b)]
    for _, r in t.iterrows():
        d[r["exit"].normalize()] = d.get(r["exit"].normalize(), 0.0) + 0.5 * r["ret"]  # 1/2 capital por episodio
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


def main():
    K, F, ev = load()
    res = {"n_total": N_TOTAL, "n_round": N_ROUND, "cost_rt": COST, "symbols_with_klines": len(K),
           "events": {u: sum(e["kind"] == u for e in ev) for u in ("fut", "spot")}, "grid": []}
    best, bsr = None, -9
    for u, H in GRID:
        s, _ = stats(trades(K, F, ev, u, H), IS0, IS_END)
        res["grid"].append({"params": [u, H], **s})
        if s["trades"] >= 5 and s["sharpe"] > bsr:
            best, bsr = (u, H), s["sharpe"]
    res["best"] = best
    if best is None:
        json.dump(res, open(os.path.join(OUT, "results_7V.json"), "w"), indent=1)
        print(json.dumps(res, indent=1)); return
    u, H = best
    t = trades(K, F, ev, u, H)
    s, d = stats(t, IS0, IS_END)
    res["is"] = s
    json.dump({"best": best, "is": s}, open(os.path.join(OUT, "r7v_IS_frozen.json"), "w"), indent=1)
    res["dsr_Ntotal"] = round(dsr_v11(d, N_TOTAL), 4)
    res["dsr_Nround"] = round(dsr_v11(d, N_ROUND), 4)
    ti = t[(t.t0 >= IS0) & (t.t0 <= IS_END)].sort_values("ret")
    res["is_ex_top10_net_pct"] = round(100 * ti.ret.iloc[:-10].mean(), 3) if len(ti) > 10 else None
    res["robust"] = {f"H{h}": stats(trades(K, F, ev, u, h), IS0, IS_END)[0] for h in (round(H * 0.8), round(H * 1.2))}
    res["cost_x2"] = stats(trades(K, F, ev, u, H, cost=2 * COST), IS0, IS_END)[0]
    mid = IS0 + (IS_END - IS0) / 2
    res["halves"] = [stats(t, IS0, mid)[0], stats(t, mid, IS_END)[0]]
    rng = np.random.default_rng(SEED)
    pl = []
    for sh in rng.integers(7, 181, 50):
        tp = trades(K, F, ev, u, H, shift=int(sh))
        pl.append(stats(tp, IS0, IS_END)[0]["sharpe"] if len(tp) else 0.0)
    res["placebo"] = {"sharpe_mean": round(float(np.mean(pl)), 3), "p": round(float((np.array(pl) >= s["sharpe"]).mean()), 3)}
    try:
        e6 = pd.read_csv(E6, index_col=0, parse_dates=True).iloc[:, 0]
        j = pd.concat([d, e6], axis=1, join="inner")
        res["corr_e6"] = round(float(j.corr().iloc[0, 1]), 3)
    except Exception as ex:
        res["corr_e6"] = str(ex)
    res["oos"] = stats(t, OOS0, pd.Timestamp("2026-11-30"))[0]
    json.dump(res, open(os.path.join(OUT, "results_7V.json"), "w"), indent=1, default=str)
    print(json.dumps(res, indent=1, default=str))


if __name__ == "__main__":
    main()
