"""Conciliación K3-13: p de especificidad de T3 (0.039, IC con ceros) vs R (0.07 IC de spikes, 0.35 trade).

Hipótesis de R: el IC "con ceros" mezcla dos cosas. (a) Cuánto revierte cada spike y (b) cuántos
spikes hay. Los días con release tienen ~3× más spikes >1.5σ (37 % vs 12 %), así que su IC con
ceros es mayor en módulo aunque la reversión por spike fuera la misma. Al permutar etiquetas, el
grupo "release" sorteado hereda la densidad genérica y el null queda cerca de −0.04.

Se calcula: (1) la métrica de T3 con permutación de etiquetas sobre todos los días; (2) la misma
métrica con densidad emparejada: se sortean días genéricos estratificados (spike / no spike) para
reproducir la proporción de spikes de los días con release, y se compara el IC con ceros.
"""
import numpy as np
import pandas as pd
from scipy import stats

import K3_13_base as b  # noqa: N813  (reutiliza table() y el calendario limpio)

rng = np.random.default_rng(20261028)
FWD = "fwd_next"


def ic0(t):
    return stats.spearmanr(t["sig"], t[FWD]).statistic


if __name__ == "__main__":
    ev, gen = b.build()
    obs = ic0(ev) - ic0(gen)
    allt = pd.concat([ev.assign(g=1), gen.assign(g=0)])
    null = np.empty(5000)
    g0 = allt["g"].to_numpy()
    for i in range(5000):
        g = rng.permutation(g0)
        null[i] = ic0(allt[g == 1]) - ic0(allt[g == 0])
    print("densidad de spikes: release %.3f, genérico %.3f" % (ev["big"].mean(), gen["big"].mean()))
    print("(1) métrica T3, IC con ceros: release %.3f genérico %.3f diff %.3f p=%.4f" % (
        ic0(ev), ic0(gen), obs, (1 + (np.abs(null) >= abs(obs)).sum()) / 5001))
    # (2) densidad emparejada: muestras genéricas de n=len(ev) con la misma proporción de spikes
    n, k = len(ev), int(ev["big"].sum())
    gs, gn = gen[gen["big"]], gen[~gen["big"]]
    sims = np.array([ic0(pd.concat([gs.sample(k, random_state=int(rng.integers(1e9))),
                                    gn.sample(n - k, random_state=int(rng.integers(1e9)))])) for _ in range(5000)])
    e = ic0(ev)
    print("(2) densidad emparejada: IC genérico medio %.3f (sd %.3f) vs release %.3f -> p unilateral %.4f, bilateral %.4f" % (
        sims.mean(), sims.std(), e, (1 + (sims <= e).sum()) / 5001,
        (1 + (np.abs(sims - sims.mean()) >= abs(e - sims.mean())).sum()) / 5001))
