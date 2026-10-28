"""Holdings de BTC de MSTR/Strategy a partir de la tabla pública strategy.com/purchases (vía Wayback Machine).

strategy.com devuelve 403 directo, pero Wayback guarda la página con __NEXT_DATA__.props.pageProps.bitcoinData: 124 filas
(2020-08-10 → 2026-10-19) con btc_holdings acumulados y, desde 2025-06-30, acciones básicas/diluidas. Cada fila corresponde a
un comunicado/8-K publicado el día `date_of_purchase` antes de la apertura (holdings 'as of' el domingo previo).

Causalidad: available_at = 00:00 UTC del día SIGUIENTE a date_of_purchase (conservador).
"""
from __future__ import annotations

import json
import re

import pandas as pd

from ..cache import cached_frame
from ..http import get

URL = "https://web.archive.org/web/2026/https://www.strategy.com/purchases"


def holdings() -> pd.DataFrame:
    def fetch():
        t = get(URL).text
        j = json.loads(re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', t, re.S).group(1))
        rows = j["props"]["pageProps"]["bitcoinData"]
        df = pd.DataFrame([{k: r.get(k) for k in ("date_of_purchase", "btc_holdings", "basic_shares_outstanding",
                                                  "assumed_diluted_shares_outstanding")} for r in rows])
        df["date_of_purchase"] = pd.to_datetime(df["date_of_purchase"])
        df["available_at"] = (df["date_of_purchase"] + pd.Timedelta("1D")).dt.tz_localize("UTC").dt.as_unit("ns")
        for c in ("btc_holdings", "basic_shares_outstanding", "assumed_diluted_shares_outstanding"):
            df[c] = pd.to_numeric(df[c], errors="coerce")
        return df.dropna(subset=["btc_holdings"]).sort_values("available_at").set_index("available_at")

    return cached_frame("mstr", "purchases_wayback", fetch, ttl=24 * 3600.0, meta={"url": URL})
