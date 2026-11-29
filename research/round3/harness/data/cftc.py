"""CFTC Commitments of Traders vía Public Reporting Environment (Socrata, gratis, sin key).

Datasets (https://publicreporting.cftc.gov/):
- gpe5-46if : Traders in Financial Futures (TFF), futures only  <- default
- yw9f-hn96 : TFF, futures + options combined
- 72hh-3qpy : Disaggregated futures only;  6dca-aqww : Legacy futures only
Códigos útiles: 133741 BITCOIN (CME), 133742 MICRO BITCOIN (CME), 146021 ETHER (CME), 146022 MICRO ETHER.

Retraso de publicación (lo que hace causal a la señal): el reporte trae posiciones del
martes y se publica el viernes 15:30 ET. `release_time()` implementa:
1. viernes de la misma semana del report_date, 15:30 America/New_York;
2. si hay feriado federal (o cierre ad hoc) miércoles-viernes de esa semana, pasa al
   siguiente día hábil (lunes; martes si el lunes es feriado). Coincide con el calendario
   oficial 2026 (tests/test_data_offline.py);
3. overrides explícitos para los cierres de gobierno 2018-19 y 2025 (tablas oficiales:
   https://www.cftc.gov/PressRoom/PressReleases/7864-19 y
   https://www.cftc.gov/MarketReports/CommitmentsofTraders/HistoricalSpecialAnnouncements/index.htm).
"""
from __future__ import annotations

import datetime as dt

import pandas as pd
from pandas.tseries.holiday import USFederalHolidayCalendar

from ..cache import cached_frame
from ..http import get_json

BASE = "https://publicreporting.cftc.gov/resource"
TFF_FUTURES = "gpe5-46if"
TFF_COMBINED = "yw9f-hn96"
TTL = 24 * 3600.0
RELEASE_HOUR_ET = (15, 30)

# Cierres administrativos adicionales (órdenes ejecutivas / duelo nacional). Sumar días
# acá solo hace la señal más conservadora (nunca introduce look-ahead).
AD_HOC_CLOSURES = {
    dt.date(2018, 12, 5), dt.date(2018, 12, 24), dt.date(2019, 12, 24), dt.date(2020, 12, 24),
    dt.date(2024, 12, 24), dt.date(2025, 1, 9), dt.date(2025, 12, 24), dt.date(2025, 12, 26),
}

# report_date -> fecha de publicación efectiva (cierres de gobierno).
# 2018-19: calendario anunciado (martes y viernes desde el 1-feb-2019) + 1 día de margen
# porque no hay tabla oficial ex post.
_O19 = [("2018-12-24", "2019-02-01"), ("2018-12-31", "2019-02-05"), ("2019-01-08", "2019-02-08"),
        ("2019-01-15", "2019-02-12"), ("2019-01-22", "2019-02-15"), ("2019-01-29", "2019-02-19"),
        ("2019-02-05", "2019-02-22"), ("2019-02-12", "2019-02-26"), ("2019-02-19", "2019-03-01"),
        ("2019-02-26", "2019-03-05")]
_O25 = [("2025-09-30", "2025-11-19"), ("2025-10-07", "2025-11-21"), ("2025-10-14", "2025-11-25"),
        ("2025-10-21", "2025-12-02"), ("2025-10-28", "2025-12-05"), ("2025-11-04", "2025-12-09"),
        ("2025-11-10", "2025-12-10"), ("2025-11-18", "2025-12-12"), ("2025-11-25", "2025-12-15"),
        ("2025-12-02", "2025-12-17"), ("2025-12-09", "2025-12-19"), ("2025-12-16", "2025-12-23"),
        ("2025-12-23", "2025-12-29")]
RELEASE_OVERRIDES = {dt.date.fromisoformat(a): dt.date.fromisoformat(b) + dt.timedelta(days=1) for a, b in _O19}
RELEASE_OVERRIDES.update({dt.date.fromisoformat(a): dt.date.fromisoformat(b) for a, b in _O25})


def _closures(year_from: int = 2000, year_to: int = 2035) -> set[dt.date]:
    hol = USFederalHolidayCalendar().holidays(f"{year_from}-01-01", f"{year_to}-12-31")
    return set(hol.date) | AD_HOC_CLOSURES


_CLOSED = _closures()


def release_date(report_date: dt.date) -> dt.date:
    if report_date in RELEASE_OVERRIDES:
        return RELEASE_OVERRIDES[report_date]
    wd = report_date.weekday()
    friday = report_date + dt.timedelta(days=4 - wd)
    wed = report_date + dt.timedelta(days=max(1, 2 - wd))
    days = [wed + dt.timedelta(days=i) for i in range((friday - wed).days + 1)]
    if not any(d in _CLOSED for d in days):
        return friday
    d = friday + dt.timedelta(days=1)
    while d.weekday() >= 5 or d in _CLOSED:
        d += dt.timedelta(days=1)
    return d


def release_time(report_date) -> pd.Timestamp:
    """Instante UTC en que el reporte con ese report_date queda público."""
    d = release_date(pd.Timestamp(report_date).date())
    t = pd.Timestamp(dt.datetime(d.year, d.month, d.day, *RELEASE_HOUR_ET)).tz_localize("America/New_York")
    return t.tz_convert("UTC").as_unit("ns")


def _fetch(dataset: str, market_code: str) -> pd.DataFrame:
    rows, offset = [], 0
    while True:
        b = get_json(f"{BASE}/{dataset}.json", {
            "$where": f"cftc_contract_market_code='{market_code}'",
            "$order": "report_date_as_yyyy_mm_dd", "$limit": 50000, "$offset": offset})
        rows.extend(b)
        if len(b) < 50000:
            break
        offset += 50000
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    df["report_date"] = pd.to_datetime(df["report_date_as_yyyy_mm_dd"], utc=True).dt.as_unit("ns")
    for c in df.columns:
        if c.endswith(("_all", "_long", "_short", "_spread")) or c.startswith(("pct_", "traders_", "conc_", "change_")):
            df[c] = pd.to_numeric(df[c], errors="coerce")
    keep = [c for c in df.columns if df[c].dtype != object or c in ("market_and_exchange_names", "id")]
    df = df[keep].drop_duplicates("report_date", keep="last").set_index("report_date").sort_index()
    return df


def cot(market_code: str = "133741", dataset: str = TFF_FUTURES) -> pd.DataFrame:
    """Reporte COT por semana. Índice = report_date (martes, a veces lunes). Columna
    `available_at` = momento de publicación (usar ESTA columna como tiempo de la señal)."""
    url = f"{BASE}/{dataset}.json?cftc_contract_market_code={market_code}"
    df = cached_frame("cftc", f"{dataset}/{market_code}", lambda: _fetch(dataset, market_code), ttl=TTL, meta={"url": url})
    df = df.copy()
    df["available_at"] = [release_time(d) for d in df.index]
    return df


def tff(market_code: str = "133741", combined: bool = False) -> pd.DataFrame:
    """TFF (dealer / asset manager / leveraged funds / other / non-reportables)."""
    return cot(market_code, TFF_COMBINED if combined else TFF_FUTURES)
