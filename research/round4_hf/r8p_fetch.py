"""Ronda 20, familia 60: block trades de opciones de Deribit (history.deribit.com, gratis).

Recorre todos los trades de opciones de una moneda en orden y guarda solo los que traen
block_trade_id (operaciones negociadas fuera del libro, >= 25 BTC / 250 ETH de nocional).
Solo baja datos: no calcula señales ni retornos. Reanuda desde el último timestamp guardado.

Uso: python r8p_fetch.py BTC 2021-06-01 2026-11-30
Salida: ~/.cache/opentrading_round4/r8p/<CUR>_blocks.csv y <CUR>.done al terminar.
"""
import csv
import datetime as dt
import json
import os
import sys
import time
import urllib.request

URL = ("https://history.deribit.com/api/v2/public/get_last_trades_by_currency_and_time"
       "?currency={cur}&kind=option&start_timestamp={s}&end_timestamp={e}&count=1000&sorting=asc")
OUT = os.path.expanduser("~/.cache/opentrading_round4/r8p")
FIELDS = ["timestamp", "trade_id", "block_trade_id", "instrument_name", "direction", "amount",
          "price", "index_price", "iv", "mark_price"]


def ms(day: str) -> int:
    d = dt.datetime.strptime(day, "%Y-%m-%d").replace(tzinfo=dt.timezone.utc)
    return int(d.timestamp() * 1000)


def get(url: str) -> dict:
    for attempt in range(8):
        try:
            with urllib.request.urlopen(url, timeout=30) as r:
                return json.load(r)["result"]
        except Exception as exc:  # red o 429: espera creciente
            time.sleep(2 ** attempt)
            last = exc
    raise RuntimeError(f"fallo persistente: {last}")


def main() -> None:
    cur, start, end = sys.argv[1], ms(sys.argv[2]), ms(sys.argv[3])
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, f"{cur}_blocks.csv")
    state = os.path.join(OUT, f"{cur}_cursor.txt")
    s = int(open(state).read()) if os.path.exists(state) else start
    new = not os.path.exists(path)
    with open(path, "a", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS, extrasaction="ignore")
        if new:
            w.writeheader()
        calls = 0
        while s < end:
            res = get(URL.format(cur=cur, s=s, e=end))
            trades = res["trades"]
            if not trades:
                break
            for t in trades:
                if "block_trade_id" in t:
                    w.writerow(t)
            last = trades[-1]["timestamp"]
            # trades con el mismo ms en el borde: se avanza 1 ms; se pueden perder
            # trades del mismo ms del corte, se acepta (no sesga dirección).
            s = last + 1 if res.get("has_more") else end
            calls += 1
            if calls % 200 == 0:
                fh.flush()
                with open(state, "w") as sf:
                    sf.write(str(s))
                print(cur, dt.datetime.utcfromtimestamp(s / 1000).isoformat(), calls, flush=True)
            time.sleep(0.05)
    with open(state, "w") as sf:
        sf.write(str(s))
    open(os.path.join(OUT, f"{cur}.done"), "w").write("ok\n")


if __name__ == "__main__":
    main()
