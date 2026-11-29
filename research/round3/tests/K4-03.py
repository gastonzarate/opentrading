"""K4-03 — Utilization-Spike Borrow-Rate Shock (Aave V3 USDC/USDT/WETH).

Ficha: docs/research/round3/k4-defi-lag.md §K4-03.
Diseño fijado ANTES de mirar resultados:
- Datos: Aave V3 mainnet PoolDataProvider.getReserveData(asset) vía eth_call histórico en bloques muestreados cada 4 h
  (el proveedor se resuelve por bloque con PoolAddressesProvider.getPoolDataProvider()). Utilización = deuda variable/aToken total.
  NO se usó el JSON de th3nolo/aave-v3-data porque es snapshot actual sin historia; el estado on-chain es la fuente primaria.
- Señal primaria: distancia firmada al kink de USDC = utilización − 0.92 (óptimo de la curva USDC/USDT en Aave V3 mainnet).
  Se conoce en el bloque muestreado. Descartado mientras total_atoken < 50 M USDC (arranque del mercado).
- Objetivo: ETHUSDT spot 1d. expected_sign=-1 (tramo convexo -> desapalancamiento -> risk-off). Horizontes 1D,2D; primario 2D.
- Controles: funding ETHUSDT medio 7d (ficha) + vol realizada.
- Regla P&L: dist > 0 (sobre el kink) -> short ETH, hold 2D. Funding ETH perp.
- Variantes (4): USDC dist-kink [primaria]; USDT dist-kink; z30d de la tasa variable USDC; cambio 24h de utilización USDC.
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import numpy as np  # noqa: E402
from harness import battery, verdict  # noqa: E402
from harness.data import binance, chain  # noqa: E402

ID, TITLE = "K4-03", "Utilization-Spike Borrow-Rate Shock"
usdc = chain.aave_reserve_series("USDC"); usdc = usdc[usdc.total_atoken > 5e7]
usdt = chain.aave_reserve_series("USDT"); usdt = usdt[usdt.total_atoken > 5e7]
px = binance.klines("ETHUSDT", "1d", "spot")["close"]
fr = binance.funding_rate("ETHUSDT", "um")
fund7 = fr.rolling(21).mean()
KINK = 0.92
rule = lambda s: np.where(s > 0, -1.0, 0.0)  # noqa: E731
lr = np.log(usdc["variable_borrow_rate"].clip(lower=1e-4))
common = dict(close=px, horizons=["1D", "2D"], primary="2D", expected_sign=-1, controls={"eth_funding_7d": fund7}, n_perm=3000)
variants = [
    {"name": "usdc_dist_kink", "primary": True, "description": "util USDC - 0.92; >0 short ETH hold 2D",
     "result": battery.continuous(usdc["utilization"] - KINK, rule=rule, hold="2D", funding=fr, **common)},
    {"name": "usdt_dist_kink", "description": "util USDT - 0.92", "result": battery.continuous(usdt["utilization"] - KINK, **common)},
    {"name": "usdc_rate_z30", "description": "z30d del log tasa variable USDC",
     "result": battery.continuous(((lr - lr.rolling(180).mean()) / lr.rolling(180).std()).dropna(), **common)},
    {"name": "usdc_dutil_24h", "description": "cambio 24h de utilización USDC",
     "result": battery.continuous(usdc["utilization"].diff(6).dropna(), **common)},
]
for v in variants:
    print(v["name"], verdict.summarize(v["result"]))
doc = verdict.write_result(ID, TITLE, variants=variants, tester="T4", data_sources=[
    {"name": "Aave V3 PoolDataProvider.getReserveData (eth_call histórico, RPC público mevblocker)",
     "url": "https://etherscan.io/address/0x2f39d218133AFaB8F2B819B1066c7E434Ad94E9e", "range": f"{usdc.index[0]:%Y-%m-%d}..{usdc.index[-1]:%Y-%m-%d} (cada 4h)"},
    {"name": "Binance spot ETHUSDT 1d", "url": "https://data.binance.vision/?prefix=data/spot/monthly/klines/ETHUSDT/1d/", "range": f"{px.index[0]:%Y-%m-%d}..{px.index[-1]:%Y-%m-%d}"},
    {"name": "Binance USDT-M fundingRate ETHUSDT", "url": "https://data.binance.vision/?prefix=data/futures/um/monthly/fundingRate/ETHUSDT/", "range": "2019-11.."}],
    notes="Kink fijo 0.92 (el óptimo de USDC cambió poco en el período; no se modeló la curva histórica exacta).")
print(doc["verdict"], doc["verdict_reasons"])
