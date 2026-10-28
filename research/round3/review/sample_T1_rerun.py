"""Muestra del 10 % de las ❌ de T1 (sorteo default_rng(20261028) sobre las 15 ❌ cerradas sin re-corrida previa → K1-01, K1-03).
Datos con los loaders (caché); cálculo propio, una decisión diaria a las 00:00 UTC, no solapado por fases.

K1-01: z30 de (funding anualizado del perp COIN-M − base anualizada del trimestral frontal con ≥10 d) → retorno fwd 2D
  del BTCUSD_PERP. expected −1.
K1-03: z270 de la 2.ª diferencia del funding agregado (6 perps, ponderado por OI) cuando z(nivel) > 1, si no 0
  → retorno fwd 1D de BTCUSDT perp. expected +1.
"""
import os
import sys

import numpy as np
import pandas as pd
from scipy import stats

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import t1lib  # noqa: E402  (datos)
from harness.data import binance  # noqa: E402  (datos)

rng = np.random.default_rng(20261028)


def phases_ic(sig, px, h_days):
    t = sig.index
    f = np.log(px.reindex(t + pd.Timedelta(days=h_days)).to_numpy() / px.reindex(t).to_numpy())
    df = pd.DataFrame({"s": sig.to_numpy(), "f": f}, index=t).dropna()
    ics = [stats.spearmanr(df["s"].iloc[k::h_days], df["f"].iloc[k::h_days]).statistic for k in range(h_days)]
    s0 = df.iloc[::h_days]
    obs = stats.spearmanr(s0["s"], s0["f"]).statistic
    n = len(s0)
    b = max(1, round(n ** (1 / 3)))
    blocks = [np.arange(i, min(i + b, n)) for i in range(0, n, b)]
    rs, rf = stats.rankdata(s0["s"]), stats.rankdata(s0["f"])
    null = np.array([np.corrcoef(rs[np.concatenate([blocks[j] for j in rng.permutation(len(blocks))])], rf)[0, 1]
                     for _ in range(3000)])
    k = int(n * 0.6)
    return {"n": n, "ic_f0": round(obs, 4), "p": round((1 + (np.abs(null) >= abs(obs)).sum()) / 3001, 4),
            "fases": [round(x, 4) for x in ics],
            "is": round(stats.spearmanr(s0["s"][:k], s0["f"][:k]).statistic, 4),
            "oos": round(stats.spearmanr(s0["s"][k:], s0["f"][k:]).statistic, 4)}


def k1_01():
    perp = binance.klines("BTCUSD_PERP", "1h", "cm")["close"]
    fr = binance.funding_rate("BTCUSD_PERP", "cm")
    q = t1lib.cm_quarterlies("BTCUSD")
    exp = {k: pd.Timestamp("20" + k.split("_")[1], tz="UTC") + pd.Timedelta(hours=8) for k in q}
    days = pd.date_range(perp.index[0].normalize() + pd.Timedelta(days=1), perp.index[-1].normalize(), freq="D", tz="UTC")
    rows = []
    for t in days:
        c = [(e, k) for k, e in exp.items() if (e - t).days >= 10]
        if not c:
            continue
        e, k = min(c)
        s = q[k].loc[:t]
        p = perp.loc[:t]
        if not len(s) or not len(p) or t - s.index[-1] > pd.Timedelta("2h") or t - p.index[-1] > pd.Timedelta("2h"):
            continue
        basis = (s.iloc[-1] / p.iloc[-1] - 1) * 365 / ((e - t).total_seconds() / 86400)
        fund = fr.loc[:t].iloc[-3:].mean() * 3 * 365
        rows.append((t, fund - basis))
    sp = pd.Series(dict(rows)).sort_index()
    z = ((sp - sp.rolling(30).mean()) / sp.rolling(30).std()).dropna()
    return {"id": "K1-01", **phases_ic(z, perp, 2)}


def k1_03():
    syms = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT", "DOGEUSDT"]
    F = pd.concat({s: binance.funding_rate(s) for s in syms}, axis=1, sort=True)
    F = F[(F.index.minute == 0) & (F.index >= "2021-12-02")].dropna()
    oi = pd.concat({s: t1lib.metrics_1h(s)["sum_open_interest_value"] for s in syms}, axis=1, sort=True)
    W = oi.reindex(oi.index.union(F.index)).ffill().reindex(F.index)
    W = W.div(W.sum(axis=1), axis=0)
    agg = (F * W).sum(axis=1).rolling(3).mean()
    acc = agg.diff().diff()
    lz = (agg - agg.rolling(270).mean()) / agg.rolling(270).std()
    za = (acc - acc.rolling(270).mean()) / acc.rolling(270).std()
    sig = za.where(lz > 1, 0.0).dropna()
    sig = sig[sig.index.hour == 0]  # decisión diaria a las 00:00 (liquidación conocida)
    px = binance.klines("BTCUSDT", "1h", "um")["close"]
    return {"id": "K1-03", **phases_ic(sig, px, 1)}


if __name__ == "__main__":
    print(k1_01())
    print(k1_03())
