"""Ronda 8F · liquidaciones diarias reales (Coinalyze) → reversión en el perp (familia 43, PREREG_8F_liqs.md, 4 variantes). @quant.

    ~/.cache/opentrading_round4/venv/bin/python research/round4_hf/r8f_run.py

Datos: r8f_fetch.py (liq_<COIN>.parquet, oi_<COIN>.parquet). Precio: velas de 1 h de Binance (r7p) agregadas a días UTC completos.
Señal del día d con datos cerrados (liquidaciones de d, OI al cierre de d-1), entrada al open de d+1, salida a H días.
Si el mismo día-par disparan largo y corto (V3/V4), no se opera (declarado aquí, antes de correr).
Elige por Sharpe diario IS, escribe out/r8f_IS_frozen.json y recién entonces calcula el OOS (desde 2026-06-01).
"""
import json
import os
import traceback

import numpy as np
import pandas as pd

import hf_lib as L
import r5a_run as A
import run_round4b as R4B
import r7y_run as Y

OUT = A.OUT
N_TOTAL, N_ROUND = int(os.environ.get("N_TOTAL", 897)), 4
IS_END = A.IS_END
SEED = 20261130
C8F = os.path.expanduser("~/.cache/opentrading_round4/r8f")
R7P = os.path.expanduser("~/.cache/opentrading_round4/r7p")
COIN = {s: s.replace("USDT", "") for s in L.PAIRS}


def load():
    raw = L.load()
    D = {"funding": raw["funding"], "d1": {}, "zl": {}, "zs": {}}
    for s in L.PAIRS:
        X = pd.read_parquet(os.path.join(R7P, f"{s}_1h.parquet"))[["open", "high", "low", "close"]]
        n = X["close"].resample("1D").count()
        X = X.resample("1D").agg({"open": "first", "high": "max", "low": "min", "close": "last"})[n == 24].asfreq("1D").ffill()
        D["d1"][s] = X
        lq = pd.read_parquet(os.path.join(C8F, f"liq_{COIN[s]}.parquet"))
        oi = pd.read_parquet(os.path.join(C8F, f"oi_{COIN[s]}.parquet"))["oi_close"]
        oi_prev = oi.shift(1)
        for side, col, key in (("L", "liq_long_usd", "zl"), ("S", "liq_short_usd", "zs")):
            x = np.log(lq[col] / oi_prev.reindex(lq.index) + 1e-6)
            z = (x - x.rolling(90, min_periods=90).mean().shift(1)) / x.rolling(90, min_periods=90).std().shift(1)
            D[key][s] = z.reindex(X.index)
    return D


START = None  # se fija en main: primer día con z válido en todos los pares


def signal(D, s, p, sc=1.0):
    k, H, mode = p
    k, H = k * sc, max(1, int(round(H * sc)))
    zl, zs = D["zl"][s].to_numpy(), D["zs"][s].to_numpy()
    lo = np.nan_to_num(zl, nan=-9) >= k
    sh = np.nan_to_num(zs, nan=-9) >= k
    a = np.zeros(len(zl), dtype=int)
    if mode in ("L", "LS"):
        a[lo] = 1
    if mode in ("S", "LS"):
        a[sh & ~lo] = -1
        if mode == "LS":
            a[sh & lo] = 0
    a[D["d1"][s].index < START] = 0
    return a, H


def run(D, p, sc=1.0, roll=None):
    parts = []
    for s in L.PAIRS:
        X = D["d1"][s]
        sig, H = signal(D, s, p, sc)
        if roll is not None:
            m = X.index >= START
            sig = sig.copy()
            sig[m] = np.roll(sig[m], roll)
        t = L.trades_from_signals(X, sig, H, D["funding"][s])
        t["pair"] = s
        parts.append(t)
    return pd.concat(parts, ignore_index=True)


def stats(t, start, end):
    return Y.stats(t, start, end)


G = [(2.0, 1, "L"), (2.0, 1, "S"), (2.0, 1, "LS"), (2.0, 3, "LS")]


def events_8f(D, p):
    ev = set()
    for s in L.PAIRS:
        sig, _ = signal(D, s, p)
        idx = D["d1"][s].index
        ev |= {(s, d) for d, v in zip(idx, sig) if v != 0 and d <= IS_END}
    return ev


def events_7y():
    DY = Y.load()
    Y.START = Y.START  # sin cambios
    ev = set()
    for s in L.PAIRS:
        sig, _ = Y.signal(DY, s, "B1", (3.0, 24))
        idx = DY["h1"][s].index
        ev |= {(s, d.normalize()) for d, v in zip(idx, sig) if v != 0 and d <= IS_END}
    return ev


def events_7h():
    import r7h_run as H7
    DH = H7.load()
    ev = set()
    for s in L.PAIRS:
        mp = H7.near_mass(DH["h1"][s], DH["oi"][s], 10, taker=False)
        sig, _ = H7.signal(DH["h1"][s], DH["oi"][s], mp, 12)
        idx = DH["h1"][s].index
        ev |= {(s, d.normalize()) for d, v in zip(idx, sig) if v != 0 and d <= IS_END}
    return ev


def jacc(a, b):
    return round(len(a & b) / max(1, len(a | b)), 3)


def main():
    global START
    D = load()
    START = max(max(z.first_valid_index() for z in D["zl"].values()), max(z.first_valid_index() for z in D["zs"].values()))
    e6 = pd.read_csv(R4B.E6, index_col=0, parse_dates=True).iloc[:, 0]
    btc_d = D["d1"]["BTCUSDT"]["close"]
    bull = (btc_d > btc_d.rolling(200).mean()).shift(1).fillna(False)
    end = D["d1"]["BTCUSDT"].index[-1]
    res = {"n_total": N_TOTAL, "n_round": N_ROUND, "cost_rt": L.COST, "start": str(START.date()), "data_end": str(end.date()), "hyp": {}}
    rows = []
    for p in G:
        full = run(D, p)
        rows.append({"params": list(p), "_full": full, "_t": full[full["t_in"] < L.OOS_START].reset_index(drop=True)})
    ds = [stats(r["_t"], START, IS_END) for r in rows]
    j = int(np.argmax([x[1]["sharpe"] for x in ds]))
    d, st = ds[j]
    bp = tuple(rows[j]["params"])
    r = {"best": list(bp), "grid": [{"params": rr["params"], **x[1]} for rr, x in zip(rows, ds)], "is": st}
    wf0 = (START + pd.Timedelta(days=730)).normalize()
    wt, segs = R4B.walk_forward(rows, IS_END + pd.Timedelta("1D"), first=wf0)
    wd = L.daily_series(wt, start=wf0, end=IS_END)
    r["wf"] = {"start": str(wf0.date()), "sharpe": round(L.sharpe(wd), 3), "pnl_pct": round(float(wd.sum() * 100), 2),
               "ops": int(len(wt)), "segs": [x["params"] for x in segs]}
    r["dsr_N%d" % N_TOTAL] = A.VD.dsr(d, N_TOTAL)
    r["dsr_Nround"] = A.VD.dsr(d, N_ROUND)
    o = e6.reindex(d.index).fillna(0)
    m = (d != 0) | (o != 0)
    r["corr_e6"] = round(float(d[m].corr(o[m])), 3) if m.sum() > 30 else None
    bm = bull.reindex(d.index).fillna(False).astype(bool)
    r["pnl_bull_pct"], r["pnl_bear_pct"] = round(float(d[bm].sum() * 100), 2), round(float(d[~bm].sum() * 100), 2)
    r["x2_pnl_pct"] = round(float(L.daily_series(rows[j]["_t"], start=START, end=IS_END, cost_mult=2).sum() * 100), 2)
    half = START + (IS_END - START) / 2
    r["halves_pnl_pct"] = [round(float(d[d.index < half].sum() * 100), 2), round(float(d[d.index >= half].sum() * 100), 2)]
    r["robust_pm20"] = {}
    for sc in (0.8, 1.2):
        tt = run(D, bp, sc)
        r["robust_pm20"][str(sc)] = stats(tt[tt["t_in"] < L.OOS_START], START, IS_END)[1]
    tt = rows[j]["_t"]
    r["by_side"] = {str(sd): {"trades": int((tt["side"] == sd).sum()), "net_pct": round(float(tt.loc[tt["side"] == sd, "net"].mean() * 100), 4) if (tt["side"] == sd).any() else None} for sd in (1, -1)}
    r["is_sin_top10_dias_pct"] = round(float(d.sort_values().iloc[:-10].sum() * 100), 2)
    rng = np.random.default_rng(SEED)
    ps = []
    for _ in range(50):
        pt = run(D, bp, roll=int(rng.integers(7, 180)))
        ps.append(stats(pt[pt["t_in"] < L.OOS_START], START, IS_END)[1]["sharpe"])
    r["placebo_time"] = {"n": 50, "mean_sharpe": round(float(np.mean(ps)), 3), "p": round(float(np.mean(np.array(ps) >= st["sharpe"])), 3)}
    e8 = events_8f(D, G[2])
    dup = {"events_V3": len(e8)}
    for name, fn in (("7Y", events_7y), ("7H", events_7h)):
        try:
            e = fn()
            dup[name] = {"events": len(e), "jaccard": jacc(e8, e)}
        except Exception as ex:  # noqa: BLE001
            dup[name] = {"error": repr(ex)[:200]}
    r["duplicate"] = dup
    d.to_csv(os.path.join(OUT, "daily_8F_IS.csv"), header=["pnl"])
    res["hyp"]["F1"] = r
    print(r["best"], st, "WF", r["wf"], "placebo", r["placebo_time"], "dup", dup, flush=True)
    json.dump({"frozen_at": pd.Timestamp.now("UTC").isoformat(), "variants": {"F1": list(bp)}},
              open(os.path.join(OUT, "r8f_IS_frozen.json"), "w"), indent=1)
    full = rows[j]["_full"]  # OOS sellado hasta aquí
    oos = full[full["t_in"] >= L.OOS_START]
    r["oos"] = stats(oos, L.OOS_START, end)[1] if len(oos) else {"trades": 0}
    json.dump(res, open(os.path.join(OUT, "results_8F.json"), "w"), indent=1, default=str)


if __name__ == "__main__":
    try:
        main()
        open(os.path.join(OUT, "DONE_8F"), "w").write("ok " + pd.Timestamp.now("UTC").isoformat())
    except Exception:  # noqa: BLE001
        open(os.path.join(OUT, "DONE_8F"), "w").write("FAIL\n" + traceback.format_exc())
        raise
