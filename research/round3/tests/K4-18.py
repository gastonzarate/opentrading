"""K4-18 — Gas-Price Percentile Capitulation (contrarian BTC).

Ficha: docs/research/round3/k4-defi-lag.md §K4-18.
Diseño fijado ANTES de mirar resultados:
- Señal primaria: percentil (rank rolling, 365d, mín 180d) del baseFee medio de los últimos 7 días. Conocido al cierre UTC del día.
- Objetivo BTCUSDT spot 1d. expected_sign=-1 (percentil bajo -> retorno forward alto). Horizontes 3D,5D,7D; primario 5D.
- Control extra: drawdown de BTC vs máximo 90d (ficha: 'coincidente con precio bajo') + vol realizada.
- Regla P&L: percentil < 0.10 -> long BTC, hold 5D. Funding BTC perp.
- Variantes (3): pct 7d/365d (primaria); pct 3d/180d; z90 del log baseFee.
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import numpy as np  # noqa: E402
from harness import battery, verdict  # noqa: E402
from harness.data import binance, chain  # noqa: E402

ID, TITLE = "K4-18", "Gas-Price Percentile Capitulation"
fee = chain.daily_basefee()["mean"]
px = binance.klines("BTCUSDT", "1d", "spot")["close"]
fr = binance.funding_rate("BTCUSDT", "um")
dd = px / px.rolling(90).max() - 1
pct = lambda s, w, mn: s.rolling(w, min_periods=mn).apply(lambda a: (a[:-1] < a[-1]).mean(), raw=True)  # noqa: E731
rule = lambda s: np.where(s < 0.10, 1.0, 0.0)  # noqa: E731
common = dict(close=px, horizons=["3D", "5D", "7D"], primary="5D", expected_sign=-1, controls={"drawdown90": dd}, n_perm=3000)
lf = np.log(fee)
variants = [
    {"name": "pct7_365", "primary": True, "description": "percentil 365d de media 7d del baseFee; pct<0.10 long, hold 5D",
     "result": battery.continuous(pct(fee.rolling(7).mean(), 365, 180), rule=rule, hold="5D", funding=fr, **common)},
    {"name": "pct3_180", "description": "percentil 180d de media 3d", "result": battery.continuous(pct(fee.rolling(3).mean(), 180, 90), **common)},
    {"name": "z90", "description": "z90 del log baseFee", "result": battery.continuous((lf - lf.rolling(90).mean()) / lf.rolling(90).std(), **common)},
]
for v in variants:
    print(v["name"], verdict.summarize(v["result"]))
doc = verdict.write_result(ID, TITLE, variants=variants, tester="T4", data_sources=[
    {"name": "BigQuery crypto_ethereum.blocks (base_fee_per_gas)", "url": "https://console.cloud.google.com/marketplace/product/ethereum/crypto-ethereum-blockchain",
     "range": f"{fee.index[0]:%Y-%m-%d}..{fee.index[-1]:%Y-%m-%d}"},
    {"name": "Binance spot BTCUSDT 1d", "url": "https://data.binance.vision/?prefix=data/spot/monthly/klines/BTCUSDT/1d/", "range": f"{px.index[0]:%Y-%m-%d}..{px.index[-1]:%Y-%m-%d}"},
    {"name": "Binance USDT-M fundingRate BTCUSDT", "url": "https://data.binance.vision/?prefix=data/futures/um/monthly/fundingRate/BTCUSDT/", "range": "2019-09.."}],
    notes="Percentil calculado solo con pasado (a[:-1] < a[-1]). Control por drawdown 90d.")
print(doc["verdict"], doc["verdict_reasons"])
