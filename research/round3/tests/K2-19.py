"""K2-19 — Mining-Difficulty-Adjustment Timing (BTC).

Ficha: docs/research/round3/k2-timing-metadata.md §K2-19.
Diseño fijado ANTES de mirar resultados:
- Señal: variación % de la dificultad en cada ajuste (cada 2016 bloques). available_at =
  timestamp del bloque de ajuste (el valor nuevo ya es público al minarse ese bloque).
- Primaria: IC de Spearman (señal -> retorno BTCUSDT spot forward 5D desde la primera barra
  1h posterior a la publicación), signo esperado -1 (alza fuerte = presión de venta minera),
  decision='on_update' (una obs por ajuste; 5D < 14D => casi no solapa).
- Variantes: horizonte 3D/7D (dentro de la misma corrida), y evento 'ajuste > +3%' [0,5D].
- Regla P&L: short 5D si change > +2 %, long 5D si change < -2 %; 0.08 % RT.
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import numpy as np  # noqa: E402

from harness import battery, verdict  # noqa: E402
from harness.data import binance  # noqa: E402
from t5 import sources  # noqa: E402

ID, TITLE = "K2-19", "Mining-Difficulty-Adjustment Timing (BTC)"
px = binance.klines("BTCUSDT", "1h", "spot")["close"]
fr = binance.funding_rate("BTCUSDT", "um")
d = sources.btc_difficulty()
d = d[d.index >= px.index[0]]
sig = d["change"]

rule = lambda s: np.where(s > 0.02, -1, np.where(s < -0.02, 1, 0))  # noqa: E731
common = dict(close=px, horizons=["3D", "5D", "7D"], expected_sign=-1, decision="on_update",
              funding=fr, n_perm=2000, rule=rule, hold="5D")
strong = d.index[d["change"] > 0.03]
variants = [
    {"name": "ic_5D", "primary": True, "description": "IC change% -> fwd 5D, no solapado, regla +/-2%",
     "result": battery.continuous(sig, primary="5D", **common)},
    {"name": "ic_7D", "description": "mismo, primaria 7D",
     "result": battery.continuous(sig, primary="7D", **common)},
    {"name": "event_up3", "description": "evento ajuste > +3 %, [0,5D], placebo régimen+hora",
     "result": battery.event(px, strong, "0h", "120h", expected_sign=-1, funding=fr, n_placebo=3000)},
]
for v in variants:
    print(v["name"], verdict.summarize(v["result"]))
doc = verdict.write_result(
    ID, TITLE, variants=variants, tester="T5",
    data_sources=[
        {"name": "mempool.space difficulty-adjustments", "url": "https://mempool.space/api/v1/mining/difficulty-adjustments",
         "range": f"{d.index[0]:%Y-%m-%d}..{d.index[-1]:%Y-%m-%d} ({len(d)} ajustes)"},
        {"name": "Binance spot BTCUSDT 1h", "url": "https://data.binance.vision/?prefix=data/spot/monthly/klines/BTCUSDT/1h/",
         "range": f"{px.index[0]:%Y-%m-%d}..{px.index[-1]:%Y-%m-%d}"},
        {"name": "Binance fundingRate", "url": "https://fapi.binance.com/fapi/v1/fundingRate", "range": "2019-09.."}],
    notes="3 variantes (Bonferroni x3). Ajuste conocido al minarse el bloque; decisión en la 1ª vela 1h posterior.")
print(doc["verdict"], doc["verdict_reasons"])
