"""R7f · open interest diario (metrics 5 min, último snapshot del día) de data.binance.vision.

Solo baja los días en que el símbolo está en el top-15 o lo estará en los 15 días siguientes (≈ 28,7 mil archivos).
Uso: ~/.cache/opentrading_round4/venv/bin/python research/round7/fetch_oi_metrics.py
Caché: ~/.cache/opentrading_round7/oi/<SYM>.pkl (Series diaria); al terminar escribe ~/.cache/opentrading_round7/OI_DONE.
"""
import io
import os
import pickle
import sys
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import run_round7 as r7  # noqa: E402
from fetch_premium import get  # noqa: E402

BASE = "https://data.binance.vision/data/futures/um/daily/metrics/{s}/{s}-metrics-{d}.zip"
CACHE = os.path.expanduser("~/.cache/opentrading_round7")


def day(sym, d):
    b = get(BASE.format(s=sym, d=d.strftime("%Y-%m-%d")))
    if not b:
        return None
    try:
        z = zipfile.ZipFile(io.BytesIO(b))
        df = pd.read_csv(z.open(z.namelist()[0]))
        v = pd.to_numeric(df["sum_open_interest_value"], errors="coerce").dropna()
        return float(v.iloc[-1]) if len(v) else None
    except Exception:
        return None


def one(sym, days):
    path = os.path.join(CACHE, "oi", f"{sym}.pkl")
    if os.path.exists(path):
        return sym, "cached"
    with ThreadPoolExecutor(8) as ex:
        vals = list(ex.map(lambda d: day(sym, d), days))
    s = pd.Series(vals, index=pd.DatetimeIndex(days), dtype=float).dropna()
    pickle.dump(s, open(path, "wb"))
    return sym, len(s)


def main():
    os.makedirs(os.path.join(CACHE, "oi"), exist_ok=True)
    M = r7.load()
    U = M["U"].astype(float)
    need = U[::-1].rolling(16, min_periods=1).max()[::-1].astype(bool)
    need = need[(need.index >= "2021-12-01") & (need.index <= r7.END)]
    jobs = [(s, list(need.index[need[s]])) for s in need.columns if need[s].any()]
    with ThreadPoolExecutor(4) as ex:
        for sym, n in ex.map(lambda j: one(*j), jobs):
            print(sym, n, flush=True)
    open(os.path.join(CACHE, "OI_DONE"), "w").write(time.strftime("%Y-%m-%dT%H:%M:%S"))


if __name__ == "__main__":
    main()
