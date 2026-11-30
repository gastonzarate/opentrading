"""Familia Investigación 30: conteo aproximado de listados KRW de Bithumb con perp USDT-M previo.

Fecha de listado = primer día con vela diaria en Bithumb (candles/months para ubicar el mes,
candles/days para el día). Solo mercados vivos hoy (los deslistados faltan: cota inferior).
Perp previo = el perp de Binance tiene cierre >= 7 d antes del listado. Excluye listados con
Upbit KRW a +-3 d (primer día de Upbit en data/KRW-*.json de count_kpremium.py, si existe).
No mira retornos.
"""
import json, os, time, urllib.request
import pandas as pd

SYM = os.path.expanduser("~/.cache/opentrading_round5/sym")
OUT = os.path.join(os.path.dirname(__file__), "data")


def get(url):
    for _ in range(4):
        try:
            return json.load(urllib.request.urlopen(url, timeout=20))
        except Exception:
            time.sleep(1)
    return []


perps = {f[:-4] for f in os.listdir(SYM)}
mk = [m["market"] for m in get("https://api.bithumb.com/v1/market/all") if m["market"].startswith("KRW-")]
eps = []
for m in mk:
    t = m[4:]
    if f"{t}USDT" not in perps:
        continue
    mo = get(f"https://api.bithumb.com/v1/candles/months?market={m}&count=200")
    time.sleep(0.1)
    if not mo:
        continue
    first_month = mo[-1]["candle_date_time_utc"][:7]
    end = pd.Timestamp(first_month + "-01") + pd.offsets.MonthEnd(2)
    d = get(f"https://api.bithumb.com/v1/candles/days?market={m}&count=200&to={end.date()}T00:00:00")
    time.sleep(0.1)
    if not d:
        continue
    lst = pd.Timestamp(min(r["candle_date_time_utc"][:10] for r in d))
    b = pd.read_pickle(f"{SYM}/{t}USDT.pkl")[0]
    b.index = pd.to_datetime(b.index)
    if b.index.min() > lst - pd.Timedelta(days=7):
        continue
    up = os.path.join(OUT, f"KRW-{t}.json")
    if os.path.exists(up):
        r = json.load(open(up))
        if r and abs((pd.Timestamp(min(x[0] for x in r)) - lst).days) <= 3:
            continue
    eps.append((t, str(lst.date())))
is_eps = [e for e in eps if "2020-01-01" <= e[1] <= "2026-05-31"]
s = {"total": len(eps), "is": len(is_eps), "oos": len([e for e in eps if e[1] > "2026-05-31"]),
     "is_por_anio": pd.Series([e[1][:4] for e in is_eps]).value_counts().sort_index().to_dict()}
json.dump({"summary": s, "episodios": eps}, open(os.path.join(OUT, "bithumb_count.json"), "w"), indent=1)
print(json.dumps(s))
