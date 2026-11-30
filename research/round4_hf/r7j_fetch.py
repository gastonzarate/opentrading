"""Familia 12 (propuesta, aún sin pre-registro): klines 1 h de los trimestrales USDT-M de Binance.

Solo descarga datos; no calcula señales ni mira resultados. El pre-registro
PREREG_7J_quarterly.md se escribe antes de cualquier corrida de r7j_run.py.

    ~/.cache/opentrading_round4/venv/bin/python research/round4_hf/r7j_fetch.py

Salida: ~/.cache/opentrading_round4/r7j/<SYMBOL>_1h.parquet y out/DONE_7J_fetch.
"""
import io
import os
import re
import time
import zipfile

import pandas as pd
import requests

OUT = os.path.expanduser("~/.cache/opentrading_round4/r7j")
DONE = os.path.join(os.path.dirname(__file__), "out", "DONE_7J_fetch")
S3 = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"
DL = "https://data.binance.vision"
BASES = ("BTCUSDT", "ETHUSDT")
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
    df.columns = COLS
    return df


def main():
    os.makedirs(OUT, exist_ok=True)
    for base in BASES:
        syms = sorted({re.search(rf"({base}_\d{{6}})", p).group(1)
                       for p in listing(f"data/futures/um/monthly/klines/{base}_")
                       if re.search(rf"{base}_\d{{6}}", p)})
        for sym in syms:
            dst = os.path.join(OUT, f"{sym}_1h.parquet")
            if os.path.exists(dst):
                continue
            keys = [k for k in listing(f"data/futures/um/monthly/klines/{sym}/1h/") if k.endswith(".zip")]
            parts = [read_zip(f"{DL}/{k}") for k in keys]
            # El mes en curso todavía no tiene zip mensual: completar con diarios.
            months = {re.search(r"(\d{4}-\d{2})\.zip$", k).group(1) for k in keys}
            if pd.Timestamp("20" + sym[-6:], tz="UTC") >= pd.Timestamp.utcnow().normalize().replace(day=1):
                dkeys = [k for k in listing(f"data/futures/um/daily/klines/{sym}/1h/") if k.endswith(".zip")]
                dkeys = [k for k in dkeys if re.search(r"(\d{4}-\d{2})-\d{2}\.zip$", k).group(1) not in months]
                parts += [read_zip(f"{DL}/{k}") for k in dkeys]
            parts = [p for p in parts if p is not None and len(p)]
            if not parts:
                print("vacío", sym, flush=True)
                continue
            df = pd.concat(parts).drop_duplicates("open_time").sort_values("open_time")
            df["ts"] = pd.to_datetime(df["open_time"], unit="ms", utc=True)
            df[["ts", "open", "high", "low", "close", "volume", "quote_volume", "trades"]].to_parquet(dst)
            print(sym, len(df), df["ts"].iloc[0], df["ts"].iloc[-1], flush=True)
    with open(DONE, "w") as f:
        f.write(f"ok {pd.Timestamp.utcnow().isoformat()}\n")


if __name__ == "__main__":
    main()
