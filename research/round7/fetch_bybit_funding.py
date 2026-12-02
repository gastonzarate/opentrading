"""R7g · historial de funding de Bybit (linear USDT) para los símbolos del universo top-15 (API pública v5).

Uso: ~/.cache/opentrading_round4/venv/bin/python research/round7/fetch_bybit_funding.py
Caché: ~/.cache/opentrading_round7/bybit/<SYM>.pkl (Series fundingRate por timestamp; None si Bybit no lo tiene).
Al terminar escribe ~/.cache/opentrading_round7/BYBIT_DONE.
Nota: la API puede no devolver símbolos deslistados en Bybit; se registra cuáles faltan.
"""
import json
import os
import pickle
import sys
import time
import urllib.request

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import run_round7 as r7  # noqa: E402

URL = "https://api.bybit.com/v5/market/funding/history?category=linear&symbol={s}&limit=200&endTime={e}"
CACHE = os.path.expanduser("~/.cache/opentrading_round7")
START_MS = int(pd.Timestamp("2020-01-01").timestamp() * 1000)


def get(url):
    for k in range(4):
        try:
            with urllib.request.urlopen(url, timeout=30) as resp:
                return json.loads(resp.read())
        except Exception:
            time.sleep(2 ** k)
    return None


def one(sym):
    path = os.path.join(CACHE, "bybit", f"{sym}.pkl")
    if os.path.exists(path):
        return sym, "cached"
    rows, end = [], int(time.time() * 1000)
    while end > START_MS:
        j = get(URL.format(s=sym, e=end))
        lst = (j or {}).get("result", {}).get("list") or []
        if not lst:
            break
        rows += [(int(x["fundingRateTimestamp"]), float(x["fundingRate"])) for x in lst]
        new_end = min(r[0] for r in rows) - 1
        if new_end >= end:
            break
        end = new_end
        time.sleep(0.05)
    if not rows:
        pickle.dump(None, open(path, "wb"))
        return sym, 0
    s = pd.Series(dict(rows)).sort_index()
    s.index = pd.to_datetime(s.index, unit="ms")
    pickle.dump(s, open(path, "wb"))
    return sym, len(s)


def main():
    os.makedirs(os.path.join(CACHE, "bybit"), exist_ok=True)
    M = r7.load()
    syms = sorted(M["mem"].columns[M["mem"][M["mem"].index <= r7.END].any()])
    for sym in syms:
        print(*one(sym), flush=True)
    open(os.path.join(CACHE, "BYBIT_DONE"), "w").write(time.strftime("%Y-%m-%dT%H:%M:%S"))


if __name__ == "__main__":
    main()
