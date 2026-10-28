"""Deribit API pública: DVOL (índice de vol implícita 30d) y volumen por instrumento.

Docs: https://docs.deribit.com/ (public/get_volatility_index_data, get_tradingview_chart_data)
Convención: `ts` = fin de la barra (inicio + resolución) = instante en que el valor de cierre se conoce.
El historial de OI por strike y la superficie de IV NO están en la API pública (solo snapshot).
"""
from __future__ import annotations

import pandas as pd

from ..cache import cached_frame
from ..http import get_json

BASE = "https://www.deribit.com/api/v2/public"
TAIL_TTL = 3600.0


def _now():
    return pd.Timestamp.now(tz="UTC")


def dvol(currency: str = "BTC", resolution: int = 3600, start="2021-03-01", end=None) -> pd.DataFrame:
    """DVOL OHLC (puntos de vol anualizada). Columnas open/high/low/close. Índice = fin de barra."""
    now = _now()
    start = pd.Timestamp(start, tz="UTC")
    end = pd.Timestamp(end, tz="UTC") if end is not None else now
    cur = now.tz_convert(None).to_period("M")
    step = pd.Timedelta(seconds=resolution)
    parts = []
    for m in pd.period_range(start.tz_convert(None).to_period("M"), min(end, now).tz_convert(None).to_period("M"), freq="M"):
        ms = m.start_time.tz_localize("UTC")
        me = min((m + 1).start_time.tz_localize("UTC"), now)

        def fetch(ms=ms, me=me):
            rows, cur_end = [], int(me.timestamp() * 1000)
            lo = int(ms.timestamp() * 1000)
            while cur_end > lo:  # la API devuelve las últimas N barras y da `continuation`
                j = get_json(f"{BASE}/get_volatility_index_data", {
                    "currency": currency, "start_timestamp": lo, "end_timestamp": cur_end, "resolution": resolution})
                res = j["result"]
                data = res.get("data") or []
                rows.extend(data)
                cont = res.get("continuation")
                if not cont or not data:
                    break
                cur_end = int(cont)
            df = pd.DataFrame(rows, columns=["t", "open", "high", "low", "close"])
            if df.empty:
                return pd.DataFrame({"open": [], "high": [], "low": [], "close": []},
                                    index=pd.DatetimeIndex([], tz="UTC", name="ts"))
            df = df.drop_duplicates("t").sort_values("t")
            df["ts"] = (pd.to_datetime(df["t"], unit="ms", utc=True) + step).dt.as_unit("ns")
            df = df.drop(columns="t").set_index("ts").astype(float)
            return df[df.index <= _now()]

        parts.append(cached_frame("deribit", f"dvol/{currency}/{resolution}/{m}", fetch,
                                  ttl=TAIL_TTL if m >= cur else None, meta={"url": f"{BASE}/get_volatility_index_data"}))
    parts = [p for p in parts if len(p)]
    if not parts:
        return pd.DataFrame()
    df = pd.concat(parts).sort_index()
    df = df[~df.index.duplicated(keep="last")]
    return df[(df.index >= start) & (df.index <= end)]
