"""Ronda 9b-alt (T-37) A2: velas 1h Upbit KRW-BTC/KRW-ETH desde 2020-01-01 + USD/KRW diario FRED DEXKOUS.

    ~/.cache/opentrading_round4/venv/bin/python research/round9b_alt/fetch_upbit_fx.py

Guarda ~/.cache/opentrading_round9b_alt/data/up_{BTC,ETH}_1h.pkl (índice = apertura UTC), dexkous.csv y UP_DONE.
"""
import io
import os
import time

import pandas as pd
import requests

D = os.path.expanduser("~/.cache/opentrading_round9b_alt/data")


def fetch(mkt):
    to = pd.Timestamp.now(tz="UTC").floor("h")
    stop = pd.Timestamp("2020-01-01", tz="UTC")
    rows = []
    while to > stop:
        for _ in range(5):
            r = requests.get("https://api.upbit.com/v1/candles/minutes/60",
                             params={"market": mkt, "count": 200, "to": to.strftime("%Y-%m-%dT%H:%M:%S")}, timeout=20)
            if r.status_code == 200:
                break
            time.sleep(1.5)
        js = r.json()
        if not js:
            break
        rows += js
        to = pd.Timestamp(js[-1]["candle_date_time_utc"], tz="UTC")
        time.sleep(0.12)
    df = pd.DataFrame(rows).drop_duplicates("candle_date_time_utc")
    df.index = pd.to_datetime(df["candle_date_time_utc"])
    return df.rename(columns={"trade_price": "close"})[["close"]].sort_index()


if __name__ == "__main__":
    os.makedirs(D, exist_ok=True)
    for m in ("KRW-BTC", "KRW-ETH"):
        fetch(m).to_pickle(os.path.join(D, f"up_{m.split('-')[1]}_1h.pkl"))
    fx = requests.get("https://fred.stlouisfed.org/graph/fredgraph.csv?id=DEXKOUS", timeout=30).text
    pd.read_csv(io.StringIO(fx)).to_csv(os.path.join(D, "dexkous.csv"), index=False)
    open(os.path.join(D, "UP_DONE"), "w").write("ok")
