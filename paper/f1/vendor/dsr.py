"""Deflated Sharpe según CRITERIO.md v2 §2.1 (Bailey & López de Prado 2014; López de Prado 2018/2019).

Uso como librería (para @quant / @investigacion en cada ronda):

    from dsr import n_effective, dsr, sr_required
    k, labels = n_effective(trials_is_daily)      # DataFrame día x variante, IS, días sin posición = 0
    p = dsr(candidate_is_daily, n=k)               # probabilidad; aprueba si >= 0,90
    sr_req = sr_required(T, n=k)                   # Sharpe IS anual que hace falta (sin skew/curtosis)

Por línea de comandos (tabla de T-11 con los trials de la ronda 4):

    python research/validation/dsr.py --trials research/validation/out/trials_round4_is_daily.csv

Reglas (no cambiar sin subir la versión de CRITERIO.md):
- N bruto = todas las variantes probadas sobre una muestra IS que se solapa con la de la candidata,
  incluidas las refutadas y las que murieron por costos.
- N efectivo = número de clústeres: correlación de Pearson de retornos diarios IS, distancia
  d = sqrt((1 - rho) / 2), enlace promedio, corte en rho = 0,5 (d = 0,5). Variantes sin operaciones = 1 clúster.
  Las variantes sin serie diaria disponible cuentan cada una como 1 clúster.
- sigma del Sharpe entre pruebas = error de muestreo bajo la nula SR = 0: 1 / sqrt(T - 1) por día.
- SR evaluado = Sharpe diario IS de la variante elegida sobre T días (calendario completo, ceros incluidos).
"""
import argparse
import json
import math
from statistics import NormalDist

import numpy as np
import pandas as pd

EMC = 0.5772156649015329
ND = NormalDist()
RHO_CUT = 0.5
THRESHOLD = 0.90


def expected_max_z(n):
    """E[max de n normales estándar] (aprox. de Bailey & López de Prado 2014, ec. del 'False Strategy Theorem')."""
    n = max(int(n), 2)
    return (1 - EMC) * ND.inv_cdf(1 - 1 / n) + EMC * ND.inv_cdf(1 - 1 / (n * math.e))


def n_effective(df, rho_cut=RHO_CUT):
    """Devuelve (K, etiquetas) agrupando variantes con retornos diarios correlacionados."""
    from scipy.cluster.hierarchy import fcluster, linkage
    from scipy.spatial.distance import squareform

    sd = df.std()
    flat = sd[sd == 0].index.tolist()
    live = df.loc[:, sd > 0]
    labels = {c: 0 for c in flat}
    k = 1 if flat else 0
    if live.shape[1] == 1:
        labels[live.columns[0]] = k + 1
        return k + 1, labels
    if live.shape[1] > 1:
        rho = live.corr().clip(-1, 1).to_numpy()
        dist = np.sqrt(np.clip((1 - rho) / 2, 0, None))
        np.fill_diagonal(dist, 0)
        z = linkage(squareform(dist, checks=False), method="average")
        lab = fcluster(z, t=math.sqrt((1 - rho_cut) / 2), criterion="distance")
        for c, l in zip(live.columns, lab):
            labels[c] = int(l) + k
        k += int(lab.max())
    return k, labels


def sigma_null(T):
    """Desvío del Sharpe diario estimado bajo SR = 0 con T observaciones."""
    return 1 / math.sqrt(T - 1)


def dsr_from_stats(sr_d, T, n, g3=0.0, g4=3.0):
    sr0 = sigma_null(T) * expected_max_z(n)
    den = math.sqrt(max(1e-12, 1 - g3 * sr_d + (g4 - 1) / 4 * sr_d ** 2))
    return ND.cdf((sr_d - sr0) * math.sqrt(T - 1) / den), sr0


def dsr(d, n):
    """d: serie diaria IS de la candidata (ceros incluidos). Devuelve dict con DSR y nula."""
    x = pd.Series(d, dtype=float)
    T = len(x)
    sr = x.mean() / x.std()
    g3 = float(((x - x.mean()) ** 3).mean() / x.std(ddof=0) ** 3)
    g4 = float(((x - x.mean()) ** 4).mean() / x.std(ddof=0) ** 4)
    p, sr0 = dsr_from_stats(sr, T, n, g3, g4)
    return {"T": T, "n": int(n), "sr_ann": round(sr * math.sqrt(365), 3), "skew": round(g3, 2), "kurt": round(g4, 1),
            "null_max_sr_ann": round(sr0 * math.sqrt(365), 3), "dsr": round(p, 3),
            "sr_required_ann": round(sr_required(T, n, g3, g4), 3)}


def sr_required(T, n, g3=0.0, g4=3.0, p=THRESHOLD):
    """Sharpe IS anual mínimo para DSR >= p (búsqueda por bisección, con skew/curtosis dados)."""
    lo, hi = 0.0, 1.0
    for _ in range(80):
        mid = (lo + hi) / 2
        if dsr_from_stats(mid, T, n, g3, g4)[0] >= p:
            hi = mid
        else:
            lo = mid
    return hi * math.sqrt(365)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--trials", required=True, help="CSV día x variante (IS)")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    df = pd.read_csv(a.trials, index_col=0, parse_dates=True)
    k, labels = n_effective(df)
    sizes = pd.Series(labels).value_counts()
    sr = (df.mean() / df.std() * math.sqrt(365)).fillna(0.0)
    rep = {"n_bruto": int(df.shape[1]), "n_efectivo": int(k), "T": int(len(df)),
           "cluster_sizes": sizes.sort_values(ascending=False).astype(int).tolist(),
           "clusters": {}, "sigma_null_ann": round(sigma_null(len(df)) * math.sqrt(365), 3),
           "sigma_cross_all_ann": round(float(sr.std(ddof=0)), 3)}
    for lab in sorted(set(labels.values())):
        members = [c for c, l in labels.items() if l == lab]
        rep["clusters"][str(lab)] = {"members": members, "best": max(members, key=lambda c: sr[c]),
                                     "best_sr_ann": round(float(sr[members].max()), 3)}
    reps = [v["best_sr_ann"] for v in rep["clusters"].values()]
    rep["sigma_cross_cluster_best_ann"] = round(float(np.std(reps)), 3)
    print(json.dumps({k_: v for k_, v in rep.items() if k_ != "clusters"}, indent=1))
    if a.out:
        with open(a.out, "w") as f:
            json.dump(rep, f, indent=1)


if __name__ == "__main__":
    main()
