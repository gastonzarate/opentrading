"""Hyperliquid: reconstrucción de posiciones por wallet desde userFillsByTime (método §4g L7), PROXY top-N.

- Universo: leaderboard público (stats-data.hyperliquid.xyz). Se elige por estado ACTUAL (accountValue y volumen mensual): sesgo de
  supervivencia declarado; la señal es agregada (concentración, apalancamiento) y no depende del PnL de cada wallet.
- userFillsByTime solo entrega las ~10.000 fills más recientes por cuenta: los wallets de alta frecuencia cubren horas, los direccionales
  meses. Cada fill trae `startPosition` (posición absoluta antes del fill) => la posición es exacta desde el primer fill; lo que no se
  mueve durante la ventana de cobertura no aparece (posición dormida sin ver).
- Posición después de cada fill = startPosition + (sz si side == 'B' else -sz). Índice = tiempo del fill (se conoce al ejecutarse).
Rate limit de la API: peso 1200/min por IP; userFillsByTime pesa 20 + 1 por cada 20 fills devueltos. Se espacian las llamadas.
"""
from __future__ import annotations

import json
import time

import pandas as pd
import requests

from ..align import data_end
from ..cache import cache_file, cached_frame
from ..http import HttpError, session
from .hyperliquid import URL, post

LEADERBOARD = "https://stats-data.hyperliquid.xyz/Mainnet/leaderboard"


def resolve_snapshot_date(snapshot_date=None) -> str:
    """Fecha del snapshot del leaderboard: parámetro explícito; si no, la fecha de OT_DATA_END; si no, hoy (UTC)."""
    if snapshot_date is not None:
        return pd.Timestamp(snapshot_date).strftime("%Y-%m-%d")
    end = data_end()
    if end is not None:
        return end.strftime("%Y-%m-%d")
    return pd.Timestamp.now(tz="UTC").strftime("%Y-%m-%d")


def leaderboard(snapshot_date=None) -> pd.DataFrame:
    """Leaderboard público de Hyperliquid. Es un snapshot EN VIVO (sin histórico): solo se puede bajar el de hoy.
    Para otra fecha tiene que existir en caché; si no, falla en vez de guardar el de hoy bajo otra fecha.
    La fecha usada queda en df.attrs["snapshot_date"]; registrarla con snapshot_source()."""
    d = resolve_snapshot_date(snapshot_date)
    key = f"leaderboard/{d}"
    today = pd.Timestamp.now(tz="UTC").strftime("%Y-%m-%d")
    if d != today and not cache_file("hl_wallets", key).exists():
        raise RuntimeError(f"no hay snapshot del leaderboard del {d} en caché y la API solo entrega el actual ({today}); "
                           "pasar snapshot_date de un snapshot cacheado o ajustar OT_DATA_END")

    def fetch():
        rows = session().get(LEADERBOARD, timeout=300).json()["leaderboardRows"]
        out = []
        for r in rows:
            w = dict(r["windowPerformances"])
            out.append({"address": r["ethAddress"], "account_value": float(r["accountValue"]),
                        "vlm_month": float(w["month"]["vlm"]), "pnl_month": float(w["month"]["pnl"]),
                        "vlm_all": float(w["allTime"]["vlm"]), "pnl_all": float(w["allTime"]["pnl"])})
        return pd.DataFrame(out).set_index("address")

    df = cached_frame("hl_wallets", key, fetch, ttl=None, meta={"url": LEADERBOARD, "snapshot_date": d})
    df.attrs["snapshot_date"] = d
    return df


def snapshot_source(snapshot_date=None) -> dict:
    """Entrada para data_sources del veredicto con la fecha del snapshot usado (no descarga nada)."""
    d = resolve_snapshot_date(snapshot_date)
    meta = cache_file("hl_wallets", f"leaderboard/{d}").with_suffix(".parquet.meta.json")
    fetched = json.loads(meta.read_text()).get("fetched_at") if meta.exists() else None
    return {"name": "Hyperliquid leaderboard (stats-data), snapshot único", "url": LEADERBOARD,
            "range": f"snapshot {d}" + (f" (descargado {fetched})" if fetched else " (no está en caché)"),
            "snapshot_date": d, "fetched_at": fetched,
            "notes": "snapshot único del leaderboard: sesgo de supervivencia (universo elegido por estado actual)"}


def fills(address: str, start_ms: int | None = None) -> pd.DataFrame:
    """Fills de una wallet desde start_ms (por defecto los últimos 150 días, para acotar el peso de la API), cacheadas."""
    if start_ms is None:
        start_ms = int((pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=150)).timestamp() * 1000)
    def fetch():
        rows, st = [], start_ms
        while True:
            d = None
            for wait in (1, 5, 20, 60, 120):
                try:
                    d = post({"type": "userFillsByTime", "user": address, "startTime": st, "aggregateByTime": False})
                    break
                except HttpError:
                    time.sleep(wait)
            if d is None:
                raise HttpError(f"HL userFillsByTime {address[:8]}: reintentos agotados")
            time.sleep(0.8)  # presupuesto de peso por minuto
            if not d:
                break
            rows += d
            if len(d) < 2000:
                break
            st = d[-1]["time"] + 1
        df = pd.DataFrame(rows)
        if df.empty:
            return pd.DataFrame({"coin": [], "px": [], "sz": [], "side": [], "start_position": []}, index=pd.DatetimeIndex([], tz="UTC", name="ts"))
        df["ts"] = pd.to_datetime(df["time"], unit="ms", utc=True).dt.as_unit("ns")
        df["px"], df["sz"], df["start_position"] = df["px"].astype(float), df["sz"].astype(float), df["startPosition"].astype(float)
        return df.set_index("ts")[["coin", "px", "sz", "side", "start_position"]].sort_index()

    return cached_frame("hl_wallets", f"fills/{address}", fetch, ttl=None, meta={"url": URL, "type": "userFillsByTime"})


def position_after(f: pd.DataFrame, coin: str) -> pd.Series:
    c = f[f["coin"] == coin]
    return c["start_position"] + c["sz"] * c["side"].map({"B": 1.0, "A": -1.0})
