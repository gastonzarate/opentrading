"""Helpers de T1 (perps CEX) por encima del harness: metrics horarios, funding multi-venue, universo de alts."""
from __future__ import annotations

import pandas as pd
from concurrent.futures import ThreadPoolExecutor

from harness.cache import cached_frame
from harness.data import binance
from harness.http import NotFound

ALTS = ["ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT", "DOGEUSDT", "ADAUSDT", "LINKUSDT", "AVAXUSDT"]
METRICS_START = "2020-09-01"
# create_time del snapshot de 5 min: el dato se conoce a partir de ese instante; sumamos 5 min por prudencia.
SNAP_LAG = pd.Timedelta("5min")


def metrics_1h(sym: str, start: str = METRICS_START) -> pd.DataFrame:
    """Metrics de data.binance.vision resampleados a 1h (ultimo snapshot de la hora); ts = fin de hora."""
    end = pd.Timestamp.now(tz="UTC").normalize()
    days = pd.date_range(pd.Timestamp(start, tz="UTC"), end - pd.Timedelta(days=1), freq="30D")

    def chunk(a):
        b = min(a + pd.Timedelta(days=30), end)
        try:
            return binance.um_metrics(sym, a.strftime('%Y-%m-%d'), b.strftime('%Y-%m-%d'))
        except NotFound:
            return None

    def fetch():
        with ThreadPoolExecutor(6) as ex:
            parts = [p for p in ex.map(chunk, days) if p is not None and len(p)]
        d = pd.concat(parts).sort_index()
        d = d[~d.index.duplicated(keep="last")]
        d.index = d.index + SNAP_LAG
        h = d.resample("1h", label="right", closed="right").last()
        return h.dropna(how="all")

    return cached_frame("t1", f"metrics_1h/{sym}", fetch, ttl=12 * 3600, meta={"url": "https://data.binance.vision/data/futures/um/daily/metrics/" + sym})


# ----------------------------------------------------------------- Hyperliquid funding (POST /info, desde 2023-05)
HL = "https://api.hyperliquid.xyz/info"


def hl_funding(coin: str, start: str = "2023-05-01") -> pd.Series:
    """Funding horario de Hyperliquid (fraccion por hora). ts = time del pago."""
    import requests, time

    def fetch():
        cur = int(pd.Timestamp(start, tz="UTC").timestamp() * 1000)
        end = int(pd.Timestamp.now(tz="UTC").timestamp() * 1000)
        rows = []
        while cur < end:
            for _ in range(5):
                r = requests.post(HL, json={"type": "fundingHistory", "coin": coin, "startTime": cur}, timeout=30)
                if r.status_code == 200:
                    break
                time.sleep(2 * (_ + 1))
            r.raise_for_status()
            b = r.json()
            if not b:
                break
            rows.extend(b)
            nxt = int(b[-1]["time"]) + 1
            if nxt <= cur or len(b) < 500:
                break
            cur = nxt
            time.sleep(0.2)
        if not rows:
            raise NotFound(f"HL sin funding {coin}")
        idx = pd.DatetimeIndex(pd.to_datetime([int(x["time"]) for x in rows], unit="ms", utc=True).floor("s"), name="ts").as_unit("ns")
        return pd.DataFrame({"funding_rate": [float(x["fundingRate"]) for x in rows]}, index=idx).sort_index()

    df = cached_frame("t1", f"hl_funding/{coin}", fetch, ttl=6 * 3600, meta={"url": HL})
    return df["funding_rate"][~df.index.duplicated(keep="last")]


def hl_funding_8h(coin: str, start: str = "2023-05-01") -> pd.Series:
    """Suma de 8 pagos horarios -> equivalente a un funding de 8h, estampado en 00/08/16 UTC (fin de ventana)."""
    s = hl_funding(coin, start)
    o = s.resample("8h", label="right", closed="right").sum(min_count=6)
    return o[o.index <= s.index[-1]]  # no emitir ventanas incompletas (look-ahead)
