"""TradFi vía Yahoo Finance (chart API, gratis, sin key). Lo usa T3 (macro / TradFi / calendario).

Convención de índice (regla de causalidad del harness): el índice es el instante en que el
dato se conoce.
- `daily(symbol)`: una fila por sesión con columnas `open`, `high`, `low`, `close`, `volume`,
  `open_at` (09:30 ET, UTC) y `close_at` (16:00 ET o 13:00 en media sesión, UTC). El índice es
  `close_at`: el close/volumen del día se conoce al cierre; el `open` se conoce en `open_at`
  (úsalo con esa columna si decides a la apertura).
- `intraday(symbol, interval)`: velas, índice = fin de vela. Yahoo solo da ~730 días de 1h y
  ~60 días de 5-15 min.
Fechas: Yahoo devuelve el timestamp de apertura de la sesión; se normaliza a la fecha de la
sesión en America/New_York.

Fuente: https://query1.finance.yahoo.com/v8/finance/chart/<symbol>
"""
from __future__ import annotations

import pandas as pd

from ..cache import cached_frame
from ..http import get_json

BASE = "https://query1.finance.yahoo.com/v8/finance/chart"
TTL = 6 * 3600.0
ET = "America/New_York"


def _fetch_chart(symbol: str, interval: str, period1: int, period2: int) -> pd.DataFrame:
    j = get_json(f"{BASE}/{symbol}", {"period1": period1, "period2": period2, "interval": interval,
                                      "events": "div,splits", "includePrePost": "false"})
    res = j["chart"]["result"][0]
    ts = res.get("timestamp") or []
    q = res["indicators"]["quote"][0]
    df = pd.DataFrame({k: q[k] for k in ("open", "high", "low", "close", "volume")},
                      index=pd.to_datetime(ts, unit="s", utc=True).as_unit("ns"))
    df.index.name = "start"
    return df.dropna(subset=["close"])


def daily(symbol: str, start: str = "2017-01-01") -> pd.DataFrame:
    """Sesiones diarias. Índice = cierre de la sesión (UTC); columnas open/high/low/close/volume/open_at."""
    p1 = int(pd.Timestamp(start, tz="UTC").timestamp())
    p2 = int((pd.Timestamp.now(tz="UTC") + pd.Timedelta("2D")).timestamp())

    def fetch():
        df = _fetch_chart(symbol, "1d", p1, p2)
        # fecha de sesión en ET (Yahoo estampa la apertura de la sesión; futuros: puede ser la víspera 18:00 ET)
        sess = df.index.tz_convert(ET)
        d = pd.DatetimeIndex(sess.normalize().tz_localize(None))
        out = df.copy()
        out["session"] = d
        return out.reset_index(drop=True)

    raw = cached_frame("yahoo", f"daily/{symbol}/{start}", fetch, ttl=TTL,
                       meta={"url": f"{BASE}/{symbol}?interval=1d"})
    raw = raw.copy()
    day = pd.DatetimeIndex(raw["session"])
    raw["open_at"] = (day + pd.Timedelta("9h30m")).tz_localize(ET, ambiguous="NaT", nonexistent="NaT").tz_convert("UTC")
    raw["close_at"] = (day + pd.Timedelta("16h")).tz_localize(ET, ambiguous="NaT", nonexistent="NaT").tz_convert("UTC")
    raw = raw.dropna(subset=["close_at"]).set_index("close_at").sort_index()
    raw.index = raw.index.as_unit("ns")
    grace = pd.Timedelta("1h") if symbol.endswith("=F") else pd.Timedelta(0)  # futuros CME cierran 17:00 ET (1 h después de la hora de bolsa)
    raw = raw[raw.index + grace <= pd.Timestamp.now(tz="UTC")]  # excluye la sesión en curso
    raw["open_at"] = raw["open_at"].dt.as_unit("ns")
    return raw.drop(columns=["session"])


def intraday(symbol: str, interval: str = "1h", days: int = 700) -> pd.DataFrame:
    """Velas intradía recientes; índice = fin de vela (UTC). Yahoo limita el historial (1h: ~730 d)."""
    p2 = int(pd.Timestamp.now(tz="UTC").timestamp())
    p1 = p2 - days * 86400
    step = pd.Timedelta({"1m": "1min", "5m": "5min", "15m": "15min", "30m": "30min", "60m": "1h", "1h": "1h"}[interval])

    def fetch():
        return _fetch_chart(symbol, interval, p1, p2).reset_index()

    raw = cached_frame("yahoo", f"intraday/{symbol}/{interval}/{days}", fetch, ttl=TTL,
                       meta={"url": f"{BASE}/{symbol}?interval={interval}"}).set_index("start")
    raw.index = raw.index + step
    return raw
