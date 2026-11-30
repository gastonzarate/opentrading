"""Familia Investigación 13 · conteo previo (sin precios del perp): listados USD de Coinbase de monedas con perp USDT-M.

Para cada base con perp de Binance (allperps_daily.pkl), busca la primera vela diaria de <BASE>-USD en la API pública de
Coinbase Exchange desde el primer día del perp; si Coinbase ya cotizaba ese día, no es episodio (listado previo al perp).
Salida: out_coinbase.json con (base, día del primer trade en Coinbase) y conteo IS / OOS. No mira precios del perp.

Uso: ~/.cache/opentrading_round4/venv/bin/python research/inv9_releases/count_coinbase.py
"""
import json
import os
import pickle
import time
import urllib.request
from collections import Counter
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
ALL = os.path.expanduser("~/.cache/opentrading_round5/allperps_daily.pkl")
API = "https://api.exchange.coinbase.com"


def get(url):
    for k in range(5):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "opentrading-research"})
            return json.load(urllib.request.urlopen(req, timeout=20))
        except Exception:
            time.sleep(1 + 2 * k)
    return None


def main():
    D = pickle.load(open(ALL, "rb"))
    prods = {p["base_currency"]: p["id"] for p in get(f"{API}/products") if p["quote_currency"] == "USD"}
    res, c = [], Counter()
    for sym in D["close"].columns:
        base = sym[:-4]
        for pre in ("1000000", "1000"):
            if base.startswith(pre):
                base = base[len(pre):]
        if base not in prods:
            continue
        f0 = D["close"][sym].first_valid_index().to_pydatetime().replace(tzinfo=timezone.utc)
        s, first = f0, None
        end = datetime(2026, 11, 1, tzinfo=timezone.utc)
        while s < end and first is None:
            e = min(s + timedelta(days=299), end)
            rows = get(f"{API}/products/{prods[base]}/candles?granularity=86400&start={s:%Y-%m-%d}&end={e:%Y-%m-%d}")
            time.sleep(0.12)
            if rows:
                first = datetime.fromtimestamp(min(r[0] for r in rows), timezone.utc)
            s = e
        if first is None:
            continue
        new = first.date() > f0.date()
        d = first.strftime("%Y-%m-%d")
        seg = "IS" if d <= "2026-05-31" else ("OOS" if d <= "2026-10-31" else None)
        res.append({"sym": sym, "product": prods[base], "perp_first": f0.strftime("%Y-%m-%d"), "cb_first": d,
                    "episodio": bool(new and seg)})
        if new and seg:
            c[seg] += 1
            c[f"{seg}_{d[:4]}"] += 1
        print(sym, d, new, flush=True)
    json.dump({"conteo": dict(sorted(c.items())), "filas": res}, open(os.path.join(HERE, "out_coinbase.json"), "w"),
              indent=1)
    print(json.dumps(dict(sorted(c.items()))))


if __name__ == "__main__":
    main()
