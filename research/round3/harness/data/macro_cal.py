"""Calendarios macro (T3): fechas de publicación de NFP y CPI y triple witching.

BLS bloquea scraping (403), así que las fechas reales de publicación salen de ALFRED
(St. Louis Fed): la página `series/downloaddata?seid=<ID>` lista las *vintage dates*, es decir,
el día en que BLS publicó cada versión. PAYEMS -> Employment Situation (NFP); CPIAUCSL -> CPI.
Hora de publicación: 08:30 America/New_York.

Causalidad: estas fechas se conocen ex post en la serie ALFRED, pero BLS las publica con ~1 año de
antelación (calendario anual). Para eventos con ventana pre-release se usa solo el calendario
anunciado; desvíos (p. ej. oct-nov 2025, cierre de gobierno) son pocos y se documentan.
"""
from __future__ import annotations

import re

import pandas as pd

from ..cache import cached_frame
from ..http import get

ALFRED = "https://alfred.stlouisfed.org/series/downloaddata"
SERIES = {"nfp": "PAYEMS", "cpi": "CPIAUCNS"}  # CPIAUCNS (no ajustado) no se revisa: una vintage por mes
ET = "America/New_York"


def dedupe_month(d: pd.Series, kind: str) -> pd.Series:
    """Una publicación por mes calendario. ALFRED lista también vintages que no son releases (revisiones, benchmark,
    ajustes estacionales). NFP: preferir viernes y luego la más temprana. CPI: la ÚLTIMA fecha del mes (la vintage espuria
    2026-09-01 precede al release real del 2026-09-11)."""
    g = pd.DataFrame({"d": pd.to_datetime(pd.Series(d).to_numpy())})
    g["m"] = g["d"].dt.to_period("M")
    if kind == "nfp":
        g["fri"] = g["d"].dt.dayofweek == 4
        out = g.sort_values(["m", "fri", "d"], ascending=[True, False, True]).groupby("m").head(1)["d"]
    else:
        out = g.sort_values(["m", "d"]).groupby("m").tail(1)["d"]
    return pd.Series(pd.to_datetime(out.sort_values().to_numpy()))


def release_times(kind: str, first_year: int = 2017) -> pd.DatetimeIndex:
    """Instantes UTC (08:30 ET) de publicación de NFP ('nfp') o CPI ('cpi')."""
    sid = SERIES[kind]

    def fetch():
        txt = get(ALFRED, {"seid": sid}).text
        ds = sorted(set(re.findall(r"\b(20\d\d-\d\d-\d\d)\b", txt)))
        return pd.DataFrame({"date": ds})

    df = cached_frame("alfred_cal", f"{sid}", fetch, ttl=24 * 3600.0,
                      meta={"url": f"{ALFRED}?seid={sid}"})
    d = pd.to_datetime(df["date"])
    d = d[(d.dt.year >= first_year) & (d.dt.dayofweek < 5)]
    d = dedupe_month(d, kind)
    t = (d + pd.Timedelta("8h30m")).dt.tz_localize(ET).dt.tz_convert("UTC").dt.as_unit("ns")
    return pd.DatetimeIndex(t)


def triple_witching(first_year: int = 2017, last_year: int = 2026) -> pd.DatetimeIndex:
    """Tercer viernes de mar/jun/sep/dic, 16:00 ET (cierre) en UTC. Si es feriado (Good Friday) -> jueves."""
    out = []
    for y in range(first_year, last_year + 1):
        for m in (3, 6, 9, 12):
            d = pd.Timestamp(year=y, month=m, day=1)
            fridays = pd.date_range(d, d + pd.offsets.MonthEnd(0), freq="W-FRI")
            f = fridays[2]
            if f == pd.Timestamp(year=y, month=4, day=1):  # no aplica
                continue
            out.append(f)
    # Good Friday: 3er viernes de marzo/abril puede coincidir; vencimiento pasa al jueves.
    from dateutil.easter import easter
    gf = {pd.Timestamp(easter(y)) - pd.Timedelta("2D") for y in range(first_year, last_year + 1)}
    out = [f - pd.Timedelta("1D") if f in gf else f for f in out]
    t = (pd.DatetimeIndex(out) + pd.Timedelta("16h")).tz_localize(ET).tz_convert("UTC").as_unit("ns")
    return t
