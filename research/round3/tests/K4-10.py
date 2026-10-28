"""K4-10 — LST Rebase-Day Flow (rebase diario de stETH).

Ficha: docs/research/round3/k4-defi-lag.md §K4-10.
Diseño fijado ANTES de mirar resultados:
- Datos: evento TokenRebased del contrato Lido (stETH, 0xae7a...fE84) vía eth_getLogs desde el bloque 17 266 000 (Lido V2, may-2023).
  El rebase se conoce en el bloque del evento (oracle report ~1/día).
- Primaria: event-study ETHUSDT spot 1h, ventana [0h, +6h] tras el rebase, expected_sign=+1 (reinversión de rewards / claims).
  Placebo: ventanas de 6h que no tocan ningún rebase, emparejadas por régimen 200dMA. (No se puede emparejar por hora: hay un rebase por día.)
  Control de día de la semana: variante con match=(regime, weekday).
- Variantes (3): [0,6h] régimen [primaria]; [0,6h] régimen+día de semana; continua: z30 del rebase (% de rewards del día,
  postTotalEther/preTotalEther) vs retorno ETH 1D/3D.
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from harness import battery, verdict  # noqa: E402
from harness.data import binance, chain  # noqa: E402

ID, TITLE = "K4-10", "LST Rebase-Day Flow"
T = chain.topic("TokenRebased(uint256,uint256,uint256,uint256,uint256,uint256,uint256)")
lg = chain.get_logs("0xae7ab96520DE3A18E5e111B5EaAb095312D7fE84", T, 17_266_000, None, "lido_tokenrebased")
w = lg["data"].map(chain.hex_words)
lg["pre_ether"] = w.map(lambda x: x[3]) / 1e18; lg["post_ether"] = w.map(lambda x: x[4]) / 1e18
lg["ts"] = chain.block_ts(lg["block"]).array
lg = lg.dropna(subset=["ts"]).set_index("ts").sort_index()
lg = lg[~lg.index.duplicated()]
ev = pd.DatetimeIndex(lg.index)
reward = (lg["post_ether"] / lg["pre_ether"] - 1)
hrs = ev.hour.value_counts().sort_index()
px1 = binance.klines("ETHUSDT", "1h", "spot")["close"]
px1d = binance.klines("ETHUSDT", "1d", "spot")["close"]
rz = (reward - reward.rolling(30).mean()) / reward.rolling(30).std()
common = dict(close=px1, events=ev, expected_sign=1, n_placebo=3000)
variants = [
    {"name": "ev_0_6h_regime", "primary": True, "description": "CAR [0,6h] tras rebase vs placebo por régimen",
     "result": battery.event(start_off="0h", end_off="6h", match=("regime",), **common)},
    {"name": "ev_0_6h_regime_weekday", "description": "idem, placebo régimen+día de semana",
     "result": battery.event(start_off="0h", end_off="6h", match=("regime", "weekday"), **common)},
    {"name": "reward_z30", "description": "z30 del % de rewards del rebase vs ETH 1D/3D",
     "result": battery.continuous(rz.dropna(), close=px1d, horizons=["1D", "3D"], primary="1D", expected_sign=1, n_perm=3000)},
]
for v in variants:
    print(v["name"], verdict.summarize(v["result"]))
doc = verdict.write_result(ID, TITLE, variants=variants, tester="T4", data_sources=[
    {"name": "Lido stETH TokenRebased (eth_getLogs RPC público)", "url": "https://etherscan.io/address/0xae7ab96520DE3A18E5e111B5EaAb095312D7fE84#events",
     "range": f"{ev[0]:%Y-%m-%d}..{ev[-1]:%Y-%m-%d} ({len(ev)} rebases)"},
    {"name": "Binance spot ETHUSDT 1h / 1d", "url": "https://data.binance.vision/?prefix=data/spot/monthly/klines/ETHUSDT/", "range": f"{px1.index[0]:%Y-%m-%d}..{px1.index[-1]:%Y-%m-%d}"}],
    notes=f"Hora UTC de los rebases (conteo por hora): {hrs.to_dict()}. Un rebase por día, así que el placebo no puede igualar la hora del evento.")
print(doc["verdict"], doc["verdict_reasons"])
