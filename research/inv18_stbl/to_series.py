"""Convierte ~/.cache/opentrading_inv18/stbl/{cadena}.json (count_stbl.py) a data/stbl/{SYM}.json {fecha: USD}."""
import json, pathlib, datetime as dt
C = pathlib.Path.home() / ".cache/opentrading_inv18"
M = {"Ethereum": "ETHUSDT", "Solana": "SOLUSDT", "BSC": "BNBUSDT", "Tron": "TRXUSDT", "Avalanche": "AVAXUSDT", "Arbitrum": "ARBUSDT",
     "Polygon": ["MATICUSDT", "POLUSDT"], "OP Mainnet": "OPUSDT", "Aptos": "APTUSDT", "Sui": "SUIUSDT", "TON": "TONUSDT", "Near": "NEARUSDT",
     "Sei": "SEIUSDT", "Fantom": "FTMUSDT", "Sonic": "SUSDT", "Cardano": "ADAUSDT", "Algorand": "ALGOUSDT", "Stellar": "XLMUSDT",
     "XRPL": "XRPUSDT", "Celo": "CELOUSDT", "Mantle": "MNTUSDT", "Kava": "KAVAUSDT", "Hedera": "HBARUSDT", "Injective": "INJUSDT",
     "Starknet": "STRKUSDT", "zkSync Era": "ZKUSDT", "Hyperliquid L1": "HYPEUSDT", "Berachain": "BERAUSDT"}
out = C / "data/stbl"; out.mkdir(parents=True, exist_ok=True)
for ch, syms in M.items():
    rows = json.loads((C / "stbl" / (ch.replace(" ", "_") + ".json")).read_text())
    s = {dt.datetime.utcfromtimestamp(int(r["date"])).date().isoformat(): (r.get("totalCirculatingUSD") or {}).get("peggedUSD", 0) for r in rows}
    s = {k: v for k, v in s.items() if v and v > 50e6}
    for sym in (syms if isinstance(syms, list) else [syms]):
        (out / f"{sym}.json").write_text(json.dumps(s))
print("ok", len(list(out.iterdir())))
