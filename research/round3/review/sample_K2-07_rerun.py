"""Muestra del 10 % de las ❌ nuevas de apoyo T3 (sorteo default_rng(20261028) sobre [K2-07, K2-17] → K2-07).
Re-corrida independiente de K2-07 sin harness.stats: datos de snapshot_org.proposals y klines 1d spot (loaders).

- Señal propia: z = (ln votos − media de ln votos de las 20 propuestas previas del espacio, por `end`) / sd, mín. 10 previas,
  propuestas con ≥10 votos; conocida en `end`. Entrada: cierre diario de la vela que termina en o después de `end`.
- Objetivo: |ln(token/BTC)| a 3 días; también con signo y |7d|.
- No solapamiento por token (≥3 d entre propuestas usadas). Sin tiempos artificiales: la inferencia se hace con
  bootstrap por bloques de semana calendario (las propuestas de distintos tokens en la misma semana comparten el mercado).
- Control de vol previa: Spearman parcial con |CAR 7d previo| (rangos residualizados).
- Robustez: entrada con 1 día extra de retraso (por si `end` se publica tarde).
"""
import os
import sys

import numpy as np
import pandas as pd
from scipy import stats as st

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tests"))
from harness.data import binance, snapshot_org  # noqa: E402  (datos)

SPACES = {"uniswapgovernance.eth": "UNI", "aave.eth": "AAVE", "ens.eth": "ENS", "lido-snap.eth": "LDO", "balancer.eth": "BAL", "sushigov.eth": "SUSHI",
          "gitcoindao.eth": "GTC", "comp-vote.eth": "COMP", "cvx.eth": "CVX", "1inch.eth": "1INCH", "arbitrumfoundation.eth": "ARB", "opcollective.eth": "OP",
          "apecoin.eth": "APE", "ssv.eth": "SSV", "safe.eth": "SAFE", "dydxgov.eth": "DYDX", "frax.eth": "FXS", "makerdao.eth": "MKR", "hop.eth": "HOP",
          "rocketpool-dao.eth": "RPL", "stgdao.eth": "STG", "cakevote.eth": "CAKE", "gmx.eth": "GMX", "snapshot.dcl.eth": "MANA", "yam.eth": "YAM"}
END_N = pd.Timestamp("2026-10-28")
btc = binance.klines("BTCUSDT", "1d", "spot", end=END_N)["close"]


def build(delay_days=0):
    rows = []
    for sp, tk in SPACES.items():
        try:
            pr = snapshot_org.proposals(sp)
            px = binance.klines(f"{tk}USDT", "1d", "spot", end=END_N)["close"]
        except Exception:
            continue
        pr = pr[pr["votes"] >= 10].sort_values("end").reset_index(drop=True)
        if len(pr) < 30 or len(px) < 300:
            continue
        lv = np.log(pr["votes"].astype(float))
        z = (lv - lv.shift(1).rolling(20, min_periods=10).mean()) / lv.shift(1).rolling(20, min_periods=10).std()
        rel = np.log(px / btc.reindex(px.index)).dropna()
        last = None
        for i, r in pr.iterrows():
            if not np.isfinite(z[i]) or (last is not None and r["end"] - last < pd.Timedelta("3D")):
                continue
            pos = rel.index.searchsorted(r["end"] + pd.Timedelta(days=delay_days), side="left")
            if pos < 8 or pos + 7 >= len(rel) or rel.index[pos] - r["end"] > pd.Timedelta(days=2 + delay_days):
                continue
            last = r["end"]
            rows.append({"t": rel.index[pos], "tok": tk, "z": z[i], "c3": rel.iloc[pos + 3] - rel.iloc[pos],
                         "c7": rel.iloc[pos + 7] - rel.iloc[pos], "prior": abs(rel.iloc[pos] - rel.iloc[pos - 7])})
    return pd.DataFrame(rows).sort_values("t").reset_index(drop=True)


def partial_spearman(x, y, c):
    rx, ry, rc = (pd.Series(v).rank().to_numpy() for v in (x, y, c))
    res = lambda a: a - np.polyval(np.polyfit(rc, a, 1), rc)  # noqa: E731
    return st.pearsonr(res(rx), res(ry))[0]


def week_boot(df, f, n=5000, seed=20261028):
    wk = df.t.dt.to_period("W").astype(str).to_numpy()
    groups = [np.where(wk == w)[0] for w in pd.unique(wk)]
    r = np.random.default_rng(seed)
    obs = f(df)
    reps = np.empty(n)
    for i in range(n):
        ix = np.concatenate([groups[j] for j in r.integers(len(groups), size=len(groups))])
        reps[i] = f(df.iloc[ix])
    return obs, (1 + (reps <= 0).sum()) / (n + 1)    # p a una cola, signo esperado +1 (H0: IC ≤ 0)


for delay in (0, 1):
    df = build(delay)
    print(f"\nretraso {delay} d: n={len(df)}, tokens={df.tok.nunique()}, {df.t.min():%Y-%m-%d}..{df.t.max():%Y-%m-%d}")
    for name, y in (("|CAR3| (primaria)", df.c3.abs()), ("CAR3 con signo", df.c3), ("|CAR7|", df.c7.abs())):
        ic, p = week_boot(df.assign(y=y), lambda d: st.spearmanr(d.z, d.y)[0])
        pc = partial_spearman(df.z, y, df.prior)
        print(f"   {name:18} IC {ic:+.3f}  p(bootstrap semanal, 1 cola) {p:.3f} | parcial vs |CAR 7d previo| {pc:+.3f}")
    hi = df.z > 1.5
    print(f"   z>1.5 (n={hi.sum()}): |CAR3| {df.c3.abs()[hi].mean():.4f} vs resto {df.c3.abs()[~hi].mean():.4f}")
