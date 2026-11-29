"""On-chain (T4): JSON-RPC público con paginado por rango de bloques y BigQuery con tope y ledger.

- `get_logs(address, topic0, start, end, key)`: eth_getLogs paginado, cacheado por tramos de
  `CHUNK_BLOCKS` bloques. Parte el rango solo si el nodo rechaza por límite de rango/resultados.
- `call_at(...)`, `block_time(...)`: lecturas puntuales (eth_call histórico, timestamps).
- `bq_query(sql, hid, ...)`: dry-run obligatorio, `maximum_bytes_billed`, ledger en
  ~/.cache/opentrading-research/bq-ledger.csv. Credenciales solo por GOOGLE_APPLICATION_CREDENTIALS.
- `eth_blocks()`: number/timestamp/base_fee_per_gas de crypto_ethereum.blocks (desde Londres).

Causalidad: el índice de cada log es el timestamp de su bloque (`available_at` = bloque minado).
"""
from __future__ import annotations

import csv
import itertools
import logging
import os
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import requests

from ..cache import cached_frame
from ..paths import CACHE_ROOT

log = logging.getLogger("harness.chain")

ETH_RPCS = ["https://rpc.mevblocker.io", "https://gateway.tenderly.co/public/mainnet"]
CHUNK_BLOCKS = 500_000
LEDGER = CACHE_ROOT / "bq-ledger.csv"
TESTER = "T4"
MIN_GAP = {"https://arb1.arbitrum.io/rpc": 0.7}
_rr = itertools.count()
_lock = threading.Lock()
_last = {}


class RpcError(Exception):
    pass


def _post(url: str, payload, timeout=60):
    with _lock:
        w = _last.get(url, 0) + MIN_GAP.get(url, 0.12) - time.monotonic()
        if w > 0:
            time.sleep(w)
        _last[url] = time.monotonic()
    return requests.post(url, json=payload, timeout=timeout)


def rpc(method: str, params: list, rpcs: list[str] | None = None, retries: int = 12):
    rpcs = rpcs or ETH_RPCS
    delay, last = 1.0, None
    for a in range(retries):
        url = rpcs[next(_rr) % len(rpcs)]
        try:
            r = _post(url, {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).json()
        except Exception as e:  # noqa: BLE001
            last = f"{type(e).__name__}"
            time.sleep(delay); delay = min(delay * 2, 30); continue
        if "error" in r:
            msg = str(r["error"])
            ml = msg.lower()
            if any(k in ml for k in ("range", "limit", "more than", "exceed", "10000", "response size")) \
                    and not any(k in ml for k in ("rate", "429", "too many requests")):
                raise RpcError("RANGE:" + msg[:200])
            last = msg[:160]
            time.sleep(delay); delay = min(delay * 2, 60); continue
        return r["result"]
    raise RpcError(f"{method} agotó reintentos: {last}")


def _logs_range(address, topics, a, b, rpcs):
    flt = {"fromBlock": hex(a), "toBlock": hex(b), "topics": topics}
    if address:
        flt["address"] = address
    try:
        return rpc("eth_getLogs", [flt], rpcs)
    except RpcError as e:
        if not str(e).startswith("RANGE") or b <= a:
            raise
        m = (a + b) // 2
        return _logs_range(address, topics, a, m, rpcs) + _logs_range(address, topics, m + 1, b, rpcs)


def head_block(rpcs=None) -> int:
    return int(rpc("eth_blockNumber", [], rpcs), 16)


def _to_df(logs: list[dict]) -> pd.DataFrame:
    rows = []
    for l in logs:
        t = l["topics"] + [None] * (4 - len(l["topics"]))
        rows.append((int(l["blockNumber"], 16), int(l["logIndex"], 16), l["address"].lower(), t[0], t[1], t[2], t[3],
                     l["data"], l["transactionHash"]))
    df = pd.DataFrame(rows, columns=["block", "log_index", "address", "t0", "t1", "t2", "t3", "data", "tx"])
    return df.astype({"block": "int64", "log_index": "int64"})


def get_logs(address, topic0, start: int, end: int | None = None, key: str = "", topics_extra=(), rpcs=None,
             sub_chunk: int = 100_000) -> pd.DataFrame:
    """Logs [start, end] (bloques). `key` identifica la consulta en la caché (única por address+topics)."""
    head = head_block(rpcs)
    end = min(end or head, head)
    topics = [topic0, *topics_extra] if topic0 else list(topics_extra)
    out = []
    c0 = (start // CHUNK_BLOCKS) * CHUNK_BLOCKS
    for cs in range(c0, end + 1, CHUNK_BLOCKS):
        ce = cs + CHUNK_BLOCKS - 1
        a, b = max(cs, start), min(ce, end)
        closed = ce < head - 200

        def fetch(a=cs, b=min(ce, end)):
            res = []
            for s in range(a, b + 1, sub_chunk):
                res += _logs_range(address, topics, s, min(s + sub_chunk - 1, b), rpcs)
            return _to_df(res)
        df = cached_frame("eth_logs", f"{key}/{cs}", fetch, ttl=None if closed else 3600,
                          meta={"url": "eth_getLogs " + ",".join(ETH_RPCS), "address": str(address), "topics": str(topics)})
        out.append(df[(df.block >= a) & (df.block <= b)])
    return pd.concat(out, ignore_index=True) if out else _to_df([])


def hex_words(data: str) -> list[int]:
    d = data[2:]
    return [int(d[i:i + 64], 16) for i in range(0, len(d), 64)]


def signed(x: int) -> int:
    return x - (1 << 256) if x >= 1 << 255 else x


def topic_addr(t: str) -> str:
    return "0x" + t[-40:]


# ------------------------------------------------------------------ BigQuery
def _ledger(hid: str, gb: float, note: str, dry_gb: float = 0.0, job_id: str = ""):
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    new = not LEDGER.exists()
    with open(LEDGER, "a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["date", "tester", "id", "gb", "dry_run_gb", "cache_hit", "job_id", "note"])
        w.writerow([datetime.now(timezone.utc).isoformat(timespec="seconds"), TESTER, hid, round(gb, 4), round(dry_gb, 4),
                    False, job_id, note])


def bq_query(sql: str, hid: str, key: str, max_gb: float = 20.0) -> pd.DataFrame:
    """Dry-run -> si > max_gb aborta; ejecuta con maximum_bytes_billed; cachea el resultado en parquet."""
    def fetch():
        from google.cloud import bigquery
        assert os.environ.get("GOOGLE_APPLICATION_CREDENTIALS"), "falta GOOGLE_APPLICATION_CREDENTIALS"
        c = bigquery.Client()
        dry = c.query(sql, job_config=bigquery.QueryJobConfig(dry_run=True, use_query_cache=False))
        gb = dry.total_bytes_processed / 1e9
        if gb > max_gb:
            raise RuntimeError(f"dry-run {gb:.1f} GB > tope {max_gb} GB; no se ejecuta")
        job = c.query(sql, job_config=bigquery.QueryJobConfig(maximum_bytes_billed=int(max_gb * 1e9) + 1))
        df = job.to_dataframe()
        _ledger(hid, (job.total_bytes_billed or 0) / 1e9, key, dry_gb=gb, job_id=job.job_id)
        return df
    return cached_frame("bq", key, fetch, ttl=None, meta={"url": "https://console.cloud.google.com/bigquery?p=bigquery-public-data&d=crypto_ethereum", "sql": sql[:500]})


def eth_blocks() -> pd.DataFrame:
    """Bloques post-Londres: index=block number, columnas ts (UTC, = available_at) y base_fee (wei)."""
    sql = ("select number, timestamp as ts, base_fee_per_gas as base_fee "
           "from `bigquery-public-data.crypto_ethereum.blocks` where timestamp >= '2021-08-05' order by number")
    df = bq_query(sql, "K4-17/18", "eth_blocks_2021-08", max_gb=2.0)
    df["ts"] = pd.to_datetime(df["ts"], utc=True)
    return df.set_index("number")


def block_ts(blocks: pd.Series | list[int]) -> pd.Series:
    """Timestamp UTC de cada número de bloque (>= London) usando eth_blocks()."""
    b = eth_blocks()
    s = pd.Series(blocks)
    return pd.Series(b["ts"].reindex(s.values).array, index=s.index)


# ------------------------------------------------------------------ helpers de mercado
def daily_basefee() -> pd.DataFrame:
    """baseFee diario (gwei): mean/median/p10/p90 y n bloques. Índice = fin del día UTC (= available_at)."""
    b = eth_blocks().dropna(subset=["base_fee"])
    g = (b["base_fee"].astype("float64") / 1e9).groupby(b["ts"].dt.floor("D"))
    d = pd.DataFrame({"mean": g.mean(), "median": g.median(), "p10": g.quantile(0.1), "p90": g.quantile(0.9),
                      "n": g.size()})
    d.index = d.index + pd.Timedelta("1D")
    return d[d["n"] > 5000]  # días completos (~7200 bloques)


ALTS = ["ETHUSDT", "BNBUSDT", "XRPUSDT", "ADAUSDT", "DOGEUSDT", "SOLUSDT", "LINKUSDT", "AVAXUSDT"]


def alt_minus_btc(interval: str = "1d", alts=ALTS) -> pd.Series:
    """Índice sintético (close) de canasta equiponderada de alts menos BTC (retornos log). Causal."""
    from . import binance
    btc = binance.klines("BTCUSDT", interval, "spot")["close"]
    rets = {}
    for s in alts:
        try:
            rets[s] = binance.klines(s, interval, "spot")["close"].pipe(lambda x: x.apply("log").diff())
        except Exception as e:  # noqa: BLE001
            log.warning("sin %s: %s", s, e)
    r = pd.DataFrame(rets).reindex(btc.index).mean(axis=1) - btc.apply("log").diff()
    return r.fillna(0).cumsum().apply("exp").rename("alts_minus_btc")


def topic(sig: str) -> str:
    """topic0 = keccak256(firma del evento)."""
    from Crypto.Hash import keccak
    return "0x" + keccak.new(digest_bits=256, data=sig.encode()).hexdigest()


# ------------------------------------------------------------------ Aave V3 (Ethereum mainnet)
AAVE_V3_POOL = "0x87870Bca3F3fD6335C3F4ce8392D69350B4fA4E2"
AAVE_V3_FIRST_BLOCK = 16_291_127
TOKENS = {  # address -> (symbol, decimals, USD proxy: 'usd' | par de Binance | ('ETH', ratio))
    "0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48": ("USDC", 6, "usd"),
    "0xdac17f958d2ee523a2206206994597c13d831ec7": ("USDT", 6, "usd"),
    "0x6b175474e89094c44da98b954eedeac495271d0f": ("DAI", 18, "usd"),
    "0x40d16fc0246ad3160ccc09b8d0d3a2cd28ae6c2f": ("GHO", 18, "usd"),
    "0x4c9edd5852cd905f086c759e8383e09bff1e68b3": ("USDe", 18, "usd"),
    "0x853d955acef822db058eb8505911ed77f175b99e": ("FRAX", 18, "usd"),
    "0xc02aaa39b223fe8d0a0e5c4f27ead9083c756cc2": ("WETH", 18, "ETHUSDT"),
    "0x2260fac5e5542a773aa44fbcfedf7c193bc2c599": ("WBTC", 8, "BTCUSDT"),
    "0x7f39c581f595b53c5cb19bd0b3f8da6c935e2ca0": ("wstETH", 18, "ETHUSDT*1.15"),
    "0x514910771af9ca656af840dff83e8264ecf986ca": ("LINK", 18, "LINKUSDT"),
}


def aave_liquidations() -> pd.DataFrame:
    """LiquidationCall del pool Aave V3 mainnet. Índice = timestamp del bloque (available_at)."""
    T = topic("LiquidationCall(address,address,address,uint256,uint256,address,bool)")
    lg = get_logs(AAVE_V3_POOL, T, AAVE_V3_FIRST_BLOCK, None, "aave3_liquidationcall")
    w = lg["data"].map(hex_words)
    lg["debt_to_cover"] = w.map(lambda x: x[0])
    lg["collateral_amt"] = w.map(lambda x: x[1])
    lg["collateral"] = lg["t1"].map(topic_addr)
    lg["debt"] = lg["t2"].map(topic_addr)
    lg["user"] = lg["t3"].map(topic_addr)
    lg["ts"] = block_ts(lg["block"]).array
    return lg.dropna(subset=["ts"]).set_index("ts").sort_index()


def usd_value(df: pd.DataFrame, col: str, token_col: str, prices: dict[str, pd.Series]) -> pd.Series:
    """USD aproximado de cantidades `col` del token `token_col` en el momento del evento (df indexado por ts).
    prices: {'ETHUSDT': close 1h, 'BTCUSDT': ..., 'LINKUSDT': ...}. Tokens desconocidos -> NaN."""
    out = pd.Series(np.nan, index=df.index, dtype="float64")
    for addr, (sym, dec, proxy) in TOKENS.items():
        m = (df[token_col] == addr).to_numpy()
        if not m.any():
            continue
        amt = df.loc[m, col].astype("float64") / 10 ** dec
        if proxy == "usd":
            out[m] = amt
            continue
        ratio = 1.0
        if "*" in proxy:
            proxy, r = proxy.split("*"); ratio = float(r)
        p = prices[proxy].reindex(df.index[m], method="ffill")
        out[m] = amt.to_numpy() * p.to_numpy() * ratio
    return out


# ------------------------------------------------------------------ eth_call histórico en lote
BATCH_RPC = "https://rpc.mevblocker.io"


def eth_call_batch(calls: list[tuple[str, str, int]], batch: int = 100, url: str = BATCH_RPC) -> list[str | None]:
    """calls = [(to, data, block)] -> lista de resultados hex (None si revierte/ no existe aún)."""
    out: list[str | None] = []
    for i in range(0, len(calls), batch):
        part = calls[i:i + batch]
        payload = [{"jsonrpc": "2.0", "id": k, "method": "eth_call", "params": [{"to": t, "data": d}, hex(b)]}
                   for k, (t, d, b) in enumerate(part)]
        delay = 1.0
        for a in range(8):
            try:
                r = _post(url, payload, timeout=120)
                j = r.json()
                if isinstance(j, dict) or r.status_code == 429:
                    raise RpcError(str(j)[:100])
                break
            except Exception:  # noqa: BLE001
                time.sleep(delay); delay = min(delay * 2, 30)
        else:
            raise RpcError("eth_call_batch agotó reintentos")
        res = {x["id"]: x.get("result") for x in j}
        out += [res.get(k) for k in range(len(part))]
    return out


def sample_blocks(freq: str = "4h", start: str = "2021-08-06", end: str | None = None) -> pd.DataFrame:
    """Último bloque minado en o antes de cada marca de `freq`. Columnas: block, ts_block (available_at)."""
    b = eth_blocks()
    end_ts = pd.Timestamp(end, tz="UTC") if end else b["ts"].iloc[-1]
    grid = pd.date_range(pd.Timestamp(start, tz="UTC"), end_ts, freq=freq)
    ts = b["ts"]
    pos = ts.searchsorted(grid, side="right") - 1
    pos = pos[pos >= 0]
    return pd.DataFrame({"block": b.index.to_numpy()[pos], "ts_block": ts.iloc[pos].array}, index=grid[-len(pos):])


def call_series(key: str, to: str, data: str, freq: str = "4h", start: str = "2023-01-05", end: str | None = None) -> pd.DataFrame:
    """Resultado crudo (hex) de eth_call(to, data) muestreado en la grilla `freq`. Index = grilla (instante en que se conoce)."""
    def fetch():
        sb = sample_blocks(freq, start, end)
        res = eth_call_batch([(to, data, int(b)) for b in sb["block"]])
        df = sb.copy(); df["raw"] = res
        return df
    return cached_frame("eth_call", f"{key}_{freq}_{start}", fetch, ttl=86400 * 3650,
                        meta={"url": BATCH_RPC, "to": to, "data": data})


def word(raw: str | None, i: int, signed_: bool = False) -> float:
    if not isinstance(raw, str) or len(raw) < 2 + 64 * (i + 1):
        return float("nan")
    v = int(raw[2 + 64 * i: 2 + 64 * (i + 1)], 16)
    return float(signed(v) if signed_ else v)


AAVE_ADDR_PROVIDER = "0x2f39d218133AFaB8F2B819B1066c7E434Ad94E9e"
AAVE_ASSETS = {"USDC": "a0b86991c6218b36c1d19d4a2e9eb0ce3606eb48", "USDT": "dac17f958d2ee523a2206206994597c13d831ec7",
               "WETH": "c02aaa39b223fe8d0a0e5c4f27ead9083c756cc2", "DAI": "6b175474e89094c44da98b954eedeac495271d0f",
               "wstETH": "7f39c581f595b53c5cb19bd0b3f8da6c935e2ca0"}


def aave_reserve_series(sym: str, freq: str = "4h", start: str = "2023-01-05") -> pd.DataFrame:
    """Aave V3 mainnet, estado del reserve en la grilla: supply_rate, variable_borrow_rate (APR, ray/1e27),
    utilization = totalVariableDebt/totalAToken, total_atoken (unidades del token). Index = grilla (conocido en el bloque)."""
    asset = AAVE_ASSETS[sym]
    data = "0x35ea6a75" + "0" * 24 + asset
    dec = next(v[1] for k, v in TOKENS.items() if k.endswith(asset))

    def fetch():
        sb = sample_blocks(freq, start)
        prov = eth_call_batch([(AAVE_ADDR_PROVIDER, topic("getPoolDataProvider()")[:10], int(b)) for b in sb["block"]])
        calls, ok = [], []
        for p, b in zip(prov, sb["block"]):
            ok.append(bool(p))
            calls.append(("0x" + p[-40:] if p else AAVE_ADDR_PROVIDER, data, int(b)))
        res = eth_call_batch(calls)
        df = sb.copy()
        df["raw"] = [r if o else None for r, o in zip(res, ok)]
        return df
    df = cached_frame("eth_call", f"aave3_reserve_{sym}_{freq}_{start}", fetch, ttl=86400 * 3650,
                      meta={"url": "Aave V3 PoolDataProvider.getReserveData via " + BATCH_RPC})
    out = pd.DataFrame(index=df.index)
    out["total_atoken"] = df["raw"].map(lambda r: word(r, 2)) / 10 ** dec
    out["total_var_debt"] = df["raw"].map(lambda r: word(r, 4)) / 10 ** dec
    out["supply_rate"] = df["raw"].map(lambda r: word(r, 5)) / 1e27
    out["variable_borrow_rate"] = df["raw"].map(lambda r: word(r, 6)) / 1e27
    out["utilization"] = out["total_var_debt"] / out["total_atoken"]
    return out.dropna()


# ------------------------------------------------------------------ Chainlink (proxy.latestRoundData)
CHAINLINK = {  # proxy en Ethereum mainnet, decimales
    "ETH/USD": ("0x5f4eC3Df9cbd43714FE2740f5E3616155c5b8419", 8),
    "BTC/USD": ("0xF4030086522a5bEEa4988F8cA5B36dbC97BeE88c", 8),
    "stETH/ETH": ("0x86392dC19c0b719886221c78AB11eb8Cf5c52812", 18),
    "stETH/USD": ("0xCfE54B5cD566aB89272946F602D76Ea879CAb4a8", 8),
}


def chainlink_series(feed: str, freq: str = "1h", start: str = "2021-08-06") -> pd.DataFrame:
    """Estado de un feed Chainlink en cada marca de la grilla: price, updated_at (UTC), age (s desde el último update).
    Index = grilla. Se conoce en el último bloque <= marca."""
    proxy, dec = CHAINLINK[feed]
    raw = call_series(f"chainlink_{feed.replace('/', '_')}", proxy, "0xfeaf968c", freq, start)
    out = pd.DataFrame(index=raw.index)
    out["price"] = raw["raw"].map(lambda r: word(r, 1)) / 10 ** dec
    upd = raw["raw"].map(lambda r: word(r, 3))
    out["updated_at"] = pd.to_datetime(upd, unit="s", utc=True)
    out["age_s"] = (raw["ts_block"] - out["updated_at"]).dt.total_seconds()
    out["round_id"] = raw["raw"].map(lambda r: word(r, 0))
    return out.dropna(subset=["price"])


# ------------------------------------------------------------------ Lido withdrawal queue
LIDO_WQ = "0x889edC2eDab5f40e902b864aD4d7AdE8E412F9B1"
LIDO_WQ_FIRST_BLOCK = 17_150_000


def lido_withdrawals() -> tuple[pd.DataFrame, pd.DataFrame]:
    """(requests, finalizations) indexados por timestamp de bloque.
    requests: eth (stETH pedido, ~ETH), shares; finalizations: eth_locked, from_id, to_id."""
    tr = topic("WithdrawalRequested(uint256,address,address,uint256,uint256)")
    tf = topic("WithdrawalsFinalized(uint256,uint256,uint256,uint256,uint256)")
    rq = get_logs(LIDO_WQ, tr, LIDO_WQ_FIRST_BLOCK, None, "lido_wq_requested")
    fn = get_logs(LIDO_WQ, tf, LIDO_WQ_FIRST_BLOCK, None, "lido_wq_finalized")
    w = rq["data"].map(hex_words)
    rq["eth"] = w.map(lambda x: x[0]) / 1e18
    rq["shares"] = w.map(lambda x: x[1]) / 1e18
    rq["id"] = rq["t1"].map(lambda t: int(t, 16))
    w = fn["data"].map(hex_words)
    fn["eth_locked"] = w.map(lambda x: x[0]) / 1e18
    fn["from_id"] = fn["t1"].map(lambda t: int(t, 16)); fn["to_id"] = fn["t2"].map(lambda t: int(t, 16))
    for d in (rq, fn):
        d["ts"] = block_ts(d["block"]).array
    return rq.dropna(subset=["ts"]).set_index("ts").sort_index(), fn.dropna(subset=["ts"]).set_index("ts").sort_index()


def rpc_batch(method: str, params_list: list[list], batch: int = 100, url: str = BATCH_RPC) -> list:
    out: list = []
    for i in range(0, len(params_list), batch):
        part = params_list[i:i + batch]
        payload = [{"jsonrpc": "2.0", "id": k, "method": method, "params": p} for k, p in enumerate(part)]
        delay = 1.0
        for a in range(8):
            try:
                r = _post(url, payload, timeout=120); j = r.json()
                if isinstance(j, dict) or r.status_code == 429:
                    raise RpcError(str(j)[:100])
                break
            except Exception:  # noqa: BLE001
                time.sleep(delay); delay = min(delay * 2, 30)
        else:
            raise RpcError("rpc_batch agotó reintentos")
        res = {x["id"]: x.get("result") for x in j}
        out += [res.get(k) for k in range(len(part))]
    return out


L1_BRIDGES = {  # escrow de ETH en L1
    "arbitrum": ["0x8315177aB297bA92A06054cE80a67Ed4DBd7ed3a"],
    "optimism": ["0xbEb5Fc579115071764c7423A4f12eDde41f106Ed", "0x322b47FF1fa8d5611f761e3E275c45B71B294d43"],  # OptimismPortal + ETHLockbox
    "base": ["0x49048044D57e1C92A77f79988d21Fa8fAF74E97e"],
}


def eth_balance_series(name: str, addrs: list[str], freq: str = "6h", start: str = "2022-09-01") -> pd.Series:
    """Suma de ETH (wei/1e18) de `addrs` en la grilla. Index = grilla (se conoce en el último bloque <= marca)."""
    def fetch():
        sb = sample_blocks(freq, start)
        tot = np.zeros(len(sb))
        for a in addrs:
            res = rpc_batch("eth_getBalance", [[a, hex(int(b))] for b in sb["block"]])
            tot += np.array([int(r, 16) / 1e18 if isinstance(r, str) else np.nan for r in res])
        df = sb.copy(); df["eth"] = tot
        return df
    df = cached_frame("eth_balance", f"{name}_{freq}_{start}", fetch, ttl=86400 * 3650, meta={"url": BATCH_RPC, "addrs": ",".join(addrs)})
    return df["eth"]


# ------------------------------------------------------------------ Arbitrum One: retiros L2->L1 (ArbSys)
ARB_RPC = ["https://arb1.arbitrum.io/rpc"]
ARBSYS = "0x0000000000000000000000000000000000000064"
ARB_NITRO_BLOCK = 22_207_817


def arb_withdrawals() -> pd.DataFrame:
    """L2ToL1Tx de ArbSys (retiros iniciados en Arbitrum One). Índice = timestamp L2 del evento (available_at).
    callvalue_eth = ETH enviado en el retiro (puede ser 0 para mensajes)."""
    T = topic("L2ToL1Tx(address,address,uint256,uint256,uint256,uint256,uint256,uint256,bytes)")
    lg = get_logs(ARBSYS, T, ARB_NITRO_BLOCK, None, "arb_l2tol1tx", rpcs=ARB_RPC, sub_chunk=100_000)
    w = lg["data"].map(hex_words)
    lg["ts"] = pd.to_datetime(w.map(lambda x: x[3]), unit="s", utc=True)
    lg["callvalue_eth"] = (w.map(lambda x: x[4]) / 1e18).astype("float64")
    lg["dest"] = lg["t1"].map(topic_addr)
    return lg.set_index("ts").sort_index()


def aave_borrows() -> pd.DataFrame:
    """Borrow del pool Aave V3 mainnet (deuda a nombre de onBehalfOf). Índice = ts del bloque."""
    T = topic("Borrow(address,address,address,uint256,uint8,uint256,uint16)")
    lg = get_logs(AAVE_V3_POOL, T, AAVE_V3_FIRST_BLOCK, None, "aave3_borrow")
    w = lg["data"].map(hex_words)
    lg["amount"] = w.map(lambda x: x[1]).astype("float64")
    lg["reserve"] = lg["t1"].map(topic_addr)
    lg["user"] = lg["t2"].map(topic_addr)
    lg["ts"] = block_ts(lg["block"]).array
    return lg.dropna(subset=["ts"]).set_index("ts").sort_index()


def aave_user_snapshots(freq: str = "2D", start: str = "2023-02-01", min_borrowed_usd: float = 5e6, log_every: int = 20) -> pd.DataFrame:
    """Pool.getUserAccountData(user) histórico para los prestatarios 'grandes' conocidos en cada fecha.

    Conjunto en la fecha t (causal): usuarios cuyo total prestado acumulado (Σ Borrow USD) hasta t es >= min_borrowed_usd.
    Una fila por (snapshot, usuario): coll_usd, debt_usd, lt_bps, hf (inf si no hay deuda). Cacheado por mes (reanudable).
    """
    from . import binance
    b = aave_borrows()
    prices = {"ETHUSDT": binance.klines("ETHUSDT", "1h", "spot")["close"], "BTCUSDT": binance.klines("BTCUSDT", "1h", "spot")["close"],
              "LINKUSDT": binance.klines("LINKUSDT", "1h", "spot")["close"]}
    b["usd"] = usd_value(b, "amount", "reserve", prices).fillna(0.0)
    sb = sample_blocks(freq, start)
    sel = topic("getUserAccountData(address)")[:10]
    cum = b.groupby([b.index.floor("D"), "user"])["usd"].sum().unstack(fill_value=0.0).sort_index().cumsum()
    months = sorted({t.strftime("%Y-%m") for t in sb.index})
    out = []
    for mth in months:
        grid = sb[[t.strftime("%Y-%m") == mth for t in sb.index]]

        def fetch(grid=grid):
            rows = []
            for ts, r in grid.iterrows():
                d = ts.floor("D") - pd.Timedelta("1D")  # el acumulado incluye hasta el día previo completo
                if d < cum.index[0]:
                    continue
                c = cum.loc[:d].iloc[-1]
                users = c[c >= min_borrowed_usd].index.tolist()
                if not users:
                    continue
                res = eth_call_batch([(AAVE_V3_POOL, sel + "0" * 24 + u[2:], int(r["block"])) for u in users])
                for u, x in zip(users, res):
                    if not isinstance(x, str) or len(x) < 2 + 64 * 6:
                        continue
                    rows.append((ts, u, word(x, 0) / 1e8, word(x, 1) / 1e8, word(x, 3), word(x, 5)))
            df = pd.DataFrame(rows, columns=["ts", "user", "coll_usd", "debt_usd", "lt_bps", "hf_raw"])
            df["hf"] = df["hf_raw"] / 1e18
            return df.drop(columns="hf_raw")
        df = cached_frame("aave_uad", f"{freq}_{int(min_borrowed_usd)}_{mth}", fetch,
                          ttl=None if mth < pd.Timestamp.now(tz="UTC").strftime("%Y-%m") else 6 * 3600,
                          meta={"url": "Aave V3 Pool.getUserAccountData eth_call histórico " + BATCH_RPC})
        log.warning("aave_uad %s listo (%d filas)", mth, len(df))
        out.append(df)
    return pd.concat(out, ignore_index=True)
