"""Ronda 6B (familia 3: base y funding entre exchanges) — descarga de datos públicos gratuitos. @quant.

- Bybit USDT perpetual: funding (8 h) y klines 1 h desde 2021-01 (api.bybit.com v5, sin clave).
- Hyperliquid: funding horario desde 2023-05 (api.hyperliquid.xyz/info fundingHistory, sin clave).
- OKX: la API pública solo da ~3 meses de funding; sin histórico gratis por API → no se usa.
Salida: ~/.cache/opentrading_round4/r6b/{bybit_fund,bybit_k1h,hl_fund}_<SYM>.pkl y FETCH_EXIT.
Reanudable: salta archivos ya escritos.
"""
import os
import time

import pandas as pd
import requests

CACHE = os.path.expanduser("~/.cache/opentrading_round4/r6b")
SYMS = ("BTC", "ETH", "SOL", "BNB", "XRP", "DOGE")
START_MS = int(pd.Timestamp("2021-01-01", tz="UTC").timestamp() * 1000)
NOW_MS = int(time.time() * 1000)
S = requests.Session()


def _req(method, url, **kw):
    for attempt in range(8):
        try:
            r = S.request(method, url, timeout=30, **kw)
            if r.status_code == 200:
                return r.json()
            if r.status_code == 429:
                time.sleep(2 + attempt)
                continue
        except Exception:
            pass
        time.sleep(min(2 ** attempt, 30))
    raise RuntimeError(f"fallo {url} {kw}")


def bybit_funding(sym):
    rows, end = [], NOW_MS
    while end > START_MS:
        js = _req("GET", "https://api.bybit.com/v5/market/funding/history",
                  params={"category": "linear", "symbol": f"{sym}USDT", "endTime": end, "limit": 200})
        lst = js["result"]["list"]
        if not lst:
            break
        rows += lst
        oldest = min(int(x["fundingRateTimestamp"]) for x in lst)
        if oldest >= end:
            break
        end = oldest - 1
        time.sleep(0.05)
    df = pd.DataFrame(rows)
    df["ts"] = pd.to_datetime(df["fundingRateTimestamp"].astype("int64"), unit="ms")
    df["rate"] = df["fundingRate"].astype(float)
    return df[["ts", "rate"]].drop_duplicates("ts").sort_values("ts").set_index("ts")


def bybit_klines(sym):
    rows, end = [], NOW_MS
    while end > START_MS:
        js = _req("GET", "https://api.bybit.com/v5/market/kline",
                  params={"category": "linear", "symbol": f"{sym}USDT", "interval": "60", "end": end, "limit": 1000})
        lst = js["result"]["list"]
        if not lst:
            break
        rows += lst
        oldest = min(int(x[0]) for x in lst)
        if oldest >= end:
            break
        end = oldest - 1
        time.sleep(0.05)
    df = pd.DataFrame(rows, columns=["t", "o", "h", "l", "c", "v", "qv"])
    df["ts"] = pd.to_datetime(df["t"].astype("int64"), unit="ms")
    for c in ("o", "h", "l", "c", "v", "qv"):
        df[c] = df[c].astype(float)
    return df.drop(columns="t").drop_duplicates("ts").sort_values("ts").set_index("ts")


def hl_funding(sym):
    rows, start = [], int(pd.Timestamp("2023-01-01", tz="UTC").timestamp() * 1000)
    while start < NOW_MS:
        lst = _req("POST", "https://api.hyperliquid.xyz/info",
                   json={"type": "fundingHistory", "coin": sym, "startTime": start})
        if not lst:
            break
        rows += lst
        newest = max(int(x["time"]) for x in lst)
        if newest <= start:
            break
        start = newest + 1
        time.sleep(0.2)
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    df["ts"] = pd.to_datetime(df["time"].astype("int64"), unit="ms").dt.floor("h")
    df["rate"] = df["fundingRate"].astype(float)
    df["premium"] = df["premium"].astype(float)
    return df[["ts", "rate", "premium"]].drop_duplicates("ts").sort_values("ts").set_index("ts")


def main():
    os.makedirs(CACHE, exist_ok=True)
    jobs = [("bybit_fund", bybit_funding), ("bybit_k1h", bybit_klines), ("hl_fund", hl_funding)]
    for name, fn in jobs:
        for sym in SYMS:
            path = os.path.join(CACHE, f"{name}_{sym}.pkl")
            if os.path.exists(path):
                continue
            df = fn(sym)
            df.to_pickle(path)
            rng = (df.index.min(), df.index.max()) if len(df) else (None, None)
            print(name, sym, df.shape, *rng, flush=True)


if __name__ == "__main__":
    main()
