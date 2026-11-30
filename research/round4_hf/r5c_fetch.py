"""Ronda 5C (opciones Deribit) — descarga de datos públicos gratuitos. @quant.

- DVOL BTC/ETH 1 h (public/get_volatility_index_data, paginado con continuation).
- Muestra de trades de opciones: hasta 1.000 trades en los últimos 30 min de cada hora (history.deribit.com).
Salida: ~/.cache/opentrading_round4/r5c/{dvol,opt}_<CUR>.pkl y DONE_fetch. Reanudable por mes (opt_<CUR>_<YYYY-MM>.pkl).
"""
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import pandas as pd
import requests

CACHE = os.path.expanduser("~/.cache/opentrading_round4/r5c")
CURS = ("BTC", "ETH")
START = pd.Timestamp("2021-03-01")
END = pd.Timestamp.now("UTC").tz_localize(None).floor("h") - pd.Timedelta(hours=1)
S = requests.Session()


def _get(url, params):
    for attempt in range(8):
        try:
            r = S.get(url, params=params, timeout=30)
            if r.status_code == 200:
                return r.json()["result"]
            if r.status_code == 429:
                time.sleep(1 + attempt)
                continue
        except Exception:
            pass
        time.sleep(min(2 ** attempt, 30))
    raise RuntimeError(f"fallo {url} {params}")


def fetch_dvol(cur):
    ms = lambda t: int(t.timestamp() * 1000)
    rows, end = [], ms(END)
    start = ms(START)
    while True:
        res = _get("https://www.deribit.com/api/v2/public/get_volatility_index_data",
                   dict(currency=cur, start_timestamp=start, end_timestamp=end, resolution=3600))
        rows += res["data"]
        if not res.get("continuation") or not res["data"]:
            break
        end = res["continuation"]
    df = pd.DataFrame(rows, columns=["ts", "open", "high", "low", "close"]).drop_duplicates("ts")
    df["t"] = pd.to_datetime(df["ts"], unit="ms")
    df = df.set_index("t").sort_index()[["close"]].rename(columns={"close": "dvol"})
    df.to_pickle(os.path.join(CACHE, f"dvol_{cur}.pkl"))
    print("dvol", cur, df.shape, df.index.min(), df.index.max(), flush=True)


def _hour(args):
    cur, h = args
    t1 = int((h + pd.Timedelta(hours=1)).timestamp() * 1000)
    t0 = t1 - 30 * 60 * 1000
    res = _get("https://history.deribit.com/api/v2/public/get_last_trades_by_currency_and_time",
               dict(currency=cur, kind="option", start_timestamp=t0, end_timestamp=t1 - 1,
                    count=1000, include_old="true", sorting="desc"))
    return [(x["timestamp"], x["instrument_name"], x["iv"], x["index_price"], x["direction"] == "buy",
             x["amount"], x["price"]) for x in res["trades"] if x.get("iv")]


def fetch_opt(cur):
    months = pd.date_range(START, END, freq="MS")
    parts = []
    for m in months:
        p = os.path.join(CACHE, f"opt_{cur}_{m:%Y-%m}.pkl")
        last = m + pd.offsets.MonthBegin(1) <= END
        if os.path.exists(p) and last:
            parts.append(pd.read_pickle(p))
            continue
        hours = pd.date_range(m, min(m + pd.offsets.MonthBegin(1), END) - pd.Timedelta(hours=1), freq="h")
        with ThreadPoolExecutor(8) as ex:
            rows = [r for chunk in ex.map(_hour, [(cur, h) for h in hours]) for r in chunk]
        df = pd.DataFrame(rows, columns=["ts", "inst", "iv", "idx", "buy", "amount", "price"])
        df.to_pickle(p)
        parts.append(df)
        print("opt", cur, f"{m:%Y-%m}", len(df), flush=True)
    pd.concat(parts, ignore_index=True).to_pickle(os.path.join(CACHE, f"opt_{cur}.pkl"))


if __name__ == "__main__":
    os.makedirs(CACHE, exist_ok=True)
    for c in CURS:
        fetch_dvol(c)
    with ThreadPoolExecutor(2) as ex:
        list(ex.map(fetch_opt, CURS))
    open(os.path.join(CACHE, "DONE_fetch"), "w").write(time.strftime("%F %T"))
    print("DONE", flush=True)
    sys.exit(0)
