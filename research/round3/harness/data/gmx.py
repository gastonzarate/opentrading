"""GMX v2 (Arbitrum) vía subgraph público de Subsquid (GraphQL, sin key).

URL: https://gmx.squids.live/gmx-synthetics-arbitrum:prod/api/graphql
- fundingBalanceOiSnapshots: OI long/short en USD (escala 1e30), horario, desde 2023-07-05.
- fundingRateSnapshots / borrowingRateSnapshots: factores por segundo (escala 1e30).
Convención: `snapshotTimestamp` es el INICIO de un bucket horario que se sigue actualizando durante esa hora; el valor
definitivo se conoce al cierre, así que `ts` = snapshotTimestamp + 1 h y el bucket en curso (ts > ahora) se descarta.
"""
from __future__ import annotations

import time

import pandas as pd

from ..cache import cached_frame
from ..http import HttpError, get_json, session

URL = "https://gmx.squids.live/gmx-synthetics-arbitrum:prod/api/graphql"
MARKETS_URL = "https://arbitrum-api.gmxinfra.io/markets/info"
TAIL_TTL = 3600.0
SCALE = 1e30
BUCKET = pd.Timedelta(hours=1)


def _now():
    return pd.Timestamp.now(tz="UTC")


def gql(query: str, retries: int = 6):
    delay = 1.0
    for _ in range(retries):
        r = session().post(URL, json={"query": query}, timeout=90)
        if r.status_code == 429 or r.status_code >= 500:
            time.sleep(delay)
            delay = min(delay * 2, 30)
            continue
        j = r.json()
        if "errors" in j:
            raise HttpError(f"GMX GraphQL: {str(j['errors'])[:300]}")
        time.sleep(0.1)
        return j["data"]
    raise HttpError("GMX: reintentos agotados")


def market_address(index: str = "BTC", stable: str = "USDC") -> str:
    """Dirección del mercado perp 'INDEX/USD [... -USDC]' más líquido (WBTC.b/ETH según nombre)."""
    j = get_json(MARKETS_URL)
    cands = [m for m in j["markets"] if m["name"].startswith(f"{index}/USD") and m["name"].endswith(f"-{stable}]")]
    if not cands:
        raise KeyError(f"mercado {index} no encontrado")
    return cands[0]["marketToken"]


def _paged(entity: str, fields: str, market: str, lo: int, hi: int):
    rows = []
    key = "address_eq" if entity in ("borrowingRateSnapshots", "cumulativePoolValues") else "marketAddress_eq"
    extra = ", isSnapshot_eq: true" if entity == "cumulativePoolValues" else ""
    while lo < hi:
        q = (f'{{ {entity}(limit: 1000, orderBy: snapshotTimestamp_ASC, where: {{{key}: "{market}"{extra}, '
             f'snapshotTimestamp_gte: {lo}, snapshotTimestamp_lt: {hi}}}) {{ snapshotTimestamp {fields} }} }}')
        d = gql(q)[entity]
        if not d:
            break
        rows.extend(d)
        nxt = int(d[-1]["snapshotTimestamp"]) + 1
        if nxt <= lo or len(d) < 1000:
            break
        lo = nxt
    return rows


def _monthly(source_key, entity, fields, cols, market, start, end):
    now = _now()
    start = pd.Timestamp(start, tz="UTC")
    end = pd.Timestamp(end, tz="UTC") if end is not None else now
    cur = now.tz_convert(None).to_period("M")
    parts = []
    for m in pd.period_range(start.tz_convert(None).to_period("M"), min(end, now).tz_convert(None).to_period("M"), freq="M"):
        ms = m.start_time.tz_localize("UTC")
        me = min((m + 1).start_time.tz_localize("UTC"), now)

        def fetch(ms=ms, me=me):
            rows = _paged(entity, fields, market, int(ms.timestamp()), int(me.timestamp()))
            if not rows:
                return pd.DataFrame({c: [] for c in cols}, index=pd.DatetimeIndex([], tz="UTC", name="ts"))
            df = pd.DataFrame(rows).drop_duplicates("snapshotTimestamp")
            df["ts"] = (pd.to_datetime(df["snapshotTimestamp"].astype(int), unit="s", utc=True) + BUCKET).dt.as_unit("ns")
            df = df[df["ts"] <= _now()]  # el bucket en curso todavía cambia: no entra
            for c in cols:  # strings enormes (1e30): pasar por float
                df[c] = df[c].map(float) / SCALE
            return df.set_index("ts")[cols].sort_index()

        parts.append(cached_frame("gmx", f"v2/{source_key}/{market}/{m}", fetch,
                                  ttl=TAIL_TTL if m >= cur else None, meta={"url": URL}))
    parts = [p for p in parts if len(p)]
    if not parts:
        return pd.DataFrame()
    df = pd.concat(parts).sort_index()
    df = df[~df.index.duplicated(keep="last")]
    return df[(df.index >= start) & (df.index <= end)]


def open_interest(market: str, start="2023-07-01", end=None) -> pd.DataFrame:
    """OI long/short en USD, horario."""
    return _monthly("oi", "fundingBalanceOiSnapshots", "longOpenInterestUsd shortOpenInterestUsd",
                    ["longOpenInterestUsd", "shortOpenInterestUsd"], market, start, end)


def funding_rate(market: str, start="2023-07-01", end=None) -> pd.DataFrame:
    """Factores de funding por segundo (long/short); escala dividida por 1e30."""
    return _monthly("funding", "fundingRateSnapshots", "fundingFactorPerSecondLong fundingFactorPerSecondShort",
                    ["fundingFactorPerSecondLong", "fundingFactorPerSecondShort"], market, start, end)


def pool_value(market: str, start="2023-09-01", end=None) -> pd.DataFrame:
    """Valor del pool (USD) horario (cumulativePoolValues snapshots), desde 2023-09-25."""
    return _monthly("poolvalue", "cumulativePoolValues", "lastPoolValue", ["lastPoolValue"], market, start, end)
