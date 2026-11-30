"""Familia Investigación #5 · F1-F3 flujos DeFi. Baja series diarias de DefiLlama (API pública sin key).

Uso: ~/.cache/opentrading_round4/venv/bin/python research/inv5_defi/fetch_defillama.py
Salida: $INV5_DATA (por defecto ~/.cache/opentrading_inv5/data)/{tvl,dex,fees}/<SYMBOL>.json con {AAAAMMDD: valor}
y FETCH_DONE. Universo fijo según PREREG_INV5_defi.md (no se cambia tras ver resultados).
"""
import json
import os
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone

DATA = os.environ.get("INV5_DATA", os.path.expanduser("~/.cache/opentrading_inv5/data"))
UA = {"User-Agent": "opentrading-research/1.0 (research backtest)"}

# símbolo del perp → nombre de cadena en DefiLlama (TVL y DEX)
CHAINS = {
    "ETHUSDT": "Ethereum", "SOLUSDT": "Solana", "BNBUSDT": "BSC", "AVAXUSDT": "Avalanche", "TRXUSDT": "Tron",
    "ADAUSDT": "Cardano", "DOTUSDT": "Polkadot", "NEARUSDT": "Near", "SUIUSDT": "Sui", "APTUSDT": "Aptos",
    "ARBUSDT": "Arbitrum", "OPUSDT": "OP Mainnet", "TONUSDT": "TON", "SEIUSDT": "Sei", "INJUSDT": "Injective",
    "FTMUSDT": "Fantom", "SUSDT": "Sonic", "MATICUSDT": "Polygon", "POLUSDT": "Polygon", "ATOMUSDT": "CosmosHub",
    "ALGOUSDT": "Algorand", "HBARUSDT": "Hedera", "TIAUSDT": "Celestia", "STXUSDT": "Stacks", "KAVAUSDT": "Kava",
    "CELOUSDT": "Celo", "ZKUSDT": "ZKsync Era", "STRKUSDT": "Starknet", "BERAUSDT": "Berachain",
    "HYPEUSDT": "Hyperliquid L1",
}
# símbolo del perp → slug de protocolo en DefiLlama (fees)
PROTOCOLS = {
    "UNIUSDT": "uniswap", "AAVEUSDT": "aave", "MKRUSDT": "makerdao", "LDOUSDT": "lido", "CRVUSDT": "curve-finance",
    "COMPUSDT": "compound-finance", "SUSHIUSDT": "sushi", "DYDXUSDT": "dydx", "GMXUSDT": "gmx", "PENDLEUSDT": "pendle",
    "JUPUSDT": "jupiter", "RAYUSDT": "raydium", "CAKEUSDT": "pancakeswap", "SNXUSDT": "synthetix",
    "1INCHUSDT": "1inch-network", "BALUSDT": "balancer", "YFIUSDT": "yearn-finance", "ENAUSDT": "ethena",
    "ETHFIUSDT": "ether.fi", "JTOUSDT": "jito", "MORPHOUSDT": "morpho", "EIGENUSDT": "eigenlayer",
}


def get(url):
    for i in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code in (400, 404):
                return None
            time.sleep(3 * (i + 1))
        except Exception:
            time.sleep(3 * (i + 1))
    return None


def day(ts):
    return datetime.fromtimestamp(int(ts), tz=timezone.utc).strftime("%Y%m%d")


def save(kind, sym, series, log):
    os.makedirs(os.path.join(DATA, kind), exist_ok=True)
    with open(os.path.join(DATA, kind, f"{sym}.json"), "w") as f:
        json.dump(series, f)
    log.append({"kind": kind, "sym": sym, "n": len(series)})
    print(kind, sym, len(series), flush=True)


def main():
    log = []
    q = urllib.parse.quote
    for sym, ch in CHAINS.items():
        d = get(f"https://api.llama.fi/v2/historicalChainTvl/{q(ch)}")
        save("tvl", sym, {day(x["date"]): float(x["tvl"]) for x in (d or [])}, log)
        d = get(f"https://api.llama.fi/overview/dexs/{q(ch)}?excludeTotalDataChartBreakdown=true")
        save("dex", sym, {day(t): float(v) for t, v in ((d or {}).get("totalDataChart") or [])}, log)
        time.sleep(0.5)
    for sym, slug in PROTOCOLS.items():
        d = get(f"https://api.llama.fi/summary/fees/{q(slug)}?dataType=dailyFees")
        save("fees", sym, {day(t): float(v) for t, v in ((d or {}).get("totalDataChart") or [])}, log)
        time.sleep(0.5)
    with open(os.path.join(DATA, "fetch_log.json"), "w") as f:
        json.dump(log, f, indent=1)
    open(os.path.join(DATA, "FETCH_DONE"), "w").write("ok")


if __name__ == "__main__":
    main()
