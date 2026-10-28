"""Alineación causal. Regla única del harness:

    Toda serie se indexa por el instante en que su valor se CONOCE (available_at).
    En un instante de decisión t solo se usan valores con available_at <= t.

- Precios: índice = fin de la vela (el close se conoce al cerrar).
- Señal: índice = publicación (COT: viernes 15:30 ET; FRED: fecha + lag; etc.).
- Retorno forward desde t: log(P(t+h) / P(t)), con P(x) = último close conocido en x.

Con esto el look-ahead solo puede entrar si el tester estampa mal `available_at`.
`lookahead_probe` (en stats) ayuda a detectar ese error.
"""
from __future__ import annotations

import os

import numpy as np
import pandas as pd


def utc_index(idx) -> pd.DatetimeIndex:
    idx = pd.DatetimeIndex(idx)
    idx = idx.tz_localize("UTC") if idx.tz is None else idx.tz_convert("UTC")
    return idx.as_unit("ns")


def _clean(values: pd.Series) -> pd.Series:
    v = values.dropna()
    v = v.copy()
    v.index = utc_index(v.index)
    v = v[~v.index.duplicated(keep="last")].sort_index()
    return v


def asof(values: pd.Series, at, *, max_age: str | pd.Timedelta | None = None) -> pd.Series:
    """Último valor con available_at <= at (para cada instante de `at`). NaN si no hay.

    max_age: descarta valores más viejos que eso (p. ej. un reporte semanal que dejó de salir).
    """
    v = _clean(values)
    at = utc_index(at)
    if v.empty:
        return pd.Series(np.nan, index=at, dtype=float)
    pos = v.index.searchsorted(at, side="right") - 1
    ok = pos >= 0
    out = np.full(len(at), np.nan)
    out[ok] = v.to_numpy(dtype=float)[pos[ok]]
    if max_age is not None:
        age = np.full(len(at), np.inf)
        age[ok] = (at[ok] - v.index[pos[ok]]).total_seconds()
        out[age > pd.Timedelta(max_age).total_seconds()] = np.nan
    return pd.Series(out, index=at, name=values.name)


def decision_times(available_at, bars) -> pd.DatetimeIndex:
    """Primer instante de la grilla de barras >= cada available_at (cuándo se puede actuar)."""
    bars = utc_index(bars)
    av = utc_index(pd.DatetimeIndex(available_at).dropna()).sort_values()
    pos = bars.searchsorted(av, side="left")
    pos = pos[pos < len(bars)]
    return pd.DatetimeIndex(np.unique(bars[pos].asi8)).tz_localize("UTC").as_unit("ns")


def price_at(close: pd.Series, at) -> pd.Series:
    return asof(close, at)


def forward_return(close: pd.Series, at, horizon: str | pd.Timedelta) -> pd.Series:
    """log(P(t+h)/P(t)); NaN si t+h cae después del último close disponible."""
    at = utc_index(at)
    h = pd.Timedelta(horizon)
    c = _clean(close)
    p0 = asof(c, at).to_numpy()
    p1 = asof(c, at + h).to_numpy()
    r = np.log(p1 / p0)
    r[(at + h) > c.index[-1]] = np.nan
    return pd.Series(r, index=at, name=f"fwd_{horizon}")


def log_returns(close: pd.Series) -> pd.Series:
    c = _clean(close)
    return np.log(c).diff()


def realized_vol(close: pd.Series, window: int) -> pd.Series:
    """Desvío de log-retornos de las últimas `window` barras, incluida la que cierra en t
    (conocida en t). Índice = fin de vela."""
    return log_returns(close).rolling(window, min_periods=max(5, window // 2)).std()


def regime(close_daily: pd.Series, ma: int = 200) -> pd.Series:
    """+1 BULL (close > SMA(ma)), -1 BEAR, NaN sin historia suficiente. Causal (índice = fin de vela)."""
    c = _clean(close_daily)
    sma = c.rolling(ma, min_periods=ma).mean()
    out = pd.Series(np.where(c > sma, 1.0, -1.0), index=c.index)
    out[sma.isna()] = np.nan
    return out


def to_daily_close(close: pd.Series) -> pd.Series:
    """Close diario UTC a partir de velas intradía (último close de cada día, índice = 00:00 del día siguiente)."""
    c = _clean(close)
    d = c.resample("1D", label="right", closed="right").last().dropna()
    return d


def nonoverlap_mask(times, horizon, start: int = 0) -> np.ndarray:
    """Selección greedy: toma la obs `start`, luego la primera con t >= t_prev + horizon, etc."""
    t = utc_index(times).asi8
    h = pd.Timedelta(horizon).value
    mask = np.zeros(len(t), dtype=bool)
    if len(t) == 0 or start >= len(t):
        return mask
    i = start
    while i < len(t):
        mask[i] = True
        i = int(np.searchsorted(t, t[i] + h, side="left"))
    return mask


def n_phases(times, horizon) -> int:
    """Cantidad de fases de arranque posibles del no solapado (obs dentro del primer horizonte)."""
    t = utc_index(times)
    if len(t) == 0:
        return 0
    return max(1, int(np.searchsorted(t.asi8, t.asi8[0] + pd.Timedelta(horizon).value, side="left")))


def nonoverlap_offsets(times, horizon, max_offsets: int = 200) -> list[np.ndarray]:
    """Máscaras no solapadas arrancando en cada una de las obs dentro del primer horizonte
    (para ver que el IC no depende de la fase elegida)."""
    t = utc_index(times)
    if len(t) == 0:
        return []
    first = int(np.searchsorted(t.asi8, t.asi8[0] + pd.Timedelta(horizon).value, side="left"))
    starts = np.unique(np.linspace(0, max(first - 1, 0), num=min(max(first, 1), max_offsets)).astype(int))
    return [nonoverlap_mask(t, horizon, s) for s in starts]


def data_end() -> pd.Timestamp | None:
    """Corte global de datos (variable de entorno OT_DATA_END, p. ej. '2026-10-28T00:00Z').
    None si no está definida. Usar `cut_to_data_end` en paneles propios que no pasan por battery."""
    v = os.environ.get("OT_DATA_END")
    if not v:
        return None
    t = pd.Timestamp(v)
    return (t.tz_localize("UTC") if t.tzinfo is None else t.tz_convert("UTC")).as_unit("ns")


def cut_to_data_end(obj, end: pd.Timestamp | None = None):
    """Recorta una Series/DataFrame/DatetimeIndex indexada por available_at a ts <= OT_DATA_END.
    Sin corte definido devuelve el objeto sin cambios."""
    end = data_end() if end is None else end
    if end is None or obj is None:
        return obj
    if isinstance(obj, pd.DatetimeIndex):
        return obj[utc_index(obj) <= end]
    idx = utc_index(obj.index)
    return obj[np.asarray(idx <= end)]
