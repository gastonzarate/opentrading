"""Ronda 8O · hackeos de protocolos (DefiLlama /hacks) → corto en el token de la cadena, cubierto con β·BTC:
H1 de PREREG_8O_hacks.md (4 variantes). @quant.

    ~/.cache/opentrading_round4/venv/bin/python research/round4_hf/r8o_run.py

Elige variante por Sharpe IS (hasta 2026-05-31), escribe out/r8o_IS_frozen.json y recién entonces calcula el OOS.
Controles (no suman a N): placebo de tiempo (corrimiento circular 5-60 días, 50 réplicas), ±20 % de H,
costos ×2, sin cobertura, mitades, toro/oso, corr. diaria con la 6, diagnóstico por token.
Salida: out/results_8O.json, out/daily_8O_<id>_IS.csv, out/DONE_8O.
"""
import json
import os
import traceback

import numpy as np
import pandas as pd

import hf_lib as L
import r5a_run as A
import run_round4b as R4B

OUT = A.OUT
N_TOTAL, N_ROUND = int(os.environ.get("N_TOTAL", 957)), 4
IS_END = A.IS_END
START = max(L.START, pd.Timestamp("2021-06-01"))
SEED = 20261130


R8I = os.path.expanduser("~/.cache/opentrading_round4/r7p")


def load():
    raw = L.load()
    D = {"funding": raw["funding"], "h1": {}, "ok": ["ETHUSDT", "BNBUSDT", "SOLUSDT", "BTCUSDT"], "F": {}, "hedge": True}
    hk = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "data_8o", "hacks.json")))
    MAP = {"Ethereum": "ETHUSDT", "Arbitrum": "ETHUSDT", "Optimism": "ETHUSDT", "Base": "ETHUSDT",
           "BSC": "BNBUSDT", "Solana": "SOLUSDT", "Bitcoin": "BTCUSDT"}
    ev = []
    for x in hk:
        sym = MAP.get(x["chain"][0]) if x.get("chain") else None
        if sym:
            ev.append((pd.Timestamp(x["date"], unit="s").normalize(), sym, float(x.get("amount") or 0)))
    D["ev"] = pd.DataFrame(ev, columns=["d", "sym", "amt"])
    B = pd.read_parquet(os.path.join(R8I, "BTCUSDT_1h.parquet")).asfreq("1h").ffill()
    D["B"] = B
    rb = np.log(B["close"]).diff()
    vb = rb.shift(1).rolling(720, min_periods=360).var()
    Rb = np.log(B["close"]).diff(4)
    for s in D["ok"]:
        if s == "BTCUSDT":
            D["h1"][s] = B
            D["F"][s] = pd.DataFrame({"beta": pd.Series(0.0, index=B.index)})
            continue
        X = pd.read_parquet(os.path.join(R8I, f"{s}_1h.parquet")).asfreq("1h").ffill().reindex(B.index).ffill()
        ra = np.log(X["close"]).diff()
        beta = ra.shift(1).rolling(720, min_periods=360).cov(rb.shift(1)) / vb
        D["h1"][s] = X
        D["F"][s] = pd.DataFrame({"beta": beta})
    return D


def pairs_for(h, D):
    return list(D["ok"])


def signal(D, s, h, p, sc=1.0):
    A_, H = p
    H = max(1, int(round(H * sc)))
    idx = D["h1"][s].index
    e = D["ev"]
    days = e[(e["sym"] == s) & (e["amt"] >= A_)]["d"].unique()
    # el día D cerró en la barra de las 23:00 (cierra 24:00) → entrada en la apertura de D+1 00:00
    sb = pd.DatetimeIndex(days) + pd.Timedelta("23h")
    a = pd.Series(0, index=idx)
    a[a.index.isin(sb)] = -1
    a = a.to_numpy().astype(int)
    a[idx < START] = 0
    return a, H


def hedge(D, s, t):
    """Pata BTC de cada trade: lado −side × β, mismas barras, costo y funding de BTC × β."""
    B, f = D["B"], D["funding"]["BTCUSDT"]
    op, idx = B["open"].to_numpy(), B.index
    days = idx.normalize()
    pos = {ts: i for i, ts in enumerate(idx)}
    beta = D["F"][s]["beta"]
    gs, ns, Ls = [], [], []
    for r in t.itertuples():
        e, x = pos[r.t_in], pos[r.t_out]
        b = float(np.clip(beta.iloc[e - 1], 0.0, 3.0)) if np.isfinite(beta.iloc[e - 1]) else 1.0
        side = -r.side * b
        legs = dict(r.legs)
        prev = op[e]
        for j in range(e + 1, x + 1):
            if days[j] != days[j - 1] or j == x:
                d = days[j - 1] if days[j] != days[j - 1] else days[x]
                legs[d] = legs.get(d, 0.0) + side * (op[j] - prev) / op[e]
                prev = op[j]
        legs[days[e]] = legs.get(days[e], 0.0) - b * L.COST / 2
        legs[days[x]] = legs.get(days[x], 0.0) - b * L.COST / 2
        fu = f[(f.index > r.t_in) & (f.index <= r.t_out)]
        for ts, v in fu.items():
            legs[ts.normalize()] = legs.get(ts.normalize(), 0.0) - side * v
        g = side * (op[x] / op[e] - 1.0)
        gs.append(r.gross + g)
        ns.append(r.net + g - side * fu.sum() - b * L.COST)
        Ls.append(legs)
    t = t.copy()
    t["gross"], t["net"], t["legs"] = gs, ns, Ls
    return t


def run(D, h, p, sc=1.0, roll=None):
    parts = []
    for s in pairs_for(h, D):
        X = D["h1"][s]
        sig, H = signal(D, s, h, p, sc)
        if roll is not None:
            m = X.index >= START
            sig = sig.copy()
            sig[m] = np.roll(sig[m], roll)
        t = L.trades_from_signals(X, sig, H, D["funding"][s])
        t = hedge(D, s, t) if (len(t) and D["hedge"] and s != "BTCUSDT") else t
        t["pair"] = s
        parts.append(t)
    return pd.concat(parts, ignore_index=True)


def stats(t, start, end):
    d = L.daily_series(t, start=start, end=end)
    weeks = (d.index[-1] - d.index[0]).days / 7
    return d, {"trades": int(len(t)), "ops_week": round(len(t) / weeks, 2),
               "gross_pct": round(float(t["gross"].mean() * 100), 4) if len(t) else None,
               "net_pct": round(float(t["net"].mean() * 100), 4) if len(t) else None,
               "win": round(float((t["net"] > 0).mean()), 3) if len(t) else None,
               "pnl_pct": round(float(d.sum() * 100), 2), "sharpe": round(L.sharpe(d), 3),
               "maxdd_pct": round(L.max_dd(d) * 100, 2)}


G = [(5e6, 24), (5e6, 72), (10e6, 24), (10e6, 72)]  # monto mínimo USD, H horas
HYP = {"H1": G}


def main():
    D = load()
    cov = {}
    e6 = pd.read_csv(R4B.E6, index_col=0, parse_dates=True).iloc[:, 0]
    btc_d = L.resample(L.load()["k15"]["BTCUSDT"], "1D")["close"]
    bull = (btc_d > btc_d.rolling(200).mean()).shift(1).fillna(False)
    end = D["h1"]["ETHUSDT"].index[-1].normalize() - pd.Timedelta("1D")
    res = {"n_total": N_TOTAL, "n_round": N_ROUND, "cost_rt": L.COST, "data_end": str(end.date()),
           "pairs": {h: pairs_for(h, D) for h in HYP}, "p_diag": cov, "hyp": {}}
    frozen, fulls = {}, {}
    rng = np.random.default_rng(SEED)
    for h, grid in HYP.items():
        rows = []
        for p in grid:
            full = run(D, h, p)
            rows.append({"params": list(p), "_full": full, "_t": full[full["t_in"] < L.OOS_START].reset_index(drop=True)})
        ds = [stats(r["_t"], START, IS_END) for r in rows]
        j = int(np.argmax([x[1]["sharpe"] for x in ds]))
        d, st = ds[j]
        bp = tuple(rows[j]["params"])
        r = {"best": list(bp), "grid": [{"params": rr["params"], **x[1]} for rr, x in zip(rows, ds)], "is": st}
        wt, segs = R4B.walk_forward(rows, IS_END + pd.Timedelta("1D"))
        wd = L.daily_series(wt, start=pd.Timestamp("2022-01-01"), end=IS_END)
        r["wf"] = {"sharpe": round(L.sharpe(wd), 3), "pnl_pct": round(float(wd.sum() * 100), 2),
                   "ops": int(len(wt)), "segs": [x["params"] for x in segs]}
        r["dsr_N%d" % N_TOTAL] = A.VD.dsr(d, N_TOTAL)
        r["dsr_Nround"] = A.VD.dsr(d, N_ROUND)
        o = e6.reindex(d.index).fillna(0)
        m = (d != 0) | (o != 0)
        r["corr_e6"] = round(float(d[m].corr(o[m])), 3) if m.sum() > 30 else None
        bm = bull.reindex(d.index).fillna(False).astype(bool)
        r["pnl_bull_pct"], r["pnl_bear_pct"] = round(float(d[bm].sum() * 100), 2), round(float(d[~bm].sum() * 100), 2)
        r["x2_pnl_pct"] = round(float(L.daily_series(rows[j]["_t"], start=START, end=IS_END, cost_mult=2).sum() * 100), 2)
        half = pd.Timestamp("2023-12-01")
        r["halves_pnl_pct"] = [round(float(d[d.index < half].sum() * 100), 2), round(float(d[d.index >= half].sum() * 100), 2)]
        rob = {}
        for sc in (0.8, 1.2):
            tt = run(D, h, bp, sc)
            rob[str(sc)] = stats(tt[tt["t_in"] < L.OOS_START], START, IS_END)[1]
        r["robust_pm20"] = rob
        D["hedge"] = False
        tt = run(D, h, bp)
        r["sin_cobertura"] = stats(tt[tt["t_in"] < L.OOS_START], START, IS_END)[1]
        D["hedge"] = True
        r["por_token"] = {s: stats(g, START, IS_END)[1] for s, g in rows[j]["_t"].groupby("pair")}
        ti = pd.to_datetime(rows[j]["_t"]["t_in"]).sort_values()
        r["episodes_is"] = int(1 + (ti.diff() > pd.Timedelta("8h")).sum()) if len(ti) else 0
        r["is_sin_top10_dias_pct"] = round(float(d.sort_values().iloc[:-10].sum() * 100), 2)
        ps = []
        for _ in range(50):
            sh = int(rng.integers(5 * 24, 60 * 24)) * int(rng.choice([-1, 1]))  # barras de 1 h
            pt = run(D, h, bp, roll=sh)
            ps.append(stats(pt[pt["t_in"] < L.OOS_START], START, IS_END)[1]["sharpe"])
        r["placebo_time"] = {"n": 50, "mean_sharpe": round(float(np.mean(ps)), 3),
                             "p": round(float(np.mean(np.array(ps) >= st["sharpe"])), 3)}
        d.to_csv(os.path.join(OUT, f"daily_8O_{h}_IS.csv"), header=["pnl"])
        fulls[h], frozen[h], res["hyp"][h] = rows[j]["_full"], list(bp), r
        print(h, r["best"], st, "WF", r["wf"]["sharpe"], "placebo", r["placebo_time"], flush=True)
    json.dump({"frozen_at": pd.Timestamp.now("UTC").isoformat(), "variants": frozen},
              open(os.path.join(OUT, "r8o_IS_frozen.json"), "w"), indent=1)
    for h, full in fulls.items():  # OOS sellado hasta aquí
        oos = full[full["t_in"] >= L.OOS_START]
        res["hyp"][h]["oos"] = stats(oos, L.OOS_START, end)[1] if len(oos) else {"trades": 0}
    json.dump(res, open(os.path.join(OUT, "results_8O.json"), "w"), indent=1, default=str)


if __name__ == "__main__":
    try:
        main()
        open(os.path.join(OUT, "DONE_8O"), "w").write("ok " + pd.Timestamp.now("UTC").isoformat())
    except Exception:  # noqa: BLE001
        open(os.path.join(OUT, "DONE_8O"), "w").write("FAIL\n" + traceback.format_exc())
        raise
