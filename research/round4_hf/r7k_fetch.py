"""Familia 13 (prima COIN-M vs USDT-M): premiumIndexKlines 1 h de los perps COIN-M y USDT-M de Binance.

Solo descarga datos; no calcula señales ni mira resultados. El pre-registro
PREREG_7K_coinm.md se escribe antes de cualquier corrida de r7k_run.py.

    ~/.cache/opentrading_round4/venv/bin/python research/round4_hf/r7k_fetch.py

Salida: ~/.cache/opentrading_round4/r7k/<cm|um>_<SYMBOL>_prem1h.parquet y out/DONE_7K_fetch.
"""
import io
import os
import re
import time
import zipfile

import pandas as pd
import requests

OUT = os.path.expanduser("~/.cache/opentrading_round4/r7k")
DONE = os.path.join(os.path.dirname(__file__), "out", "DONE_7K_fetch")
S3 = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"
DL = "https://data.binance.vision"
COINS = ("BTC", "ETH", "SOL", "BNB", "XRP", "DOGE")
COLS = ["open_time", "open", "high", "low", "close", "volume", "close_time",
        "quote_volume", "trades", "taker_buy_volume", "taker_buy_quote", "ignore"]


def listing(prefix):
    keys, marker = [], ""
    while True:
        r = requests.get(S3, params={"delimiter": "/", "prefix": prefix, "marker": marker}, timeout=30)
        r.raise_for_status()
        ks = re.findall(r"<Key>([^<]+)</Key>", r.text) + re.findall(r"<Prefix>([^<]+)</Prefix>", r.text)
        keys += ks
        if "<IsTruncated>true</IsTruncated>" not in r.text or not ks:
            return keys
        marker = ks[-1]


def read_zip(url):
    for attempt in range(5):
        try:
            r = requests.get(url, timeout=60)
            if r.status_code == 404:
                return None
            r.raise_for_status()
            break
        except requests.RequestException:
            time.sleep(2 ** attempt)
    else:
        raise RuntimeError(url)
    with zipfile.ZipFile(io.BytesIO(r.content)) as z:
        raw = z.read(z.namelist()[0]).decode()
    first = raw.split("\n", 1)[0]
    df = pd.read_csv(io.StringIO(raw), header=0 if first.startswith("open_time") else None)
    df.columns = COLS[: df.shape[1]]
    return df


def fetch(market, sym):
    dst = os.path.join(OUT, f"{market}_{sym}_prem1h.parquet")
    if os.path.exists(dst):
        return
    keys = [k for k in listing(f"data/futures/{market}/monthly/premiumIndexKlines/{sym}/1h/") if k.endswith(".zip")]
    parts = [read_zip(f"{DL}/{k}") for k in keys]
    months = {re.search(r"(\d{4}-\d{2})\.zip$", k).group(1) for k in keys}
    # Meses sin zip mensual (el en curso y, si falta, el anterior): diarios construidos por fecha.
    today = pd.Timestamp.utcnow().normalize().tz_localize(None)
    for d in pd.date_range(today - pd.Timedelta(days=62), today - pd.Timedelta(days=1)):
        if d.strftime("%Y-%m") in months:
            continue
        parts.append(read_zip(f"{DL}/data/futures/{market}/daily/premiumIndexKlines/{sym}/1h/{sym}-1h-{d:%Y-%m-%d}.zip"))
    parts = [p for p in parts if p is not None and len(p)]
    if not parts:
        print("vacío", market, sym, flush=True)
        return
    df = pd.concat(parts).drop_duplicates("open_time").sort_values("open_time")
    df["ts"] = pd.to_datetime(df["open_time"], unit="ms", utc=True)
    df[["ts", "open", "high", "low", "close"]].astype({"close": float}).to_parquet(dst)
    print(market, sym, len(df), df["ts"].iloc[0], df["ts"].iloc[-1], flush=True)


def main():
    os.makedirs(OUT, exist_ok=True)
    for c in COINS:
        fetch("cm", f"{c}USD_PERP")
        fetch("um", f"{c}USDT")
    with open(DONE, "w") as f:
        f.write(f"ok {pd.Timestamp.utcnow().isoformat()}\n")


if __name__ == "__main__":
    main()
