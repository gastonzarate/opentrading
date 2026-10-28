"""Velas horarias de venues spot distintos de Binance (APIs públicas, sin key): MEXC, KuCoin, Gate, Bybit.

`hourly(venue, token, start, end)` -> Serie de cierres indexada por el FIN de la vela (open + 1 h, UTC), o None si el venue no
tiene el par/rango. Uso: tokens que cotizaban en otro venue antes de listarse en Binance (K2-02). Solo pares USDT. Los pares
deslistados del venue no existen en estas APIs (sesgo de supervivencia, declarado por quien lo usa).
"""
from __future__ import annotations

import pandas as pd
import requests

from ..cache import cached_frame

H = pd.Timedelta("1h")


def _mexc(tk, a, b):
    out, cur = [], int(a.timestamp() * 1000)
    while cur < int(b.timestamp() * 1000):
        r = requests.get("https://api.mexc.com/api/v3/klines", params={"symbol": f"{tk}USDT", "interval": "60m", "startTime": cur, "endTime": int(b.timestamp() * 1000), "limit": 500}, timeout=30)
        j = r.json() if r.status_code == 200 else None
        if not isinstance(j, list) or not j:
            break
        out += [(int(x[0]), float(x[4])) for x in j]
        nxt = int(j[-1][0]) + 3_600_000
        if nxt <= cur:
            break
        cur = nxt
    return out


def _kucoin(tk, a, b):
    r = requests.get("https://api.kucoin.com/api/v1/market/candles", params={"symbol": f"{tk}-USDT", "type": "1hour", "startAt": int(a.timestamp()), "endAt": int(b.timestamp())}, timeout=30)
    j = r.json()
    return [(int(x[0]) * 1000, float(x[2])) for x in j.get("data", [])] if j.get("code") == "200000" else []


def _gate(tk, a, b):
    r = requests.get("https://api.gateio.ws/api/v4/spot/candlesticks", params={"currency_pair": f"{tk}_USDT", "interval": "1h", "from": int(a.timestamp()), "to": int(b.timestamp())}, timeout=30)
    return [(int(x[0]) * 1000, float(x[2])) for x in r.json()] if r.status_code == 200 else []


def _bybit(tk, a, b):
    r = requests.get("https://api.bybit.com/v5/market/kline", params={"category": "spot", "symbol": f"{tk}USDT", "interval": "60", "start": int(a.timestamp() * 1000), "end": int(b.timestamp() * 1000), "limit": 1000}, timeout=30)
    j = r.json()
    return [(int(x[0]), float(x[4])) for x in j["result"]["list"]] if j.get("retCode") == 0 else []


VENUES = {"mexc": _mexc, "kucoin": _kucoin, "gate": _gate, "bybit": _bybit}


def hourly(venue: str, token: str, start: pd.Timestamp, end: pd.Timestamp) -> pd.Series | None:
    key = f"{venue}/{token}/{start:%Y%m%d%H}-{end:%Y%m%d%H}"

    def fetch():
        rows = VENUES[venue](token, start, end)
        df = pd.DataFrame(rows, columns=["t", "close"]).drop_duplicates("t").sort_values("t")
        if df.empty:
            return pd.DataFrame({"end": pd.Series(dtype="datetime64[ns, UTC]"), "close": pd.Series(dtype=float)})
        df["end"] = pd.to_datetime(df["t"], unit="ms", utc=True).dt.as_unit("ns") + H
        return df[["end", "close"]].reset_index(drop=True)

    df = cached_frame("altvenues", key, fetch, ttl=None, meta={"venue": venue, "token": token})
    return df.set_index("end")["close"] if len(df) else None
