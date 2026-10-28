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

from ..cache import cached_frame
from ..http import HttpError, session
from .hyperliquid import URL, post

LEADERBOARD = "https://stats-data.hyperliquid.xyz/Mainnet/leaderboard"


def leaderboard() -> pd.DataFrame:
    def fetch():
        rows = session().get(LEADERBOARD, timeout=300).json()["leaderboardRows"]
        out = []
        for r in rows:
            w = dict(r["windowPerformances"])
            out.append({"address": r["ethAddress"], "account_value": float(r["accountValue"]),
                        "vlm_month": float(w["month"]["vlm"]), "pnl_month": float(w["month"]["pnl"]),
                        "vlm_all": float(w["allTime"]["vlm"]), "pnl_all": float(w["allTime"]["pnl"])})
        return pd.DataFrame(out).set_index("address")

    return cached_frame("hl_wallets", f"leaderboard/{pd.Timestamp.now(tz='UTC'):%Y-%m-%d}", fetch, ttl=None,
                        meta={"url": LEADERBOARD})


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
