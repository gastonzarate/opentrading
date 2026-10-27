"""Bybit V5 (API pública, sin key): kline, funding history y open interest.

Docs: https://bybit-exchange.github.io/docs/v5/market/kline
      https://bybit-exchange.github.io/docs/v5/market/history-fund-rate
      https://bybit-exchange.github.io/docs/v5/market/open-interest
Convención de índice: `ts` = instante en que el dato se conoce (fin de vela,
timestamp de funding, timestamp del snapshot de OI). Caché por mes; los meses
cerrados son permanentes y el mes en curso tiene TTL de 1 h.
"""
from __future__ import annotations

import time

import pandas as pd

from ..cache import cached_frame
from ..http import HttpError, get_json

BASE = "https://api.bybit.com/v5/market"
TAIL_TTL = 3600.0
INTERVALS = {"1": "1min", "3": "3min", "5": "5min", "15": "15min", "30": "30min", "60": "1h", "120": "2h",
             "240": "4h", "360": "6h", "720": "12h", "D": "1D", "W": "7D"}


def _now():
    return pd.Timestamp.now(tz="UTC")


def _call(path: str, params: dict) -> dict:
    delay = 2.0
    for _ in range(8):
        j = get_json(f"{BASE}/{path}", params)
        if j.get("retCode") == 10006:  # rate limit: esperar y reintentar
            time.sleep(delay)
            delay = min(delay * 2, 60)
            continue
        if j.get("retCode") != 0:
            raise HttpError(f"Bybit {path} retCode={j.get('retCode')} {j.get('retMsg')} params={params}")
        return j["result"]
    raise HttpError(f"Bybit {path}: rate limit persistente (retCode 10006) params={params}")


def _paged_backwards(path, params, start_ms, end_ms, limit, time_of, start_key="start", end_key="end"):
    """Bybit devuelve lo más nuevo primero: pagina hacia atrás moviendo `end`."""
    rows, end = [], end_ms
    while end >= start_ms:
        res = _call(path, {**params, start_key: start_ms, end_key: end, "limit": limit})
        lst = res.get("list") or []
        if not lst:
            break
        rows.extend(lst)
        oldest = min(time_of(x) for x in lst)
        if len(lst) < limit or oldest <= start_ms:
            break
        end = oldest - 1
    return rows


def _monthly(source_key: str, start, end, fetch_month) -> pd.DataFrame:
    now = _now()
    start = pd.Timestamp(start, tz="UTC")
    end = pd.Timestamp(end, tz="UTC") if end is not None else now
    cur = now.tz_convert(None).to_period("M")
    parts = []
    for m in pd.period_range(start.tz_convert(None).to_period("M"), min(end, now).tz_convert(None).to_period("M"), freq="M"):
        ms = m.start_time.tz_localize("UTC")
        me = min((m + 1).start_time.tz_localize("UTC"), now)
        parts.append(cached_frame("bybit", f"{source_key}/{m}", lambda: fetch_month(ms, me),
                                  ttl=TAIL_TTL if m >= cur else None, meta={"url": BASE}))
    parts = [p for p in parts if len(p)]
    if not parts:
        return pd.DataFrame()
    df = pd.concat(parts).sort_index()
    df = df[~df.index.duplicated(keep="last")]
    return df[(df.index >= start) & (df.index <= end)]


def kline(symbol: str, interval: str = "D", category: str = "linear", start="2018-11-01", end=None) -> pd.DataFrame:
    """category: linear (USDT perps), inverse (coin-M, p. ej. BTCUSD), spot. interval: 1..720, D, W."""
    if interval not in INTERVALS:
        raise ValueError(f"interval {interval} no soportado: {list(INTERVALS)}")
    step = pd.Timedelta(INTERVALS[interval])

    def fetch_month(ms, me):
        rows = _paged_backwards("kline", {"category": category, "symbol": symbol, "interval": interval},
                                int(ms.timestamp() * 1000), int(me.timestamp() * 1000) - 1, 1000, lambda x: int(x[0]))
        df = pd.DataFrame(rows, columns=["start", "open", "high", "low", "close", "volume", "turnover"])
        if df.empty:
            return df.set_index(pd.DatetimeIndex([], tz="UTC", name="ts"))
        df["open_time"] = pd.to_datetime(pd.to_numeric(df["start"]), unit="ms", utc=True)
        df["ts"] = (df["open_time"] + step).dt.as_unit("ns")
        df = df.drop(columns=["start"]).set_index("ts").sort_index()
        for c in ["open", "high", "low", "close", "volume", "turnover"]:
            df[c] = df[c].astype(float)
        return df[df.index <= _now()]  # solo velas cerradas

    return _monthly(f"{category}/kline/{symbol}/{interval}", start, end, fetch_month)


def funding(symbol: str, category: str = "linear", start="2018-11-01", end=None) -> pd.Series:
    def fetch_month(ms, me):
        rows = _paged_backwards("funding/history", {"category": category, "symbol": symbol},
                                int(ms.timestamp() * 1000), int(me.timestamp() * 1000) - 1, 200,
                                lambda x: int(x["fundingRateTimestamp"]), "startTime", "endTime")
        idx = pd.DatetimeIndex(pd.to_datetime([int(r["fundingRateTimestamp"]) for r in rows], unit="ms", utc=True),
                               name="ts").as_unit("ns")
        return pd.DataFrame({"funding_rate": [float(r["fundingRate"]) for r in rows]}, index=idx).sort_index()

    df = _monthly(f"{category}/funding/{symbol}", start, end, fetch_month)
    return df["funding_rate"] if len(df) else pd.Series(dtype=float, name="funding_rate")


def open_interest(symbol: str, category: str = "linear", interval_time: str = "1d", start="2018-11-01", end=None) -> pd.Series:
    """OI en contratos (inverse: USD; linear: moneda base). interval_time: 5min,15min,30min,1h,4h,1d."""
    def fetch_month(ms, me):
        rows = _paged_backwards("open-interest", {"category": category, "symbol": symbol, "intervalTime": interval_time},
                                int(ms.timestamp() * 1000), int(me.timestamp() * 1000) - 1, 200,
                                lambda x: int(x["timestamp"]), "startTime", "endTime")
        idx = pd.DatetimeIndex(pd.to_datetime([int(r["timestamp"]) for r in rows], unit="ms", utc=True), name="ts").as_unit("ns")
        return pd.DataFrame({"open_interest": [float(r["openInterest"]) for r in rows]}, index=idx).sort_index()

    df = _monthly(f"{category}/oi/{symbol}/{interval_time}", start, end, fetch_month)
    return df["open_interest"] if len(df) else pd.Series(dtype=float, name="open_interest")
