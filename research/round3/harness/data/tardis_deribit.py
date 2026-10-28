"""Snapshots de la cadena completa de opciones de Deribit desde los dumps GRATIS de Tardis.dev
(primer día de cada mes). https://datasets.tardis.dev/v1/deribit/options_chain/YYYY/MM/01/OPTIONS.csv.gz

Cada archivo diario tiene ~40 MB gz con actualizaciones tick a tick de TODA la cadena (OI, IV, griegas).
Solo se baja el inicio del stream (~120 s tras las 00:00 UTC), suficiente para obtener la última actualización
de cada instrumento. Resultado = foto de las 00:02 UTC del día 1. `available_at` = instante máximo del snapshot.
Solo existen estos snapshots mensuales (días 2..31 devuelven 404 sin cuenta): es la única historia de
OI por strike gratis; no hay serie diaria.
"""
from __future__ import annotations

import io
import time
import zlib

import pandas as pd

from ..cache import cached_frame
from ..http import HttpError, NotFound, session

BASE = "https://datasets.tardis.dev/v1/deribit/options_chain"
WINDOW_S = 120


def _fetch(day: pd.Timestamp) -> pd.DataFrame:
    url = f"{BASE}/{day:%Y/%m/%d}/OPTIONS.csv.gz"
    for wait in (20, 60, 120, 240, 480, 0):
        r = session().get(url, stream=True, timeout=120)
        if r.status_code == 404:
            raise NotFound(url)
        if r.status_code != 429 or not wait:
            break
        ra = float(r.headers.get("retry-after", 0) or 0)
        r.close()
        if ra > 900:  # cuota diaria de transferencia agotada: no tiene sentido esperar
            raise HttpError(f"Tardis 429: cuota de transferencia anónima agotada, reintentar en {ra:.0f}s ({day:%Y-%m-%d})")
        time.sleep(wait)  # Tardis limita el ritmo de descargas anónimas
    r.raise_for_status()
    dec = zlib.decompressobj(16 + zlib.MAX_WBITS)
    buf, limit = b"", int((day + pd.Timedelta(seconds=WINDOW_S)).timestamp() * 1e6)
    header, got = None, []
    done = False
    tail = b""
    for chunk in r.iter_content(1 << 20):
        data = tail + dec.decompress(chunk)
        lines = data.split(b"\n")
        tail = lines.pop()
        if header is None:
            header = lines.pop(0).decode()
        got.append(b"\n".join(lines))
        # mirar el timestamp de la última línea completa (columna 3)
        if lines:
            try:
                if int(lines[-1].split(b",")[2]) > limit:
                    done = True
            except (ValueError, IndexError):
                pass
        if done:
            break
    r.close()
    df = pd.read_csv(io.StringIO(header + "\n" + b"\n".join(got).decode()))
    df = df[df["timestamp"] <= limit]
    df = df.sort_values("timestamp").groupby("symbol", as_index=False).last()
    df["ts"] = pd.to_datetime(df["timestamp"], unit="us", utc=True).dt.as_unit("ns")
    df["expiration"] = pd.to_datetime(df["expiration"], unit="us", utc=True).dt.as_unit("ns")
    df["snapshot_at"] = df["ts"].max()
    return df.drop(columns=["exchange", "local_timestamp", "timestamp"]).set_index("ts").sort_index()


def snapshot(day) -> pd.DataFrame:
    day = pd.Timestamp(day)
    day = (day.tz_localize("UTC") if day.tzinfo is None else day.tz_convert("UTC")).normalize()
    return cached_frame("tardis_deribit", f"options_chain/{day:%Y-%m-%d}", lambda: _fetch(day), ttl=None,
                        meta={"url": f"{BASE}/{day:%Y/%m/%d}/OPTIONS.csv.gz"})


def all_snapshots(start="2019-04-01", end=None) -> dict:
    end = end or pd.Timestamp.now(tz="UTC").strftime("%Y-%m-%d")
    out = {}
    for d in pd.date_range(start, end, freq="MS"):
        try:
            out[d] = snapshot(d)
        except NotFound:
            pass
        except HttpError as e:  # cuota agotada: devolver lo que haya en caché, avisando
            print(f"[tardis_deribit] {e}", flush=True)
            break
    return out


if __name__ == "__main__":
    import sys

    for d in pd.date_range(sys.argv[1] if len(sys.argv) > 1 else "2019-04-01", pd.Timestamp.now().strftime("%Y-%m-%d"), freq="MS"):
        try:
            s = snapshot(d)
            print(d.date(), len(s), s.index.max(), flush=True)
            time.sleep(8)
        except NotFound:
            print(d.date(), "404", flush=True)
