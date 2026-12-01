"""Inv familia 18 (nueva): stablecoins circulantes por cadena (DefiLlama stablecoincharts/{chain}, gratis).
Cuenta episodios IS (2021-01-01 .. 2026-05-31): cadena-día con flujo 7 d (Δ log supply 7 d) a |z| >= 2
frente a su propia media/σ de 90 d, separados >= 7 d por cadena; y semanas con >= 8 cadenas (sección cruzada)."""
import json, pathlib, urllib.request, time, math, collections, datetime as dt
C = pathlib.Path.home() / ".cache/opentrading_inv18/stbl"; C.mkdir(parents=True, exist_ok=True)
CHAINS = {"Ethereum": "ETH", "Solana": "SOL", "BSC": "BNB", "Tron": "TRX", "Avalanche": "AVAX", "Arbitrum": "ARB",
          "Polygon": "POL", "OP Mainnet": "OP", "Aptos": "APT", "Sui": "SUI", "TON": "TON", "Near": "NEAR", "Sei": "SEI",
          "Sonic": "S", "Fantom": "FTM", "Cardano": "ADA", "Algorand": "ALGO", "Stellar": "XLM", "XRPL": "XRP", "Celo": "CELO",
          "Mantle": "MNT", "Kava": "KAVA", "Hedera": "HBAR", "Injective": "INJ", "Starknet": "STRK", "zkSync Era": "ZK",
          "Base": None, "Hyperliquid L1": "HYPE", "Berachain": "BERA", "Cronos": "CRO"}
A, B = dt.date(2021, 1, 1), dt.date(2026, 5, 31)
ser = {}
for ch, tok in CHAINS.items():
    f = C / (ch.replace(" ", "_") + ".json")
    if not f.exists():
        f.write_bytes(urllib.request.urlopen("https://stablecoins.llama.fi/stablecoincharts/" + urllib.parse.quote(ch), timeout=30).read()); time.sleep(0.3)
    rows = json.loads(f.read_text())
    s = {dt.date.fromtimestamp(int(r["date"])): (r.get("totalCirculatingUSD") or {}).get("peggedUSD", 0) for r in rows}
    s = {k: v for k, v in s.items() if v and v > 50e6}  # cadena con > 50 M USD de stables
    if tok and s: ser[ch] = s
import urllib.parse
ep, wk = collections.Counter(), collections.Counter()
per_year = collections.Counter()
for ch, s in ser.items():
    days = sorted(s); last = None
    fl = {}
    for d in days:
        p = d - dt.timedelta(days=7)
        if p in s: fl[d] = math.log(s[d] / s[p])
    fds = sorted(fl)
    for i, d in enumerate(fds):
        if not (A <= d <= B): continue
        hist = [fl[x] for x in fds[max(0, i - 97):i - 7]]
        if len(hist) < 60: continue
        m = sum(hist) / len(hist); sd = (sum((h - m) ** 2 for h in hist) / len(hist)) ** .5
        if sd == 0: continue
        z = (fl[d] - m) / sd
        if abs(z) >= 2 and (last is None or (d - last).days >= 7):
            ep[ch] += 1; per_year[d.year] += 1; last = d
        if d.weekday() == 0: wk[d] += 1
print("cadenas con datos:", len(ser))
print("episodios |z|>=2 IS:", sum(ep.values()), dict(per_year), "por cadena:", dict(ep.most_common()))
print("semanas IS con >= 8 cadenas:", sum(1 for v in wk.values() if v >= 8), "de", len(wk))
