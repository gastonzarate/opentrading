"""K4-12 — Canonical-Bridge Net-Flow Lead (ETH hacia Arbitrum/Optimism/Base).

Ficha: docs/research/round3/k4-defi-lag.md §K4-12.
Diseño fijado ANTES de mirar resultados:
- Datos: saldo de ETH de los escrows canónicos en L1 (Arbitrum Bridge, OptimismPortal + ETHLockbox, Base OptimismPortal) vía
  eth_getBalance histórico cada 6 h (RPC público). Net-flow = Δ saldo = depósitos - retiros finalizados (la ficha lo define así).
  Solo ETH (los stables van por CCTP/bridges de terceros: ver K4-15). Desde 2022-09 (Arbitrum Nitro).
- Señal primaria: net-flow 24h agregado de los 3 escrows / saldo medio 30d, z-score 30d. Conocida al cierre del bloque de la marca.
- Objetivo: canasta (OP, ARB spot Binance, los disponibles en cada fecha) MENOS BTC, 1d. expected_sign=+1 (capital entra -> demanda tokens L2).
  Horizontes 1D,2D,3D; primario 2D. Controles: funding ETH 7d + vol realizada.
- Regla P&L: z>1 long canasta-BTC, hold 2D (long/short sintético, sin funding).
- Variantes (3): z30 net-flow agregado [primaria]; solo Arbitrum vs ARB-BTC; solo Optimism+Base vs OP-BTC.
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from harness import battery, verdict  # noqa: E402
from harness.data import binance, chain  # noqa: E402

ID, TITLE = "K4-12", "Canonical-Bridge Net-Flow Lead"
bal = {k: chain.eth_balance_series(k, v) for k, v in chain.L1_BRIDGES.items()}
tot = sum(bal.values())
flow24 = tot.diff(4)
z = lambda s: (s - s.rolling(120).mean()) / s.rolling(120).std()  # noqa: E731
sig = z(flow24 / tot.rolling(120).mean()).dropna()
basket = chain.alt_minus_btc("1d", ["OPUSDT", "ARBUSDT"])
arb_btc = chain.alt_minus_btc("1d", ["ARBUSDT"])["2023-03-25":]
op_btc = chain.alt_minus_btc("1d", ["OPUSDT"])
fr = binance.funding_rate("ETHUSDT", "um")
fund7 = fr.rolling(21).mean()
rule = lambda s: np.where(s > 1, 1.0, 0.0)  # noqa: E731
common = dict(horizons=["1D", "2D", "3D"], primary="2D", expected_sign=1, controls={"eth_funding_7d": fund7}, n_perm=3000)
sa = z(bal["arbitrum"].diff(4) / bal["arbitrum"].rolling(120).mean()).dropna()
so = z((bal["optimism"] + bal["base"]).diff(4) / (bal["optimism"] + bal["base"]).rolling(120).mean()).dropna()
variants = [
    {"name": "agg_z30", "primary": True, "description": "net-flow 24h (3 escrows)/saldo medio, z30; z>1 long canasta-BTC hold 2D",
     "result": battery.continuous(sig, close=basket, rule=rule, hold="2D", cost_rt=0.0016, **common)},
    {"name": "arb_only", "description": "Arbitrum net-flow vs ARB-BTC", "result": battery.continuous(sa, close=arb_btc, **common)},
    {"name": "op_base", "description": "Optimism+Base net-flow vs OP-BTC", "result": battery.continuous(so, close=op_btc, **common)},
]
for v in variants:
    print(v["name"], verdict.summarize(v["result"]))
doc = verdict.write_result(ID, TITLE, variants=variants, tester="T4", data_sources=[
    {"name": "eth_getBalance de Arbitrum Bridge / OptimismPortal+ETHLockbox / Base OptimismPortal (RPC público mevblocker)",
     "url": "https://docs.optimism.io/op-stack/bridging/cross-domain", "range": f"{sig.index[0]:%Y-%m-%d}..{sig.index[-1]:%Y-%m-%d} (cada 6h)"},
    {"name": "Binance spot OPUSDT/ARBUSDT/BTCUSDT 1d", "url": "https://data.binance.vision/?prefix=data/spot/monthly/klines/", "range": f"{basket.index[0]:%Y-%m-%d}..{basket.index[-1]:%Y-%m-%d}"}],
    notes="P&L con cost_rt=0.16 % (canasta vs BTC, dos patas). Canasta OP/ARB de tokens existentes hoy (solo se usan los disponibles en cada fecha). Δ saldo del escrow = depósitos - retiros finalizados (no separa los dos flujos). No incluye stables ni bridges de terceros. Control blob-fee de la ficha no usado (ya refutado en §4b).")
print(doc["verdict"], doc["verdict_reasons"])
