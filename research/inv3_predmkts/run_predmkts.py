"""Familia Investigación #3 · PM1-PM2 tasa esperada de la Fed en Kalshi. Reglas en PREREG_INV3_predmkts.md (commit 7c384bf).

Uso: ~/.cache/opentrading_round4/venv/bin/python research/inv3_predmkts/run_predmkts.py
Lee $INV3_DATA (fetch_kalshi_fed.py) y ~/.cache/opentrading_round5/allperps_daily.pkl.
Salida: research/inv3_predmkts/out/results.json y DONE.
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
DATA = os.environ.get("INV3_DATA", os.path.expanduser("~/.cache/opentrading_inv3/data"))
ALL = os.path.expanduser("~/.cache/opentrading_round5/allperps_daily.pkl")
OOS, END = pd.Timestamp("2026-06-01"), pd.Timestamp("2026-10-31")
IS_END = OOS - pd.Timedelta("1D")
WF_FIRST = pd.Timestamp("2023-07-01")
N_VIGENTE = 795  # N vigente según @quant (T-53, 30-11-2026)
RT = 0.0014
MAX_SPREAD = 0.10
PAIRS = ["BTCUSDT", "ETHUSDT"]
VARIANTS = {"PM1": [(k, h) for k in (2, 5) for h in (1, 3)], "PM2": [(k, h) for k in (5, 10) for h in (3, 7)]}
LAG = {"PM1": 1, "PM2": 5}
rng = np.random.default_rng(11)


# ----------------------------------------------------------------------------- datos
def load_market():
    D = pickle.load(open(ALL, "rb"))
    C = D["close"][PAIRS]
    C = C[(C.index >= "2021-01-01") & (C.index <= END)]
    R = C.pct_change(fill_method=None).fillna(0.0)
    fund = {}
    for s in PAIRS:
        f = D["funding"][s].copy()
        f.index = f.index - pd.Timedelta("1ns")
        fund[s] = f.resample("1D").sum()
    F = pd.DataFrame(fund).reindex(R.index).fillna(0.0)
    return R.mean(axis=1), F.mean(axis=1)


def load_kalshi(days):
    meta = json.load(open(os.path.join(DATA, "markets.json")))
    samp = days + pd.Timedelta("23h")  # 23:00 UTC de cada día
    probs, decision = {}, {}
    for m in meta:
        f = os.path.join(DATA, "kalshi_fed", m["ticker"] + ".json")
        if not os.path.exists(f) or m["strike_type"] != "greater":
            continue
        rows = []
        for c in json.load(open(f)):
            yb, ya = c.get("yes_bid", {}), c.get("yes_ask", {})
            b = yb.get("close", yb.get("close_dollars"))  # /historical usa «close», /series «close_dollars»
            a = ya.get("close", ya.get("close_dollars"))
            if b is None or a is None:
                continue
            rows.append((pd.Timestamp(c["end_period_ts"], unit="s"), float(b), float(a)))
        ev = m["event_ticker"]
        decision[ev] = max(decision.get(ev, pd.Timestamp(0)), pd.Timestamp(m["close_time"]).tz_localize(None).normalize())
        if not rows:
            continue
        x = pd.DataFrame(rows, columns=["t", "b", "a"]).drop_duplicates("t", keep="last").set_index("t").sort_index()
        x = x.reindex(x.index.union(samp)).ffill().reindex(samp)
        x.index = days
        mid = (x["b"] + x["a"]) / 2
        mid[(x["a"] - x["b"]) > MAX_SPREAD] = np.nan
        mid[days >= decision[ev]] = np.nan
        probs.setdefault(ev, {})[m["floor_strike"]] = mid
    P = {ev: pd.DataFrame(v) for ev, v in probs.items()}
    return P, decision


def delta_e(P, decision, days, lag):
    """ΔE en pb de la próxima reunión, sobre strikes válidos en ambas fechas."""
    dec = sorted((d, ev) for ev, d in decision.items() if ev in P)
    excl = set()
    for d, _ in dec:
        excl |= {d, d + pd.Timedelta("1D")}
    out = pd.Series(np.nan, index=days)
    for i, d in enumerate(days):
        if d in excl or i < lag:
            continue
        nxt = [ev for dd, ev in dec if dd > d + pd.Timedelta("1D")]
        if not nxt:
            continue
        p = P[nxt[0]]
        a, b = p.loc[d], p.loc[days[i - lag]]
        ok = a.notna() & b.notna()
        if ok.sum() >= 2:
            out[d] = 0.25 * float((a[ok] - b[ok]).sum()) * 100  # pb
    return out


# ----------------------------------------------------------------------------- simulación
def signals(dE, k):
    s = pd.Series(0, index=dE.index)
    s[dE <= -k] = 1
    s[dE >= k] = -1
    return s


def sim(sig, H, R, F, cost_mult=1.0):
    """sig en el día d (23:00 UTC) → posición desde el cierre de d; gana R de d+1..d+H."""
    days = R.index
    pos = np.zeros(len(days))
    entry = np.zeros(len(days))
    cur, exit_i = 0, -1
    s = sig.reindex(days).fillna(0).values
    for i in range(len(days)):
        if i > exit_i:
            cur = 0
        if s[i] != 0:
            if s[i] != cur:
                entry[i] = 1
            cur, exit_i = s[i], i + H
        pos[i] = cur  # posición que gana el retorno del día i+1
    p = pd.Series(pos, index=days)
    held = p.shift(1).fillna(0)
    gross = held * R
    fund = -held * F
    cost = p.diff().abs().fillna(p.abs()) * RT / 2 * cost_mult
    pnl = gross + fund - cost.shift(1).fillna(0)
    bt = pd.DataFrame({"pnl": pnl, "gross": gross, "fund": fund, "cost": cost.shift(1).fillna(0),
                       "op": pd.Series(entry, index=days).shift(1).fillna(0), "pos": held})
    return bt


def trade_pnls(bt):
    tid = (bt["op"] > 0).cumsum().where(bt["pos"] != 0)
    return bt.groupby(tid)["pnl"].sum()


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


def wf(series, train=730, test=182):
    parts, segs, s0 = [], [], WF_FIRST
    while s0 <= END:
        s1 = min(s0 + pd.Timedelta(days=test), END + pd.Timedelta("1D"))
        a = s0 - pd.Timedelta(days=train)
        sc = [sharpe(s[(s.index >= a) & (s.index < s0)]["pnl"]) for s in series]
        j = int(np.argmax(sc))
        parts.append(series[j][(series[j].index >= s0) & (series[j].index < s1)])
        segs.append({"start": str(s0.date()), "variant": j})
        s0 = s1
    return pd.concat(parts), segs


def placebo(sig, H, R, F, start, reps=200):
    isd = sig[(sig.index >= start) & (sig.index <= IS_END)]
    real = sharpe(sim(isd, H, R, F).loc[start:IS_END, "pnl"])
    nz = isd[isd != 0].values
    pool = isd.index.values
    better = 0
    for _ in range(reps):
        s = pd.Series(0, index=isd.index)
        s.loc[rng.choice(pool, len(nz), replace=False)] = rng.permutation(nz)
        if sharpe(sim(s, H, R, F).loc[start:IS_END, "pnl"]) >= real:
            better += 1
    return round(better / reps, 3)


def main():
    os.makedirs(OUT, exist_ok=True)
    R, F = load_market()
    days = R.index
    P, decision = load_kalshi(days)
    res = {"n_vigente": N_VIGENTE, "events": len(P), "variants": {}}
    dEs = {h: delta_e(P, decision, days, LAG[h]) for h in VARIANTS}
    start = min(d.first_valid_index() for d in dEs.values())
    res["is_start"] = str(start.date())
    res["coverage_days"] = {h: int(d.notna().sum()) for h, d in dEs.items()}
    bts = {}
    for h, vs in VARIANTS.items():
        for k, H in vs:
            name = f"{h}_k{k}_H{H}"
            sig = signals(dEs[h], k)
            bt = sim(sig, H, R, F)
            bts[name] = bt
            tp = trade_pnls(bt.loc[start:IS_END])
            res["variants"][name] = {
                "IS": summ(bt, start, IS_END), "OOS": summ(bt, OOS, END),
                "cost2_IS": summ(sim(sig, H, R, F, 2.0), start, IS_END)["pnl_pct"],
                "rob_k-20": summ(sim(signals(dEs[h], k * 0.8), H, R, F), start, IS_END)["sharpe"],
                "rob_k+20": summ(sim(signals(dEs[h], k * 1.2), H, R, F), start, IS_END)["sharpe"],
                "sin_top10_IS_pct": round(float(tp.sort_values().iloc[:-10].sum()) * 100, 2) if len(tp) > 10 else None,
                "placebo_p": placebo(sig, H, R, F, start),
                "long_IS_pct": round(float(bt.loc[start:IS_END].query("pos>0")["pnl"].sum()) * 100, 2),
                "short_IS_pct": round(float(bt.loc[start:IS_END].query("pos<0")["pnl"].sum()) * 100, 2),
            }
    sr_is = [v["IS"]["sharpe"] for v in res["variants"].values()]
    sd = float(np.std(sr_is, ddof=1))
    res["sr_std_ann_IS"] = round(sd, 3)
    for name, bt in bts.items():
        res["variants"][name]["dsr"] = round(dsr(bt.loc[start:END, "pnl"], sd, N_VIGENTE), 4)
    res["wf"] = {}
    for h, vs in VARIANTS.items():
        ser = [bts[f"{h}_k{k}_H{H}"] for k, H in vs]
        w, segs = wf(ser)
        res["wf"][h] = {"sharpe": round(sharpe(w["pnl"]), 3), "pnl_pct": round(w["pnl"].sum() * 100, 2), "segments": segs}
    json.dump(res, open(os.path.join(OUT, "results.json"), "w"), indent=1)
    open(os.path.join(OUT, "DONE"), "w").write("ok")
    print(json.dumps(res, indent=1)[:4000])


if __name__ == "__main__":
    main()
