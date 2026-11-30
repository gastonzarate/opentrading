"""8G · familia 26 (noticias por moneda) · fetch GDELT DOC 2.0 (gratis, sin cuenta).

Baja el conteo horario de artículos por moneda (timelinevolraw, ventanas de 7 días
=> resolución horaria) desde 2022-10-01 hasta hoy. Respeta el límite de GDELT
(en la práctica 1 consulta cada 30 s; con menos devuelve 429. Backoff largo si limita).

Salida: ~/.cache/opentrading_round4/r8g/gdelt_hourly.csv (coin, win, ts_utc, count, norm)
Al terminar escribe ~/.cache/opentrading_round4/r8g/DONE_FETCH con el estado
(OK, o NO_HOURLY si GDELT no da resolución horaria para fechas viejas).
"""
import csv
import json
import os
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

OUT_DIR = os.path.expanduser("~/.cache/opentrading_round4/r8g")
OUT = os.path.join(OUT_DIR, "gdelt_hourly.csv")
DONE = os.path.join(OUT_DIR, "DONE_FETCH")

QUERIES = {
    "BTC": "bitcoin",
    "ETH": "ethereum",
    "SOL": "solana",
    "BNB": '(BNB OR "binance coin")',
    "XRP": "XRP",
    "DOGE": "dogecoin",
}
START = datetime(2022, 10, 1, tzinfo=timezone.utc)
END = datetime(2026, 11, 30, tzinfo=timezone.utc)
STEP = timedelta(days=7) - timedelta(hours=1)  # < 1 semana -> horario
API = "https://api.gdeltproject.org/api/v2/doc/doc"
LIMIT_MSG = "Please limit requests"


def get(query, a, b):
    params = {
        "query": query,
        "mode": "timelinevolraw",
        "format": "json",
        "startdatetime": a.strftime("%Y%m%d%H%M%S"),
        "enddatetime": b.strftime("%Y%m%d%H%M%S"),
    }
    url = API + "?" + urllib.parse.urlencode(params)
    wait = 90
    for _ in range(12):
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                txt = r.read().decode("utf-8", "replace")
        except Exception as e:  # red o 5xx
            txt = f"ERR {e}"
        if txt.lstrip().startswith("{"):
            time.sleep(30)
            return json.loads(txt)
        if LIMIT_MSG not in txt:
            print("respuesta rara:", txt[:200], flush=True)
        time.sleep(wait)
        wait = min(wait * 2, 600)
    raise RuntimeError("GDELT sigue limitando tras 12 intentos")



def done(status):
    with open(DONE, "w") as f:
        f.write(status + "\n")


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    seen = set()
    if os.path.exists(OUT):
        with open(OUT) as f:
            for row in csv.DictReader(f):
                seen.add((row["coin"], row["win"]))
    new = not os.path.exists(OUT)
    fh = open(OUT, "a", newline="")
    w = csv.writer(fh)
    if new:
        w.writerow(["coin", "win", "ts_utc", "count", "norm"])
    try:
        for coin, q in QUERIES.items():
            a = START
            while a < END:
                b = min(a + STEP, END)
                win = a.strftime("%Y%m%d%H")
                if (coin, win) not in seen:
                    js = get(q, a, b)
                    data = (js.get("timeline") or [{}])[0].get("data", [])
                    if data and len(data) < 50 and (b - a) > timedelta(days=3):
                        done(f"NO_HOURLY {coin} {win} n={len(data)}")
                        return
                    for p in data:
                        w.writerow([coin, win, p["date"], p["value"], p.get("norm", "")])
                    if not data:
                        w.writerow([coin, win, "", "", ""])
                    fh.flush()
                    print(coin, win, len(data), flush=True)
                a = b
        done("OK")
    except Exception as e:
        done(f"ERROR {e}")
        raise
    finally:
        fh.close()


if __name__ == "__main__":
    sys.exit(main())
