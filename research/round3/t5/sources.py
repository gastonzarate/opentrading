"""Loaders de fuentes públicas de T5. Cada serie se indexa por available_at (UTC)."""
from __future__ import annotations

import pandas as pd

from harness.cache import cached_frame
from harness.http import get_json


def btc_difficulty() -> pd.DataFrame:
    """Ajustes de dificultad de BTC (mempool.space). Índice = timestamp del bloque del ajuste
    (instante en que el nuevo valor es público). Columnas: height, difficulty, change (fracción)."""
    url = "https://mempool.space/api/v1/mining/difficulty-adjustments"

    def fetch():
        rows = get_json(url)
        df = pd.DataFrame(rows, columns=["ts", "height", "difficulty", "change_pct"])
        df["available_at"] = pd.to_datetime(df["ts"], unit="s", utc=True)
        df["change"] = df["change_pct"] - 1.0  # el 4º campo es el cociente nuevo/anterior
        return df.set_index("available_at").sort_index()[["height", "difficulty", "change"]]

    return cached_frame("mempool", "difficulty_adjustments", fetch, ttl=6 * 3600, meta={"url": url})


def wikipedia_pageviews(article: str, start: str = "20150701", agent: str = "user") -> pd.Series:
    """Pageviews diarios (all-access, agent=user) de un artículo de en.wikipedia. Índice =
    día + 36 h (el día D, 00:00-24:00 UTC, se cierra a D+1 00:00; margen de 12 h para que la
    API lo publique), es decir available_at conservador."""
    import urllib.parse
    end = pd.Timestamp.now(tz="UTC").strftime("%Y%m%d")
    art = urllib.parse.quote(article, safe="")
    url = ("https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia/all-access/"
           f"{agent}/{art}/daily/{start}/{end}")

    def fetch():
        items = get_json(url)["items"]
        df = pd.DataFrame(items)
        day = pd.to_datetime(df["timestamp"].str[:8], format="%Y%m%d", utc=True)
        return pd.DataFrame({"views": df["views"].astype(float).to_numpy()},
                            index=pd.DatetimeIndex(day + pd.Timedelta("36h"), name="available_at"))

    df = cached_frame("wikimedia", f"pv_{article}_{agent}", fetch, ttl=12 * 3600, meta={"url": url})
    return df["views"]
