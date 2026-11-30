"""Familia 20 (tamaño medio de trade): velas 1 h USDT-M con número de trades (campo 8 de /fapi/v1/klines).

Solo descarga datos; no calcula señales. El pre-registro PREREG_7P_tradesize.md se escribe antes de correr r7p_run.py.

    ~/.cache/opentrading_round4/venv/bin/python research/round4_hf/r7p_fetch.py

Salida: ~/.cache/opentrading_round4/r7p/<SYM>_1h.parquet y out/DONE_7P_fetch.
"""
import os
import time

import pandas as pd
import requests

OUT = os.path.expanduser("~/.cache/opentrading_round4/r7p")
DONE = os.path.join(os.path.dirname(__file__), "out", "DONE_7P_fetch")
PAIRS = ("BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT", "DOGEUSDT")
START = int(pd.Timestamp("2020-12-01", tz="UTC").timestamp() * 1000)
S = requests.Session()


def get(params):
    for i in range(6):
        try:
            r = S.get("https://fapi.binance.com/fapi/v1/klines", params=params, timeout=30)
            if r.status_code == 200:
                return r.json()
        except requests.RequestException:
            pass
        time.sleep(2 ** i)
    raise RuntimeError(f"falló {params}")


def fetch(sym):
    rows, s = [], START
    while True:
        b = get({"symbol": sym, "interval": "1h", "startTime": s, "limit": 1500})
        if not b:
            break
        rows += b
        s = b[-1][0] + 3600 * 1000
        if len(b) < 1500:
            break
        time.sleep(0.15)
    df = pd.DataFrame(rows).iloc[:, [0, 1, 2, 3, 4, 5, 7, 8, 9]]
    df.columns = ["t", "open", "high", "low", "close", "volume", "quote_vol", "n_trades", "taker_buy"]
    df["t"] = pd.to_datetime(df["t"], unit="ms")
    df = df.set_index("t").astype(float)
    df = df[~df.index.duplicated()]
    now = pd.Timestamp.now("UTC").tz_localize(None).floor("h")
    return df[df.index < now]


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for p in PAIRS:
        fetch(p).to_parquet(os.path.join(OUT, f"{p}_1h.parquet"))
        print(p, "ok", flush=True)
    open(DONE, "w").write("ok " + pd.Timestamp.now("UTC").isoformat())
