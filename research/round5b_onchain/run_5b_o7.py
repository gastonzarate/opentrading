"""Ronda 5B (T-41): O7 depósitos ≥1.000 ETH a wallets de exchange, resolución horaria (PREREG_5B.md §O7).

Dato: bigquery-public-data.crypto_ethereum.transactions (transferencias de ETH de primer nivel, receipt_status=1,
valor ≥800 ETH, desde 2022-01-01; 335 GB, dentro del TB gratis del mes). Las transferencias internas (traces,
2 TB) quedan fuera: desvío de costo declarado. Exchanges = nameTag de dawsbot/eth-labels que empieza con un CEX
grande (CEX_RE); el origen debe ser no-exchange.

    cd research/round4_hf && ~/.cache/opentrading_round4/venv/bin/python ../round5b_onchain/run_5b_o7.py

Salida: out/results_5b_o7.json, daily_5b_O7.csv y DONE_5b_o7.
"""
import csv
import json
import os
import re
import sys
import traceback

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import run_5b_cm as C  # noqa: E402

L, R4B, R9 = C.L, C.R4B, C.R9
N_TOTAL = 538          # 537 tras O1-O4 + O7
CEX_RE = re.compile(r"^(binance|coinbase|kraken|okx|okex|bitfinex|huobi|htx|bybit|kucoin|gemini|bitstamp|gate\.?io|"
                    r"crypto\.com|bitget|deribit|upbit|bithumb|mexc|poloniex|bittrex)\b", re.I)


def cex_set():
    with open(os.path.join(C.DATA, "eth_labels_accounts.csv")) as f:
        return {r["address"].lower() for r in csv.DictReader(f) if CEX_RE.match(r["nameTag"].strip())}


_EV = {}


def events():
    if "d" not in _EV:
        tx = pd.read_csv(os.path.join(C.DATA, "eth_tx_ge800_2022.csv.gz"))
        cex = cex_set()
        to_c = tx["to_address"].str.lower().isin(cex)
        from_c = tx["from_address"].str.lower().isin(cex)
        d = tx[to_c & ~from_c].copy()
        d["ts"] = pd.to_datetime(d["block_timestamp"], utc=True).dt.tz_convert(None)
        _EV["d"] = d[["ts", "eth"]]
        _EV["n_all"] = int(len(tx))
    return _EV["d"]


def o7(raw, thr=1000.0, hold=16):
    k15 = raw["k15"]["ETHUSDT"]
    ev = events()
    hours = ev.loc[ev["eth"] >= thr, "ts"].dt.floor("h").drop_duplicates()
    dec = hours + pd.Timedelta("1h")          # señal al cierre de la vela que abre h+1h → entrada h+1h15m
    sig = pd.Series(0, index=k15.index)
    common = pd.DatetimeIndex(dec).intersection(k15.index)
    sig.loc[common] = -1
    t = L.trades_from_signals(k15, sig.to_numpy(), hold, raw["funding"]["ETHUSDT"])
    t["pair"] = "ETHUSDT"
    return t[t["t_in"] >= pd.Timestamp("2022-01-01")]


ROB = (("thr=800", {"thr": 800.0}), ("thr=1200", {"thr": 1200.0}), ("hold=13", {"hold": 13}), ("hold=19", {"hold": 19}))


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
    ev = events()
    res = {"n_vigente": N_TOTAL, "data_end": str(end.date()),
           "note": "IS 2022-01 → 2026-05 (recorte por costo de BigQuery); solo transferencias de primer nivel",
           "events": {"tx_ge800_all": _EV["n_all"], "deposits_ge800": int(len(ev)),
                      "deposits_ge1000": int((ev["eth"] >= 1000).sum()),
                      "hours_ge1000": int(ev.loc[ev["eth"] >= 1000, "ts"].dt.floor("h").nunique())},
           "hyp": {}}
    res["hyp"]["O7"] = C.evaluate("O7", o7, 1, ROB, raw, others, bull, end, N_TOTAL)
    json.dump(res, open(os.path.join(C.OUT, "results_5b_o7.json"), "w"), indent=1, default=str)
    print("O7", res["events"], res["hyp"]["O7"]["verdict"], res["hyp"]["O7"]["checks"], flush=True)


if __name__ == "__main__":
    try:
        main()
        open(os.path.join(C.OUT, "DONE_5b_o7"), "w").write("ok " + pd.Timestamp.now("UTC").isoformat())
    except Exception:  # noqa: BLE001
        os.makedirs(C.OUT, exist_ok=True)
        open(os.path.join(C.OUT, "DONE_5b_o7"), "w").write("FAIL\n" + traceback.format_exc())
        raise
