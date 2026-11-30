"""Familia 29 · filtro de duplicado contra 8E (cuota de volumen de Upbit) antes de pre-registrar.

Reconstruye los eventos de 8E (z >= k de la cuota de volumen Upbit/Binance de ETH, XRP, DOGE menos BTC,
720 h, como r8e_run.py) y los pasa a días UTC. Compara con los días de episodio de count_summary.json.
No mira retornos.

    ~/.cache/opentrading_round4/venv/bin/python research/inv29_kpremium/jaccard_8e.py
"""
import json
import os

import numpy as np
import pandas as pd

C8 = os.path.expanduser("~/.cache/opentrading_round4/r8c")
R7P = os.path.expanduser("~/.cache/opentrading_round4/r7p")
HERE = os.path.dirname(os.path.abspath(__file__))
IS = (pd.Timestamp("2021-06-01"), pd.Timestamp("2026-05-31 23:00"))

fx = pd.read_csv(os.path.join(C8, "dexkous.csv"))
fx.columns = ["date", "krw"]
fx = pd.to_numeric(fx["krw"], errors="coerce").set_axis(pd.to_datetime(fx["date"])).dropna()
S = {}
for c in ["BTC", "ETH", "XRP", "DOGE"]:
    B = pd.read_parquet(os.path.join(R7P, f"{c}USDT_1h.parquet")).asfreq("1h")
    idx = B.index
    days = pd.date_range(idx[0].normalize(), idx[-1].normalize(), freq="D")
    fxh = fx.reindex(fx.index.union(days)).ffill().shift(1).reindex(days).reindex(idx.normalize()).to_numpy()
    kv = pd.read_parquet(os.path.join(C8, f"upbit_{c}_1h.parquet"))["krw_vol"]
    kv.index = pd.DatetimeIndex(kv.index).as_unit(idx.unit)
    kv = kv.reindex(idx).fillna(0.0).rolling(24, min_periods=20).sum()
    qv = B["quote_vol"].fillna(0.0).rolling(24, min_periods=20).sum()
    S[c] = pd.Series(np.log((kv / fxh).where(kv > 0) / qv.where(qv > 0)), index=idx)

ep = json.load(open(os.path.join(HERE, "data", "count_summary.json")))["episodios"]
out = {}
for k8 in [2, 3]:
    ev8 = {}
    for c in ["ETH", "XRP", "DOGE"]:
        s = (S[c] - S["BTC"]).dropna()
        z = (s - s.rolling(720, min_periods=500).mean().shift(1)) / s.rolling(720, min_periods=500).std().shift(1)
        z = z[(z.index >= IS[0]) & (z.index <= IS[1])]
        ev8[c] = {str(d.date()) for d in z[z >= k8].index}
    d8 = set().union(*ev8.values())
    for k in ["3", "5"]:
        e = [x for x in ep[k] if x[1] >= "2021-06-01"]
        d29 = {x[1] for x in e}
        td29 = {(x[0], x[1]) for x in e if x[0] in ev8}
        td8 = {(c, d) for c, ds in ev8.items() for d in ds}
        out[f"8E_k{k8}_vs_29_k{k}"] = {
            "dias_8E": len(d8), "dias_29": len(d29),
            "jaccard_dias": round(len(d8 & d29) / max(1, len(d8 | d29)), 3),
            "frac_dias_29_en_8E": round(len(d8 & d29) / max(1, len(d29)), 3),
            "episodios_29_en_ETH_XRP_DOGE": len(td29),
            "jaccard_token_dia_3_monedas": round(len(td8 & td29) / max(1, len(td8 | td29)), 3),
        }
json.dump(out, open(os.path.join(HERE, "data", "jaccard_8e.json"), "w"), indent=1)
print(json.dumps(out, indent=1))
