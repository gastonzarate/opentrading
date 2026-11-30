"""Inv familia 20: cuenta episodios IS (< 2026-06-01) de perps USDT nuevos en Bybit
cuyo token ya tenía perp USDT-M en Binance >= 30 días antes (onboardDate de fapi exchangeInfo)."""
import json, re, pathlib, urllib.request, collections, datetime as dt
C = pathlib.Path.home() / ".cache/opentrading_inv18"
rows = json.loads((C / "bybit_newcrypto.json").read_text())
ei = json.load(urllib.request.urlopen("https://fapi.binance.com/fapi/v1/exchangeInfo", timeout=30))
onb = {s["symbol"]: s["onboardDate"] for s in ei["symbols"] if s["contractType"] == "PERPETUAL" and s["quoteAsset"] == "USDT"}
pt = lambda r: r.get("publishTime") or r["dateTimestamp"]
ts = [pt(r) for r in rows]
print("rango avisos:", dt.datetime.utcfromtimestamp(min(ts)/1e3).date(), "->", dt.datetime.utcfromtimestamp(max(ts)/1e3).date())
IS_END = dt.datetime(2026, 6, 1).timestamp() * 1e3
ep, days, yr, oos = set(), set(), collections.Counter(), 0
for r in rows:
    t = r["title"]
    if "perpetual" not in t.lower() or "tradfi" in t.lower():
        continue
    for sym in set(re.findall(r"\b([0-9A-Z]{2,15}USDT)\b", t)):
        o = onb.get(sym)
        if o is None or o > pt(r) - 30 * 86400e3:
            continue
        d = dt.datetime.utcfromtimestamp(pt(r) / 1e3).date()
        if pt(r) >= IS_END:
            oos += 1; continue
        ep.add((d, sym)); days.add(d); yr[d.year] += 1
print("episodios IS (día, símbolo):", len(ep), "días distintos:", len(days), "por año:", dict(sorted(yr.items())), "OOS:", oos)
