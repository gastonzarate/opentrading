"""Hyperliquid info API (POST https://api.hyperliquid.xyz/info), sin key.

Disponible con historia: fundingHistory (horario, desde 2023-05), candleSnapshot (últimas 5000 velas/intervalo).
NO hay historial de OI ni de posiciones por wallet en la API (solo snapshot actual: metaAndAssetCtxs,
clearinghouseState).
Convención: `ts` = instante de liquidación del funding (cuando se conoce) / fin de vela.
"""
from __future__ import annotations

import time

import pandas as pd

from ..cache import cached_frame
from ..http import HttpError, session

URL = "https://api.hyperliquid.xyz/info"
TAIL_TTL = 3600.0


def _now():
    return pd.Timestamp.now(tz="UTC")


def post(payload: dict, retries: int = 6):
    delay = 1.0
    for _ in range(retries):
        r = session().post(URL, json=payload, timeout=60)
        if r.status_code == 429 or r.status_code >= 500:
            time.sleep(delay)
            delay = min(delay * 2, 30)
            continue
        if r.status_code >= 400:
            raise HttpError(f"HL HTTP {r.status_code}: {r.text[:200]}")
        time.sleep(0.15)
        return r.json()
    raise HttpError("HL: reintentos agotados")


def funding(coin: str, start="2023-05-01", end=None) -> pd.DataFrame:
    """Funding horario (fundingRate por hora, premium). Índice = tiempo de liquidación."""
    now = _now()
    start = pd.Timestamp(start, tz="UTC")
    end = pd.Timestamp(end, tz="UTC") if end is not None else now
    cur = now.tz_convert(None).to_period("M")
    parts = []
    for m in pd.period_range(start.tz_convert(None).to_period("M"), min(end, now).tz_convert(None).to_period("M"), freq="M"):
        ms = m.start_time.tz_localize("UTC")
        me = min((m + 1).start_time.tz_localize("UTC"), now)

        def fetch(ms=ms, me=me):
            rows, lo, hi = [], int(ms.timestamp() * 1000), int(me.timestamp() * 1000)
            while lo < hi:
                d = post({"type": "fundingHistory", "coin": coin, "startTime": lo, "endTime": hi})
                if not d:
                    break
                rows.extend(d)
                nxt = max(x["time"] for x in d) + 1
                if nxt <= lo or len(d) < 500:
                    break
                lo = nxt
            if not rows:
                return pd.DataFrame({"funding_rate": [], "premium": []}, index=pd.DatetimeIndex([], tz="UTC", name="ts"))
            df = pd.DataFrame(rows).drop_duplicates("time")
            df["ts"] = pd.to_datetime(df["time"], unit="ms", utc=True).dt.as_unit("ns")
            df["funding_rate"] = df["fundingRate"].astype(float)
            df["premium"] = df["premium"].astype(float)
            return df.set_index("ts")[["funding_rate", "premium"]].sort_index()

        parts.append(cached_frame("hyperliquid", f"funding/{coin}/{m}", fetch,
                                  ttl=TAIL_TTL if m >= cur else None, meta={"url": URL}))
    parts = [p for p in parts if len(p)]
    if not parts:
        return pd.DataFrame()
    df = pd.concat(parts).sort_index()
    df = df[~df.index.duplicated(keep="last")]
    return df[(df.index >= start) & (df.index <= end)]
