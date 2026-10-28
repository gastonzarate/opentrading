"""Muestra del 10 % del bloque de apoyo de T3 a T5 (sorteo default_rng(20261028) sobre K2-20/22/23/24 → K2-20).

K2-20: major bumps de SDKs (npm/PyPI/crates) → CAR token/BTC [entrada, +14d], entrada en el primer cierre
diario ≥ publicación. Reimplementación propia del event-study agrupado: placebo = días del mismo token, mismo
régimen BTC (close > SMA200), a más de 14 d de cualquier evento del token; 5000 réplicas sorteando un candidato
por evento. Los eventos se leen con harness.data.registries (caché); la lista de paquetes es la de T3.
"""
import importlib.util
import os
import pathlib
import sys

import numpy as np
import pandas as pd

here = pathlib.Path(__file__).resolve()
sys.path.insert(0, str(here.parents[1]))
sys.path.insert(0, str(here.parents[1] / "tests"))
from harness.data import binance, registries as reg  # noqa: E402

rng = np.random.default_rng(20261028)
src = (here.parents[1] / "tests" / "K2-20.py").read_text()
PKGS = eval(src.split("PKGS = ")[1].split("]\n")[0] + "]")  # misma lista declarada por T3


def run(h=14, kind="major"):
    btc = binance.klines("BTCUSDT", "1d", "spot")["close"]
    sma = btc.rolling(200).mean()
    regime = (btc > sma).astype(float).where(sma.notna())
    ev = []
    px = {}
    for registry, pkg, tick in PKGS:
        try:
            df = getattr(reg, registry)(pkg)
            b = reg.major_bumps(df) if kind == "major" else reg.minor_bumps(df)
            if tick not in px:
                px[tick] = binance.klines(f"{tick}USDT", "1d", "spot")["close"]
        except Exception:  # noqa: BLE001
            continue
        ev += [(tick, a) for a in b["published_at"]]
    cars, null_parts = [], []
    for tick, g in pd.DataFrame(ev, columns=["k", "a"]).groupby("k"):
        rel = np.log(px[tick] / btc.reindex(px[tick].index)).dropna()
        idx = rel.index
        if len(idx) < 300:
            continue
        pos = sorted({int(p) for p in idx.searchsorted(g["a"], side="left")
                      if 31 <= p < len(idx) - h and (idx[p] - g["a"][g.index[0]]) is not None})
        # un evento por token cada h días (como T3)
        kept, last = [], -10**9
        for p in pos:
            if p - last >= h:
                kept.append(p)
                last = p
        car = rel.shift(-h).to_numpy() - rel.to_numpy()
        rg = regime.reindex(idx).to_numpy()
        clash = np.zeros(len(idx), bool)
        for p in kept:
            clash[max(0, p - h):p + h + 1] = True
        cand = np.where(np.isfinite(car) & ~clash & np.isfinite(rg))[0]
        for p in kept:
            if not np.isfinite(car[p]) or not np.isfinite(rg[p]):
                continue
            pool = cand[rg[cand] == rg[p]]
            if len(pool) == 0:
                continue
            cars.append(car[p])
            null_parts.append(car[pool])
    cars = np.array(cars)
    reps = np.array([[pool[rng.integers(len(pool))] for pool in null_parts] for _ in range(5000)]).mean(axis=1)
    obs = cars.mean()
    c = reps.mean()
    return {"kind": kind, "h": h, "n_eventos": len(cars), "CAR_medio_%": round(obs * 100, 2),
            "placebo_%": round(c * 100, 2), "p_bilateral": round((1 + (np.abs(reps - c) >= abs(obs - c)).sum()) / 5001, 4),
            "hit_rate": round(float((cars > 0).mean()), 3)}


if __name__ == "__main__":
    print(run(14, "major"))
    print(run(14, "minor"))
