"""FRED (St. Louis Fed).

- `series(id)`: serie revisada actual vía fredgraph.csv (gratis, sin key). Índice =
  fecha de OBSERVACIÓN, no de publicación: el tester debe aplicar el retraso con
  `available_at(...)` antes de usarla como señal.
- `first_release(id)`: valores tal como se publicaron por primera vez (ALFRED,
  output_type=4) con `realtime_start` = fecha real de publicación. Requiere la
  variable de entorno FRED_API_KEY (key gratuita); nunca se escribe en disco ni logs.

Docs: https://fred.stlouisfed.org/docs/api/fred/series_observations.html
"""
from __future__ import annotations

import io
import os

import pandas as pd

from ..cache import cached_frame
from ..http import get, get_json

GRAPH = "https://fred.stlouisfed.org/graph/fredgraph.csv"
API = "https://api.stlouisfed.org/fred/series/observations"
TTL = 12 * 3600.0


def series(series_id: str) -> pd.Series:
    """Serie FRED (última revisión). Índice: fecha de observación (00:00 UTC)."""
    def fetch():
        df = pd.read_csv(io.BytesIO(get(GRAPH, {"id": series_id}).content))
        df.columns = ["date", "value"]
        df["value"] = pd.to_numeric(df["value"], errors="coerce")
        df["date"] = pd.to_datetime(df["date"], utc=True).dt.as_unit("ns")
        return df.dropna().set_index("date")

    s = cached_frame("fred", f"graph/{series_id}", fetch, ttl=TTL, meta={"url": f"{GRAPH}?id={series_id}"})["value"]
    s.name = series_id
    return s


def first_release(series_id: str) -> pd.DataFrame:
    """Valor de primera publicación por observación: columnas value, realtime_start (UTC).
    Usar `realtime_start` (+ hora de publicación conocida) como available_at."""
    key = os.environ.get("FRED_API_KEY")
    if not key:
        raise RuntimeError("FRED_API_KEY no está definida (key gratis en https://fredaccount.stlouisfed.org/apikeys); "
                           "sin ella usar series() + retraso conservador")

    def fetch():
        j = get_json(API, {"series_id": series_id, "api_key": key, "file_type": "json", "output_type": 4,
                           "realtime_start": "1776-07-04", "realtime_end": "9999-12-31"})
        df = pd.DataFrame(j["observations"])
        df["value"] = pd.to_numeric(df["value"], errors="coerce")
        df["date"] = pd.to_datetime(df["date"], utc=True).dt.as_unit("ns")
        df["realtime_start"] = pd.to_datetime(df["realtime_start"], utc=True).dt.as_unit("ns")
        return df[["date", "value", "realtime_start"]].dropna().set_index("date")

    return cached_frame("fred", f"alfred-first/{series_id}", fetch, ttl=TTL, meta={"url": API, "series_id": series_id})


def available_at(index: pd.DatetimeIndex, lag: str | pd.Timedelta, hour_et: str | None = None) -> pd.DatetimeIndex:
    """Fecha de observación + retraso de publicación (+ hora ET opcional, p. ej. '16:30').

    Ejemplo H.4.1 (WALCL, nivel del miércoles, publicado el jueves 16:30 ET):
        available_at(s.index, '1D', '16:30')
    Ante la duda usar un retraso mayor: llegar tarde no sesga, adelantarse sí.
    """
    d = pd.DatetimeIndex(index).tz_convert(None).normalize() + pd.Timedelta(lag)
    if hour_et is None:
        return d.tz_localize("UTC")
    hh, mm = map(int, hour_et.split(":"))
    et = (d + pd.Timedelta(hours=hh, minutes=mm)).tz_localize("America/New_York", ambiguous="NaT", nonexistent="shift_forward")
    return et.tz_convert("UTC").as_unit("ns")
