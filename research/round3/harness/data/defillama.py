"""TVL histórico de DefiLlama (API pública gratuita, sin key): protocolo, cadena y total.

Índice = fin del día UTC (fecha de DefiLlama + 1 día): el valor diario se considera conocido al terminar ese día. Se descartan
ceros iniciales. Endpoints: /protocol/<slug> (tvl[].totalLiquidityUSD), /v2/historicalChainTvl[/<chain>] (tvl).
"""
from __future__ import annotations

import pandas as pd

from ..cache import cached_frame
from ..http import get_json

BASE = "https://api.llama.fi"


def _series(rows, vkey) -> pd.Series:
    df = pd.DataFrame(rows)
    s = pd.Series(df[vkey].astype(float).to_numpy(), index=pd.to_datetime(df["date"], unit="s", utc=True).dt.as_unit("ns") + pd.Timedelta("1D"))
    return s[s > 0].sort_index()


def protocol(slug: str) -> pd.Series:
    def fetch():
        j = get_json(f"{BASE}/protocol/{slug}")
        s = _series(j["tvl"], "totalLiquidityUSD")
        return s.rename("tvl").reset_index().rename(columns={"index": "ts"})

    d = cached_frame("defillama", f"protocol/{slug}", fetch, ttl=24 * 3600.0, meta={"url": f"{BASE}/protocol/{slug}"})
    return d.set_index(d.columns[0])["tvl"]


def chain(name: str | None = None) -> pd.Series:
    path = f"/v2/historicalChainTvl/{name}" if name else "/v2/historicalChainTvl"

    def fetch():
        s = _series(get_json(BASE + path), "tvl")
        return s.rename("tvl").reset_index().rename(columns={"index": "ts"})

    d = cached_frame("defillama", f"chain/{name or 'TOTAL'}", fetch, ttl=24 * 3600.0, meta={"url": BASE + path})
    return d.set_index(d.columns[0])["tvl"]
