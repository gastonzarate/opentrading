"""Muestra del apoyo de T1 a T5 (sorteo default_rng(20261028) entre K2-03/K2-04 → K2-03). Eventos: los de T1 (se ejecuta
tests/K2-03.py para tomarlos y se restauran los JSON). Cálculo propio: Σ|r 15m| de Bybit BTCUSDT en [inicio, +2h]
contra ventanas de 2 h que arrancan a la misma hora UTC (y mismo minuto), mismo régimen BTC (SMA200 diaria), a más de
1 día de cualquier evento; 20 000 réplicas.
"""
import os, runpy, subprocess
import numpy as np, pandas as pd
here = os.path.dirname(os.path.abspath(__file__)); root = os.path.abspath(os.path.join(here, ".."))
ns = runpy.run_path(os.path.join(root, "tests", "K2-03.py"), run_name="k203")
subprocess.run(["git", "checkout", "--", "results"], cwd=root, check=False)
ev, k = pd.DatetimeIndex(ns["events"]).unique().sort_values(), ns["k"]
k = k[~k.index.duplicated(keep="last")].sort_index()
a = np.log(k).diff().abs().fillna(0.0); ca = a.cumsum()
def win(t):
    t0 = pd.DatetimeIndex(t); t1 = t0 + pd.Timedelta("2h")
    g = lambda x: ca.reindex(ca.index.union(x)).ffill().reindex(x).to_numpy()
    return g(t1) - g(t0)
daily = k[k.index.hour == 0]; sma = daily.rolling(200).mean()
reg = (daily > sma).astype(float).where(sma.notna())
def reg_at(t):
    t = pd.DatetimeIndex(t); return reg.reindex(reg.index.union(t)).ffill().reindex(t).to_numpy()
y = win(ev); re_ = reg_at(ev)
grid = k.index[(k.index >= k.index[0] + pd.Timedelta("1D")) & (k.index <= k.index[-1] - pd.Timedelta("2h"))]
d = np.min(np.abs(grid.asi8[:, None] - ev.asi8[None, :]), axis=1)
grid = grid[d > pd.Timedelta("1D").value]
yc, rc = win(grid), reg_at(grid)
pools = []
for t, r in zip(ev, re_):
    m = (grid.hour == t.hour) & (grid.minute == t.minute) & (rc == r)
    pools.append(yc[m])
ok = [len(p) > 20 and np.isfinite(v) for p, v in zip(pools, y)]
y = y[ok]; pools = [p for p, o in zip(pools, ok) if o]
rng = np.random.default_rng(20261028)
null = np.array([np.mean([p[rng.integers(len(p))] for p in pools]) for _ in range(20000)])
obs = y.mean(); c = null.mean()
print({"id": "K2-03", "n": len(y), "vol_evento": round(obs, 5), "vol_placebo": round(c, 5), "ratio": round(obs / c, 3),
       "p_bilateral": round((1 + (np.abs(null - c) >= abs(obs - c)).sum()) / 20001, 4)})
