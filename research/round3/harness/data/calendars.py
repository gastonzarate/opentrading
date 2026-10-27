"""Calendarios de eventos con fecha publicada de antemano.

FOMC: https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm (últimos ~5 años y
el próximo) + https://www.federalreserve.gov/monetarypolicy/fomchistorical<AÑO>.htm.
El statement sale el último día de la reunión: 14:00 ET desde 2013 (14:15 ET antes;
a veces 12:30 en 2011-12, cuando había conferencia). Las reuniones programadas se
conocen con ~1 año de anticipación, así que operar ANTES del anuncio no tiene look-ahead.
Las no programadas (unscheduled) y los notation votes se marcan aparte: su fecha NO
era conocida de antemano y no deben usarse para estrategias pre-evento.
"""
from __future__ import annotations

import datetime as dt
import re

import pandas as pd

from ..cache import cached_frame
from ..http import NotFound, get

CURRENT = "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm"
HISTORICAL = "https://www.federalreserve.gov/monetarypolicy/fomchistorical{year}.htm"
MONTHS = {m: i for i, m in enumerate(
    ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november",
     "december"], 1)}
MONTHS.update({k[:3]: v for k, v in list(MONTHS.items())})
MONTHS["sept"] = 9

# Hora ET de anuncios no programados conocidos (para event-studies post-evento).
# clave = último día de la reunión según la Fed; valor = fecha y hora ET del anuncio.
UNSCHEDULED_TIMES = {dt.date(2020, 3, 2): dt.datetime(2020, 3, 3, 10, 0), dt.date(2020, 3, 15): dt.datetime(2020, 3, 15, 17, 0)}


def _month(tok: str) -> int:
    return MONTHS[tok.strip().lower().rstrip(".")]


def _parse_entry(year: int, month_txt: str, date_txt: str) -> dict | None:
    """month_txt: 'January' | 'Jan/Feb' | 'April/May'; date_txt: '27-28' | '30-1' | '16-17*' |
    '22 (notation vote)' | '4 (unscheduled)' | '17-18 (cancelled)'."""
    low = date_txt.lower()
    kind = "scheduled"
    if "notation" in low:
        kind = "notation_vote"
    elif "unscheduled" in low:
        kind = "unscheduled"
    elif "cancel" in low:
        kind = "cancelled"
    sep = "*" in date_txt
    days = [int(x) for x in re.findall(r"\d+", re.sub(r"\(.*?\)", "", date_txt))]
    if not days:
        return None
    months = [_month(m) for m in re.split(r"[/-]", month_txt) if m.strip()]
    m_start, m_end = months[0], months[-1]
    d_start, d_end = days[0], days[-1]
    if len(months) == 1 and d_end < d_start:  # '30-1' con un solo mes declarado
        m_end = m_start + 1
    y_end = year + (1 if m_end < m_start else 0)
    start = dt.date(year, m_start, d_start)
    end = dt.date(y_end, m_end, d_end)
    return {"start": start, "end": end, "kind": kind, "sep": sep}


def parse_current_page(html: str) -> list[dict]:
    out = []
    secs = re.split(r'<h4><a id="\d+">(\d{4}) FOMC Meetings', html)
    for k in range(1, len(secs), 2):
        year, body = int(secs[k]), secs[k + 1]
        for mon, date in re.findall(
                r'fomc-meeting__month[^>]*>\s*<strong>([^<]+)</strong>.*?fomc-meeting__date[^>]*>([^<]+)<', body, re.S):
            e = _parse_entry(year, mon, date)
            if e:
                out.append(e)
    return out


def parse_historical_page(html: str, year: int) -> list[dict]:
    out = []
    for h in re.findall(r"<h5[^>]*>([^<]*)</h5>", html):
        m = re.match(r"\s*([A-Za-z/]+)\s+([\d\-]+(?:\s*\([^)]*\))?)\s*(Meeting)?\s*-\s*(\d{4})", h)
        if not m:
            continue
        e = _parse_entry(int(m.group(4)), m.group(1), m.group(2))
        if e:
            out.append(e)
    return out


def _announce_time(e: dict) -> pd.Timestamp | None:
    d = e["end"]
    if e["kind"] == "scheduled":
        hh, mm = (14, 0) if d.year >= 2013 else (14, 15)
        t = dt.datetime(d.year, d.month, d.day, hh, mm)
    elif e["kind"] == "unscheduled" and d in UNSCHEDULED_TIMES:
        t = UNSCHEDULED_TIMES[d]
    else:
        return None
    return pd.Timestamp(t).tz_localize("America/New_York").tz_convert("UTC")


def fomc_meetings(first_year: int = 2015) -> pd.DataFrame:
    """Reuniones FOMC. Columnas: start, end (date), kind (scheduled|unscheduled|notation_vote|
    cancelled), sep (con proyecciones), announce_at (UTC; NaT si desconocido). Orden por end."""
    def fetch():
        rows = parse_current_page(get(CURRENT).text)
        have = {r["end"].year for r in rows}
        for y in range(first_year, dt.date.today().year + 1):
            if y in have:
                continue
            try:
                html = cached_frame("fed", f"historical/{y}",
                                    lambda: pd.DataFrame({"html": [get(HISTORICAL.format(year=y)).text]}),
                                    meta={"url": HISTORICAL.format(year=y)})["html"].iloc[0]
            except NotFound:
                continue
            rows += parse_historical_page(html, y)
        df = pd.DataFrame(rows)
        df["announce_at"] = pd.DatetimeIndex([_announce_time(r) for r in rows]).as_unit("ns")
        df["start"] = pd.to_datetime(df["start"]).dt.as_unit("ns")
        df["end"] = pd.to_datetime(df["end"]).dt.as_unit("ns")
        df = df.drop_duplicates(["end", "kind"]).sort_values("end").reset_index(drop=True)
        return df

    df = cached_frame("fed", f"fomc/meetings-from-{first_year}", fetch, ttl=7 * 86400, meta={"url": CURRENT})
    return df[df["end"].dt.year >= first_year].reset_index(drop=True)
