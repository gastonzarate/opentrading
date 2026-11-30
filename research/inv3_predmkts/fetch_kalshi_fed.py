"""Baja velas horarias de los mercados de tasa de la Fed de Kalshi (series FED y KXFED).

Uso: python research/inv3_predmkts/fetch_kalshi_fed.py
Salida: $INV3_DATA (por defecto ~/.cache/opentrading_inv3/data)/kalshi_fed/<ticker>.json
         y markets.json con metadatos (strike, close_time). Al terminar escribe FETCH_DONE.
API pública sin clave. Mercados viejos en /historical, recientes en /series/<s>/markets.
Reanuda: salta archivos ya bajados.
"""
import json
import os
import time
import urllib.request

API = "https://api.elections.kalshi.com/trade-api/v2"
DATA = os.environ.get("INV3_DATA", os.path.expanduser("~/.cache/opentrading_inv3/data"))
OUT = os.path.join(DATA, "kalshi_fed")
CHUNK = 4000 * 3600  # ~4000 velas horarias por pedido


def get(url, tries=4):
    for i in range(tries):
        try:
            with urllib.request.urlopen(url, timeout=30) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            time.sleep(2 * (i + 1))
        except Exception:
            time.sleep(2 * (i + 1))
    return None


def events():
    ev = []
    for s in ("KXFED",):
        d = get(f"{API}/events?series_ticker={s}&limit=200")
        ev += [e["event_ticker"] for e in d["events"]]
    return ev


def markets(evt):
    for base in (f"{API}/historical/markets", f"{API}/markets"):
        d = get(f"{base}?event_ticker={evt}&limit=200")
        if d and d.get("markets"):
            return d["markets"], base.endswith("historical/markets")
    return [], False


def iso(ts):
    import datetime as dt
    return int(dt.datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp())


def candles(m, hist):
    t0, t1 = iso(m["open_time"]), min(iso(m["close_time"]), int(time.time()))
    series = m["event_ticker"].split("-")[0]
    out = []
    s = t0
    while s < t1:
        e = min(s + CHUNK, t1)
        if hist:
            u = f"{API}/historical/markets/{m['ticker']}/candlesticks?start_ts={s}&end_ts={e}&period_interval=60"
        else:
            u = f"{API}/series/{series}/markets/{m['ticker']}/candlesticks?start_ts={s}&end_ts={e}&period_interval=60"
        d = get(u)
        if d is None and not hist:
            u = f"{API}/historical/markets/{m['ticker']}/candlesticks?start_ts={s}&end_ts={e}&period_interval=60"
            d = get(u)
        if d:
            out += d.get("candlesticks", [])
        s = e
        time.sleep(0.15)
    return out


def main():
    os.makedirs(OUT, exist_ok=True)
    meta = []
    for evt in events():
        ms, hist = markets(evt)
        for m in ms:
            meta.append({k: m.get(k) for k in ("ticker", "event_ticker", "floor_strike", "strike_type",
                                                 "open_time", "close_time", "result")} | {"hist": hist})
            f = os.path.join(OUT, m["ticker"] + ".json")
            if os.path.exists(f) or iso(m["open_time"]) > time.time():
                continue
            c = candles(m, hist)
            with open(f, "w") as fh:
                json.dump(c, fh)
            print(evt, m["ticker"], len(c), flush=True)
    with open(os.path.join(DATA, "markets.json"), "w") as fh:
        json.dump(meta, fh)
    open(os.path.join(DATA, "FETCH_DONE"), "w").write(str(len(meta)))


if __name__ == "__main__":
    main()
