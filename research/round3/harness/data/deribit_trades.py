"""Historial de TRADES de opciones de Deribit (history.deribit.com, API pública sin key).

Cada trade trae precio, iv, mark_price, index_price, amount, direction. Permite reconstruir volumen put/call,
IV ATM por vencimiento (term structure) y un proxy de OI por strike (volumen acumulado).
NO es OI real: la API pública no expone OI histórico por strike.
Caché: un parquet por día y moneda en data/deribit_trades/<CUR>/YYYY-MM-DD.parquet (días cerrados permanentes).
Índice = timestamp del trade (instante en que se conoce).
Uso en lote: python -m harness.data.deribit_trades BTC 2019-03-30 [fin]
"""
from __future__ import annotations

import sys

import pandas as pd

from ..cache import cached_frame
from ..http import get_json

URL = "https://history.deribit.com/api/v2/public/get_last_trades_by_currency_and_time"
COLS = ["instrument_name", "price", "mark_price", "iv", "index_price", "amount", "direction"]


def _fetch_day(currency: str, day: pd.Timestamp) -> pd.DataFrame:
    lo = int(day.timestamp() * 1000)
    hi = lo + 86_400_000 - 1
    rows = []
    while lo <= hi:
        j = get_json(URL, {"currency": currency, "kind": "option", "start_timestamp": lo, "end_timestamp": hi,
                           "count": 10000, "sorting": "asc"})
        res = j["result"]
        tr = res["trades"]
        rows.extend(tr)
        if not res.get("has_more") or not tr:
            break
        last = tr[-1]["timestamp"]
        # evitar perder trades del mismo ms: retroceder 1 ms y deduplicar por trade_id
        lo = last
    df = pd.DataFrame(rows)
    if df.empty:
        return pd.DataFrame({c: [] for c in COLS}, index=pd.DatetimeIndex([], tz="UTC", name="ts"))
    df = df.drop_duplicates("trade_id").sort_values(["timestamp", "trade_seq"] if "trade_seq" in df else "timestamp")
    df["ts"] = pd.to_datetime(df["timestamp"], unit="ms", utc=True).dt.as_unit("ns")
    df = df.set_index("ts")[COLS]
    for c in ["price", "mark_price", "iv", "index_price", "amount"]:
        df[c] = df[c].astype(float)
    return df


def day(currency: str, d) -> pd.DataFrame:
    d = pd.Timestamp(d)
    d = (d.tz_localize("UTC") if d.tzinfo is None else d.tz_convert("UTC")).normalize()
    closed = d < pd.Timestamp.now(tz="UTC").normalize()
    return cached_frame("deribit_trades", f"{currency}/{d:%Y-%m-%d}", lambda: _fetch_day(currency, d),
                        ttl=None if closed else 1800.0, meta={"url": URL})


def range_(currency: str, start, end) -> pd.DataFrame:
    parts = [day(currency, d) for d in pd.date_range(start, end, freq="D")]
    parts = [p for p in parts if len(p)]
    return pd.concat(parts) if parts else pd.DataFrame()


if __name__ == "__main__":
    cur, start = sys.argv[1], sys.argv[2]
    end = sys.argv[3] if len(sys.argv) > 3 else (pd.Timestamp.now(tz="UTC").normalize() - pd.Timedelta(days=1)).strftime("%Y-%m-%d")
    for d in pd.date_range(start, end, freq="D"):
        n = len(day(cur, d))
        if d.day == 1:
            print(cur, d.date(), n, flush=True)
