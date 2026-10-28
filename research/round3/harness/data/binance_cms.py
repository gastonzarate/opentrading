"""Anuncios oficiales de Binance (CMS público, sin key): fecha de publicación exacta de cada artículo.

`articles(catalog_id)` -> DataFrame [title, code, release (UTC)] de TODO el catálogo (paginado de a 50).
Catálogo 49 = 'Latest Binance News' (incluye las publicaciones de Proof of Reserves), 48 = nuevos listados, 161 = bajas.
`release` es `releaseDate` (ms) del artículo: instante de publicación (available_at).
"""
from __future__ import annotations

import time

import pandas as pd

from ..cache import cached_frame
from ..http import get_json

URL = "https://www.binance.com/bapi/composite/v1/public/cms/article/list/query"


def articles(catalog_id: int = 49, page_size: int = 50) -> pd.DataFrame:
    def fetch():
        rows, page = [], 1
        while True:
            j = get_json(URL, {"type": 1, "catalogId": catalog_id, "pageNo": page, "pageSize": page_size})
            cat = j["data"]["catalogs"][0]
            arts = cat["articles"]
            rows += [{"title": a["title"], "code": a["code"], "release": pd.to_datetime(a["releaseDate"], unit="ms", utc=True)} for a in arts]
            total = cat.get("total") or 0
            if not arts or page * page_size >= total:
                break
            page += 1
            time.sleep(0.3)
        df = pd.DataFrame(rows).drop_duplicates("code")
        df["release"] = pd.to_datetime(df["release"], utc=True).dt.as_unit("ns")
        return df.sort_values("release").reset_index(drop=True)

    return cached_frame("binance_cms", f"articles/{catalog_id}", fetch, ttl=24 * 3600.0, meta={"url": URL, "catalogId": catalog_id})
