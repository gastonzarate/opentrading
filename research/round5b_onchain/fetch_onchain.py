"""Ronda 5B (T-41): descarga de datos on-chain gratis (PREREG_5B.md §Fuentes).

    python3 research/round5b_onchain/fetch_onchain.py

- Coin Metrics Community API v4 (sin clave): BTC y ETH diarios FlowInExNtv, FlowOutExNtv, SplyExNtv, SplyCur,
  y AssetEODCompletionTime (hora en que Coin Metrics cerró el dato del día, para fijar la latencia).
- BGeometrics (bitcoin-data.com): STH-SOPR diario (historia gratis; últimos 7 días requieren plan pago).
Salida: ~/.cache/opentrading_r5b/data/{cm_btc,cm_eth,sth_sopr}.csv. Solo stdlib + pandas.
"""
import json
import os
import time
import urllib.request

import pandas as pd

DATA = os.path.expanduser("~/.cache/opentrading_r5b/data")
CM = "https://community-api.coinmetrics.io/v4/timeseries/asset-metrics"
METRICS = "FlowInExNtv,FlowOutExNtv,SplyExNtv,SplyCur,AssetEODCompletionTime"


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "opentrading-research/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())


def fetch_cm(asset):
    rows, url = [], f"{CM}?assets={asset}&metrics={METRICS}&frequency=1d&start_time=2017-01-01&page_size=10000"
    while url:
        d = get(url)
        rows += d["data"]
        url = d.get("next_page_url")
        time.sleep(0.5)
    df = pd.DataFrame(rows)
    df["time"] = pd.to_datetime(df["time"]).dt.tz_localize(None)
    df = df.set_index("time").drop(columns=["asset"])
    for c in df.columns:
        if c != "AssetEODCompletionTime":
            df[c] = pd.to_numeric(df[c], errors="coerce")
    return df


def fetch_sth_sopr():
    d = get("https://bitcoin-data.com/v1/sth-sopr")
    df = pd.DataFrame(d)
    df["d"] = pd.to_datetime(df["d"])
    return df.set_index("d")[["sthSopr"]].astype(float)


def main():
    os.makedirs(DATA, exist_ok=True)
    for a in ("btc", "eth"):
        df = fetch_cm(a)
        df.to_csv(os.path.join(DATA, f"cm_{a}.csv"))
        print(a, len(df), df.index.min(), df.index.max())
    s = fetch_sth_sopr()
    s.to_csv(os.path.join(DATA, "sth_sopr.csv"))
    print("sth_sopr", len(s), s.index.min(), s.index.max())


if __name__ == "__main__":
    main()
