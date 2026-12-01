"""Familia Investigación 22 (reemplazo): flujos netos a liquid staking por token.

Conteo de episodios IS antes de listar. Fuente: DefiLlama (gratis)
  /protocols (categoría Liquid Staking) y /protocol/{slug} (tokens por día por cadena).
Unidad de episodio: semana con >= MIN_TOK tokens nativos con historia LST y perp USDT-M de Binance.
"""
import json, os, sys, time, collections, urllib.request
import pandas as pd

D = os.path.join(os.path.dirname(__file__), "data")
os.makedirs(D, exist_ok=True)
IS_END = pd.Timestamp("2026-05-31")
MIN_TVL = 5e6      # USD por token para considerar el token "con LST"
MIN_TOK = 8

# cadena de DefiLlama (clave chainTvls) -> token nativo con perp
NATIVE = {"Ethereum": "ETH", "Solana": "SOL", "Tron": "TRX", "Binance": "BNB", "BSC": "BNB",
          "TON": "TON", "Avalanche": "AVAX", "Near": "NEAR", "Sui": "SUI", "Stacks": "STX",
          "Algorand": "ALGO", "Flare": "FLR", "Injective": "INJ", "Starknet": "STRK",
          "ICP": "ICP", "Elrond": "EGLD", "MultiversX": "EGLD", "Sei": "SEI", "Aptos": "APT",
          "Klaytn": "KLAY", "Filecoin": "FIL", "Celo": "CELO", "IoTeX": "IOTX", "Cosmos": "ATOM",
          "Polkadot": "DOT", "Polygon": "MATIC", "Hyperliquid L1": "HYPE", "Fantom": "FTM",
          "Kava": "KAVA", "Osmosis": "OSMO", "Cardano": "ADA", "Tezos": "XTZ", "Kusama": "KSM",
          "Berachain": "BERA", "Celestia": "TIA", "dYdX": "DYDX", "Moonbeam": "GLMR",
          "Harmony": "ONE", "Terra": "LUNA", "Terra2": None, "Evmos": "EVMOS", "Juno": "JUNO",
          "Persistence": "XPRT", "Stride": None, "Mantle": "MNT", "Monad": "MON"}


def get(url, path):
    if os.path.exists(path):
        return json.load(open(path))
    for _ in range(3):
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                j = json.load(r)
            json.dump(j, open(path, "w"))
            return j
        except Exception as e:
            print("retry", url, e, file=sys.stderr); time.sleep(2)
    return None


def main():
    prots = json.load(open(os.path.join(D, "protocols.json")))
    ls = [p for p in prots if p.get("category") == "Liquid Staking" ] # todos, vivos y muertos (sin sesgo de supervivencia)
    # también los que tuvieron TVL relevante antes (muertos): incluir por tvlPrevMonth o chainTvls
    print("protocolos LST (todos):", len(ls))
    series = collections.defaultdict(lambda: collections.defaultdict(float))  # tok -> date -> usd
    for p in ls:
        j = get(f"https://api.llama.fi/protocol/{p['slug']}", os.path.join(D, f"p_{p['slug']}.json"))
        if not j:
            continue
        for ch, v in (j.get("chainTvls") or {}).items():
            tok = NATIVE.get(ch)
            if not tok or "-" in ch:
                continue
            for row in v.get("tvl", []):
                series[tok][pd.Timestamp(row["date"], unit="s").normalize()] += row["totalLiquidityUSD"]
    perps = pd.read_pickle(os.path.expanduser("~/.cache/opentrading_round5/allperps_daily.pkl"))
    first = first_perp_dates(perps)
    start = {}
    for tok, s in series.items():
        s = pd.Series(s).sort_index()
        ok = s[s >= MIN_TVL]
        if ok.empty:
            continue
        sym = tok + "USDT"
        pf = first.get(sym) or first.get("1000" + sym)
        if tok == "MATIC":
            pf = first.get("MATICUSDT") or first.get("POLUSDT")
        if pf is None:
            print("sin perp:", tok); continue
        start[tok] = max(ok.index[0], pf)
        out = os.path.expanduser("~/.cache/opentrading_inv18/data/lst"); os.makedirs(out, exist_ok=True)
        sym = "POLUSDT" if tok == "MATIC" and "MATICUSDT" not in first else (sym if sym in first else "1000" + sym)
        z = s[s.index >= ok.index[0]]
        for x in (["MATICUSDT", "POLUSDT"] if tok == "MATIC" else [sym]):
            json.dump({d.date().isoformat(): float(v) for d, v in z.items()}, open(os.path.join(out, x + ".json"), "w"))
    print("tokens con LST >= 5M y perp:", len(start))
    for t, d in sorted(start.items(), key=lambda kv: kv[1]):
        print(f"  {t:6s} {d.date()}")
    weeks = pd.date_range("2020-01-06", IS_END, freq="W-MON")
    n = pd.Series([sum(1 for d in start.values() if d <= w) for w in weeks], index=weeks)
    good = n[n >= MIN_TOK]
    print(f"semanas IS con >= {MIN_TOK} tokens: {len(good)} (desde {good.index[0].date() if len(good) else '-'})")
    print("por año:", good.groupby(good.index.year).size().to_dict())
    print("tokens por semana (mediana):", int(good.median()) if len(good) else 0)


def first_perp_dates(perps):
    if isinstance(perps, dict) and "close" in perps:
        c = perps["close"]
        return {k: c[k].first_valid_index() for k in c.columns if c[k].first_valid_index() is not None}
    if isinstance(perps, dict):
        return {k: pd.Timestamp(v.index[0]).normalize() for k, v in perps.items() if len(v)}
    df = perps
    if "symbol" in df.columns:
        dcol = [c for c in df.columns if "date" in c.lower() or "time" in c.lower()][0]
        return df.groupby("symbol")[dcol].min().apply(lambda x: pd.Timestamp(x).normalize()).to_dict()
    return {c: df[c].first_valid_index() for c in df.columns.get_level_values(0).unique()}


if __name__ == "__main__":
    main()
