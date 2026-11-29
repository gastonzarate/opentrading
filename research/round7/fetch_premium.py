"""R7e · premium index diario (1d) de data.binance.vision para los 78 símbolos que pasan por el universo top-15.

Uso: ~/.cache/opentrading_round4/venv/bin/python research/round7/fetch_premium.py
Caché: ~/.cache/opentrading_round7/premium/<SYM>.pkl; al terminar escribe ~/.cache/opentrading_round7/PREMIUM_DONE.
"""
import io
import os
import pickle
import sys
import time
import urllib.error
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import run_round7 as r7  # noqa: E402

BASE = "https://data.binance.vision/data/futures/um/monthly/premiumIndexKlines/{s}/1d/{s}-1d-{m}.zip"
CACHE = os.path.expanduser("~/.cache/opentrading_round7")
COLS = ["open_time", "open", "high", "low", "close", "v", "close_time", "qv", "n", "tb", "tq", "ig"]


def get(url):
    for k in range(4):
        try:
            with urllib.request.urlopen(url, timeout=30) as resp:
                return resp.read()
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
        except Exception:
            pass
        time.sleep(2 ** k)
    return None


def one(sym, months):
    path = os.path.join(CACHE, "premium", f"{sym}.pkl")
    if os.path.exists(path):
        return sym, "cached"
    parts = []
    for m in months:
        b = get(BASE.format(s=sym, m=m))
        if not b:
            continue
        z = zipfile.ZipFile(io.BytesIO(b))
        df = pd.read_csv(z.open(z.namelist()[0]), header=None)
        if not str(df.iloc[0, 0]).isdigit():
            df = df.iloc[1:]
        df = df.iloc[:, :5]
        df.columns = COLS[:5]
        parts.append(df)
    if not parts:
        pickle.dump(None, open(path, "wb"))
        return sym, 0
    df = pd.concat(parts)
    s = pd.Series(df["close"].astype(float).values, index=pd.to_datetime(df["open_time"].astype("int64"), unit="ms"))
    s = s[~s.index.duplicated()].sort_index()
    pickle.dump(s, open(path, "wb"))
    return sym, len(s)


def main():
    os.makedirs(os.path.join(CACHE, "premium"), exist_ok=True)
    M = r7.load()
    syms = sorted(M["mem"].columns[M["mem"][M["mem"].index <= r7.END].any()])
    months = [d.strftime("%Y-%m") for d in pd.date_range("2020-01-01", "2026-10-01", freq="MS")]
    with ThreadPoolExecutor(8) as ex:
        for sym, n in ex.map(lambda s: one(s, months), syms):
            print(sym, n, flush=True)
    open(os.path.join(CACHE, "PREMIUM_DONE"), "w").write(time.strftime("%Y-%m-%dT%H:%M:%S"))


if __name__ == "__main__":
    main()
