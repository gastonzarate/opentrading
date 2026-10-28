"""Muestra (único ❌ nuevo de 1df8859): K2-13. Racimos ≥10 slashings del mismo operador en <24 h (available_at = 10.º
slashing), entrada en el primer cierre diario ≥ available_at, ETH/BTC log [0,+3d] (expected −1). Placebo: días del
mismo régimen BTC (close > SMA200) a más de 3 d de cualquier evento, 20 000 réplicas de n=len(eventos). Cálculo propio.
"""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from harness.data import beacon, binance  # noqa: E402  (datos)

rng = np.random.default_rng(20261028)
sl = beacon.slashings()
ev = []
for cred, g in sl.groupby("cred"):
    t = g["slashed_at"].sort_values().to_numpy()
    s = 0
    for i in range(1, len(t) + 1):
        if i == len(t) or t[i] - t[i - 1] > np.timedelta64(24, "h"):
            if i - s >= 10:
                ev.append(pd.Timestamp(t[s + 9]).tz_localize("UTC") if pd.Timestamp(t[s + 9]).tzinfo is None else pd.Timestamp(t[s + 9]))
            s = i
eth, btc = binance.klines("ETHUSDT", "1d", "spot")["close"], binance.klines("BTCUSDT", "1d", "spot")["close"]
rel = np.log(eth / btc.reindex(eth.index)).dropna()
idx = rel.index
car = rel.shift(-3).to_numpy() - rel.to_numpy()
sma = btc.rolling(200).mean()
reg = (btc > sma).astype(float).where(sma.notna()).reindex(idx).to_numpy()
pos = sorted({int(p) for p in idx.searchsorted(pd.DatetimeIndex(ev), side="left") if p < len(idx) - 3})
pos = [p for p in pos if np.isfinite(car[p]) and np.isfinite(reg[p])]
clash = np.zeros(len(idx), bool)
for p in pos:
    clash[max(0, p - 3):p + 4] = True
cand = np.where(np.isfinite(car) & ~clash & np.isfinite(reg))[0]
pools = [cand[reg[cand] == reg[p]] for p in pos]
obs = np.mean([car[p] for p in pos])
null = np.array([np.mean([car[pl[rng.integers(len(pl))]] for pl in pools]) for _ in range(20000)])
c = null.mean()
print({"id": "K2-13", "n": len(pos), "CAR_%": round(obs * 100, 2), "placebo_%": round(c * 100, 2),
       "p_bilateral": round((1 + (np.abs(null - c) >= abs(obs - c)).sum()) / 20001, 4),
       "hit_rate_neg": round(float(np.mean([car[p] < 0 for p in pos])), 2)})
