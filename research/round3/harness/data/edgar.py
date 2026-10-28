"""SEC EDGAR (data.sec.gov) con User-Agent declarado por variable de entorno.

Reglas de la SEC (fair access) y de la persona:
- El User-Agent con contacto se lee de la variable de entorno SEC_USER_AGENT (p. ej. "opentrading-research <email>"). NUNCA se
  escribe en el repo, en logs ni en la caché; si falta, el loader falla con un mensaje claro.
- Máximo 10 req/s (SEC); aquí ≤ 5 req/s, caché local y reintentos con backoff.

`filings(cik)` -> DataFrame de TODAS las presentaciones del emisor [form, accepted (UTC), filed, accession, primary_doc, items],
`accepted` = acceptanceDateTime (instante exacto en que EDGAR aceptó y publicó el documento: available_at).
"""
from __future__ import annotations

import os
import threading
import time

import pandas as pd
import requests

from ..cache import cached_frame

BASE = "https://data.sec.gov"
MIN_INTERVAL = 0.2  # 5 req/s
_lock = threading.Lock()
_last = [0.0]


def _ua() -> str:
    ua = os.environ.get("SEC_USER_AGENT", "").strip()
    if not ua:
        raise RuntimeError("Falta la variable de entorno SEC_USER_AGENT (formato: 'opentrading-research <email de contacto>'). "
                           "La SEC bloquea clientes sin User-Agent con contacto; no la hardcodees ni la commitees.")
    return ua


def _get(url: str, tries: int = 6, sleep=time.sleep, session=requests) -> dict:
    ua = _ua()
    last = None
    for i in range(tries):
        with _lock:
            wait = MIN_INTERVAL - (time.monotonic() - _last[0])
            if wait > 0:
                sleep(wait)
            _last[0] = time.monotonic()
        try:
            r = session.get(url, headers={"User-Agent": ua, "Accept-Encoding": "gzip, deflate"}, timeout=60)
            if r.status_code == 200:
                return r.json()
            last = f"HTTP {r.status_code}"
            if r.status_code == 404:
                break
        except Exception as e:  # noqa: BLE001
            last = type(e).__name__
        sleep(min(60.0, 2.0 ** (i + 1)))
    raise RuntimeError(f"EDGAR {url} sin respuesta tras reintentos: {last}")


def _rows(block: dict) -> pd.DataFrame:
    if not block or not block.get("accessionNumber"):
        return pd.DataFrame()
    return pd.DataFrame({"form": block["form"], "accepted": block["acceptanceDateTime"], "filed": block["filingDate"], "accession": block["accessionNumber"],
                         "primary_doc": block.get("primaryDocument"), "items": block.get("items", [""] * len(block["form"]))})


def filings(cik: int) -> pd.DataFrame:
    def fetch():
        j = _get(f"{BASE}/submissions/CIK{int(cik):010d}.json")
        parts = [_rows(j["filings"]["recent"])]
        for f in j["filings"].get("files", []):
            parts.append(_rows(_get(f"{BASE}/submissions/{f['name']}")))
        df = pd.concat([p for p in parts if len(p)], ignore_index=True)
        df["accepted"] = pd.to_datetime(df["accepted"], utc=True).dt.as_unit("ns")
        df["cik"] = int(cik)
        df["name"] = j.get("name")
        return df.sort_values("accepted").reset_index(drop=True)

    return cached_frame("edgar", f"submissions/{int(cik):010d}", fetch, ttl=12 * 3600.0, meta={"url": f"{BASE}/submissions/CIK{int(cik):010d}.json"})
