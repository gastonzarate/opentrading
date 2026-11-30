"""Inv familia 19 (nueva): demanda de préstamo on-chain por token (Aave v2/v3, Compound v3) vía DefiLlama yields
(gratis: /pools y /chart/{pool}; apyBase de depósito = tasa de préstamo × utilización). Cuenta episodios IS
token-día con Δ7d de apyBase a z >= 2 (frente a 90 d), separados >= 7 d por token, solo tokens con perp USDT-M."""
import json, pathlib, urllib.request, urllib.error, time, collections, datetime as dt
C = pathlib.Path.home() / ".cache/opentrading_inv18/aave"; C.mkdir(parents=True, exist_ok=True)
pools = json.load(open(pathlib.Path.home() / ".cache/opentrading_inv18/pools.json"))["data"]
ei = json.load(urllib.request.urlopen("https://fapi.binance.com/fapi/v1/exchangeInfo", timeout=30))
perp = {s["baseAsset"] for s in ei["symbols"] if s["contractType"] == "PERPETUAL" and s["quoteAsset"] == "USDT"}
alias = {"WETH": "ETH", "WBTC": "BTC", "WAVAX": "AVAX", "WMATIC": "MATIC", "WPOL": "POL", "WBNB": "BNB", "WS": "S"}
best = {}
for p in pools:
    if p["project"] not in ("aave-v3", "aave-v2", "compound-v3", "spark", "radiant-v2", "venus-core-pool"): continue
    sym = alias.get(p["symbol"], p["symbol"])
    if sym in ("BTC", "ETH") or sym not in perp or p["stablecoin"]: continue
    if p["tvlUsd"] > best.get(sym, (0,))[0]: best[sym] = (p["tvlUsd"], p["pool"], p["project"], p["chain"])
A, B = dt.date(2021, 1, 1), dt.date(2026, 5, 31)
ep, yr, per = 0, collections.Counter(), {}
for sym, (_, pool, proj, ch) in sorted(best.items()):
    f = C / f"{pool}.json"
    if not f.exists():
        for k in range(6):
            try:
                f.write_bytes(urllib.request.urlopen(f"https://yields.llama.fi/chart/{pool}", timeout=30).read()); break
            except urllib.error.HTTPError as e:
                if e.code != 429: raise
                time.sleep(5 * (k + 1))
        time.sleep(1.5)
        if not f.exists(): continue
    rows = json.loads(f.read_text()).get("data", [])
    s = {dt.date.fromisoformat(r["timestamp"][:10]): r.get("apyBase") for r in rows if r.get("apyBase") is not None}
    ds = sorted(s); fl = {d: s[d] - s[d - dt.timedelta(days=7)] for d in ds if d - dt.timedelta(days=7) in s}
    fd = sorted(fl); last = None; n = 0
    for i, d in enumerate(fd):
        if not (A <= d <= B): continue
        h = [fl[x] for x in fd[max(0, i - 97):i - 7]]
        if len(h) < 60: continue
        m = sum(h) / len(h); sd = (sum((v - m) ** 2 for v in h) / len(h)) ** .5
        if sd > 0 and (fl[d] - m) / sd >= 2 and (last is None or (d - last).days >= 7):
            n += 1; yr[d.year] += 1; last = d
    per[sym] = (n, proj, ch, ds[0].isoformat() if ds else None)
print("tokens:", len(per)); print("episodios IS z>=2 (sube la demanda de préstamo):", sum(v[0] for v in per.values()), dict(sorted(yr.items())))
print(per)
