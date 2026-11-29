"""Ronda 9b-alt (T-37): velas 1h de Coinbase Exchange (API pública) para BTC-USD y ETH-USD desde 2020-01-01.

    ~/.cache/opentrading_round4/venv/bin/python research/round9b_alt/fetch_coinbase.py

Guarda ~/.cache/opentrading_round9b_alt/data/cb_{BTC,ETH}_1h.pkl (índice = apertura de la vela, UTC) y CB_DONE.
"""
import os
import time

import pandas as pd
import requests

D = os.path.expanduser("~/.cache/opentrading_round9b_alt/data")
URL = "https://api.exchange.coinbase.com/products/{}/candles"


def fetch(prod):
    t = pd.Timestamp("2020-01-01", tz="UTC")
    end = pd.Timestamp.now(tz="UTC").floor("h")
    rows = []
    while t < end:
        t2 = min(t + pd.Timedelta(hours=300), end)
        for _ in range(5):
            r = requests.get(URL.format(prod), params={"granularity": 3600, "start": t.isoformat(), "end": t2.isoformat()}, timeout=20)
            if r.status_code == 200:
                break
            time.sleep(1.5)
        rows += r.json()
        t = t2
        time.sleep(0.15)
    df = pd.DataFrame(rows, columns=["ts", "low", "high", "open", "close", "volume"]).drop_duplicates("ts")
    df.index = pd.to_datetime(df.pop("ts"), unit="s")
    return df.sort_index()


if __name__ == "__main__":
    os.makedirs(D, exist_ok=True)
    for p in ("BTC-USD", "ETH-USD"):
        fetch(p).to_pickle(os.path.join(D, f"cb_{p.split('-')[0]}_1h.pkl"))
    open(os.path.join(D, "CB_DONE"), "w").write("ok")
