"""Caché de descargas en ~/.cache/opentrading-research/data/<fuente>/<clave>.parquet.

- Idempotente: si el archivo existe (y no venció su TTL) no se vuelve a bajar.
- Lock de archivo (filelock) por clave: dos testers que piden lo mismo a la vez
  bajan una sola vez; el segundo espera y lee lo que dejó el primero.
- Escritura atómica (tmp + os.replace): nunca queda un parquet a medio escribir.
- Negative cache: un 404 deja un marcador `.missing` (TTL corto) para no repetir
  miles de requests a meses que no existen.
- Cada archivo lleva un `.meta.json` con URL, fecha de descarga y filas.
"""
from __future__ import annotations

import json
import os
import re
import tempfile
import time
from pathlib import Path
from typing import Callable

import pandas as pd
from filelock import FileLock

from .http import NotFound
from .paths import data_dir

LOCK_TIMEOUT = 1800  # s; una descarga grande puede tardar
MISSING_TTL = 3 * 86400

_SAFE = re.compile(r"[^A-Za-z0-9._=\-/]")


def _path(source: str, key: str, ext: str) -> Path:
    key = _SAFE.sub("_", key).strip("/")
    p = data_dir() / _SAFE.sub("_", source) / f"{key}.{ext}"
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def _fresh(p: Path, ttl: float | None) -> bool:
    if not p.exists():
        return False
    return ttl is None or (time.time() - p.stat().st_mtime) < ttl


def _atomic_write(p: Path, writer: Callable[[str], None]) -> None:
    fd, tmp = tempfile.mkstemp(dir=p.parent, prefix=p.name + ".", suffix=".tmp")
    os.close(fd)
    try:
        writer(tmp)
        os.replace(tmp, p)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def _write_meta(p: Path, meta: dict | None, rows: int | None) -> None:
    m = dict(meta or {})
    m.update({"fetched_at": pd.Timestamp.now(tz="UTC").isoformat(), "rows": rows, "file": p.name})
    _atomic_write(p.with_suffix(p.suffix + ".meta.json"), lambda t: Path(t).write_text(json.dumps(m, indent=1)))


def _cached(p: Path, fetch, read, write, ttl, meta, rows_of):
    missing = p.with_suffix(p.suffix + ".missing")
    if _fresh(p, ttl):
        return read(p)
    if _fresh(missing, MISSING_TTL):
        raise NotFound(f"(cache negativo) {p}")
    with FileLock(str(p) + ".lock", timeout=LOCK_TIMEOUT):
        if _fresh(p, ttl):  # otro proceso lo bajó mientras esperábamos
            return read(p)
        try:
            obj = fetch()
        except NotFound:
            missing.write_text(pd.Timestamp.now(tz="UTC").isoformat())
            raise
        _atomic_write(p, lambda t: write(obj, t))
        _write_meta(p, meta, rows_of(obj))
        if missing.exists():
            missing.unlink()
        return read(p)


def cached_frame(
    source: str,
    key: str,
    fetch: Callable[[], pd.DataFrame],
    *,
    ttl: float | None = None,
    meta: dict | None = None,
) -> pd.DataFrame:
    """Devuelve el DataFrame cacheado o lo baja con `fetch()` bajo lock.

    ttl=None => inmutable (p. ej. un mes cerrado de data.binance.vision).
    """
    return _cached(
        _path(source, key, "parquet"),
        fetch,
        pd.read_parquet,
        lambda df, t: df.to_parquet(t),
        ttl,
        meta,
        len,
    )


def cached_bytes(
    source: str,
    key: str,
    fetch: Callable[[], bytes],
    *,
    ttl: float | None = None,
    meta: dict | None = None,
    ext: str = "bin",
) -> bytes:
    return _cached(
        _path(source, key, ext),
        fetch,
        lambda p: p.read_bytes(),
        lambda b, t: Path(t).write_bytes(b),
        ttl,
        meta,
        lambda b: None,
    )


def cache_file(source: str, key: str, ext: str = "parquet") -> Path:
    """Ruta donde vive (o viviría) un objeto cacheado. Útil para inspección."""
    return _path(source, key, ext)
