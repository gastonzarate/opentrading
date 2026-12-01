"""Inv familia 19: altas de margen (cross/isolated) en Binance separadas del listado spot, desde el catálogo 48 del CMS
(cache ~/.cache/opentrading_inv9/cms48.json). Episodio = (día, token) con perp USDT-M >= 30 d antes; independientes = días."""
import json, re, collections, datetime as dt, urllib.request, pathlib
x = json.load(open(pathlib.Path.home() / ".cache/opentrading_inv9/cms48.json"))
ei = json.load(urllib.request.urlopen("https://fapi.binance.com/fapi/v1/exchangeInfo", timeout=30))
onb = {s["baseAsset"]: s["onboardDate"] for s in ei["symbols"] if s["contractType"] == "PERPETUAL" and s["quoteAsset"] == "USDT"}
IS = dt.datetime(2026, 6, 1).timestamp() * 1e3
STOP = {"BINANCE", "MARGIN", "CROSS", "ISOLATED", "ADDS", "AND", "MORE", "PAIRS", "NEW", "ON", "FOR", "TRADING", "ENABLED", "WILL", "ADD", "USDT", "BTC", "FDUSD", "USDC", "BNB", "TRY", "EUR"}
ep, days, oos, yr = set(), set(), 0, collections.Counter()
for a in x:
    t = a["title"]
    if "margin" not in t.lower() or "futures" in t.lower() or re.search(r"earn|convert|will list|delist|remove|removal|tier|collateral|interest|ratio|airdrop", t, re.I):
        continue
    if not re.search(r"adds|enabled|will add|launch", t, re.I):
        continue
    toks = {w for w in re.findall(r"\b([A-Z0-9]{2,10})\b", re.sub(r"\(.*?\)|-\s*\d{4}-\d{2}-\d{2}", "", t))} - STOP
    for k in toks:
        o = onb.get(k)
        if o is None or o > a["releaseDate"] - 30 * 86400e3: continue
        d = dt.datetime.utcfromtimestamp(a["releaseDate"] / 1e3).date()
        if a["releaseDate"] >= IS: oos += 1; continue
        ep.add((d, k)); days.add(d); yr[d.year] += 1
print("episodios IS (día, token):", len(ep), "días:", len(days), dict(sorted(yr.items())), "OOS:", oos)
