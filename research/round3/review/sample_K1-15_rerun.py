"""Muestra del bloque K1-15/K1-25 de T2 (sorteo default_rng(20261028) → K1-15). Datos: fills de las wallets del panel
de T2 (load_panel solo para obtener la lista de wallets y Tstart; las posiciones las reconstruyo yo desde los fills de
la caché de hl_wallets: posición tras cada fill = startPosition ± sz). Señal: top-5 share del nocional long − top-5 short
(BTC, nocional = posición × close 1h perp Binance), z 336 h, retorno log fwd 24 h; no solapado en las 24 fases.
"""
import os, sys
import numpy as np, pandas as pd
from scipy import stats
here = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(here, "..")); sys.path.insert(0, os.path.join(here, "..", "tests"))
from _hl_proxy import load_panel  # noqa: E402  (lista de wallets y Tstart)
from harness.data import binance, hl_wallets  # noqa: E402  (datos)

rng = np.random.default_rng(20261028)
px = binance.klines("BTCUSDT", "1h", "um", start="2025-06-01")["close"]
_, used, tstart = load_panel("BTC", px)
grid = px.index[px.index >= tstart]
P = {}
for w in used:
    f = hl_wallets.fills(w)
    f = f[f["coin"] == "BTC"].sort_index()
    if f.empty:
        P[w] = pd.Series(0.0, index=grid); continue
    after = f["start_position"] + np.where(f["side"] == "B", f["sz"], -f["sz"])
    s = pd.Series(after.to_numpy(), index=f.index)
    s = s[~s.index.duplicated(keep="last")]
    # antes del primer fill del panel: posición = startPosition del primer fill
    first = pd.Series([f["start_position"].iloc[0]], index=[grid[0] - pd.Timedelta("1ns")])
    P[w] = pd.concat([first, s[s.index > first.index[0]]]).reindex(pd.concat([first, s]).index.union(grid)).ffill().reindex(grid)
pos = pd.DataFrame(P)
notional = pos.mul(px.reindex(grid), axis=0)
L, S = notional.clip(lower=0), (-notional).clip(lower=0)
def top5(x):
    tot = x.sum(axis=1)
    return (x.apply(lambda r: np.sort(r.to_numpy())[-5:].sum(), axis=1) / tot.replace(0, np.nan))
raw = top5(L) - top5(S)
z = ((raw - raw.rolling(336).mean()) / raw.rolling(336).std()).dropna()
t = z.index
f = np.log(px.reindex(t + pd.Timedelta("24h")).to_numpy() / px.reindex(t).to_numpy())
d = pd.DataFrame({"z": z.to_numpy(), "f": f}, index=t).dropna()
ph = [stats.spearmanr(d["z"].iloc[k::24], d["f"].iloc[k::24]).statistic for k in range(24)]
s0 = d.iloc[::24]
rx, ry = stats.rankdata(s0["z"]), stats.rankdata(s0["f"]); n = len(rx); b = max(1, round(n ** (1 / 3)))
blocks = [np.arange(i, min(i + b, n)) for i in range(0, n, b)]
null = np.array([np.corrcoef(rx[np.concatenate([blocks[j] for j in rng.permutation(len(blocks))])], ry)[0, 1] for _ in range(3000)])
obs = np.corrcoef(rx, ry)[0, 1]
print({"id": "K1-15", "wallets": len(used), "desde": str(tstart)[:16], "n": n, "ic_f0": round(obs, 4),
       "p": round((1 + (np.abs(null) >= abs(obs)).sum()) / 3001, 4), "fases_media": round(float(np.nanmean(ph)), 4),
       "fases_rango": [round(float(np.nanmin(ph)), 3), round(float(np.nanmax(ph)), 3)]})
