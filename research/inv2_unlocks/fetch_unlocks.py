"""Familia Investigación #2 · baja calendarios de desbloqueo de DefiLlama (gratis) y mapea a símbolos.

Uso: ~/.cache/opentrading_round4/venv/bin/python research/inv2_unlocks/fetch_unlocks.py
Salida en ~/.cache/opentrading_unlocks/data: <slug>.json, symbols.json, FETCH_DONE.
"""
import json
import os
import time
import urllib.request

DATA = os.path.expanduser("~/.cache/opentrading_unlocks/data")
BASE = "https://defillama-datasets.llama.fi"


def get(url, tries=3):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read())
        except Exception as e:  # noqa: BLE001
            if i == tries - 1:
                print("FAIL", url, e, flush=True)
                return None
            time.sleep(2)


def main():
    os.makedirs(DATA, exist_ok=True)
    slugs = get(f"{BASE}/emissionsProtocolsList")
    print(len(slugs), "protocolos", flush=True)
    tokens = {}
    for i, s in enumerate(slugs):
        p = os.path.join(DATA, f"{s}.json")
        if not os.path.exists(p):
            d = get(f"{BASE}/emissions/{s}")
            if d is None:
                continue
            json.dump(d, open(p, "w"))
        d = json.load(open(p))
        tok = (d.get("metadata") or {}).get("token")
        if tok:
            tokens[s] = {"token": tok, "gecko_id": d.get("gecko_id"), "name": d.get("name")}
        if i % 25 == 0:
            print(i, s, flush=True)
    # símbolo vía coins.llama.fi (acepta chain:address y coingecko:id)
    keys = sorted({v["token"] for v in tokens.values()})
    sym = {}
    for j in range(0, len(keys), 40):
        chunk = ",".join(keys[j : j + 40])
        r = get(f"https://coins.llama.fi/prices/current/{chunk}")
        for k, v in ((r or {}).get("coins") or {}).items():
            sym[k] = v.get("symbol")
    for s, v in tokens.items():
        v["symbol"] = sym.get(v["token"])
    json.dump(tokens, open(os.path.join(DATA, "symbols.json"), "w"), indent=1)
    open(os.path.join(DATA, "FETCH_DONE"), "w").write(str(len(tokens)))
    print("DONE", len(tokens), sum(1 for v in tokens.values() if v["symbol"]), flush=True)


if __name__ == "__main__":
    main()
