"""Re-corridas independientes de K4-17 y K4-05 (T4) por R.

Los datos se leen con los loaders (son caché: base fee diario de BigQuery, Chainlink por eth_call,
klines de Binance); todo el cálculo es propio, sin battery/stats/verdict.

K4-17: z30 del log base fee medio del día D (conocido a las 00:00 UTC de D+1) → retorno fwd 2D de la
  canasta equiponderada de 8 alts menos BTC. Robustez: (a) sin ETH en la canasta (el gas es demanda
  de ETH), (b) solo desde que existen las 8 (2020-09 → toda la muestra post-Londres ya las tiene),
  (c) P&L con costo de las DOS patas (0.16 % RT: canasta + BTC).
K4-05: gap = (Chainlink ETH/USD − Binance ETHUSDT)/spot en cada hora. Se descompone en
  stale = log(S(updatedAt)/S(t))  (lo que se movió el spot desde la última actualización del oráculo)
  basis = log(O/S(updatedAt))     (diferencia oráculo vs Binance en el instante de actualización:
                                    USDT/USD + diferencia de venue)
  con S(updatedAt) = close 5m de Binance asof updatedAt. Si el IC sale de `stale`, es reversión de
  corto plazo del spot (no un efecto del oráculo); si sale de `basis`, es la prima USDT.
"""
import os
import sys

import numpy as np
import pandas as pd
from scipy import stats

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from harness.data import binance, chain  # noqa: E402  (solo datos)

rng = np.random.default_rng(20261028)


def perm_p(x, y, n=3000, block=None):
    x, y = np.asarray(x), np.asarray(y)
    rx, ry = stats.rankdata(x), stats.rankdata(y)
    obs = np.corrcoef(rx, ry)[0, 1]
    m = len(rx)
    b = block or max(1, round(m ** (1 / 3)))
    blocks = [np.arange(i, min(i + b, m)) for i in range(0, m, b)]
    null = np.array([np.corrcoef(rx[np.concatenate([blocks[j] for j in rng.permutation(len(blocks))])], ry)[0, 1]
                     for _ in range(n)])
    return round(obs, 4), round((1 + (np.abs(null) >= abs(obs)).sum()) / (n + 1), 4)


def partial(x, y, Z):
    Zr = np.column_stack([np.ones(len(x))] + [stats.rankdata(z) for z in Z])

    def res(v):
        r = stats.rankdata(v)
        b, *_ = np.linalg.lstsq(Zr, r, rcond=None)
        return r - Zr @ b
    return round(np.corrcoef(res(x), res(y))[0, 1], 4)


def k4_17():
    fee = chain.daily_basefee()
    lm = np.log(fee["mean"])
    z = ((lm - lm.rolling(30).mean()) / lm.rolling(30).std()).dropna()
    btc = binance.klines("BTCUSDT", "1d", "spot")["close"]
    lr = {s: np.log(binance.klines(s, "1d", "spot")["close"]).diff() for s in chain.ALTS}
    lr = pd.DataFrame(lr).reindex(btc.index)
    lb = np.log(btc).diff()
    out = {"id": "K4-17"}
    for lab, cols in (("canasta8", chain.ALTS), ("sin_ETH", [c for c in chain.ALTS if c != "ETHUSDT"])):
        rel = lr[cols].mean(axis=1) - lb
        idx = rel.dropna().index
        cum = rel.fillna(0).cumsum()
        t = z.index.intersection(idx)
        fwd = (cum.reindex(t + pd.Timedelta("2D")).to_numpy() - cum.reindex(t).to_numpy())
        df = pd.DataFrame({"z": z.reindex(t).to_numpy(), "f": fwd}, index=t).dropna()
        rv = rel.rolling(30).std().reindex(df.index).to_numpy()
        no = df.iloc[::2]  # no solapado 2D (decisión diaria): fase 0; se reporta también la fase 1
        ic0, p0 = perm_p(no["z"], no["f"])
        ic1 = round(stats.spearmanr(df["z"].iloc[1::2], df["f"].iloc[1::2]).statistic, 4)
        k = int(len(no) * 0.6)
        r = {"n": len(no), "ic_f0": ic0, "p_f0": p0, "ic_f1": ic1,
             "is": round(stats.spearmanr(no["z"][:k], no["f"][:k]).statistic, 4),
             "oos": round(stats.spearmanr(no["z"][k:], no["f"][k:]).statistic, 4),
             "parcial_vol": partial(no["z"], no["f"], [rv[::2]]) if np.isfinite(rv[::2]).all() else None}
        if lab == "canasta8":
            pos = np.where(no["z"] > 1, 1.0, np.where(no["z"] < -1, -1.0, 0.0))
            for cost in (0.0008, 0.0016):
                tr = pos * (np.exp(no["f"]) - 1) - np.abs(pos) * cost
                tr = tr[pos != 0]
                r[f"trade_medio_cost{cost:.2%}"] = round(tr.mean() * 100, 3)
                r[f"sharpe_cost{cost:.2%}"] = round(tr.mean() / tr.std(ddof=1) * np.sqrt(len(tr) / ((no.index[-1] - no.index[0]).days / 365.25)), 2)
            r["n_trades"] = int((pos != 0).sum())
        out[lab] = r
    return out


def k4_05():
    cl = chain.chainlink_series("ETH/USD", "1h")
    s1h = binance.klines("ETHUSDT", "1h", "spot")["close"]
    s5 = binance.klines("ETHUSDT", "5m", "spot", start=str(cl.index[0].date()))["close"]
    t = cl.index.intersection(s1h.index)
    o = cl.loc[t, "price"].to_numpy()
    st = s1h.reindex(t).to_numpy()
    upd = pd.to_datetime(cl.loc[t, "updated_at"], unit="s", utc=True) if cl["updated_at"].dtype != "datetime64[ns, UTC]" \
        else cl.loc[t, "updated_at"]
    s5 = s5[~s5.index.duplicated(keep="last")].sort_index()
    pos = s5.index.searchsorted(pd.DatetimeIndex(upd), side="right") - 1  # último close 5m <= updatedAt
    su = np.where(pos >= 0, s5.to_numpy()[np.clip(pos, 0, None)], np.nan)
    df = pd.DataFrame({"gap": (o - st) / st, "stale": np.log(su / st), "basis": np.log(o / su),
                       "ret1h": np.log(s1h).diff().reindex(t).to_numpy()}, index=t)
    df["fwd"] = np.log(s1h.reindex(t + pd.Timedelta("2h")).to_numpy() / st)
    df = df.replace([np.inf, -np.inf], np.nan).dropna()
    no = df.iloc[::2]
    out = {"id": "K4-05", "n": len(no)}
    for c in ("gap", "stale", "basis"):
        out[f"ic_{c}"], out[f"p_{c}"] = perm_p(no[c], no["fwd"])
    out["ic_gap|stale"] = partial(no["gap"], no["fwd"], [no["stale"]])
    out["ic_gap|basis"] = partial(no["gap"], no["fwd"], [no["basis"]])
    out["ic_gap|ret1h"] = partial(no["gap"], no["fwd"], [no["ret1h"]])
    out["ic_ret1h"] = round(stats.spearmanr(no["ret1h"], no["fwd"]).statistic, 4)
    out["corr_gap_stale"] = round(stats.spearmanr(no["gap"], no["stale"]).statistic, 3)
    out["corr_gap_basis"] = round(stats.spearmanr(no["gap"], no["basis"]).statistic, 3)
    out["basis_mediana_bp"] = round(float(np.median(no["basis"])) * 1e4, 1)
    return out


if __name__ == "__main__":
    print(k4_17())
    print(k4_05())
