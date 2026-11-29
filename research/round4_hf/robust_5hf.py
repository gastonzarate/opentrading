"""Sensibilidad ±20% de H20 (ronda 5 HF). No elige variante: solo mide si el resultado aguanta. @quant.

    python research/round4_hf/robust_5hf.py

Mueve cada parámetro ×0,8 y ×1,2 (uno a la vez) y todos juntos. Salida: out/robust_5hf.json.
"""
import json
import os

import numpy as np
import pandas as pd

import hf_lib as L
import run_round4b as R4B
import run_round4c as R4C
import run_round5hf as R5

BASE = {"k12": 3.0, "h12": 24, "k1": 3.5, "h1": 24, "o": 0.003}


def h20(D, D6, bull, p):
    parts = []
    for s, b, sig, hold in R4C.h12(D, p["k12"], int(round(p["h12"]))):
        t = L.trades_from_signals(b, R4B._filter(b, sig, bull), hold, D["funding"][s])
        if len(t):
            parts.append(t)
    t19 = pd.concat(parts, ignore_index=True)
    tm = R4C.h1m_trades(D6, p["o"], k=p["k1"], h=int(round(p["h1"])))
    return 0.5 * R5.ds(tm, 6) + 0.5 * R5.ds(t19, 25), len(tm) + len(t19)


def main():
    D = R4C.load()
    D["umask"] = R4C.universe_mask(D)
    raw = L.load()
    D6 = {"funding": raw["funding"], "h1": {s: L.resample(raw["k15"][s], "1h") for s in L.PAIRS}}
    bull = R4B.bull_by_day(L.resample(raw["k15"]["BTCUSDT"], "1D"))
    D6["bull"] = bull
    cases = {"base": dict(BASE)}
    for k in BASE:
        for m in (0.8, 1.2):
            cases[f"{k}x{m}"] = {**BASE, k: BASE[k] * m}
    for m in (0.8, 1.2):
        cases[f"allx{m}"] = {k: v * m for k, v in BASE.items()}
    out = {}
    for name, p in cases.items():
        d, n = h20(D, D6, bull, p)
        d_is = d[d.index <= R5.IS_END]
        out[name] = {"params": p, "trades": n, "sharpe_is": round(L.sharpe(d_is), 3), "pnl_is_pct": round(float(d_is.sum() * 100), 2),
                     "wf_cut_sharpe": round(L.sharpe(d_is[d_is.index >= R5.WF_START]), 3)}
        print(name, out[name], flush=True)
    sh = [v["sharpe_is"] for v in out.values()]
    out["_summary"] = {"min_sharpe_is": min(sh), "median_sharpe_is": float(np.median(sh)), "all_pnl_positive": all(v["pnl_is_pct"] > 0 for v in out.values() if "params" in v)}
    json.dump(out, open(os.path.join(R5.OUT, "robust_5hf.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
