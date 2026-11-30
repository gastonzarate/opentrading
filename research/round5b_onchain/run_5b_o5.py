"""Ronda 5B (T-41): O5 flujos de mineros (PREREG_5B.md §O5), con dato gratis.

Dato: github.com/ErcinDedeoglu/crypto-market-data, data/daily/btc_miner_netflow_total.json (diario, desde
2022-12-03). Desvío declarado: el registro pide flujo minero→exchanges; el dato gratis es el netflow total de
wallets de mineros (entradas − salidas). Se usa la salida neta (−netflow) como proxy. Las filas fueron reescritas
(last_modified ~2 años después del día en la mayoría), así que el resultado es cota superior (look-ahead posible).
Regla: z (90 d) de −netflow ≥ +2 → short BTCUSDT 95 velas, decisión 06:00 UTC de t+1. Robustez como O1.

    cd research/round4_hf && ~/.cache/opentrading_round4/venv/bin/python ../round5b_onchain/run_5b_o5.py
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
N_TOTAL = 541          # 540 tras O6 + O8, O5 suma 1
SRC = os.path.join(C.DATA, "o5", "btc_miner_netflow_total.json")


def miner_out():
    d = json.load(open(SRC))
    x = pd.DataFrame(d["data"])
    s = pd.Series(-x["value"].astype(float).to_numpy(), index=pd.to_datetime(x["timestamp"], unit="ms").dt.normalize())
    return s[~s.index.duplicated(keep="last")].sort_index()


def o5(raw, thr=2.0, win=90, hold=95):
    z = C.zscore(miner_out(), win)
    side = pd.Series(np.where(z >= thr, -1, 0), index=z.index)
    p = "BTCUSDT"
    t = L.trades_from_signals(raw["k15"][p], C.place(raw["k15"][p], side), hold, raw["funding"][p])
    t["pair"] = p
    return t


ROB = (("thr=1.6", {"thr": 1.6}), ("thr=2.4", {"thr": 2.4}), ("win=72", {"win": 72}), ("win=108", {"win": 108}),
       ("hold=76", {"hold": 76}), ("hold=114", {"hold": 114}))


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
    m = miner_out()
    z = C.zscore(m, 90)
    res = {"n_vigente": N_TOTAL, "data_end": str(end.date()),
           "note": "dato gratis CryptoQuant-like reescrito; proxy −netflow de mineros en vez de minero→exchange",
           "data": {"first": str(m.index[0].date()), "last": str(m.index[-1].date()), "days": int(len(m)),
                    "days_z_ge2": int((z >= 2).sum()), "days_z_ge2_is": int(((z >= 2) & (z.index < L.OOS_START)).sum())},
           "hyp": {}}
    res["hyp"]["O5"] = C.evaluate("O5", o5, 1, ROB, raw, others, bull, end, N_TOTAL)
    json.dump(res, open(os.path.join(C.OUT, "results_5b_o5.json"), "w"), indent=1, default=str)
    print("O5", res["data"], res["hyp"]["O5"]["verdict"], res["hyp"]["O5"]["checks"], flush=True)


if __name__ == "__main__":
    try:
        main()
        open(os.path.join(C.OUT, "DONE_5b_o5"), "w").write("ok " + pd.Timestamp.now("UTC").isoformat())
    except Exception:  # noqa: BLE001
        os.makedirs(C.OUT, exist_ok=True)
        open(os.path.join(C.OUT, "DONE_5b_o5"), "w").write("FAIL\n" + traceback.format_exc())
        raise
