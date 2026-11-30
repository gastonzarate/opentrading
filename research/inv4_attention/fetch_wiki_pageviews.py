"""Baja vistas diarias de Wikipedia (en, usuarios humanos) de los artículos de cada moneda del universo de Inv #4.

Uso: ~/.cache/opentrading_round4/venv/bin/python research/inv4_attention/fetch_wiki_pageviews.py
Salida: $INV4_DATA (por defecto ~/.cache/opentrading_inv4/data)/wiki/<SYMBOL>.json,
        titles.json (título pedido -> título canónico tras redirecciones) y FETCH_DONE al terminar.
API pública de Wikimedia sin clave (agent=user excluye bots y spiders). Reanuda: salta archivos ya bajados.
El universo y los títulos están fijados en PREREG_INV4_attention.md antes de ver resultados.
"""
import json
import os
import time
import urllib.parse
import urllib.request

DATA = os.environ.get("INV4_DATA", os.path.expanduser("~/.cache/opentrading_inv4/data"))
OUT = os.path.join(DATA, "wiki")
UA = {"User-Agent": "opentrading-research/1.0 (research backtest; contact via GitHub gastonzarate)"}
START, END = "20150701", "20261031"

# Símbolo del perp USDT-M -> artículo de en.wikipedia (se resuelven redirecciones).
UNIVERSE = {
    "BTCUSDT": "Bitcoin", "ETHUSDT": "Ethereum", "XRPUSDT": "XRP Ledger", "DOGEUSDT": "Dogecoin",
    "ADAUSDT": "Cardano (blockchain platform)", "SOLUSDT": "Solana (blockchain platform)",
    "LTCUSDT": "Litecoin", "DOTUSDT": "Polkadot (cryptocurrency)", "LINKUSDT": "Chainlink (blockchain)",
    "1000SHIBUSDT": "Shiba Inu (cryptocurrency)", "TRXUSDT": "Tron (cryptocurrency)",
    "BCHUSDT": "Bitcoin Cash", "ETCUSDT": "Ethereum Classic", "XLMUSDT": "Stellar (payment network)",
    "XMRUSDT": "Monero", "AVAXUSDT": "Avalanche (blockchain platform)", "BNBUSDT": "Binance",
    "EOSUSDT": "EOS.IO", "ZECUSDT": "Zcash", "DASHUSDT": "Dash (cryptocurrency)",
    "NEOUSDT": "NEO (cryptocurrency)", "IOTAUSDT": "IOTA (technology)", "XTZUSDT": "Tezos",
    "ALGOUSDT": "Algorand", "FILUSDT": "Filecoin", "UNIUSDT": "Uniswap", "AAVEUSDT": "Aave",
    "MKRUSDT": "MakerDAO", "ICPUSDT": "Internet Computer", "NEARUSDT": "Near Protocol",
    "APTUSDT": "Aptos (blockchain)", "SUIUSDT": "Sui (blockchain)", "TONUSDT": "TON (blockchain)",
    "HBARUSDT": "Hedera (distributed ledger)", "VETUSDT": "VeChain", "1000PEPEUSDT": "Pepe (cryptocurrency)",
    "ARBUSDT": "Arbitrum", "OPUSDT": "Optimism (blockchain)", "WLDUSDT": "World (blockchain)",
    "SANDUSDT": "The Sandbox (video game)", "MANAUSDT": "Decentraland", "AXSUSDT": "Axie Infinity",
    "GRTUSDT": "The Graph (blockchain)", "KSMUSDT": "Kusama (cryptocurrency)", "ZILUSDT": "Zilliqa",
    "QTUMUSDT": "Qtum", "ONTUSDT": "Ontology (blockchain)", "WAVESUSDT": "Waves (blockchain)",
    "TRUMPUSDT": "$Trump", "STXUSDT": "Stacks (blockchain)",
}


def get(url):
    for i in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            time.sleep(2 ** i)
        except Exception:
            time.sleep(2 ** i)
    return None


def canonical(title):
    q = urllib.parse.urlencode({"action": "query", "titles": title, "redirects": 1, "format": "json"})
    d = None
    for i in range(5):  # la API de resolución corta con 429 en ráfagas: reintentar antes de dar el título por perdido
        d = get("https://en.wikipedia.org/w/api.php?" + q)
        if d:
            break
        time.sleep(5 * (i + 1))
    if not d:
        return None
    pages = d.get("query", {}).get("pages", {})
    for p in pages.values():
        if "missing" in p:
            return None
        return p["title"]
    return None


def main():
    os.makedirs(OUT, exist_ok=True)
    titles = {}
    for sym, t in UNIVERSE.items():
        path = os.path.join(OUT, f"{sym}.json")
        c = canonical(t)
        time.sleep(1.0)
        # PREREG: "perps con artículo propio". Si la redirección cae en una desambiguación o en el artículo
        # de otro símbolo del universo (p. ej. Optimism → Ethereum), no hay artículo propio: se excluye.
        otros = {v for k, v in UNIVERSE.items() if k != sym} | {x["canonico"] for x in titles.values() if x["canonico"]}
        if c is not None and ("(disambiguation)" in c or c in otros):
            titles[sym] = {"pedido": t, "canonico": c, "excluido": "sin artículo propio"}
            if os.path.exists(path):
                os.remove(path)
            print(sym, t, "->", c, "(excluido: sin artículo propio)", flush=True)
            continue
        titles[sym] = {"pedido": t, "canonico": c}
        if os.path.exists(path) and os.path.getsize(path) <= 2:
            os.remove(path)  # serie vacía de una corrida anterior: reintentar
        if c is None or os.path.exists(path):
            print(sym, t, "->", c, "(salta)", flush=True)
            continue
        art = urllib.parse.quote(c.replace(" ", "_"), safe="")
        url = ("https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia/"
               f"all-access/user/{art}/daily/{START}/{END}")
        d = get(url)
        items = (d or {}).get("items", [])
        with open(path, "w") as f:
            json.dump({x["timestamp"][:8]: x["views"] for x in items}, f)
        print(sym, c, len(items), flush=True)
        time.sleep(0.3)
    with open(os.path.join(DATA, "titles.json"), "w") as f:
        json.dump(titles, f, indent=1, ensure_ascii=False)
    open(os.path.join(DATA, "FETCH_DONE"), "w").write("ok")


if __name__ == "__main__":
    main()
