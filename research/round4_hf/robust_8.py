"""Ronda 8b: ±20 % de F1 (la única con WF ≥ 0,5) — horizontes ×0,8/×1,2, vol objetivo ×0,8/×1,2, tope 2→1,6/2,4. Costo maker 0,075 % RT.

    ~/.cache/opentrading_round4/venv/bin/python research/round4_hf/robust_8.py
"""
import json
import os

import numpy as np
import pandas as pd

import hf_lib as L
import run_round8 as R8


def f1x(D, a=0.5, hm=1.0, tv=0.02, cap=2.0):
    out = []
    hs = [max(1, int(round(n * hm))) for n in (6, 18, 42, 84)]
    for s in L.PAIRS:
        b = D["h4"][s]
        c = b["close"]
        sc = sum(np.sign(c / c.shift(n) - 1) for n in hs) / 4
        lo, sh = (sc >= a).to_numpy(), (sc <= -a).to_numpy()
        sig = np.where(lo, 1, np.where(sh, -1, 0))
        hold = np.minimum(np.where(lo, R8.runlen(lo), R8.runlen(sh)), hs[-1])
        vol = np.log(c).diff().rolling(180).std() * np.sqrt(6)
        w = np.minimum(cap, tv / vol).fillna(0).to_numpy()
        sig[np.isnan(sc.to_numpy()) | (w == 0)] = 0
        out.append(R8.scale(L.trades_from_signals(b, sig, hold, D["funding"][s]), R8.entry_w(b, w)))
    t = pd.concat(out, ignore_index=True)
    t["op"] = 1
    return t[t["t_in"] < L.OOS_START].reset_index(drop=True)


raw = L.load()
D = {"funding": raw["funding"], "h4": {s: L.resample(raw["k15"][s], "4h") for s in L.PAIRS}}
L.COST = 0.00075
res = {}
for name, kw in {"central": {}, "h0.8": {"hm": 0.8}, "h1.2": {"hm": 1.2}, "tv0.8": {"tv": 0.016}, "tv1.2": {"tv": 0.024},
                 "cap1.6": {"cap": 1.6}, "cap2.4": {"cap": 2.4}}.items():
    t = f1x(D, **kw)
    d = R8.daily(t)
    res[name] = {"sharpe": round(L.sharpe(d), 3), "pnl_pct": round(float(d.sum() * 100), 2), "trades": len(t),
                 "pnl_sin_2_mejores_pct": round(float((d.sum() - t["net"].nlargest(2).sum() / 6) * 100), 2)}
    print(name, res[name], flush=True)
json.dump(res, open(os.path.join(R8.OUT, "robust_8_F1.json"), "w"), indent=1)
