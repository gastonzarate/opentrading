"""Chequeo de R del override de K2-09 (T2): ¿la señal cold→hot agrega algo sobre la persistencia de la vol?
Se ejecuta tests/K2-09.py (datos de la caché de BigQuery, sin facturar) para obtener la señal; el control es propio:
movimiento absoluto realizado pasado 1D/7D/30D (HAR) sobre Σ|r| horario de BTC fwd 3D, en las 3 fases no solapadas.
"""
import os, runpy, subprocess, sys
import numpy as np, pandas as pd
from scipy import stats
here = os.path.dirname(os.path.abspath(__file__))
root = os.path.abspath(os.path.join(here, ".."))
ns = runpy.run_path(os.path.join(root, "tests", "K2-09.py"), run_name="k209")
subprocess.run(["git", "checkout", "--", "results"], cwd=root, check=False)  # no tocar los JSON de T2
sig = ns["zs"](ns["eth_c2h"])
pb = ns["pb"]
a = np.log(pb).diff().abs(); ca = a.cumsum()
def win(t, back, fwd=False):
    t0, t1 = (t, t + pd.Timedelta(back)) if fwd else (t - pd.Timedelta(back), t)
    return ca.reindex(ca.index.union(t1)).ffill().reindex(t1).to_numpy() - ca.reindex(ca.index.union(t0)).ffill().reindex(t0).to_numpy()
t = sig.index[(sig.index >= pb.index[0] + pd.Timedelta("31D")) & (sig.index <= pb.index[-1] - pd.Timedelta("3D"))]
df = pd.DataFrame({"s": sig.reindex(t).to_numpy(), "y": win(t, "3D", True), "p1": win(t, "1D"), "p7": win(t, "7D"), "p30": win(t, "30D")}, index=t).dropna()
def partial(x, y, Z):
    Zr = np.column_stack([np.ones(len(x))] + [stats.rankdata(z) for z in Z])
    res = lambda v: stats.rankdata(v) - Zr @ np.linalg.lstsq(Zr, stats.rankdata(v), rcond=None)[0]
    return round(np.corrcoef(res(x), res(y))[0, 1], 4)
for ph in range(3):
    s = df.iloc[ph::3]
    print({"fase": ph, "n": len(s), "ic": round(stats.spearmanr(s["s"], s["y"]).statistic, 4),
           "parcial_p7": partial(s["s"], s["y"], [s["p7"]]), "parcial_HAR": partial(s["s"], s["y"], [s["p1"], s["p7"], s["p30"]]),
           "corr_s_p7": round(stats.spearmanr(s["s"], s["p7"]).statistic, 3)})
# muestra diaria completa (solapada a 3D) con permutación por bloques de 9 días (≥ 3× horizonte)
Zr = np.column_stack([np.ones(len(df))] + [stats.rankdata(df[c]) for c in ("p1", "p7", "p30")])
res = lambda v: stats.rankdata(v) - Zr @ np.linalg.lstsq(Zr, stats.rankdata(v), rcond=None)[0]
ex, ey = res(df["s"]), res(df["y"]); obs = np.corrcoef(ex, ey)[0, 1]
rng = np.random.default_rng(20261028); n = len(ex); b = 9
blocks = [np.arange(i, min(i + b, n)) for i in range(0, n, b)]
null = np.array([np.corrcoef(ex[np.concatenate([blocks[j] for j in rng.permutation(len(blocks))])], ey)[0, 1] for _ in range(5000)])
print({"diario_n": n, "parcial_HAR": round(obs, 4), "p_bloques9": round((1 + (np.abs(null) >= abs(obs)).sum()) / 5001, 4)})
