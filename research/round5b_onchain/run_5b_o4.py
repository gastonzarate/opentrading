"""Ronda 5B (T-41): O4 STH-SOPR en el punto de equilibrio (BGeometrics), PREREG_5B.md §O4.

    cd research/round4_hf && ~/.cache/opentrading_round4/venv/bin/python ../round5b_onchain/run_5b_o4.py

Usa el mismo evaluador que run_5b_cm.py. Salida: out/results_5b_o4.json, daily_5b_O4.csv y DONE_5b_o4.
"""
import json
import os
import sys
import traceback

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import run_5b_cm as C  # noqa: E402

L, R4B, R9 = C.L, C.R4B, C.R9
N_TOTAL = 537          # 536 tras O1-O3 + O4


def o4(raw, thr=1.0, sma=200, hold=287):
    s = pd.read_csv(os.path.join(C.DATA, "sth_sopr.csv"), index_col=0, parse_dates=True)["sthSopr"]
    k15 = raw["k15"]["BTCUSDT"]
    c = L.resample(k15, "1D")["close"]
    up = (c > c.rolling(sma).mean()).reindex(s.index)
    side = pd.Series(np.where(up & (s < thr), 1, np.where((~up) & (s >= thr), -1, 0)), index=s.index)
    side[up.isna()] = 0
    t = L.trades_from_signals(k15, C.place(k15, side), hold, raw["funding"]["BTCUSDT"])
    t["pair"] = "BTCUSDT"
    return t


ROB = (("thr=0.99", {"thr": 0.99}), ("thr=1.01", {"thr": 1.01}), ("sma=160", {"sma": 160}), ("sma=240", {"sma": 240}),
       ("hold=230", {"hold": 230}), ("hold=344", {"hold": 344}))


def main():
    os.makedirs(C.OUT, exist_ok=True)
    raw = L.load()
    btc_d = L.resample(raw["k15"]["BTCUSDT"], "1D")["close"]
    bull = (btc_d > btc_d.rolling(200).mean()).shift(1).fillna(False)
    end = pd.Timestamp(raw["k15"]["BTCUSDT"].index[-1]).normalize() - pd.Timedelta("1D")
    r7c = R9.R7C if os.path.exists(R9.R7C) else C._R7C_ALT
    others = {"e6": pd.read_csv(R4B.E6, index_col=0, parse_dates=True).iloc[:, 0],
              "X7": pd.read_csv(R9.X7, index_col=0, parse_dates=True)["pnl"],
              "R7c": pd.read_csv(r7c, index_col=0, parse_dates=True)["pnl"],
              "F1": pd.read_csv(R9.F1, index_col=0, parse_dates=True)["pnl"]}
    res = {"n_vigente": N_TOTAL, "data_end": str(end.date()),
           "note": "STH-SOPR gratis desde 2022-11-30 hasta t−7 d: IS 2022-12 → 2026-05 (3,5 años)", "hyp": {}}
    res["hyp"]["O4"] = C.evaluate("O4", o4, 1, ROB, raw, others, bull, end, N_TOTAL)
    json.dump(res, open(os.path.join(C.OUT, "results_5b_o4.json"), "w"), indent=1, default=str)
    print("O4", res["hyp"]["O4"]["verdict"], res["hyp"]["O4"]["checks"], flush=True)


if __name__ == "__main__":
    try:
        main()
        open(os.path.join(C.OUT, "DONE_5b_o4"), "w").write("ok " + pd.Timestamp.now("UTC").isoformat())
    except Exception:  # noqa: BLE001
        os.makedirs(C.OUT, exist_ok=True)
        open(os.path.join(C.OUT, "DONE_5b_o4"), "w").write("FAIL\n" + traceback.format_exc())
        raise
