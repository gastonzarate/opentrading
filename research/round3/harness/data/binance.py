"""Binance: klines (spot / USDT-M / COIN-M), fundingRate y metrics (OI, ratios).

Convención de índice: `ts` = instante en que el dato se conoce (UTC).
- klines: ts = fin de la vela (open_time + intervalo). El close de la vela se conoce en ts.
- funding: ts = fundingTime (momento de liquidación del pago).
- metrics: ts = create_time del snapshot de 5 min.

Fuentes:
- Meses cerrados: https://data.binance.vision (zips inmutables; caché permanente).
- Mes en curso y meses que vision aún no publicó: REST (fapi/dapi/api v3), con TTL.
"""
from __future__ import annotations

import io
import zipfile

import numpy as np
import pandas as pd

from ..cache import cached_frame
from ..http import NotFound, get, get_json

VISION = "https://data.binance.vision/data"
REST = {
    "spot": ("https://api.binance.com/api/v3/klines", 1000),
    "um": ("https://fapi.binance.com/fapi/v1/klines", 1500),
    "cm": ("https://dapi.binance.com/dapi/v1/klines", 1500),
}
VISION_PREFIX = {"spot": "spot", "um": "futures/um", "cm": "futures/cm"}
KLINE_COLS = [
    "open_time", "open", "high", "low", "close", "volume", "close_time",
    "quote_volume", "trades", "taker_buy_base", "taker_buy_quote", "ignore",
]
FLOAT_COLS = ["open", "high", "low", "close", "volume", "quote_volume", "taker_buy_base", "taker_buy_quote"]
TAIL_TTL = 3600.0


def _now() -> pd.Timestamp:
    return pd.Timestamp.now(tz="UTC")


def _to_ts(x: pd.Series) -> pd.Series:
    """Epoch ms o µs (spot desde 2025 usa µs) -> Timestamp UTC."""
    x = pd.to_numeric(x).astype("int64")
    us = x > 10**14
    out = pd.to_datetime(np.where(us, x // 1000, x), unit="ms", utc=True)
    return pd.Series(out, index=x.index)


def _read_zip_csv(content: bytes, names: list[str] | None) -> pd.DataFrame:
    with zipfile.ZipFile(io.BytesIO(content)) as z:
        raw = z.read(z.namelist()[0])
    first = raw.split(b"\n", 1)[0]
    has_header = any(c.isalpha() for c in first.decode(errors="ignore").split(",")[0])
    if names is None:
        return pd.read_csv(io.BytesIO(raw))
    return pd.read_csv(io.BytesIO(raw), header=0 if has_header else None, names=names)


def _norm_klines(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["open_time"] = _to_ts(df["open_time"])
    close_time = _to_ts(df["close_time"])
    df["ts"] = close_time.dt.ceil("s")
    for c in FLOAT_COLS:
        df[c] = df[c].astype(float)
    df["trades"] = df["trades"].astype("int64")
    df = df.drop(columns=["close_time", "ignore"]).set_index("ts").sort_index()
    df.index = df.index.as_unit("ns")
    return df[~df.index.duplicated(keep="last")]


def _rest_klines(market: str, symbol: str, interval: str, start: pd.Timestamp, end: pd.Timestamp) -> pd.DataFrame:
    url, limit = REST[market]
    rows, cur = [], int(start.timestamp() * 1000)
    end_ms = int(end.timestamp() * 1000) - 1
    while cur <= end_ms:
        batch = get_json(url, {"symbol": symbol, "interval": interval, "startTime": cur, "endTime": end_ms, "limit": limit})
        if not batch:
            break
        rows.extend(batch)
        nxt = int(batch[-1][0]) + 1
        if nxt <= cur or len(batch) < limit:
            break
        cur = nxt
    if not rows:
        return pd.DataFrame(columns=KLINE_COLS[:-1]).set_index(pd.DatetimeIndex([], tz="UTC", name="ts"))
    return _norm_klines(pd.DataFrame(rows, columns=KLINE_COLS))


def first_kline_time(symbol: str, market: str = "um", interval: str = "1d") -> pd.Timestamp:
    """Primera vela listada (para no recorrer meses vacíos)."""
    url, _ = REST[market]

    def fetch():
        b = get_json(url, {"symbol": symbol, "interval": interval, "startTime": 0, "limit": 1})
        if not b:
            raise NotFound(f"{market}:{symbol} sin velas")
        return pd.DataFrame({"first": [pd.Timestamp(int(b[0][0]), unit="ms", tz="UTC")]})

    df = cached_frame("binance", f"{market}/first/{symbol}-{interval}", fetch)
    return pd.Timestamp(df["first"].iloc[0])


def _month_bounds(m: pd.Period) -> tuple[pd.Timestamp, pd.Timestamp]:
    s = m.start_time.tz_localize("UTC")
    return s, (m + 1).start_time.tz_localize("UTC")


def _months(start: pd.Timestamp, end: pd.Timestamp) -> list[pd.Period]:
    return list(pd.period_range(start.tz_convert(None).to_period("M"), end.tz_convert(None).to_period("M"), freq="M"))


def klines(
    symbol: str,
    interval: str = "1d",
    market: str = "um",
    start: str | pd.Timestamp | None = None,
    end: str | pd.Timestamp | None = None,
) -> pd.DataFrame:
    """Velas OHLCV completas (solo velas cerradas), índice `ts` = fin de vela UTC.

    market: 'spot' | 'um' (USDT-M perps) | 'cm' (COIN-M, p. ej. BTCUSD_PERP).
    """
    now = _now()
    start = pd.Timestamp(start, tz="UTC") if start is not None else first_kline_time(symbol, market, interval)
    end = pd.Timestamp(end, tz="UTC") if end is not None else now
    start = max(start, first_kline_time(symbol, market, interval))
    cur_month = now.tz_convert(None).to_period("M")
    parts = []
    for m in _months(start, min(end, now)):
        ms, me = _month_bounds(m)
        key = f"{market}/klines/{symbol}/{interval}/{m}"
        if m >= cur_month:
            parts.append(cached_frame("binance", key + "-rest", lambda: _rest_klines(market, symbol, interval, ms, now),
                                      ttl=TAIL_TTL, meta={"url": REST[market][0], "symbol": symbol}))
            continue
        name = f"{symbol}-{interval}-{m}"
        url = f"{VISION}/{VISION_PREFIX[market]}/monthly/klines/{symbol}/{interval}/{name}.zip"
        try:
            parts.append(cached_frame("binance", key, lambda: _norm_klines(_read_zip_csv(get(url).content, KLINE_COLS)),
                                      meta={"url": url}))
        except NotFound:
            # vision todavía no publicó el mes (primeros días) o no existe: REST (dato final, mes cerrado).
            df = cached_frame("binance", key + "-rest", lambda: _rest_klines(market, symbol, interval, ms, me),
                              ttl=6 * 3600, meta={"url": REST[market][0], "symbol": symbol})
            parts.append(df)
    if not parts:
        raise NotFound(f"sin velas {market}:{symbol} {interval} en [{start}, {end}]")
    df = pd.concat([p for p in parts if len(p)]).sort_index()
    df = df[~df.index.duplicated(keep="last")]
    df = df[df.index <= now]  # solo velas cerradas
    return df[(df["open_time"] >= start) & (df.index <= end)]


# ---------------------------------------------------------------- funding
FUNDING_REST = {"um": "https://fapi.binance.com/fapi/v1/fundingRate", "cm": "https://dapi.binance.com/dapi/v1/fundingRate"}


def _rest_funding(market: str, symbol: str, start: pd.Timestamp, end: pd.Timestamp) -> pd.DataFrame:
    rows, cur, end_ms = [], int(start.timestamp() * 1000), int(end.timestamp() * 1000) - 1
    while cur <= end_ms:
        b = get_json(FUNDING_REST[market], {"symbol": symbol, "startTime": cur, "endTime": end_ms, "limit": 1000})
        if not b:
            break
        rows.extend(b)
        nxt = int(b[-1]["fundingTime"]) + 1
        if len(b) < 1000 or nxt <= cur:
            break
        cur = nxt
    df = pd.DataFrame(rows, columns=["fundingTime", "fundingRate"])
    out = pd.DataFrame({"funding_rate": pd.to_numeric(df["fundingRate"]).astype(float).values},
                       index=pd.DatetimeIndex(_to_ts(df["fundingTime"]).dt.floor("s"), name="ts"))
    out.index = out.index.as_unit("ns")
    return out


def _vision_funding(market: str, symbol: str, m: pd.Period) -> pd.DataFrame:
    url = f"{VISION}/{VISION_PREFIX[market]}/monthly/fundingRate/{symbol}/{symbol}-fundingRate-{m}.zip"
    df = _read_zip_csv(get(url).content, None)
    out = pd.DataFrame({"funding_rate": df["last_funding_rate"].astype(float).values},
                       index=pd.DatetimeIndex(_to_ts(df["calc_time"]).dt.floor("s"), name="ts"))
    out.index = out.index.as_unit("ns")
    return out


def funding_rate(symbol: str, market: str = "um", start=None, end=None) -> pd.Series:
    """Funding liquidado por evento (fracción, p. ej. 0.0001 = 0.01%). Índice = fundingTime UTC.

    Un long paga `rate` × notional en cada ts (si rate>0); un short lo cobra.
    """
    now = _now()
    first = first_kline_time(symbol, market, "1d")
    start = max(pd.Timestamp(start, tz="UTC") if start is not None else first, first)
    end = pd.Timestamp(end, tz="UTC") if end is not None else now
    cur_month = now.tz_convert(None).to_period("M")
    parts = []
    for m in _months(start, min(end, now)):
        ms, me = _month_bounds(m)
        key = f"{market}/funding/{symbol}/{m}"
        if m >= cur_month:
            parts.append(cached_frame("binance", key + "-rest", lambda: _rest_funding(market, symbol, ms, now), ttl=TAIL_TTL,
                                      meta={"url": FUNDING_REST[market]}))
            continue
        try:
            parts.append(cached_frame("binance", key, lambda: _vision_funding(market, symbol, m),
                                      meta={"url": f"{VISION}/{VISION_PREFIX[market]}/monthly/fundingRate/{symbol}/"}))
        except NotFound:
            parts.append(cached_frame("binance", key + "-rest", lambda: _rest_funding(market, symbol, ms, me), ttl=6 * 3600,
                                      meta={"url": FUNDING_REST[market]}))
    s = pd.concat([p for p in parts if len(p)]).sort_index()["funding_rate"]
    s = s[~s.index.duplicated(keep="last")]
    return s[(s.index >= start) & (s.index <= end)]


# ---------------------------------------------------------------- metrics (OI / ratios, 5 min, desde ~2021-12)
def um_metrics(symbol: str, start, end=None) -> pd.DataFrame:
    """Snapshots de 5 min de data.binance.vision/futures/um/daily/metrics: OI (sum_open_interest,
    sum_open_interest_value), top-trader y global long/short ratio, taker ratio.

    Es un archivo por día (~1 request/día): pedir solo el rango necesario.
    """
    start = pd.Timestamp(start, tz="UTC").normalize()
    end = (pd.Timestamp(end, tz="UTC") if end is not None else _now()).normalize()
    parts = []
    for d in pd.date_range(start, end - pd.Timedelta(days=1), freq="D"):
        day = d.strftime("%Y-%m-%d")
        url = f"{VISION}/futures/um/daily/metrics/{symbol}/{symbol}-metrics-{day}.zip"

        def fetch(url=url):
            df = _read_zip_csv(get(url).content, None)
            df["ts"] = pd.to_datetime(df["create_time"], utc=True)
            return df.drop(columns=["create_time", "symbol"]).set_index("ts").astype(float)

        try:
            parts.append(cached_frame("binance", f"um/metrics/{symbol}/{day}", fetch, meta={"url": url}))
        except NotFound:
            continue
    if not parts:
        raise NotFound(f"sin metrics para {symbol} en [{start}, {end})")
    df = pd.concat(parts).sort_index()
    df.index = df.index.as_unit("ns")
    return df[~df.index.duplicated(keep="last")]


def vision_monthly(path: str, names: list[str] | None = None, ttl: float | None = None) -> pd.DataFrame:
    """Acceso genérico a cualquier zip de data.binance.vision, p. ej.
    'futures/um/monthly/premiumIndexKlines/BTCUSDT/1h/BTCUSDT-1h-2024-01.zip'. Devuelve el CSV crudo.
    Para archivos tipo kline (a veces sin header) pasar names=binance.KLINE_COLS."""
    url = f"{VISION}/{path.lstrip('/')}"
    return cached_frame("binance", "raw/" + path.removesuffix(".zip"), lambda: _read_zip_csv(get(url).content, names),
                        ttl=ttl, meta={"url": url})
