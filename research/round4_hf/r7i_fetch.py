"""Ronda 7I (familia 11: margen de Bitfinex) — descarga de datos públicos gratuitos. @quant.

- Posiciones de margen long/short 1 h: /v2/stats1/pos.size:1h:t<SYM>:<side>/hist (desde 2021-02-22).
- Mercado de préstamo fUSD (y fUST) 1 h: /v2/funding/stats/<SYM>/hist (FRR, plazo medio, monto prestado/usado).
Salida: ~/.cache/opentrading_round4/r7i/{pos_<SYM>_<side>,fstat_<SYM>}.pkl y FETCH_EXIT.
Reanudable: salta archivos ya escritos.
"""
import os
import time

import pandas as pd
import requests

CACHE = os.path.expanduser("~/.cache/opentrading_round4/r7i")
os.makedirs(CACHE, exist_ok=True)
POS_SYMS = ("BTCUSD", "ETHUSD", "SOLUSD", "XRPUSD", "DOGE:USD")
FUND_SYMS = ("fUSD", "fUST")
START_MS = int(pd.Timestamp("2021-01-01", tz="UTC").timestamp() * 1000)
NOW_MS = int(time.time() * 1000)
BASE = "https://api-pub.bitfinex.com/v2"
S = requests.Session()


def _req(url, params):
    for attempt in range(8):
        try:
            r = S.get(url, params=params, timeout=30)
            if r.status_code == 200:
                return r.json()
            if r.status_code in (429, 500, 502, 503):
                time.sleep(5 + 5 * attempt)
                continue
            print("http", r.status_code, url, params, r.text[:200], flush=True)
        except Exception as e:  # red
            print("err", e, flush=True)
        time.sleep(min(2 ** attempt, 30))
    raise RuntimeError(f"fallo {url} {params}")


def pos(sym, side):
    rows, start = [], START_MS
    url = f"{BASE}/stats1/pos.size:1h:t{sym}:{side}/hist"
    while start < NOW_MS:
        js = _req(url, {"limit": 10000, "sort": 1, "start": start})
        if not js:
            break
        rows += js
        nxt = js[-1][0] + 1
        if nxt <= start or len(js) < 2:
            break
        start = nxt
        time.sleep(1.0)
    df = pd.DataFrame(rows, columns=["ts", "size"]).drop_duplicates("ts")
    df["ts"] = pd.to_datetime(df["ts"], unit="ms", utc=True)
    return df.set_index("ts").sort_index()


def fstat(sym):
    rows, end = [], NOW_MS
    url = f"{BASE}/funding/stats/{sym}/hist"
    while end > START_MS:
        js = _req(url, {"limit": 250, "end": end})
        if not js:
            break
        rows += js
        nxt = js[-1][0] - 1
        if nxt >= end:
            break
        end = nxt
        time.sleep(0.8)
    df = pd.DataFrame([[r[0], r[3], r[4], r[7], r[8]] for r in rows],
                      columns=["ts", "frr", "avg_period", "amount", "amount_used"]).drop_duplicates("ts")
    df["ts"] = pd.to_datetime(df["ts"], unit="ms", utc=True)
    return df.set_index("ts").sort_index()


if __name__ == "__main__":
    for sym in POS_SYMS:
        for side in ("long", "short"):
            fn = os.path.join(CACHE, f"pos_{sym.replace(':', '')}_{side}.pkl")
            if os.path.exists(fn):
                continue
            try:
                df = pos(sym, side)
                df.to_pickle(fn)
                print("pos", sym, side, len(df), df.index.min(), df.index.max(), flush=True)
            except Exception as e:
                print("FALLO pos", sym, side, e, flush=True)
    for sym in FUND_SYMS:
        fn = os.path.join(CACHE, f"fstat_{sym}.pkl")
        if os.path.exists(fn):
            continue
        try:
            df = fstat(sym)
            df.to_pickle(fn)
            print("fstat", sym, len(df), df.index.min(), df.index.max(), flush=True)
        except Exception as e:
            print("FALLO fstat", sym, e, flush=True)
    open(os.path.join(CACHE, "FETCH_EXIT"), "w").write("ok\n")
