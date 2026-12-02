"""Ronda 5 · canastas cross-section diarias neutrales (X1-X8). Ver PREREG.md (commit 48ba7d7, antes de correr).

Uso: ~/.cache/opentrading_round4/venv/bin/python research/round5_xs/run_round5.py
Lee la caché de la ronda 4c (no baja datos). Salida: research/round5_xs/out/results.json y daily_<id>.csv.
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
CACHE = os.path.expanduser("~/.cache/opentrading_round4/round4c_data.pkl")
EX6 = "/Users/gaston/Documents/Code/opentrading/research/validation/out/exploit6_daily_returns.csv"
START = pd.Timestamp("2020-01-01")
IS_END = pd.Timestamp("2026-05-31")
OOS_START = pd.Timestamp("2026-06-01")
WF_FIRST = pd.Timestamp("2022-01-01")
SIDE_COST = 0.0007  # 0,14 % ida y vuelta
LEG = 0.10
N_R5 = 32
N_ACUM = 287
MIN_UNIV = 12

GRID = {
    "X1": [dict(L=L, R=R, k=5) for L in (1, 7) for R in (1, 3)],
    "X2": [dict(L=L, R=R, k=5) for L in (3, 7) for R in (1, 3)],
    "X3": [dict(L=L, R=R, k=5) for L in (1, 3) for R in (1, 2)],
    "X4": [dict(L=L, R=R, k=5) for L in (1, 3) for R in (1, 2)],
    "X5": [dict(L=W, R=R, k=5) for W in (30, 60) for R in (3, 7)],
    "X6": [dict(L=L, R=R, k=5) for L in (7, 14) for R in (1, 3)],
    "X7": [dict(L=7, R=R, k=k) for k in (3, 5) for R in (1, 3)],
    "X8": [dict(L=L, R=R, k=5) for L in (1, 3) for R in (1, 2)],
}


# ----------------------------------------------------------------------------- datos
def load():
    D = pickle.load(open(CACHE, "rb"))
    days = pd.date_range(START, pd.Timestamp.now("UTC").tz_localize(None).normalize() - pd.Timedelta("1D"), freq="D")
    close, qv, fund, first = {}, {}, {}, {}
    for s, b in D["h1"].items():
        if not len(b):
            continue
        g = b.resample("1D")
        c = g["close"].last()
        n = g["close"].count()
        close[s] = c.where(n >= 20)  # día incompleto → NaN
        qv[s] = g["qvol"].sum()
        first[s] = b.index[0]
        f = D["funding"].get(s)
        if f is not None and len(f):
            f = f.copy()
            f.index = f.index - pd.Timedelta("1ns")  # el cobro de 00:00 lo paga quien tenía la posición el día anterior
            fund[s] = f.resample("1D").sum()
    C = pd.DataFrame(close).reindex(days)
    Q = pd.DataFrame(qv).reindex(days).fillna(0.0)
    F = pd.DataFrame(fund).reindex(days).reindex(columns=C.columns).fillna(0.0)
    months = pd.date_range(START, days[-1] + pd.offsets.MonthBegin(1), freq="MS")
    mem = pd.DataFrame(False, index=months, columns=C.columns)
    for m in months:
        win = Q[(Q.index >= m - pd.Timedelta(days=90)) & (Q.index < m)].sum()
        elig = [s for s in C.columns if first[s] <= m - pd.Timedelta(days=180)]
        mem.loc[m, win[elig].nlargest(25).index] = True
    U = mem.reindex(days, method="ffill").fillna(False).astype(bool)
    R = C.pct_change(fill_method=None)
    return {"C": C, "R": R, "F": F, "U": U, "fetched_at": D.get("fetched_at"), "days": days}


# ----------------------------------------------------------------------------- señales (valor alto = short)
def zs(x):
    return x.sub(x.mean(axis=1), axis=0).div(x.std(axis=1), axis=0)


def score(M, hid, L):
    C, R, F = M["C"], M["R"], M["F"]
    if hid == "X1":
        return F.rolling(L, min_periods=L).mean()
    if hid == "X2":
        return -(C / C.shift(L) - 1)
    if hid == "X3":
        return C / C.shift(L) - 1
    if hid == "X4":
        b = R["BTCUSDT"]
        beta = R.rolling(60, min_periods=40).cov(b).div(b.rolling(60, min_periods=40).var(), axis=0)
        resid = R.sub(beta.mul(b, axis=0))
        return resid.rolling(L, min_periods=L).sum()
    if hid == "X5":
        return R.rolling(L, min_periods=int(L * 0.8)).std()
    if hid == "X6":
        return F.rolling(3, min_periods=3).mean() - F.rolling(L, min_periods=L).mean()
    if hid == "X7":
        return zs(F.rolling(7, min_periods=7).mean()) - zs(C / C.shift(7) - 1)
    if hid == "X8":
        return zs(C / C.shift(L) - 1) + zs(F)
    raise KeyError(hid)


def weights(M, S, R_, k):
    U, C = M["U"], M["C"]
    ok = U & S.notna() & C.notna() & M["R"].notna()
    W = pd.DataFrame(0.0, index=S.index, columns=S.columns)
    prev = np.zeros(S.shape[1])
    sv, okv = S.to_numpy(), ok.to_numpy()
    out = np.zeros_like(sv, dtype=float)
    for i in range(len(S)):
        if i % R_ == 0:
            idx = np.where(okv[i])[0]
            w = np.zeros(S.shape[1])
            if len(idx) >= MIN_UNIV:
                order = idx[np.argsort(sv[i, idx], kind="stable")]
                w[order[:k]] = LEG
                w[order[-k:]] = -LEG
            prev = w
        out[i] = prev
    W.iloc[:, :] = out
    return W


def backtest(M, W, cost_mult=1.0):
    """W del día d (decidida con el cierre de d) se aplica al retorno de d+1."""
    Wp = W.shift(1).fillna(0.0)
    R = M["R"].fillna(0.0)
    F = M["F"]
    long_ = (Wp.clip(lower=0) * R).sum(axis=1)
    short_ = (Wp.clip(upper=0) * R).sum(axis=1)
    fund = -(Wp * F).sum(axis=1)
    dW = (W - W.shift(1).fillna(0.0)).abs()
    cost = -(dW.sum(axis=1) * SIDE_COST * cost_mult).shift(1).fillna(0.0)  # se paga al abrir d+1
    pnl = long_ + short_ + fund + cost
    changed = (dW.sum(axis=1) > 1e-12)
    legs_opened = ((W != 0) & (W.shift(1).fillna(0.0) != W)).sum(axis=1)
    return pd.DataFrame({"pnl": pnl, "long": long_, "short": short_, "fund": fund, "cost": cost,
                         "op": changed.shift(1).fillna(False).astype(int), "legs": legs_opened.shift(1).fillna(0)})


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
    weeks = max(1e-9, len(x) / 7)
    active = x[x["op"] > 0]
    return {
        "days": int(len(x)), "ops": int(x["op"].sum()), "ops_week": round(x["op"].sum() / weeks, 2),
        "legs_opened": int(x["legs"].sum()), "pnl_pct": round(d.sum() * 100, 2), "sharpe": round(sharpe(d), 3),
        "maxdd_pct": round(max_dd(d) * 100, 2), "worst_day_pct": round(d.min() * 100, 3) if len(d) else 0.0,
        "long_pct": round(x["long"].sum() * 100, 2), "short_pct": round(x["short"].sum() * 100, 2),
        "funding_pct": round(x["fund"].sum() * 100, 2), "cost_pct": round(x["cost"].sum() * 100, 2),
        "pnl_per_op_pct": round(d.sum() / max(1, len(active)) * 100, 4),
    }


def run_variant(M, hid, p, cache):
    key = (hid, p["L"], p["R"], p["k"])
    if key not in cache:
        S = score(M, hid, p["L"])
        cache[key] = backtest(M, weights(M, S, p["R"], p["k"]))
    return cache[key]


def wf(series, end, train=730, test=182):
    parts, segs, s0 = [], [], WF_FIRST
    while s0 <= end:
        s1 = min(s0 + pd.Timedelta(days=test), end + pd.Timedelta("1D"))
        a = s0 - pd.Timedelta(days=train)
        sc = [sharpe(s[(s.index >= a) & (s.index < s0)]["pnl"]) for s in series]
        j = int(np.argmax(sc))
        parts.append(series[j][(series[j].index >= s0) & (series[j].index < s1)])
        segs.append({"start": str(s0.date()), "variant": j})
        s0 = s1
    return pd.concat(parts), segs


def perturb(p, hid):
    out = []
    for k in (4, 6):
        if hid != "X7":
            out.append(dict(p, k=k))
    if hid == "X7":
        out += [dict(p, k=max(2, round(p["k"] * 0.8))), dict(p, k=round(p["k"] * 1.2) if round(p["k"] * 1.2) != p["k"] else p["k"] + 1)]
    for f in (0.8, 1.2):
        L = max(1, round(p["L"] * f))
        if L == p["L"]:
            L = p["L"] + (1 if f > 1 else -1)
        if L >= 1:
            out.append(dict(p, L=L))
        R = max(1, round(p["R"] * f))
        if R == p["R"]:
            R = p["R"] + (1 if f > 1 else -1)
        if R >= 1:
            out.append(dict(p, R=R))
    uniq = []
    for q in out:
        if q != p and q not in uniq:
            uniq.append(q)
    return uniq


def main():
    os.makedirs(OUT, exist_ok=True)
    M = load()
    end = M["days"][-1]
    ex6 = pd.read_csv(EX6, parse_dates=["t"]).set_index("t")["ret"]
    btc = M["C"]["BTCUSDT"]
    bull = (btc > btc.rolling(200).mean()).shift(1).fillna(False).astype(bool)
    cache, res, all_sr = {}, {"fetched_at": M["fetched_at"], "end": str(end.date()), "n_r5": N_R5, "n_acum": N_ACUM, "hyp": {}}, []
    for hid, grid in GRID.items():
        rows = []
        for p in grid:
            bt = run_variant(M, hid, p, cache)
            s = summ(bt, START, IS_END)
            rows.append({"params": p, "is": s})
            all_sr.append(s["sharpe"])
            print(hid, p, s, flush=True)
        res["hyp"][hid] = {"grid": rows}
    sr_std = float(np.std(all_sr, ddof=1))
    res["sr_std_r5"] = sr_std
    for hid, grid in GRID.items():
        H = res["hyp"][hid]
        j = int(np.argmax([r["is"]["sharpe"] for r in H["grid"]]))
        p = grid[j]
        bt = run_variant(M, hid, p, cache)
        mid = START + (IS_END - START) / 2
        is_ = bt[(bt.index >= START) & (bt.index <= IS_END)]
        bt2 = backtest(M, weights(M, score(M, hid, p["L"]), p["R"], p["k"]), cost_mult=2.0)
        wfs, segs = wf([run_variant(M, hid, q, cache) for q in grid], end)
        pert = []
        for q in perturb(p, hid):
            s = summ(run_variant(M, hid, q, cache), START, IS_END)
            pert.append({"params": q, "pnl_pct": s["pnl_pct"], "sharpe": s["sharpe"]})
        both = pd.concat([is_["pnl"], ex6], axis=1, join="inner").dropna()
        both = both[(both.iloc[:, 0] != 0) | (both.iloc[:, 1] != 0)]
        years = {str(y): round(g["pnl"].sum() * 100, 2) for y, g in bt[bt.index <= end].groupby(bt.index.year)}
        bi = is_.join(bull.rename("bull"))
        H.update({
            "chosen": p, "is": summ(bt, START, IS_END),
            "h1": summ(bt, START, mid), "h2": summ(bt, mid + pd.Timedelta("1D"), IS_END),
            "cost_x2_is": summ(bt2, START, IS_END),
            "oos": summ(bt, OOS_START, end),
            "wf": summ(wfs, WF_FIRST, end), "wf_segments": segs,
            "pm20": pert,
            "pm20_sign_flip": any((x["pnl_pct"] > 0) != (H["grid"][j]["is"]["pnl_pct"] > 0) for x in pert),
            "pm20_worst_sharpe": min([x["sharpe"] for x in pert]) if pert else None,
            "grid_pos": sum(r["is"]["pnl_pct"] > 0 for r in H["grid"]),
            "dsr_n_acum": round(dsr(is_["pnl"], sr_std, N_ACUM), 3),
            "dsr_n32": round(dsr(is_["pnl"], sr_std, N_R5), 3),
            "dsr_wf_n_acum": round(dsr(wfs["pnl"], sr_std, N_ACUM), 3),
            "corr_exploit6": round(float(both.corr().iloc[0, 1]), 3) if len(both) > 30 else None,
            "years": years,
            "bull_pnl_pct": round(bi[bi["bull"].fillna(False).astype(bool)]["pnl"].sum() * 100, 2),
            "bear_pnl_pct": round(bi[~bi["bull"].fillna(False).astype(bool)]["pnl"].sum() * 100, 2),
            "now_bull": bool(bull.iloc[-1]),
        })
        bt.to_csv(os.path.join(OUT, f"daily_{hid}.csv"))
        print("==", hid, json.dumps({k: H[k] for k in ("chosen", "is", "wf", "oos", "dsr_n_acum", "corr_exploit6")}), flush=True)
    json.dump(res, open(os.path.join(OUT, "results.json"), "w"), indent=1, default=str)
    open(os.path.join(OUT, "DONE"), "w").write("ok\n")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # noqa: BLE001
        os.makedirs(OUT, exist_ok=True)
        open(os.path.join(OUT, "DONE"), "w").write(f"FAIL {e!r}\n")
        raise
