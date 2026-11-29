"""Logs de contratos EVM vía RPC público de archivo (rpc.mevblocker.io; sin key) + mapa bloque -> tiempo.

- `get_logs(address, topic0, from_block, to_block)`: baja logs en tramos adaptativos (parte el rango si el nodo responde que
  la respuesta es demasiado grande) y cachea el resultado completo.
- `block_times(blocks)`: tiempo UTC por interpolación lineal entre anclas (eth_getBlockByNumber cada 50 000 bloques, cacheadas);
  error típico < 1 min post-merge y de pocos minutos antes. Suficiente para señales diarias.
Todos los accesos son de lectura. Este RPC no es un servicio garantizado: si falla, el test queda en espera.
"""
from __future__ import annotations

import time

import numpy as np
import pandas as pd
import requests

from ..cache import cached_frame

RPC = "https://rpc.mevblocker.io"


def _call(method, params, retries=10):
    for i in range(retries):
        try:
            r = requests.post(RPC, json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params}, timeout=120).json()
            if "error" in r and "temporarily" in str(r["error"]):  # límite de tasa/servicio intermitente
                time.sleep(min(30.0, 3.0 * (i + 1))); continue
            return r
        except Exception:  # noqa: BLE001
            time.sleep(min(30.0, 2.0 * (i + 1)))
    raise RuntimeError(f"RPC {method} falló")


def head_block() -> int:
    return int(_call("eth_blockNumber", [])["result"], 16)


def _logs(address, topic0, a, b, out):
    r = _call("eth_getLogs", [{"fromBlock": hex(a), "toBlock": hex(b), "address": address, "topics": [topic0]}])
    if "error" in r:
        if b - a < 2000:
            raise RuntimeError(r["error"])
        mid = (a + b) // 2
        _logs(address, topic0, a, mid, out)
        _logs(address, topic0, mid + 1, b, out)
    else:
        out.extend(r["result"])


def _chunk(address: str, topic0: str, a: int, b: int) -> pd.DataFrame:
    def fetch():
        out: list = []
        _logs(address, topic0, a, b, out)
        df = pd.DataFrame([{"block": int(x["blockNumber"], 16), "log_index": int(x["logIndex"], 16), "tx": x["transactionHash"], "topics": ",".join(x["topics"][1:]), "data": x["data"]} for x in out])
        if df.empty:
            return pd.DataFrame({"block": pd.Series(dtype="int64"), "log_index": pd.Series(dtype="int64"), "tx": pd.Series(dtype="object"), "topics": pd.Series(dtype="object"), "data": pd.Series(dtype="object")})
        return df

    # los tramos cerrados (bloques viejos) se guardan para siempre: la descarga es reanudable
    return cached_frame("evm_logs", f"chunks/{address.lower()}/{topic0[:10]}/{a}-{b}", fetch, ttl=None, meta={"url": RPC, "address": address, "topic0": topic0, "from_block": a, "to_block": b})


def get_logs(address: str, topic0: str, from_block: int, to_block: int | None = None, step: int = 250_000) -> pd.DataFrame:
    """Logs [from_block, to_block] en tramos de `step` bloques alineados (cada tramo se cachea por separado -> reanudable)."""
    to_block = to_block or head_block() - 64
    parts, a = [], (from_block // step) * step
    while a <= to_block:
        b = a + step - 1
        lo, hi = max(a, from_block), min(b, to_block)
        if lo == a and hi == b:
            c = _chunk(address, topic0, a, b)
        else:  # tramo parcial: sin caché propia
            out: list = []
            _logs(address, topic0, lo, hi, out)
            c = pd.DataFrame([{"block": int(x["blockNumber"], 16), "log_index": int(x["logIndex"], 16), "tx": x["transactionHash"], "topics": ",".join(x["topics"][1:]), "data": x["data"]} for x in out])
        print(f"[evm_logs] {address[:8]} {topic0[:8]} tramo {a} ({len(c)} logs)", flush=True)
        parts.append(c)
        a += step
        time.sleep(0.2)
    df = pd.concat([p for p in parts if len(p)], ignore_index=True) if any(len(p) for p in parts) else pd.DataFrame(columns=["block", "log_index", "tx", "topics", "data"])
    return df.drop_duplicates(["tx", "log_index"]).sort_values(["block", "log_index"]).reset_index(drop=True)


def _anchors(lo: int, hi: int, every: int = 50_000) -> pd.Series:
    def fetch():
        rows = []
        for b in list(range(lo, hi, every)) + [hi]:
            r = _call("eth_getBlockByNumber", [hex(b), False])["result"]
            rows.append({"block": b, "ts": pd.to_datetime(int(r["timestamp"], 16), unit="s", utc=True)})
        return pd.DataFrame(rows)

    return cached_frame("evm_logs", f"anchors/{lo}-{hi}-{every}", fetch, ttl=12 * 3600.0, meta={"url": RPC})


def block_times(blocks: pd.Series, lo: int, hi: int) -> pd.DatetimeIndex:
    a = _anchors(lo, hi)
    ts = pd.to_datetime(a["ts"], utc=True).dt.as_unit("ns").astype("int64").to_numpy()
    t = np.interp(blocks.to_numpy(dtype=float), a["block"].to_numpy(dtype=float), ts.astype(float))
    return pd.DatetimeIndex(pd.to_datetime(t.astype("int64"), unit="ns", utc=True)).as_unit("ns")
