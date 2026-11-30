"""Inv familia 20 (nueva): fees de gas por cadena (DefiLlama summary/fees/{cadena}, protocolos tipo 'chain', gratis)
→ token nativo. Cuenta episodios IS cadena-día con Δ log fees 7 d a |z| >= 2 frente a 90 d, separados >= 7 d,
y semanas con >= 8 cadenas (sección cruzada)."""
import json, pathlib, urllib.request, urllib.error, time, math, collections, datetime as dt
C = pathlib.Path.home() / ".cache/opentrading_inv18/chainfees"; C.mkdir(parents=True, exist_ok=True)
CH = {"ethereum": "ETH", "solana": "SOL", "bsc": "BNB", "tron": "TRX", "avalanche": "AVAX", "arbitrum": "ARB", "polygon": "POL",
      "optimism": "OP", "aptos": "APT", "sui": "SUI", "ton": "TON", "near": "NEAR", "sei": "SEI", "fantom": "FTM", "cardano": "ADA",
      "algorand": "ALGO", "stellar": "XLM", "xrpl": "XRP", "celo": "CELO", "mantle": "MNT", "hedera": "HBAR", "injective": "INJ",
      "starknet": "STRK", "zksync-era": "ZK", "litecoin": "LTC", "bitcoin-cash": "BCH", "dogecoin": "DOGE", "filecoin": "FIL",
      "cosmos-hub": "ATOM", "polkadot": "DOT", "hyperliquid-l1": "HYPE", "sonic": "S", "berachain": "BERA", "kaia": "KAIA"}
A, B = dt.date(2021, 1, 1), dt.date(2026, 5, 31)
ser = {}
for slug in CH:
    f = C / f"{slug}.json"
    if not f.exists():
        for k in range(5):
            try:
                f.write_bytes(urllib.request.urlopen(f"https://api.llama.fi/summary/fees/{slug}?dataType=dailyFees", timeout=30).read()); break
            except urllib.error.HTTPError as e:
                if e.code == 429: time.sleep(5 * (k + 1)); continue
                f.write_text("{}"); break
        time.sleep(0.5)
    if not f.exists(): continue
    try: tdc = json.loads(f.read_text()).get("totalDataChart") or []
    except Exception: tdc = []
    s = {dt.date.fromtimestamp(int(t)): v for t, v in tdc if v and v > 0}
    if len(s) > 200: ser[slug] = s
ep, yr, wk, per = 0, collections.Counter(), collections.Counter(), {}
for slug, s in ser.items():
    ds = sorted(s); r7 = {}
    for d in ds:
        w = [s.get(d - dt.timedelta(days=j)) for j in range(7)]; w0 = [s.get(d - dt.timedelta(days=7 + j)) for j in range(7)]
        if all(w) and all(w0): r7[d] = math.log(sum(w) / sum(w0))
    fd = sorted(r7); last = None; n = 0
    for i, d in enumerate(fd):
        if not (A <= d <= B): continue
        if d.weekday() == 0: wk[d] += 1
        h = [r7[x] for x in fd[max(0, i - 97):i - 7]]
        if len(h) < 60: continue
        m = sum(h) / len(h); sd = (sum((v - m) ** 2 for v in h) / len(h)) ** .5
        if sd > 0 and abs(r7[d] - m) / sd >= 2 and (last is None or (d - last).days >= 7):
            n += 1; yr[d.year] += 1; last = d
    per[slug] = (n, ds[0].isoformat()); ep += n
print("cadenas con serie:", len(ser), "episodios IS:", ep, dict(sorted(yr.items())))
print("semanas IS con >= 8 cadenas:", sum(1 for v in wk.values() if v >= 8)); print(per)
