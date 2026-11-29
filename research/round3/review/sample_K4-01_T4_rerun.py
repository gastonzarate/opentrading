"""Muestra de las ❌ nuevas oficiales de T4 (sorteo default_rng(20261028) sobre K4-01/K4-04/K4-13 → K4-01, versión T4).
Datos: snapshots de getUserAccountData de chain.aave_user_snapshots (caché). Cálculo propio: densidad = colateral con
1 ≤ HF < 1.10 / colateral total (solo snapshots con total > 50 M), z de 90 snapshots, retorno log fwd 2D de ETHUSDT spot
desde el cierre de las 00:00 del snapshot; snapshots cada 2 días → sin solapamiento; permutación por bloques.
"""
import os, sys
import numpy as np, pandas as pd
from scipy import stats
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from harness.data import binance, chain  # noqa: E402  (datos)
rng = np.random.default_rng(20261028)
s = chain.aave_user_snapshots(); s = s[(s.debt_usd > 1.0) & np.isfinite(s.hf)]
tot = s.groupby("ts")["coll_usd"].sum()
d10 = s[(s.hf >= 1.0) & (s.hf < 1.10)].groupby("ts")["coll_usd"].sum().reindex(tot.index, fill_value=0.0)
dens = (d10 / tot)[tot > 5e7]
z = ((dens - dens.rolling(90, min_periods=45).mean()) / dens.rolling(90, min_periods=45).std()).dropna()
px = binance.klines("ETHUSDT", "1d", "spot")["close"]
t = z.index[z.index.isin(px.index)]
f = np.log(px.reindex(t + pd.Timedelta("2D")).to_numpy() / px.reindex(t).to_numpy())
d = pd.DataFrame({"z": z.reindex(t).to_numpy(), "f": f}, index=t).dropna()
rx, ry = stats.rankdata(d["z"]), stats.rankdata(d["f"]); n = len(rx); b = max(1, round(n ** (1 / 3)))
blocks = [np.arange(i, min(i + b, n)) for i in range(0, n, b)]
null = np.array([np.corrcoef(rx[np.concatenate([blocks[j] for j in rng.permutation(len(blocks))])], ry)[0, 1] for _ in range(3000)])
obs = np.corrcoef(rx, ry)[0, 1]; k = int(n * 0.6)
print({"id": "K4-01 (T4)", "n": n, "ic": round(obs, 4), "p": round((1 + (np.abs(null) >= abs(obs)).sum()) / 3001, 4),
       "is": round(stats.spearmanr(d["z"][:k], d["f"][:k]).statistic, 4), "oos": round(stats.spearmanr(d["z"][k:], d["f"][k:]).statistic, 4)})
