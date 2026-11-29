"""Muestra del bloque de apoyo de T1 a T4 (sorteo default_rng(20261028) sobre K4-01/04/24/25 → K4-01).
Datos: estado diario por usuario de t1lib (getUserAccountData a las 00:00 UTC, caché). Cálculo propio:
fracción del colateral con HF en (1, 1/0.95], z90, retorno log fwd 2D de ETHUSDT perp desde el cierre 00:00;
IC en las 2 fases, permutación por bloques en la fase 0, IS/OOS 60/40.
"""
import os, sys
import numpy as np, pandas as pd
from scipy import stats
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import t1lib  # noqa: E402  (datos)
from harness.data import binance  # noqa: E402  (datos)

rng = np.random.default_rng(20261028)
df = t1lib.aave_user_series(t1lib.aave_users_top(250)[:250])
df = df[df["debt_usd"] > 1000]
tot = df.groupby("ts")["collateral_usd"].sum()
near = df[(df["hf"] > 1.0) & (df["hf"] <= 1 / 0.95)].groupby("ts")["collateral_usd"].sum().reindex(tot.index).fillna(0.0)
s = near / tot
z = ((s - s.rolling(90, min_periods=45).mean()) / s.rolling(90, min_periods=45).std()).dropna()
px = binance.klines("ETHUSDT", "1d", "um")["close"]
t = z.index[z.index.isin(px.index)]
f = np.log(px.reindex(t + pd.Timedelta("2D")).to_numpy() / px.reindex(t).to_numpy())
d = pd.DataFrame({"z": z.reindex(t).to_numpy(), "f": f}, index=t).dropna()
ph = [stats.spearmanr(d["z"].iloc[k::2], d["f"].iloc[k::2]).statistic for k in range(2)]
s0 = d.iloc[::2]
rx, ry = stats.rankdata(s0["z"]), stats.rankdata(s0["f"])
n = len(rx); b = max(1, round(n ** (1 / 3)))
blocks = [np.arange(i, min(i + b, n)) for i in range(0, n, b)]
null = np.array([np.corrcoef(rx[np.concatenate([blocks[j] for j in rng.permutation(len(blocks))])], ry)[0, 1] for _ in range(3000)])
obs = np.corrcoef(rx, ry)[0, 1]; k = int(n * 0.6)
print({"id": "K4-01", "n": n, "ic_f0": round(obs, 4), "p": round((1 + (np.abs(null) >= abs(obs)).sum()) / 3001, 4),
       "fases": [round(x, 4) for x in ph], "is": round(stats.spearmanr(s0["z"][:k], s0["f"][:k]).statistic, 4),
       "oos": round(stats.spearmanr(s0["z"][k:], s0["f"][k:]).statistic, 4)})
