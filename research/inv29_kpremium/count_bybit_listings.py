"""Conteo (sin retornos) para una familia candidata: listados spot de Bybit de monedas con perp USDT-M de Binance >= 7 d antes.
Fuente: api.bybit.com/v5/announcements/index type=new_crypto, tag "Spot Listings". Excluye Upbit KRW y Bithumb KRW a +-3 d."""
import json, os, re, time, urllib.request
import pandas as pd
SYM = os.path.expanduser("~/.cache/opentrading_round5/sym"); OUT = os.path.join(os.path.dirname(__file__), "data")
rows, page = [], 1
CACHE = os.path.join(OUT, "bybit_new_crypto.json")
if os.path.exists(CACHE): rows = json.load(open(CACHE)); page = None
while page:
    r = json.load(urllib.request.urlopen(f"https://api.bybit.com/v5/announcements/index?locale=en-US&type=new_crypto&limit=50&page={page}", timeout=20))["result"]["list"]
    if not r: break
    rows += r; page += 1; time.sleep(0.2)
json.dump(rows, open(os.path.join(OUT, "bybit_new_crypto.json"), "w"))
perps = {f[:-4] for f in os.listdir(SYM)}
bh = {(t, d) for t, d in json.load(open(os.path.join(OUT, "bithumb_count.json")))["episodios"]}
eps = []
for a in rows:
    if "Spot Listings" not in a.get("tags", []) and "Spot" not in a.get("tags", []): continue
    txt = a["title"] + " " + a.get("description", "")
    m = re.search(r"\(([A-Z0-9]{2,12})\)\s+on\s+(?:the\s+)?Spot", txt) or re.search(r"\b([A-Z0-9]{2,12})/USDT\b", txt)
    if not m: continue
    t = m.group(1); d = pd.Timestamp(a["startDateTimestamp"] or a["dateTimestamp"], unit="ms").normalize()
    if f"{t}USDT" not in perps: continue
    b = pd.read_pickle(f"{SYM}/{t}USDT.pkl")[0]; b.index = pd.to_datetime(b.index)
    if b.index.min() > d - pd.Timedelta(days=7): continue
    eps.append((t, str(d.date())))
eps = sorted(set(eps))
is_eps = [e for e in eps if "2020-01-01" <= e[1] <= "2026-05-31"]
s = {"anuncios": len(rows), "primero": str(pd.Timestamp(min(a["dateTimestamp"] for a in rows), unit="ms").date()), "total": len(eps), "is": len(is_eps),
     "dias_is": len({d for _, d in is_eps}), "is_por_anio": pd.Series([e[1][:4] for e in is_eps]).value_counts().sort_index().to_dict()}
json.dump({"summary": s, "episodios": eps}, open(os.path.join(OUT, "bybit_count.json"), "w"), indent=1)
print(json.dumps(s))
