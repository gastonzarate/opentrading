"""Familia Investigación #18 · S1 stablecoins por cadena (DefiLlama). Reglas en PREREG_INV18_stbl.md (commit 9ffc575).
Adaptado de research/inv5_defi/run_inv5_defi.py (mismas convenciones de índice, costos y métricas).

Uso: ~/.cache/opentrading_round4/venv/bin/python research/inv5_defi/run_inv5_defi.py
Lee $INV5_DATA/{tvl,dex,fees} (fetch_defillama.py) y ~/.cache/opentrading_round5/allperps_daily.pkl.
Salida: research/inv5_defi/out/results.json y DONE.
Convención de índice (igual que Inv #3/#4): la posición en el índice d se toma al cierre de d (00:00 UTC de d+1)
y gana R de d+1. Dato DefiLlama del día t → usable en el índice t+2 (cierre de t+2 = 00:00 UTC de t+3).
Uniones del PREREG: FTM→S (una serie Fantom→Sonic) y MATIC→POL (una serie Polygon). Cada tramo calcula su señal
con su propio precio y su propia serie; se empalman señal, retorno, funding y volumen en la fecha del cambio.
El pickle repite el último cierre tras el deslistado (qvol = 0): esos días se tratan como sin precio.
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
DATA = os.path.expanduser("~/.cache/opentrading_inv18/data")
TVL5 = os.path.expanduser("~/.cache/opentrading_inv5/data")
ALL = os.path.expanduser("~/.cache/opentrading_round5/allperps_daily.pkl")
OOS, END = pd.Timestamp("2026-06-01"), pd.Timestamp("2026-10-31")
IS_END = OOS - pd.Timedelta("1D")
N_VIGENTE = 897  # vigente al correr (n-vigente-dsr.md, 2026-11-30, incluye F1-F3); PREREG: "DSR v2 con N vigente"
RT = 0.0014
LAG = 2
MIN_DAYS = 120
MIN_COINS = 8
BASE = 90
REPS = int(os.environ.get("INV18_REPS", "200"))  # solo para pruebas de humo; la corrida usa 200
SPLICE = {"FTM_S": ("FTMUSDT", "SUSDT"), "POL_MATIC": ("MATICUSDT", "POLUSDT")}
HYP = {"S1": "stbl"}
CUT = pd.Timestamp("2025-01-01")
UNIV = ["ETHUSDT","SOLUSDT","BNBUSDT","TRXUSDT","AVAXUSDT","ARBUSDT","MATICUSDT","POLUSDT","OPUSDT","APTUSDT","SUIUSDT","TONUSDT","NEARUSDT","SEIUSDT","FTMUSDT","SUSDT","ADAUSDT","ALGOUSDT","XLMUSDT","XRPUSDT","CELOUSDT","MNTUSDT","KAVAUSDT","HBARUSDT","INJUSDT","STRKUSDT","ZKUSDT","HYPEUSDT","BERAUSDT"]
VARIANTS = [(L, q) for L in (7, 28) for q in (0.2, 1 / 3)]
rng = np.random.default_rng(17)


# ----------------------------------------------------------------------------- datos
def load_market():
    D = pickle.load(open(ALL, "rb"))
    C, Q = D["close"].copy(), D["qvol"].copy()
    C = C.where(Q > 0)  # sin volumen = sin precio (deslistado con cierre repetido)
    C = C[C.index <= END]
    Q = Q.reindex(C.index)
    return D, C, Q


def daily_funding(D, s, idx):
    f = D["funding"][s].copy()
    f.index = f.index - pd.Timedelta("1ns")
    return f.resample("1D").sum().reindex(idx).fillna(0.0)


def load_series(kind, s, idx):
    p = os.path.join(TVL5 if kind == "tvl" else DATA, kind, f"{s}.json")
    if not os.path.exists(p):
        return pd.Series(np.nan, index=idx)
    v = json.load(open(p))
    x = pd.Series({pd.Timestamp(k): float(z) for k, z in v.items()}, dtype=float).sort_index()
    x = x[~x.index.duplicated(keep="last")].reindex(idx)
    x[x <= 0] = np.nan
    return x


def signal(kind, X, P, Qv, L):
    """Señal en la fecha del dato t (sin desplazar)."""
    if kind == "stbl":
        return np.log(X / X.shift(L))
    if kind == "tvl":
        return np.log(X / X.shift(L)) - np.log(P / P.shift(L))
    if kind == "fees":
        a = X.rolling(L, min_periods=L).sum()
        return np.log(a / a.shift(L))
    m = X.rolling(L, min_periods=L).mean()
    b = X.shift(L).rolling(BASE, min_periods=BASE).median()
    mq = Qv.rolling(L, min_periods=L).mean()
    bq = Qv.shift(L).rolling(BASE, min_periods=BASE).median()
    return np.log(m / b) - np.log(mq / bq)


def build(kind, syms, D, C, Q, L):
    """Devuelve R, F, S (señal ya desplazada LAG días y filtrada por elegibilidad) para el universo de la hipótesis."""
    idx = C.index
    parts = {}
    for s in syms:
        if s not in C.columns:
            continue
        X = load_series(kind, s, idx)
        P, Qv = C[s], Q[s].where(Q[s] > 0)
        sig = signal(kind, X, P, Qv, L)
        eligible = X.notna().cumsum() >= MIN_DAYS
        sig = sig.where(eligible).replace([np.inf, -np.inf], np.nan).shift(LAG)
        parts[s] = (P.pct_change(fill_method=None), daily_funding(D, s, idx), sig, P)
    R, F, S = {}, {}, {}
    used = set()
    for name, (a, b) in SPLICE.items():
        if a in parts and b in parts:
            first_b = parts[b][3].first_valid_index()
            ra, fa, sa, _ = parts[a]
            rb, fb, sb, _ = parts[b]
            R[name] = ra.where(idx < first_b, rb)
            F[name] = fa.where(idx < first_b, fb)
            S[name] = sa.where(idx < first_b, sb)
            used |= {a, b}
    for s, (r, f, sg, _) in parts.items():
        if s not in used:
            R[s], F[s], S[s] = r, f, sg
    return pd.DataFrame(R), pd.DataFrame(F), pd.DataFrame(S)


# ----------------------------------------------------------------------------- pesos y simulación
def weights(S, R, q, shuffle=False):
    alive = (R.notna() & R.shift(-1).notna()).values
    Sv = S.values
    W = np.full(S.shape, np.nan)
    sundays = np.where(S.index.dayofweek == 6)[0]
    for i in sundays:
        ok = alive[i] & ~np.isnan(Sv[i])
        row = np.zeros(S.shape[1])
        cols = np.where(ok)[0]
        if len(cols) >= MIN_COINS:
            a = Sv[i, cols].copy()
            if shuffle:
                a = rng.permutation(a)
            n = max(1, int(round(len(cols) * q)))
            o = np.argsort(a, kind="stable")
            row[cols[o[-n:]]] = 0.5 / n  # mayor señal: largo
            row[cols[o[:n]]] = -0.5 / n  # menor señal: corto
        W[i] = row
    W = pd.DataFrame(W, index=S.index, columns=S.columns).ffill().fillna(0.0)
    return W


def run_w(W, R, F, cost_mult=1.0):
    held = W.shift(1).fillna(0.0)
    gross = (held * R.fillna(0.0)).sum(axis=1)
    fund = -(held * F).sum(axis=1)
    cost = (W.diff().abs().fillna(W.abs())).sum(axis=1).shift(1).fillna(0.0) * RT / 2 * cost_mult
    return pd.DataFrame({"pnl": gross + fund - cost, "gross": gross, "fund": fund, "cost": cost})


def bt(S, R, F, q, cost_mult=1.0, shuffle=False):
    W = weights(S, R, q, shuffle)
    b = run_w(W, R, F, cost_mult)
    reb = pd.Series((W.index.dayofweek == 6) & (W.abs().sum(axis=1) > 0), index=W.index).shift(1, fill_value=False)
    b["op"] = reb.astype(float)
    b["legs"] = (W.shift(1).fillna(0.0) != 0).sum(axis=1).where(reb, 0)
    return b, W


def long_hedged(W, R, F, D, C, start):
    """Control: solo la pata larga, cubierta con β·BTC (β 60 d de retornos diarios)."""
    WL = W.clip(lower=0)
    rb = C["BTCUSDT"].pct_change(fill_method=None)
    beta = pd.DataFrame({c: R[c].rolling(60, min_periods=40).cov(rb) / rb.rolling(60, min_periods=40).var() for c in R.columns}).shift(1).fillna(1.0)
    held = WL.shift(1).fillna(0.0)
    hb = (held * beta).sum(axis=1)
    fb = daily_funding(D, "BTCUSDT", R.index)
    gross = (held * R.fillna(0.0)).sum(axis=1) - hb * rb.fillna(0.0)
    fund = -(held * F).sum(axis=1) + hb * fb
    tw = WL.diff().abs().fillna(WL.abs()).sum(axis=1) + hb.diff().abs().fillna(hb.abs())
    d = (gross + fund - tw.shift(1).fillna(0.0) * RT / 2)
    d = d.loc[start:IS_END]
    return {"pnl_pct": round(d.sum() * 100, 2), "sharpe": round(sharpe(d), 3)}


def rankcorr(S1, S2):
    cs = []
    for t in S1.index[S1.index.dayofweek == 6]:
        a, b = S1.loc[t], S2.loc[t].reindex(S1.columns)
        ok = a.notna() & b.notna()
        if ok.sum() >= MIN_COINS:
            cs.append(a[ok].rank().corr(b[ok].rank()))
    return round(float(np.mean(cs)), 3) if cs else None


# ----------------------------------------------------------------------------- métricas (idénticas a Inv #4)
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


def summ(b, a, z):
    x = b[(b.index >= a) & (b.index <= z)]
    d = x["pnl"]
    ops = int(x["op"].sum())
    return {"ops": ops, "ops_week": round(ops / max(1e-9, len(x) / 7), 2), "legs_mean": round(float(x.loc[x["op"] > 0, "legs"].mean()), 1) if ops else 0,
            "pnl_pct": round(d.sum() * 100, 2), "net_per_trade_pct": round(d.sum() * 100 / max(1, ops), 3),
            "gross_pct": round(x["gross"].sum() * 100, 2), "sharpe": round(sharpe(d), 3), "maxdd_pct": round(max_dd(d) * 100, 2),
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


def universe(kind):
    return UNIV


def _unused_universe(kind):
    import importlib.util
    spec = importlib.util.spec_from_file_location("fd", os.path.join(HERE, "fetch_defillama.py"))
    fd = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fd)
    return list(fd.PROTOCOLS if kind == "fees" else fd.CHAINS)


def main():
    os.makedirs(OUT, exist_ok=True)
    D, C, Q = load_market()
    res = {"n_vigente": N_VIGENTE, "variants": {}, "coins": {}}
    bts, starts = {}, {}
    for h, kind in HYP.items():
        syms = universe(kind)
        for L, q in VARIANTS:
            name = f"{h}_L{L}_q{round(q, 2)}"
            R, F, S = build(kind, syms, D, C, Q, L)
            res["coins"][h] = int(S.notna().any().sum())
            b, W = bt(S, R, F, q)
            if not (W.abs().sum(axis=1) > 0).any():
                res["variants"][name] = {"sin_datos": True}
                continue
            start = W.index[(W.abs().sum(axis=1) > 0).values.argmax()]
            starts[name], bts[name] = start, b
            isb = b.loc[start:IS_END]
            weekly = isb["pnl"].groupby((isb["op"] > 0).cumsum()).sum()
            real = sharpe(isb["pnl"])
            pl = [sharpe(bt(S, R, F, q, shuffle=True)[0].loc[start:IS_END, "pnl"]) for _ in range(REPS)]
            Lm, Lp = max(1, round(L * 0.8)), round(L * 1.2)
            res["variants"][name] = {
                "IS": summ(b, start, IS_END), "OOS": summ(b, OOS, END), "is_start": str(start.date()),
                "cost2_IS": summ(bt(S, R, F, q, 2.0)[0], start, IS_END)["pnl_pct"],
                f"rob_L{Lm}": summ(bt(build(kind, syms, D, C, Q, Lm)[2], R, F, q)[0], start, IS_END)["sharpe"],
                f"rob_L{Lp}": summ(bt(build(kind, syms, D, C, Q, Lp)[2], R, F, q)[0], start, IS_END)["sharpe"],
                "sin_top10_IS_pct": round(float(weekly.sort_values().iloc[:-10].sum()) * 100, 2),
                "halves_IS_pct": halves(isb["pnl"]),
                "placebo_p": round(float(np.mean([p >= real for p in pl])), 3),
                "pre2025_IS": summ(b, start, CUT - pd.Timedelta("1D")),
                "y2025_26_IS": summ(b, CUT, IS_END),
                "long_beta_btc_IS": long_hedged(W, R, F, D, C, start),
                "rankcorr_F1": rankcorr(S, build("tvl", syms, D, C, Q, L)[2]),
            }
            print(name, json.dumps(res["variants"][name]["IS"]), flush=True)
    sr_is = [v["IS"]["sharpe"] for v in res["variants"].values() if "IS" in v]
    sd = float(np.std(sr_is, ddof=1))
    res["sr_std_ann_IS"] = round(sd, 3)
    for name, b in bts.items():
        res["variants"][name]["dsr"] = round(dsr(b.loc[starts[name]:END, "pnl"], sd, N_VIGENTE), 4)
    res["wf"] = {}
    for h in HYP:
        names = [n for n in bts if n.startswith(h)]
        if not names:
            continue
        first = max(starts[n] for n in names) + pd.Timedelta(days=730)
        if first > END:
            res["wf"][h] = {"variants": names, "sin_historia": True}
            continue
        w, segs = wf([bts[n] for n in names], first)
        res["wf"][h] = {"variants": names, "sharpe": round(sharpe(w["pnl"]), 3),
                        "pnl_pct": round(w["pnl"].sum() * 100, 2), "segments": segs}
    json.dump(res, open(os.path.join(OUT, "results.json"), "w"), indent=1)
    open(os.path.join(OUT, "DONE"), "w").write("ok")
    print(json.dumps(res, indent=1)[:4000])


if __name__ == "__main__":
    main()
