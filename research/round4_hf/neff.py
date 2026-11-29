"""N efectivo de las 137 variantes de las rondas 4/4b/4c. @quant.

    python research/round4_hf/neff.py

Re-genera la serie diaria IS (2020-01-01 .. 2026-05-31, sin mirar el OOS) de cada variante con los
mismos runners y calcula cuántas apuestas independientes hay:
- Clusters: jerárquico (average linkage) sobre 1-corr diaria; corte en corr > 0,5 (distancia < 0,5).
  También se reporta el corte con complete linkage (todas las parejas del grupo con corr > 0,5).
- Espectral: participation ratio de los autovalores de la matriz de correlación, (Σλ)²/Σλ².
- DSR (criterio v1.1, §2.1: σ de muestreo bajo la nula, σ_diario = 1/√(T−1), T = días IS) de la mejor
  variante de cada hipótesis, con N = 137 y con N efectivo.
Salida: out/neff_daily_is.pkl, out/neff.json, out/DONE_neff (también si falla).
`--from-cache` reusa out/neff_daily_is.pkl sin re-simular.
"""
import json
import math
import os
import sys
import traceback
from statistics import NormalDist

import numpy as np
import pandas as pd
from scipy.cluster.hierarchy import fcluster, linkage
from scipy.spatial.distance import squareform

import hf_lib as L
import run_round4 as R4
import run_round4b as R4B
import run_round4c as R4C

OUT = R4.OUT
IS_END = L.OOS_START - pd.Timedelta("1D")
DEFAULTS = L.daily_series.__defaults__


def series_r4(series):
    raw = L.load()
    D = {"k15": raw["k15"], "funding": raw["funding"], "oi": raw["oi"],
         "h1": {s: L.resample(raw["k15"][s], "1h") for s in L.PAIRS},
         "h4": {s: L.resample(raw["k15"][s], "4h") for s in L.PAIRS}}
    D["bull"] = R4B.bull_by_day(L.resample(raw["k15"]["BTCUSDT"], "1D"))
    L.daily_series.__defaults__ = DEFAULTS
    for tag, grid in (("4", R4.GRID), ("4b", R4B.GRID)):
        for hid, (fn, params_list) in grid.items():
            for p in params_list:
                t = R4.run_variant(D, fn, p)
                t_is = t[t["t_in"] < L.OOS_START]
                series[f"{tag}|{hid}|{list(p)}"] = L.daily_series(t_is, end=IS_END)
                print(tag, hid, p, flush=True)
    return raw


def series_r4c(series, raw):
    D = R4C.load()
    D["umask"] = R4C.universe_mask(D)
    D6 = {"funding": raw["funding"], "h1": {s: L.resample(raw["k15"][s], "1h") for s in L.PAIRS}}
    D6["bull"] = R4B.bull_by_day(L.resample(raw["k15"]["BTCUSDT"], "1D"))
    for hid, (fn, params_list, w) in R4C.GRID.items():
        R4C.set_weight(w)
        for p in params_list:
            t = R4C.run(D, D6, hid, fn, p)
            t = t.sort_values("t_in").reset_index(drop=True) if len(t) else t
            t_is = t[t["t_in"] < L.OOS_START] if len(t) else t
            series[f"4c|{hid}|{list(p)}"] = L.daily_series(t_is, end=IS_END)
            print("4c", hid, p, flush=True)
    L.daily_series.__defaults__ = DEFAULTS


def clusters(C, method):
    dist = np.clip(1 - C.to_numpy(), 0, 2)
    np.fill_diagonal(dist, 0)
    Z = linkage(squareform(dist, checks=False), method=method)
    return fcluster(Z, t=0.5, criterion="distance")


def sr0_daily(T, n):
    """Máximo Sharpe diario esperado por azar entre n pruebas con SR verdadero 0 (σ de muestreo 1/√(T−1))."""
    emc, nd, n = 0.5772156649, NormalDist(), max(n, 2)
    return (1 / math.sqrt(T - 1)) * ((1 - emc) * nd.inv_cdf(1 - 1 / n) + emc * nd.inv_cdf(1 - 1 / (n * math.e)))


def dsr_v11(d, n):
    """Deflated Sharpe, criterio v1.1 §2.1; T = días IS de la serie."""
    T, sr = len(d), d.mean() / d.std()
    g3 = float(((d - d.mean()) ** 3).mean() / d.std() ** 3)
    g4 = float(((d - d.mean()) ** 4).mean() / d.std() ** 4)
    denom = math.sqrt(max(1e-12, 1 - g3 * sr + (g4 - 1) / 4 * sr ** 2))
    return float(NormalDist().cdf((sr - sr0_daily(T, n)) * math.sqrt(T - 1) / denom))


def main():
    pkl = os.path.join(OUT, "neff_daily_is.pkl")
    if "--from-cache" in sys.argv:
        M = pd.read_pickle(pkl)
    else:
        series = {}
        raw = series_r4(series)
        series_r4c(series, raw)
        M = pd.DataFrame(series).fillna(0.0)
        M.to_pickle(pkl)
    assert M.shape[1] == R4C.N_TOTAL, M.shape

    flat = M.columns[M.std() == 0].tolist()  # variantes sin trades en IS: no aportan apuesta
    C = M.drop(columns=flat).corr().fillna(0.0)
    lab_avg = clusters(C, "average")
    lab_cmp = clusters(C, "complete")
    lam = np.clip(np.linalg.eigvalsh(C.to_numpy()), 0, None)
    pr = float(lam.sum() ** 2 / (lam ** 2).sum())

    n_avg, n_cmp = int(len(set(lab_avg))), int(len(set(lab_cmp)))
    hyp = pd.Series([c.split("|")[1] for c in C.columns], index=C.columns)
    groups = {}
    for lab, col in zip(lab_avg, C.columns):
        groups.setdefault(int(lab), []).append(col)

    # DSR v1.1 de la mejor variante IS de cada hipótesis, con N bruto y con N efectivo
    sr = M.mean() / M.std().replace(0, np.nan)
    n_pr = max(2, round(pr))
    dsr = {}
    sr0 = {str(n): round(sr0_daily(len(M), n) * math.sqrt(365), 3) for n in (R4C.N_TOTAL, n_cmp, n_avg, n_pr)}
    for h in sorted(set(hyp)):
        cols = hyp.index[hyp == h]
        best = sr[cols].idxmax()
        d = M[best]
        dsr[h] = {"best": best, "sharpe_is": round(L.sharpe(d), 3), "T": int(len(d)),
                  "dsr_n137": round(dsr_v11(d, R4C.N_TOTAL), 3),
                  "dsr_neff_complete": round(dsr_v11(d, n_cmp), 3),
                  "dsr_neff_avg": round(dsr_v11(d, n_avg), 3),
                  "dsr_neff_pr": round(dsr_v11(d, n_pr), 3)}

    off = C.where(~np.eye(len(C), dtype=bool)).stack()
    res = {
        "n_variants": int(M.shape[1]), "n_flat_is": len(flat), "flat": flat,
        "n_eff_avg_linkage_corr05": n_avg, "n_eff_complete_linkage_corr05": n_cmp,
        "n_eff_participation_ratio": round(pr, 1),
        "pairwise_corr": {"median": round(float(off.median()), 3), "p90": round(float(off.quantile(0.9)), 3),
                          "share_gt_0.5": round(float((off > 0.5).mean()), 3)},
        "max_expected_sharpe_by_chance_annual": sr0,
        "clusters_avg": {str(k): v for k, v in sorted(groups.items(), key=lambda kv: -len(kv[1]))},
        "dsr": dsr,
    }
    with open(os.path.join(OUT, "neff.json"), "w") as f:
        json.dump(res, f, indent=1)
    print(json.dumps({k: v for k, v in res.items() if k not in ("clusters_avg", "flat")}, indent=1))


if __name__ == "__main__":
    try:
        main()
        open(os.path.join(OUT, "DONE_neff"), "w").write(pd.Timestamp.now("UTC").isoformat())
    except Exception:
        open(os.path.join(OUT, "DONE_neff"), "w").write("FAILED\n" + traceback.format_exc())
        raise
