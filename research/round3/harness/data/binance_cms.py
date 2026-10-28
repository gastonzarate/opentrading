"""Anuncios oficiales de Binance (CMS público, sin key): fecha de publicación exacta de cada artículo.

`articles(catalog_id)` -> DataFrame [title, code, release (UTC)] de TODO el catálogo (paginado de a 50).
Catálogo 49 = 'Latest Binance News' (incluye las publicaciones de Proof of Reserves), 48 = nuevos listados, 161 = bajas.
`release` es `releaseDate` (ms) del artículo: instante de publicación (available_at).
"""
from __future__ import annotations

import time

import pandas as pd

from ..cache import cached_frame
import requests

URL = "https://www.binance.com/bapi/composite/v1/public/cms/article/list/query"
MAX_TRIES = 6


class CmsError(RuntimeError):
    """El CMS de Binance no respondió tras los reintentos: nunca se descarta un evento en silencio."""


def _page(params: dict, sleep=time.sleep, session=requests) -> dict:
    """Una página del CMS con reintentos y backoff exponencial (429/5xx/errores de red/cuerpo no JSON); falla con CmsError."""
    last = None
    for i in range(MAX_TRIES):
        try:
            r = session.get(URL, params=params, timeout=60)
            if r.status_code == 200:
                j = r.json()
                if j.get("data", {}).get("catalogs"):
                    return j
                last = "respuesta sin catálogos"
            else:
                last = f"HTTP {r.status_code}"
        except Exception as e:  # noqa: BLE001
            last = f"{type(e).__name__}: {e}"
        sleep(min(60.0, 2.0 ** (i + 1)))
    raise CmsError(f"CMS Binance {params} sin respuesta tras {MAX_TRIES} intentos: {last}")


def expected_total(catalog_id: int) -> int:
    """Tamaño del catálogo según el CMS (para contrastar con los artículos descargados/parseados)."""
    return int(_page({"type": 1, "catalogId": catalog_id, "pageNo": 1, "pageSize": 1})["data"]["catalogs"][0].get("total") or 0)


def articles(catalog_id: int = 49, page_size: int = 50) -> pd.DataFrame:
    def fetch_once():
        rows, page = [], 1
        while True:
            j = _page({"type": 1, "catalogId": catalog_id, "pageNo": page, "pageSize": page_size})
            cat = j["data"]["catalogs"][0]
            arts = cat["articles"]
            rows += [{"title": a["title"], "code": a["code"], "release": pd.to_datetime(a["releaseDate"], unit="ms", utc=True)} for a in arts]
            total = cat.get("total") or 0
            if not arts or page * page_size >= total:
                break
            page += 1
            time.sleep(0.3)
        df = pd.DataFrame(rows).drop_duplicates("code")
        total_expected = total  # tamaño del catálogo según el CMS
        if len(df) < total_expected:
            raise CmsError(f"catálogo {catalog_id}: {len(df)} artículos descargados de {total_expected}")
        df["release"] = pd.to_datetime(df["release"], utc=True).dt.as_unit("ns")
        return df.sort_values("release").reset_index(drop=True)

    def fetch():  # si el catálogo cambia durante la paginación (artículos nuevos corren las páginas) se repite la descarga completa
        last = None
        for _ in range(3):
            try:
                return fetch_once()
            except CmsError as e:
                last = e
                time.sleep(5)
        raise last

    return cached_frame("binance_cms", f"articles/{catalog_id}", fetch, ttl=24 * 3600.0, meta={"url": URL, "catalogId": catalog_id})
