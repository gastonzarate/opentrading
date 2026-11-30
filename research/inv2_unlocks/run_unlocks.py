"""Familia Investigación #2 · U1-U3 desbloqueos y emisiones. Reglas en PREREG_INV2_unlocks.md (commit 0b1c325).

Uso: ~/.cache/opentrading_round4/venv/bin/python research/inv2_unlocks/run_unlocks.py
Lee ~/.cache/opentrading_unlocks/data (fetch_unlocks.py) y ~/.cache/opentrading_round5/allperps_daily.pkl.
Salida: research/inv2_unlocks/out/results.json y DONE.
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
DATA = os.environ.get("UNLOCK_DATA", os.path.expanduser("~/.cache/opentrading_unlocks/data"))
ALL = os.path.expanduser("~/.cache/opentrading_round5/allperps_daily.pkl")
START, OOS, END = pd.Timestamp("2020-01-01"), pd.Timestamp("2026-06-01"), pd.Timestamp("2026-10-31")
IS_END = OOS - pd.Timedelta("1D")
WF_FIRST = pd.Timestamp("2023-01-01")
N_VIGENTE = 739
RT = 0.0014
W_EV, MAX_LIVE, MIN_QV = 0.2, 5, 5e6
CATS = {"insiders", "privateSale"}
rng = np.random.default_rng(7)


# ----------------------------------------------------------------------------- datos
def load_market():
    D = pickle.load(open(ALL, "rb"))
    days = pd.date_range(START, END, freq="D")
    C = D["close"].reindex(days)
    R = C.pct_change(fill_method=None)
    Q = D["qvol"].reindex(days).fillna(0.0).rolling(30, min_periods=20).mean().shift(1)
    fund = {}
    for s, f in D["funding"].items():
        f = f.copy()
        f.index = f.index - pd.Timedelta("1ns")
        fund[s] = f.resample("1D").sum()
    F = pd.DataFrame(fund).reindex(days).reindex(columns=C.columns).fillna(0.0)
    rb = R["BTCUSDT"]
    beta = (R.rolling(90, min_periods=60).cov(rb).div(rb.rolling(90, min_periods=60).var(), axis=0)).shift(1)
    beta = beta.clip(0.5, 2.0).fillna(1.0)
    return C, R, Q, F, beta


def perp_for(sym, cols):
    if not sym:
        return None
    s = sym.upper()
    for c in (f"{s}USDT", f"1000{s}USDT", f"1000000{s}USDT"):
        if c in cols:
            return c
    return None


def load_unlocks(cols):
    toks = json.load(open(os.path.join(DATA, "symbols.json")))
    ev_rows, supply = [], {}
    for slug, v in toks.items():
        perp = perp_for(v.get("symbol"), cols)
        if perp is None or perp == "BTCUSDT":
            continue
        d = json.load(open(os.path.join(DATA, f"{slug}.json")))
        secs = (d.get("documentedData") or {}).get("data") or []
        if not secs:
            continue
        tot = None
        for sec in secs:
            s = pd.Series({pd.Timestamp(x["timestamp"], unit="s").normalize(): x.get("unlocked") or 0.0 for x in sec["data"]})
            s = s[~s.index.duplicated()]
            tot = s if tot is None else tot.add(s, fill_value=0.0)
        tot = tot.sort_index()
        if perp in supply:  # dos protocolos con el mismo token: me quedo con el de mayor oferta
            if supply[perp].max() >= tot.max():
                continue
        supply[perp] = tot
        for e in (d.get("metadata") or {}).get("events") or []:
            if e.get("unlockType") != "cliff" or e.get("category") not in CATS:
                continue
            n = sum(x for x in (e.get("noOfTokens") or []) if x)
            day = pd.Timestamp(e["timestamp"], unit="s").normalize()
            ev_rows.append({"perp": perp, "day": day, "tokens": n})
    ev = pd.DataFrame(ev_rows)
    ev = ev[(ev.day >= START) & (ev.day <= END)].groupby(["perp", "day"], as_index=False)["tokens"].sum()
    circ = []
    for _, r in ev.iterrows():
        s = supply[r.perp]
        prev = s[s.index < r.day]
        circ.append(float(prev.iloc[-1]) if len(prev) else 0.0)
    ev["circ"] = circ
    ev = ev[ev.circ > 0]
    ev["size"] = ev.tokens / ev.circ
    return ev, supply


# ----------------------------------------------------------------------------- simulación de eventos (U1/U2)
def sim_events(trades, M, cost_mult=1.0):
    """trades: lista de (perp, entry_day, exit_day, side) con side=+1 largo alt/corto BTC, −1 al revés."""
    C, R, Q, F, beta = M
    days = C.index
    live = pd.Series(0.0, index=days)
    legs = []
    for perp, a, b, side in trades:
        if a not in days or b not in days or b <= a:
            continue
        if pd.isna(C.at[a, perp]) or pd.isna(C.at[b, perp]) or Q.at[a, perp] < MIN_QV:
            continue
        idx = days[(days > a) & (days <= b)]
        bt = float(beta.at[a, perp])
        r = side * (R.loc[idx, perp].fillna(0.0) - bt * R.loc[idx, "BTCUSDT"].fillna(0.0))
        f = -side * (F.loc[idx, perp] - bt * F.loc[idx, "BTCUSDT"])
        c = pd.Series(0.0, index=idx)
        c.iloc[0] -= RT * cost_mult * (1 + bt)
        legs.append((a, idx, r + f + c, f, c))
        live.loc[idx] += 1
    scale = (MAX_LIVE / live.clip(lower=MAX_LIVE)).clip(upper=1.0)
    pnl = pd.Series(0.0, index=days)
    fund = pd.Series(0.0, index=days)
    cost = pd.Series(0.0, index=days)
    ops = pd.Series(0.0, index=days)
    per = []
    for a, idx, x, f, c in legs:
        w = W_EV * scale.loc[idx]
        pnl.loc[idx] += w * x
        fund.loc[idx] += w * f
        cost.loc[idx] += w * c
        ops.loc[a] += 1
        per.append((a, float(x.sum())))
    return pd.DataFrame({"pnl": pnl, "fund": fund, "cost": cost, "op": ops}), per


def trades_u(ev, hid, k, W):
    e = ev[ev["size"] >= k]
    if hid == "U1":
        return [(r.perp, r.day - pd.Timedelta(days=W), r.day, -1) for r in e.itertuples()]
    return [(r.perp, r.day, r.day + pd.Timedelta(days=W), +1) for r in e.itertuples()]


def placebo(ev, hid, k, W, M, reps=200):
    C = M[0]
    e = ev[(ev["size"] >= k) & (ev.day <= IS_END)]
    real = [x for a, x in sim_events(trades_u(e, hid, k, W), M)[1]]
    if not real:
        return None
    mu = float(np.mean(real))
    sims = []
    for _ in range(reps):
        fake = e.copy()
        days = []
        for r in e.itertuples():
            ok = C.index[C[r.perp].notna() & (C.index <= IS_END)]
            days.append(ok[rng.integers(len(ok))] if len(ok) else r.day)
        fake["day"] = days
        x = [v for a, v in sim_events(trades_u(fake, hid, k, W), M)[1]]
        sims.append(np.mean(x) if x else 0.0)
    return {"real_mean_pct": round(mu * 100, 3), "placebo_mean_pct": round(float(np.mean(sims)) * 100, 3),
            "p_value": round(float(np.mean(np.array(sims) >= mu)), 3)}


# ----------------------------------------------------------------------------- U3 sección cruzada
def sim_u3(supply, M, L, q, cost_mult=1.0, permute=False):
    C, R, Q, F, beta = M
    days = C.index
    mondays = days[(days.day_of_week == 0) & (days >= START)]
    Wt = pd.DataFrame(0.0, index=days, columns=list(supply))
    for m in mondays:
        sig = {}
        for p, s in supply.items():
            if pd.isna(C.at[m, p]) or Q.at[m, p] < MIN_QV:
                continue
            now = s[s.index <= m]
            fut = s[s.index <= m + pd.Timedelta(days=L)]
            if not len(now) or now.iloc[-1] <= 0:
                continue
            sig[p] = (fut.iloc[-1] - now.iloc[-1]) / now.iloc[-1]
        if len(sig) < 10:
            continue
        sg = pd.Series(sig)
        if permute:
            sg = pd.Series(rng.permutation(sg.values), index=sg.index)
        n = max(1, int(len(sg) / q))
        o = sg.sort_values()
        w = pd.Series(0.0, index=sg.index)
        w[o.index[:n]] = 0.5 / n
        w[o.index[-n:]] = -0.5 / n
        nxt = days[(days > m) & (days <= m + pd.Timedelta(days=7))]
        Wt.loc[nxt, w.index] = w.values
    cols = list(supply)
    Rr = R[cols].fillna(0.0)
    pnl_px = (Wt * Rr).sum(axis=1)
    fund = -(Wt * F[cols]).sum(axis=1)
    turn = Wt.diff().abs().sum(axis=1).fillna(0.0)
    cost = -turn * RT / 2 * cost_mult
    ops = ((Wt.diff().abs() > 0) & (Wt.shift(1).fillna(0) == 0)).sum(axis=1)
    return pd.DataFrame({"pnl": pnl_px + fund + cost, "fund": fund, "cost": cost, "op": ops.astype(float)})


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
    first = x.index[x["op"].gt(0)].min() if x["op"].gt(0).any() else a
    x = x[x.index >= first]
    d = x["pnl"]
    return {"start": str(first.date()), "ops": int(x["op"].sum()), "ops_week": round(x["op"].sum() / max(1e-9, len(x) / 7), 2),
            "pnl_pct": round(d.sum() * 100, 2), "sharpe": round(sharpe(d), 3), "maxdd_pct": round(max_dd(d) * 100, 2),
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


def main():
    os.makedirs(OUT, exist_ok=True)
    M = load_market()
    ev, supply = load_unlocks(M[0].columns)
    res = {"n_vigente": N_VIGENTE, "events_total": int(len(ev)), "tokens_with_perp": len(supply),
           "events_by_size": {f">={k}": int((ev["size"] >= k).sum()) for k in (0.01, 0.03)}, "hyp": {}}
    grids = {"U1": [(0.01, 3), (0.01, 7), (0.03, 3), (0.03, 7)], "U2": [(0.01, 3), (0.01, 7), (0.03, 3), (0.03, 7)],
             "U3": [(30, 3), (30, 5), (90, 3), (90, 5)]}
    all_sr = []
    store = {}
    for hid, grid in grids.items():
        series = []
        for p in grid:
            bt = sim_u3(supply, M, *p) if hid == "U3" else sim_events(trades_u(ev, hid, *p), M)[0]
            series.append(bt)
            all_sr.append(sharpe(bt[bt.index <= IS_END]["pnl"]))
        store[hid] = series
    sr_std = max(0.5, float(np.std(all_sr)))
    for hid, grid in grids.items():
        series = store[hid]
        isr = [sharpe(s[s.index <= IS_END]["pnl"]) for s in series]
        j = int(np.argmax(isr))
        p = grid[j]
        best = series[j]
        w, segs = wf(series)
        if hid == "U3":
            x2 = sim_u3(supply, M, *p, cost_mult=2.0)
            pert = [sim_u3(supply, M, max(1, round(p[0] * f)), p[1]) for f in (0.8, 1.2)]
            plc = [sharpe(sim_u3(supply, M, *p, permute=True)[lambda d: d.index <= IS_END]["pnl"]) for _ in range(30)]
            pl = {"real_is_sharpe": round(isr[j], 3), "perm_mean_sharpe": round(float(np.mean(plc)), 3),
                  "p_value": round(float(np.mean(np.array(plc) >= isr[j])), 3), "reps": 30}
        else:
            x2 = sim_events(trades_u(ev, hid, *p), M, cost_mult=2.0)[0]
            pert = [sim_events(trades_u(ev, hid, p[0] * f, p[1]), M)[0] for f in (0.8, 1.2)]
            pl = placebo(ev, hid, *p, M, reps=100)
        res["hyp"][hid] = {
            "variants": [{"p": list(g), "is": summ(s, START, IS_END)} for g, s in zip(grid, series)],
            "chosen": list(p), "is": summ(best, START, IS_END), "oos": summ(best, OOS, END),
            "wf": summ(w, WF_FIRST, END), "wf_segs": segs, "x2_is": summ(x2, START, IS_END),
            "pm20_is_sharpe": [round(sharpe(q[q.index <= IS_END]["pnl"]), 3) for q in pert],
            "placebo": pl, "dsr_v2": round(dsr(w["pnl"], sr_std, N_VIGENTE), 4),
        }
        print(hid, json.dumps(res["hyp"][hid]["wf"]), json.dumps(res["hyp"][hid]["oos"]), flush=True)
    res["sr_std_ann"] = round(sr_std, 3)
    json.dump(res, open(os.path.join(OUT, "results.json"), "w"), indent=1, default=str)
    open(os.path.join(OUT, "DONE"), "w").write("ok")


if __name__ == "__main__":
    main()
