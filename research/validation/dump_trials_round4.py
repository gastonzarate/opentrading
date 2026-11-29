"""Re-corre las 137 variantes de la ronda 4 (4, 4b, 4c) y guarda la serie diaria IS de cada una.

Insumo para dsr.py (N efectivo por clustering, CRITERIO.md v2 §2.1). No cambia ningún resultado de
la ronda: usa el mismo código, datos en caché y pesos de cartera de los runners de @quant.

    python research/validation/dump_trials_round4.py [--wt ~/.cache/opentrading_round4/wt]

Salida: research/validation/out/trials_round4_is_daily.csv (índice = día, columna = variante).
"""
import argparse
import os
import sys

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--wt", default=os.path.expanduser("~/.cache/opentrading_round4/wt"))
    a = ap.parse_args()
    sys.path.insert(0, os.path.join(a.wt, "research", "round4_hf"))
    import hf_lib as L
    import run_round4 as R4
    import run_round4b as R4B
    import run_round4c as R4C

    is_end = L.OOS_START - pd.Timedelta("1D")
    cols = {}

    def keep(name, t, n_pairs=len(L.PAIRS)):
        t_is = t[t["t_in"] < L.OOS_START] if len(t) else t
        cols[name] = L.daily_series(t_is, n_pairs=n_pairs, end=is_end)
        print(name, len(t_is), flush=True)

    raw = L.load()
    D = {"k15": raw["k15"], "funding": raw["funding"], "oi": raw["oi"],
         "h1": {s: L.resample(raw["k15"][s], "1h") for s in L.PAIRS},
         "h4": {s: L.resample(raw["k15"][s], "4h") for s in L.PAIRS}}
    for hid, (fn, grid) in R4.GRID.items():
        for p in grid:
            keep(f"{hid}|{p}", R4.run_variant(D, fn, p))

    D["bull"] = R4B.bull_by_day(L.resample(raw["k15"]["BTCUSDT"], "1D"))
    for hid, (fn, grid) in R4B.GRID.items():
        for p in grid:
            keep(f"{hid}|{p}", R4.run_variant(D, fn, p))

    D4 = R4C.load()
    D4["umask"] = R4C.universe_mask(D4)
    D6 = {"funding": raw["funding"], "h1": D["h1"], "bull": D["bull"]}
    for hid, (fn, grid, w) in R4C.GRID.items():
        for p in grid:
            t = R4C.run(D4, D6, hid, fn, p)
            t = t.sort_values("t_in").reset_index(drop=True) if len(t) else t
            keep(f"{hid}|{p}", t, n_pairs=w)

    df = pd.DataFrame(cols).fillna(0.0)
    assert df.shape[1] == R4C.N_TOTAL, df.shape
    os.makedirs(os.path.join(HERE, "out"), exist_ok=True)
    df.to_csv(os.path.join(HERE, "out", "trials_round4_is_daily.csv"))
    print("DONE", df.shape)


if __name__ == "__main__":
    main()
