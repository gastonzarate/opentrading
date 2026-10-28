"""K4-19 — DEX-Pool Reserve-Imbalance Pre-Move (Uniswap v3 ETH/USDC 0.05 %).

Ficha: docs/research/round3/k4-defi-lag.md §K4-19.
Diseño fijado ANTES de mirar resultados:
- Datos: saldo de USDC del pool 0x88e6A0c2dDD26FEEb64F039a2c41296FcB3f5640 (USDC.balanceOf(pool)) vía eth_call histórico cada 1 h desde 2021-08-06.
  No se usó el subgraph (The Graph requiere GRAPH_API_KEY, no disponible) ni los logs Swap (millones de eventos): el saldo es el estado
  público del contrato. LIMITACIÓN: el saldo mezcla swaps con mint/burn de LP y con el efecto mecánico del precio sobre la composición
  (concentrated liquidity); por eso el control principal es el retorno previo.
- Señal primaria: Δ saldo USDC en 4 h / saldo medio 7 d, z-score 7 d (>0 = compras netas de ETH con USDC). Conocida en la marca horaria.
- Objetivo: ETHUSDT spot 1h. expected_sign=+1 (continuación). Horizontes 1H,4H,6H; primario 4H.
- Controles: retorno ETH de las 4 h previas (coincidencia con el precio) + volumen CEX 1h (z) + vol realizada.
- Regla P&L: z>1 long, z<-1 short, hold 4H.
- Variantes (3): Δ4h z7d [primaria]; Δ1h z7d; Δ24h z7d.
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from harness import battery, verdict  # noqa: E402
from harness.data import binance, chain  # noqa: E402

ID, TITLE = "K4-19", "DEX-Pool Reserve-Imbalance Pre-Move"
POOL = "88e6A0c2dDD26FEEb64F039a2c41296FcB3f5640".lower()
USDC = "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48"
d = chain.call_series("univ3_ethusdc005_usdc_balance", USDC, "0x70a08231" + "0" * 24 + POOL, "1h", "2021-08-06")
bal = d["raw"].map(lambda r: chain.word(r, 0)).dropna() / 1e6
px = binance.klines("ETHUSDT", "1h", "spot")
close = px["close"]
vol = np.log(px["quote_volume"].clip(lower=1))
volz = (vol - vol.rolling(168).mean()) / vol.rolling(168).std()
ret4 = np.log(close).diff(4)
z7 = lambda s: (s - s.rolling(168).mean()) / s.rolling(168).std()  # noqa: E731
sig = lambda k: z7(bal.diff(k) / bal.rolling(168).mean())  # noqa: E731
rule = lambda s: np.where(s > 1, 1.0, np.where(s < -1, -1.0, 0.0))  # noqa: E731
common = dict(close=close, horizons=["1H", "4H", "6H"], primary="4H", expected_sign=1, controls={"ret_prev_4h": ret4, "cex_vol_z": volz}, n_perm=3000, vol_window=168)
variants = [
    {"name": "d4h_z7d", "primary": True, "description": "Δ saldo USDC 4h/saldo medio 7d, z7d; |z|>1 dirección, hold 4H",
     "result": battery.continuous(sig(4).dropna(), rule=rule, hold="4H", **common)},
    {"name": "d1h_z7d", "description": "Δ1h", "result": battery.continuous(sig(1).dropna(), **common)},
    {"name": "d24h_z7d", "description": "Δ24h", "result": battery.continuous(sig(24).dropna(), **common)},
]
for v in variants:
    print(v["name"], verdict.summarize(v["result"]))
doc = verdict.write_result(ID, TITLE, variants=variants, tester="T4", data_sources=[
    {"name": "USDC.balanceOf(Uniswap v3 ETH/USDC 0.05%) (eth_call histórico, RPC público mevblocker)", "url": "https://etherscan.io/address/0x88e6A0c2dDD26FEEb64F039a2c41296FcB3f5640",
     "range": f"{bal.index[0]:%Y-%m-%d}..{bal.index[-1]:%Y-%m-%d} (cada 1h)"},
    {"name": "Binance spot ETHUSDT 1h", "url": "https://data.binance.vision/?prefix=data/spot/monthly/klines/ETHUSDT/1h/", "range": f"{close.index[0]:%Y-%m-%d}..{close.index[-1]:%Y-%m-%d}"},
    {"name": "The Graph Uniswap v3 subgraph", "url": "https://docs.uniswap.org/api/subgraph/overview", "range": "no usado: requiere GRAPH_API_KEY (no disponible)"}],
    notes="Solo un pool (0.05 %). El saldo de un AMM de liquidez concentrada cambia mecánicamente con el precio: coincidente por construcción; el control por retorno previo lo parcializa.")
print(doc["verdict"], doc["verdict_reasons"])
