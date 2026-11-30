"""Familia 14 (prima de Coinbase): velas 1 h de Coinbase (<C>-USD, USDT-USD) y de Binance spot (<C>USDT).

Solo descarga datos; no calcula señales. El pre-registro PREREG_7L_coinbase.md se escribió antes (commit bc3018b).

    ~/.cache/opentrading_round4/venv/bin/python research/round4_hf/r7l_fetch.py

Salida: ~/.cache/opentrading_round4/r7l/<cb|bn>_<SYM>_1h.parquet y out/DONE_7L_fetch.
"""
import os
import time

import pandas as pd
import requests

OUT = os.path.expanduser("~/.cache/opentrading_round4/r7l")
DONE = os.path.join(os.path.dirname(__file__), "out", "DONE_7L_fetch")
START = pd.Timestamp("2021-03-01", tz="UTC")
END = pd.Timestamp.now(tz="UTC").floor("h")
CB = ("BTC", "ETH", "SOL", "DOGE", "XRP", "USDT")
BN = ("BTC", "ETH", "SOL", "BNB", "XRP", "DOGE")
S = requests.Session()


def get(url, params):
    for i in range(6):
        try:
            r = S.get(url, params=params, timeout=30)
            if r.status_code == 429:
                time.sleep(2 ** i)
                continue
            r.raise_for_status()
            return r.json()
        except requests.RequestException:
            time.sleep(2 ** i)
    raise RuntimeError(f"falló {url} {params}")


def coinbase(c):
    rows, t = [], START
    while t < END:
        e = min(t + pd.Timedelta(hours=299), END)
        js = get(f"https://api.exchange.coinbase.com/products/{c}-USD/candles",
                 {"granularity": 3600, "start": t.isoformat(), "end": e.isoformat()})
        rows += js
        t = e + pd.Timedelta(hours=1)
        time.sleep(0.12)
    df = pd.DataFrame(rows, columns=["t", "low", "high", "open", "close", "volume"]).drop_duplicates("t")
    df["ts"] = pd.to_datetime(df["t"], unit="s", utc=True)
    return df.sort_values("ts")[["ts", "open", "high", "low", "close", "volume"]]


def binance(c):
    rows, t = [], int(START.timestamp() * 1000)
    end = int(END.timestamp() * 1000)
    while t < end:
        js = get("https://api.binance.com/api/v3/klines",
                 {"symbol": f"{c}USDT", "interval": "1h", "startTime": t, "limit": 1000})
        if not js:
            break
        rows += js
        t = js[-1][0] + 3600_000
        time.sleep(0.1)
    df = pd.DataFrame([r[:6] for r in rows], columns=["t", "open", "high", "low", "close", "volume"]).drop_duplicates("t")
    df["ts"] = pd.to_datetime(df["t"], unit="ms", utc=True)
    for k in ("open", "high", "low", "close", "volume"):
        df[k] = df[k].astype(float)
    return df.sort_values("ts")[["ts", "open", "high", "low", "close", "volume"]]


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for c in BN:
        if os.path.exists(os.path.join(OUT, f"bn_{c}_1h.parquet")):
            continue
        df = binance(c)
        df.to_parquet(os.path.join(OUT, f"bn_{c}_1h.parquet"))
        print("bn", c, len(df), df["ts"].min(), df["ts"].max(), flush=True)
    for c in CB:
        if os.path.exists(os.path.join(OUT, f"cb_{c}_1h.parquet")):
            continue
        df = coinbase(c)
        df.to_parquet(os.path.join(OUT, f"cb_{c}_1h.parquet"))
        print("cb", c, len(df), df["ts"].min(), df["ts"].max(), (df["volume"] > 0).mean().round(3), flush=True)
    open(DONE, "w").write(pd.Timestamp.now(tz="UTC").isoformat())
