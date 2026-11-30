"""Ronda 5B (T-41): O6 flujo de USDT+USDC hacia wallets de exchange (BigQuery), PREREG_5B.md §O6.

Dato: bigquery-public-data.crypto_ethereum.token_transfers (USDT y USDC ERC-20, desde 2022-01-01, 562 GB),
agregado por hora en BigQuery: entrada = a wallet de exchange desde wallet no-exchange; salida = al revés
(misma lista de exchanges que O7). **Desvío declarado:** sin saldo inicial no hay nivel S, así que g_t = ΔS/S_{t−1}
se reemplaza por ΔS_t (flujo neto del día); con S de variación lenta el z de 90 d es casi el mismo.

    cd research/round4_hf && ~/.cache/opentrading_round4/venv/bin/python ../round5b_onchain/run_5b_o6.py

Salida: out/results_5b_o6.json, daily_5b_O6.csv y DONE_5b_o6.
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
N_TOTAL = 539          # 538 tras O7 + O6
DEC = pd.Timedelta("1D") + pd.Timedelta("45min")   # día t → señal al cierre de la vela 00:45 de t+1 → entrada 01:00


def netflow():
    f = pd.read_csv(os.path.join(C.DATA, "stable_cex_flows_hourly_2022.csv.gz"))
    f["h"] = pd.to_datetime(f["h"], utc=True).dt.tz_convert(None)
    d = f.groupby(f["h"].dt.floor("D"))[["inflow", "outflow"]].sum()
    d = d.reindex(pd.date_range(d.index.min(), d.index.max(), freq="D"), fill_value=0.0)
    return d["inflow"] - d["outflow"]


def o6(raw, thr=2.0, win=90, hold=95):
    z = C.zscore(netflow(), win)
    side = pd.Series(np.where(z >= thr, 1, np.where(z <= -thr, -1, 0)), index=z.index)
    dec = side[side != 0]
    dec.index = dec.index + DEC
    out = []
    for p in ("BTCUSDT", "ETHUSDT"):
        k15 = raw["k15"][p]
        sig = pd.Series(0, index=k15.index)
        common = dec.index.intersection(k15.index)
        sig.loc[common] = dec.loc[common].to_numpy()
        t = L.trades_from_signals(k15, sig.to_numpy(), hold, raw["funding"][p])
        t["pair"] = p
        out.append(t)
    return pd.concat(out)


ROB = (("thr=1.6", {"thr": 1.6}), ("thr=2.4", {"thr": 2.4}), ("win=72", {"win": 72}), ("win=108", {"win": 108}))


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
    nf = netflow()
    res = {"n_vigente": N_TOTAL, "data_end": str(end.date()),
           "note": "IS 2022-03 → 2026-05 (z de 90 d desde 2022-01); ΔS en lugar de ΔS/S (sin saldo inicial)",
           "netflow_musd": {"mean": round(float(nf.mean() / 1e6), 1), "std": round(float(nf.std() / 1e6), 1),
                            "days": int(len(nf))},
           "hyp": {}}
    res["hyp"]["O6"] = C.evaluate("O6", o6, 2, ROB, raw, others, bull, end, N_TOTAL)
    json.dump(res, open(os.path.join(C.OUT, "results_5b_o6.json"), "w"), indent=1, default=str)
    print("O6", res["netflow_musd"], res["hyp"]["O6"]["verdict"], res["hyp"]["O6"]["checks"], flush=True)


if __name__ == "__main__":
    try:
        main()
        open(os.path.join(C.OUT, "DONE_5b_o6"), "w").write("ok " + pd.Timestamp.now("UTC").isoformat())
    except Exception:  # noqa: BLE001
        os.makedirs(C.OUT, exist_ok=True)
        open(os.path.join(C.OUT, "DONE_5b_o6"), "w").write("FAIL\n" + traceback.format_exc())
        raise
