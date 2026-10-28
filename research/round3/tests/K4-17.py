"""K4-17 — L1 Base-Fee Regime -> Risk Appetite (canasta alts - BTC).

Ficha: docs/research/round3/k4-defi-lag.md §K4-17.
Diseño fijado ANTES de mirar resultados:
- Señal primaria: z-score 30d del log(baseFee medio diario) (BigQuery crypto_ethereum.blocks, post-Londres).
  El valor del día D se conoce al cierre UTC de D (available_at = 00:00 UTC de D+1); se decide en esa vela.
- Objetivo: índice sintético de canasta equiponderada de 8 alts (ETH,BNB,XRP,ADA,DOGE,SOL,LINK,AVAX spot) MENOS BTC.
- expected_sign=+1 (fee alto -> risk-on alts). Horizonte primario 2D (ficha 1-2d); secundario 1D,3D.
- Control extra: volumen CEX (quote volume BTCUSDT 1d, z 30d) + vol realizada (protocolo).
- Regla P&L: z>1 long canasta-BTC (neutral), z<-1 short, hold 2D. Se pasa funding=None (long-short spot sintético).
- Variantes (4 en total, la primaria declarada antes): z30 mean; z30 mediana; nivel (log mean); cambio 7d del log mean.
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import numpy as np  # noqa: E402
from harness import battery, verdict  # noqa: E402
from harness.data import binance, chain  # noqa: E402

ID, TITLE = "K4-17", "L1 Base-Fee Regime -> Risk Appetite"
fee = chain.daily_basefee()
px = chain.alt_minus_btc("1d")
vol = binance.klines("BTCUSDT", "1d", "spot")["quote_volume"]
volz = (np.log(vol) - np.log(vol).rolling(30).mean()) / np.log(vol).rolling(30).std()
z = lambda s: (s - s.rolling(30).mean()) / s.rolling(30).std()  # noqa: E731
lm, lmed = np.log(fee["mean"]), np.log(fee["median"])
rule = lambda s: np.where(s > 1, 1.0, np.where(s < -1, -1.0, 0.0))  # noqa: E731
common = dict(close=px, horizons=["1D", "2D", "3D"], primary="2D", expected_sign=1, controls={"cex_volume_z": volz}, n_perm=3000)
variants = [
    {"name": "z30_mean", "primary": True, "description": "z30 de log baseFee medio diario; regla |z|>1, hold 2D",
     "result": battery.continuous(z(lm), rule=rule, hold="2D", cost_rt=0.0016, **common)},
    {"name": "z30_median", "description": "z30 de log baseFee mediano", "result": battery.continuous(z(lmed), **common)},
    {"name": "level", "description": "log baseFee medio (nivel)", "result": battery.continuous(lm, **common)},
    {"name": "d7", "description": "cambio 7d del log baseFee medio", "result": battery.continuous(lm.diff(7), **common)},
]
for v in variants:
    print(v["name"], verdict.summarize(v["result"]))
doc = verdict.write_result(ID, TITLE, variants=variants, tester="T4", data_sources=[
    {"name": "BigQuery crypto_ethereum.blocks (base_fee_per_gas)", "url": "https://console.cloud.google.com/marketplace/product/ethereum/crypto-ethereum-blockchain",
     "range": f"{fee.index[0]:%Y-%m-%d}..{fee.index[-1]:%Y-%m-%d} ({len(fee)} días)"},
    {"name": "Binance spot 1d (BTC + 8 alts)", "url": "https://data.binance.vision/?prefix=data/spot/monthly/klines/",
     "range": f"{px.index[0]:%Y-%m-%d}..{px.index[-1]:%Y-%m-%d}"}],
    notes="P&L con cost_rt=0.16 % (dos patas, regla del TL; R: Sharpe ~0.8 con ese costo). SESGO DE SUPERVIVENCIA: las 8 alts se eligieron hoy, no point-in-time. Canasta alts-BTC sintética (retornos log equiponderados, tickers disponibles en cada fecha). Sin funding en el P&L (long/short spot sintético).")
print(doc["verdict"], doc["verdict_reasons"])
