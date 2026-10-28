"""Utilidades compartidas de los tests de T2 (opciones / perps DEX)."""
import numpy as np
import pandas as pd


def abs_proxy(close: pd.Series) -> pd.Series:
    """Pseudo-precio cuyo log-retorno por barra es |log-retorno real|. La CAR de una ventana sobre
    esta serie = suma de |ret| (movimiento absoluto realizado). Permite usar battery.event para
    hipótesis de volatilidad (no direccionales)."""
    r = np.log(close).diff().abs().fillna(0.0)
    return np.exp(r.cumsum())


def last_friday(year: int, month: int, hour: int = 8) -> pd.Timestamp:
    d = pd.Timestamp(year=year, month=month, day=1, tz="UTC") + pd.offsets.MonthEnd(0)
    while d.weekday() != 4:
        d -= pd.Timedelta(days=1)
    return d.replace(hour=hour, minute=0)


def third_friday(year: int, month: int, hour: int = 0) -> pd.Timestamp:
    d = pd.Timestamp(year=year, month=month, day=1, tz="UTC")
    while d.weekday() != 4:
        d += pd.Timedelta(days=1)
    return (d + pd.Timedelta(days=14)).replace(hour=hour)


def deribit_expiries(start_year: int, end_year: int, quarterly_only: bool = False) -> pd.DatetimeIndex:
    out = []
    for y in range(start_year, end_year + 1):
        for m in range(1, 13):
            if quarterly_only and m % 3:
                continue
            out.append(last_friday(y, m))
    return pd.DatetimeIndex(out)
