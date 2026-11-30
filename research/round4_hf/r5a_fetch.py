"""Ronda 5A (T-40) — descarga de datos de microestructura gratuitos de Binance. @quant.

- bookDepth USDT-M (data.binance.vision, ~30 s) → barras de 15 m: media del notional por nivel y mínimo de la profundidad total ±1 %.
- metrics USDT-M (5 m): OI, ratios long/short, ratio taker.
- klines spot 15 m (api.binance.com) con volumen comprador agresor.
Salida: ~/.cache/opentrading_round4/r5a/*.pkl y DONE_fetch al terminar.
"""
import io
import os
import sys
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor

import pandas as pd
import requests

CACHE = os.path.expanduser("~/.cache/opentrading_round4/r5a")
PAIRS = ("BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT", "DOGEUSDT")
VISION = "https://data.binance.vision/data/futures/um/daily"
END = pd.Timestamp.now("UTC").tz_localize(None).normalize() - pd.Timedelta(days=2)
S = requests.Session()


def _zip_csv(url):
    for attempt in range(5):
        try:
            r = S.get(url, timeout=60)
            if r.status_code == 404:
                return None
            if r.status_code == 200:
                z = zipfile.ZipFile(io.BytesIO(r.content))
                return pd.read_csv(z.open(z.namelist()[0]))
        except Exception:
            pass
        time.sleep(2 ** attempt)
    return None


def _depth_day(args):
    sym, day = args
    df = _zip_csv(f"{VISION}/bookDepth/{sym}/{sym}-bookDepth-{day}.zip")
    if df is None or df.empty:
        return None
    if "timestamp" not in df.columns:  # algunos archivos viejos sin cabecera
        df.columns = ["timestamp", "percentage", "depth", "notional"]
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    w = df.pivot_table(index="timestamp", columns="percentage", values="notional", aggfunc="last")
    w.columns = [f"d{float(c):+.1f}" for c in w.columns]
    w["tot1"] = w.get("d-1.0") + w.get("d+1.0")
    g = w.resample("15min")
    out = g.mean()
    out["tot1_min"] = g["tot1"].min()
    out["n_snap"] = g["tot1"].count()
    return out


def _metrics_day(args):
    sym, day = args
    df = _zip_csv(f"{VISION}/metrics/{sym}/{sym}-metrics-{day}.zip")
    if df is None or df.empty:
        return None
    df["create_time"] = pd.to_datetime(df["create_time"])
    return df.drop(columns=["symbol"]).set_index("create_time")


def _days(start):
    return [d.strftime("%Y-%m-%d") for d in pd.date_range(start, END, freq="D")]


def fetch_daily(kind, fn, start):
    for sym in PAIRS:
        path = os.path.join(CACHE, f"{kind}_{sym}.pkl")
        if os.path.exists(path):
            continue
        with ThreadPoolExecutor(16) as ex:
            parts = [p for p in ex.map(fn, [(sym, d) for d in _days(start)]) if p is not None]
        df = pd.concat(parts).sort_index()
        df = df[~df.index.duplicated()]
        df.to_pickle(path)
        print(kind, sym, df.shape, df.index[0], df.index[-1], flush=True)


def fetch_spot(sym):
    path = os.path.join(CACHE, f"spot_{sym}.pkl")
    if os.path.exists(path):
        return
    rows, s = [], int(pd.Timestamp("2021-01-01", tz="UTC").timestamp() * 1000)
    while True:
        for attempt in range(6):
            try:
                r = S.get("https://api.binance.com/api/v3/klines",
                          params={"symbol": sym, "interval": "15m", "startTime": s, "limit": 1000}, timeout=30)
                if r.status_code == 200:
                    b = r.json()
                    break
            except Exception:
                pass
            time.sleep(2 ** attempt)
        else:
            raise RuntimeError("spot klines")
        if not b:
            break
        rows += b
        s = b[-1][0] + 15 * 60 * 1000
        if len(b) < 1000:
            break
    df = pd.DataFrame(rows).iloc[:, [0, 4, 5, 9]]
    df.columns = ["t", "close", "volume", "taker_buy"]
    df["t"] = pd.to_datetime(df["t"], unit="ms")
    df = df.set_index("t").astype(float)
    df[~df.index.duplicated()].to_pickle(path)
    print("spot", sym, df.shape, flush=True)


def _job(arg):
    global PAIRS
    kind, sym = arg
    PAIRS = (sym,)
    if kind == "metrics":
        fetch_daily("metrics", _metrics_day, "2021-01-01")
    else:
        fetch_daily("depth", _depth_day, "2023-01-01")


if __name__ == "__main__":
    from concurrent.futures import ProcessPoolExecutor

    os.makedirs(CACHE, exist_ok=True)
    with ThreadPoolExecutor(6) as ex:
        list(ex.map(fetch_spot, PAIRS))
    jobs = [("depth", s) for s in PAIRS] + [("metrics", s) for s in PAIRS]
    with ProcessPoolExecutor(12) as ex:
        list(ex.map(_job, jobs))
    open(os.path.join(CACHE, "DONE_fetch"), "w").write(time.strftime("%F %T"))
    print("DONE", flush=True)
    sys.exit(0)
