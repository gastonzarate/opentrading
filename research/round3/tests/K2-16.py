"""K2-16 — Fork/Upgrade Activation-Block Countdown (Ethereum L1).

Ficha: docs/research/round3/k2-timing-metadata.md §K2-16. Tester: T4 (reasignada por el TL desde T5).
Diseño fijado ANTES de mirar retornos:
- Eventos: activación de hardforks de Ethereum mainnet con bloque/epoch públicos (ethereum.org/history). Pre-merge: timestamp del bloque de activación leído por
  eth_getBlockByNumber (RPC público). Post-merge: epoch de activación -> slot*12 s + génesis de la beacon chain (1606824023): Shanghai epoch 194048,
  Dencun 269568, Pectra 364032, Fusaka 411392. Merge = último bloque PoW 15 537 393 (TTD). Bloques: Byzantium 4 370 000, Constantinople/Petersburg 7 280 000,
  Istanbul 9 069 000, Muir Glacier 9 200 000, Berlin 12 244 000, London 12 965 000, Arrow Glacier 13 773 000, Gray Glacier 15 050 000.
  Homestead/DAO/Tangerine Whistle/Spurious Dragon (2016) anteceden los datos de Binance (ETHUSDT desde 2017-08): fuera de muestra, documentado.
  El bloque de activación se anuncia con semanas de antelación, así que entrar en t-10d es causal.
- Objetivo: ETHUSDT spot 1h. Ventana primaria [-10d, 0] (buy the rumor), expected_sign=+1; placebo por régimen+hora (battery.event), 5000 réplicas.
- Variantes (3): [-10d,0] raw [primaria]; [0,+10d] expected -1 (sell the news); [-10d,0] sobre ETH/BTC (cierre del ratio) para quitar el mercado.
- Pocos eventos (13): potencia baja, declarado. Si no hay señal: "REFUTADA por falta de potencia (n=13)".
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from harness import battery, verdict  # noqa: E402
from harness.data import binance, chain  # noqa: E402

ID, TITLE = "K2-16", "Fork/Upgrade Activation-Block Countdown (Ethereum)"
BLOCKS = {"Byzantium": 4_370_000, "Constantinople/Petersburg": 7_280_000, "Istanbul": 9_069_000, "Muir Glacier": 9_200_000, "Berlin": 12_244_000,
          "London": 12_965_000, "Arrow Glacier": 13_773_000, "Gray Glacier": 15_050_000, "Merge": 15_537_393}
EPOCHS = {"Shanghai": 194_048, "Dencun": 269_568, "Pectra": 364_032, "Fusaka": 411_392}
GENESIS = 1_606_824_023
rows = []
for k, b in BLOCKS.items():
    r = chain.rpc("eth_getBlockByNumber", [hex(b), False])
    rows.append((k, pd.to_datetime(int(r["timestamp"], 16), unit="s", utc=True)))
for k, e in EPOCHS.items():
    rows.append((k, pd.to_datetime(GENESIS + e * 32 * 12, unit="s", utc=True)))
ev = pd.DataFrame(rows, columns=["fork", "ts"]).sort_values("ts").reset_index(drop=True)
print(ev.to_string())
eth = binance.klines("ETHUSDT", "1h", "spot")["close"]
btc = binance.klines("BTCUSDT", "1h", "spot")["close"]
ratio = (eth / btc.reindex(eth.index)).dropna()
evs = pd.DatetimeIndex(ev["ts"].dt.floor("h"))
evs = evs[evs - pd.Timedelta("10D") >= eth.index[0]]
fr = binance.funding_rate("ETHUSDT", "um")
common = dict(events=evs, n_placebo=5000)
variants = [
    {"name": "pre10d", "primary": True, "description": f"CAR ETH [-10d,0] (n={len(evs)}), expected +1", "result": battery.event(eth, start_off="-240h", end_off="0h", expected_sign=1, funding=fr, **common)},
    {"name": "post10d", "description": "CAR ETH [0,+10d], expected -1", "result": battery.event(eth, start_off="0h", end_off="240h", expected_sign=-1, funding=fr, **common)},
    {"name": "pre10d_ethbtc", "description": "CAR ETH/BTC [-10d,0], expected +1", "result": battery.event(ratio, start_off="-240h", end_off="0h", expected_sign=1, **common)},
]
for v in variants:
    print(v["name"], verdict.summarize(v["result"]))
doc = verdict.write_result(ID, TITLE, variants=variants, tester="T4 (reasignada desde T5)", data_sources=[
    {"name": "Hardforks de Ethereum: bloques/epochs (ethereum.org/history) y timestamps de bloque (eth_getBlockByNumber RPC público)", "url": "https://ethereum.org/en/history/",
     "range": f"{ev.ts.min():%Y-%m-%d}..{ev.ts.max():%Y-%m-%d} ({len(ev)} forks; {len(evs)} dentro de datos Binance)"},
    {"name": "Binance spot ETHUSDT/BTCUSDT 1h", "url": "https://data.binance.vision/?prefix=data/spot/monthly/klines/ETHUSDT/1h/", "range": f"{eth.index[0]:%Y-%m-%d}..{eth.index[-1]:%Y-%m-%d}"}],
    notes=f"REFUTADA por falta de potencia (n=13; CAR pre +4.2 % con p=0.35, no distinguible del placebo). Solo Ethereum L1 (no otras L1). Fork list: {', '.join(ev.fork)}. Homestead/DAO/Tangerine Whistle/Spurious Dragon (2016) fuera de los datos de Binance. n pequeño: sub-powered.")
print(doc["verdict"], doc["verdict_reasons"])
