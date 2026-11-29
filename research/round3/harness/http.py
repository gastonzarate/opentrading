"""HTTP con reintentos, backoff y throttle por host. Sin secretos: las keys se leen
de variables de entorno en cada loader y nunca se loguean."""
from __future__ import annotations

import logging
import threading
import time
from urllib.parse import urlparse

import requests

log = logging.getLogger("harness.http")

USER_AGENT = "opentrading-research/round3 (+https://github.com/gastonzarate/opentrading)"
RETRY_STATUS = {429, 500, 502, 503, 504}
# Intervalo mínimo entre requests por host (segundos).
MIN_INTERVAL = {
    "fapi.binance.com": 0.15,
    "api.binance.com": 0.15,
    "dapi.binance.com": 0.15,
    "api.bybit.com": 0.12,
    "data.binance.vision": 0.02,
    "publicreporting.cftc.gov": 0.5,
    "fred.stlouisfed.org": 0.5,
    "api.stlouisfed.org": 0.6,
}

_session = None
_session_lock = threading.Lock()
_last_call: dict[str, float] = {}
_throttle_lock = threading.Lock()


class NotFound(Exception):
    """404 / recurso inexistente (p. ej. mes sin archivo en data.binance.vision)."""


class HttpError(Exception):
    pass


def session() -> requests.Session:
    global _session
    with _session_lock:
        if _session is None:
            s = requests.Session()
            s.headers["User-Agent"] = USER_AGENT
            _session = s
        return _session


def _throttle(host: str) -> None:
    gap = MIN_INTERVAL.get(host, 0.05)
    with _throttle_lock:
        wait = _last_call.get(host, 0.0) + gap - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        _last_call[host] = time.monotonic()


def _redact(url: str) -> str:
    # Nunca loguear api_key / tokens.
    import re

    return re.sub(r"(api_key|apikey|token|key)=[^&]+", r"\1=***", url, flags=re.I)


def get(url: str, params: dict | None = None, *, retries: int = 6, timeout: float = 60.0) -> requests.Response:
    """GET con reintentos. Lanza NotFound en 404 y HttpError en otros fallos definitivos."""
    host = urlparse(url).netloc
    delay = 1.0
    last = None
    for attempt in range(retries):
        _throttle(host)
        try:
            r = session().get(url, params=params, timeout=timeout)
        except requests.RequestException as e:  # red caída, timeout
            last = f"{type(e).__name__}: {e}"
            log.warning("GET %s falló (%s), reintento %d", _redact(url), last, attempt + 1)
            time.sleep(delay)
            delay = min(delay * 2, 60)
            continue
        if r.status_code == 404:
            raise NotFound(_redact(r.url))
        if r.status_code == 418:
            raise HttpError(f"418 (IP baneada por rate limit) en {_redact(r.url)}; esperar y bajar el ritmo")
        if r.status_code in RETRY_STATUS:
            ra = r.headers.get("Retry-After")
            wait = float(ra) if ra and ra.replace(".", "", 1).isdigit() else delay
            log.warning("GET %s -> %s, espero %.1fs", _redact(r.url), r.status_code, wait)
            time.sleep(wait)
            delay = min(delay * 2, 60)
            last = f"HTTP {r.status_code}"
            continue
        if r.status_code >= 400:
            raise HttpError(f"HTTP {r.status_code} en {_redact(r.url)}: {r.text[:300]}")
        return r
    raise HttpError(f"GET {_redact(url)} agotó {retries} reintentos: {last}")


def get_json(url: str, params: dict | None = None, **kw):
    return get(url, params=params, **kw).json()
