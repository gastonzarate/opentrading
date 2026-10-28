"""Muestra del 10 % de las ❌ de T4 (sorteo default_rng(20261028) sobre 13 ❌ sin re-corrida previa → K4-02, K4-03).
Datos con los loaders de T4 (caché); cálculo propio.

K4-02: USD liquidado por hora en Aave V3 (LiquidationCall, eventos en (t−1h, t] → t), z de log1p vs las 720 h previas
  → retorno fwd 8H de ETHUSDT spot. IC en las 8 fases del no solapado y permutación por bloques de la fase 0.
K4-03: utilización USDC − 0.92 (grilla de 4 h, conocida en el bloque) → retorno fwd 2D de ETHUSDT spot 1d,
  decisión en el primer cierre diario ≥ dato. expected −1.
"""
import os
import sys

import numpy as np
import pandas as pd
from scipy import stats

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from harness.data import binance, chain  # noqa: E402  (datos)

rng = np.random.default_rng(20261028)


def block_p(x, y, n=3000):
    rx, ry = stats.rankdata(x), stats.rankdata(y)
    obs = np.corrcoef(rx, ry)[0, 1]
    m = len(rx)
    b = max(1, round(m ** (1 / 3)))
    blocks = [np.arange(i, min(i + b, m)) for i in range(0, m, b)]
    null = np.array([np.corrcoef(rx[np.concatenate([blocks[j] for j in rng.permutation(len(blocks))])], ry)[0, 1]
                     for _ in range(n)])
    return round(obs, 4), round((1 + (np.abs(null) >= abs(obs)).sum()) / (n + 1), 4)


def k4_02():
    eth = binance.klines("ETHUSDT", "1h", "spot")["close"]
    prices = {"ETHUSDT": eth, "BTCUSDT": binance.klines("BTCUSDT", "1h", "spot")["close"],
              "LINKUSDT": binance.klines("LINKUSDT", "1h", "spot")["close"]}
    liq = chain.aave_liquidations()
    usd = chain.usd_value(liq, "debt_to_cover", "debt", prices).fillna(0.0)
    ts = liq.index.ceil("h")  # evento en (t−1h, t] → hora t
    h = pd.Series(usd.to_numpy(), index=ts).groupby(level=0).sum()
    grid = pd.date_range(h.index[0], eth.index[-1], freq="1h", tz="UTC")
    h = h.reindex(grid, fill_value=0.0)
    x = np.log1p(h)
    z = ((x - x.rolling(720).mean().shift(1)) / x.rolling(720).std().shift(1)).dropna()
    t = z.index.intersection(eth.index)
    f = np.log(eth.reindex(t + pd.Timedelta("8h")).to_numpy() / eth.reindex(t).to_numpy())
    df = pd.DataFrame({"z": z.reindex(t).to_numpy(), "f": f}, index=t).dropna()
    ics = [stats.spearmanr(df["z"].iloc[k::8], df["f"].iloc[k::8]).statistic for k in range(8)]
    ic0, p0 = block_p(df["z"].iloc[::8].to_numpy(), df["f"].iloc[::8].to_numpy())
    return {"id": "K4-02", "n": len(df) // 8, "ic_f0": ic0, "p_f0": p0, "fases_media": round(float(np.mean(ics)), 4),
            "fases": [round(v, 3) for v in ics]}


def k4_03():
    u = chain.aave_reserve_series("USDC")
    u = u[u.total_atoken > 5e7]
    sig = (u["utilization"] - 0.92).dropna()
    px = binance.klines("ETHUSDT", "1d", "spot")["close"]
    pos = px.index.searchsorted(sig.index, side="left")
    ok = pos < len(px)
    dec = pd.Series(sig.to_numpy()[ok], index=px.index[pos[ok]])
    dec = dec[~dec.index.duplicated(keep="last")]  # último dato antes de cada cierre diario
    f = np.log(px.reindex(dec.index + pd.Timedelta("2D")).to_numpy() / px.reindex(dec.index).to_numpy())
    df = pd.DataFrame({"s": dec.to_numpy(), "f": f}, index=dec.index).dropna()
    ics = [stats.spearmanr(df["s"].iloc[k::2], df["f"].iloc[k::2]).statistic for k in range(2)]
    ic0, p0 = block_p(df["s"].iloc[::2].to_numpy(), df["f"].iloc[::2].to_numpy())
    return {"id": "K4-03", "n": len(df) // 2, "ic_f0": ic0, "p_f0": p0, "fases": [round(v, 4) for v in ics]}


if __name__ == "__main__":
    print(k4_02())
    print(k4_03())
