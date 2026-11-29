import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import numpy as np, pandas as pd
import t1lib
from harness import battery, verdict
from harness.data import binance

ID, TITLE = "K4-20", "Spread funding perp CEX vs tasa de borrow Aave v3 (apalancamiento on-chain)"
px = binance.klines("BTCUSDT", "1h", "um")["close"]
fr = binance.funding_rate("BTCUSDT"); fr = fr[fr.index.minute == 0]
fund_ann = fr.rolling(3).mean() * 3 * 365                           # funding anualizado, ultimas 3 liquidaciones
aave = {s: t1lib.aave_rates(s)["variable_borrow_apr"] for s in ("USDT", "USDC")}
def asof(ser, idx):
    return ser.reindex(ser.index.union(idx)).ffill().reindex(idx)
b_usdt, b_usdc = asof(aave["USDT"], fund_ann.index), asof(aave["USDC"], fund_ann.index)
# proxy de #6: dispersion cross-seccional del funding de 6 perps (solo como control)
syms = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT", "DOGEUSDT"]
F = pd.concat({s: binance.funding_rate(s) for s in syms}, axis=1, sort=True); disp = F.std(axis=1).reindex(fund_ann.index)
start = "2023-02-14"
def z(x, w=90): return (x - x.rolling(w).mean()) / x.rolling(w).std()
spread = (fund_ann - b_usdt)[start:]
spread_usdc = (fund_ann - b_usdc)[start:]
common = dict(close=px, horizons=["1D", "2D", "3D"], expected_sign=-1, funding=fr, n_perm=2000, vol_window=24 * 30,
              controls={"fund_ann": fund_ann, "disp6": disp}, max_age="30min")
rule = lambda s: np.where(s > 1.5, -1, np.where(s < -1.5, 1, 0))
variants = [
    {"name": "fund-menos-borrowUSDT-z30", "description": "z30d de (funding BTC anualizado - tasa de borrow variable USDT Aave v3); controles: funding y dispersion (proxy #6)", "primary": True,
     "result": battery.continuous(z(spread).dropna(), primary="2D", rule=rule, hold="2D", **common)},
    {"name": "fund-menos-borrowUSDC-z30", "description": "idem con USDC", "result": battery.continuous(z(spread_usdc).dropna(), primary="2D", rule=rule, hold="2D", **common)},
    {"name": "borrowUSDT-solo", "description": "solo tasa de borrow (z30d), signo +1 contrario", "result": battery.continuous(z(b_usdt[start:]).dropna(), primary="2D", **{**common, "expected_sign": 1})},
    {"name": "funding-solo", "description": "solo funding anualizado (z30d), referencia #6", "result": battery.continuous(z(fund_ann[start:]).dropna(), primary="2D", **common)},
]
doc = verdict.write_result(ID, TITLE, variants=variants, tester="T1", data_sources=[
    {"name": "Aave v3 Ethereum PoolDataProvider.getReserveData (eth_call historico cada 4h, cache compartida de T4) + Binance fundingRate/klines", "url": "https://aave.com/docs/aave-v3/concepts/liquidity-pool", "range": f"{spread.index[0]:%Y-%m-%d}..{spread.index[-1]:%Y-%m-%d}",
     "notes": "DefiLlama chartLendBorrow (historia de borrow) es de pago (HTTP 402); aave-v3-data solo tiene snapshot; sin archivo RPC publico propio, se uso la serie que ya bajo T4."}],
    notes="Primaria declarada: z30d de (funding BTC anualizado - borrow USDT), 2D, contrarian |z|>1.5. Muestra 2023-02+ (Aave v3 mainnet USDT). La dispersion de funding de 6 perps hace de proxy de #6 como control. 4 variantes. Signo del mecanismo: perp mas caro que el leverage on-chain => apalancamiento long de perps sobreextendido => retorno negativo (supuesto del tester; la ficha dice 'firmado').")
print(doc["verdict"], doc["verdict_reasons"])
