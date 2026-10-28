import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import numpy as np, pandas as pd
import t1lib
from harness import battery, verdict
from harness.data import binance

ID, TITLE = "K1-24", "Degradación de colateral: funding ETH + borrow Aave WETH - yield stETH"
px = binance.klines("ETHUSDT", "1h", "um")["close"]
fr = binance.funding_rate("ETHUSDT"); fr = fr[fr.index.minute == 0]
fund_ann = fr.rolling(3).mean() * 3 * 365
def asof(ser, idx): return ser.reindex(ser.index.union(idx)).ffill().reindex(idx)
steth = t1lib.llama_apy(t1lib.STETH_POOL, "steth_apy") / 100
borrow_weth = t1lib.aave_rates("WETH")["variable_borrow_apr"]
st, bw = asof(steth, fund_ann.index), asof(borrow_weth, fund_ann.index)
start = "2023-02-01"
cost = (fund_ann + bw - st)[start:]                      # costo de mantener un long ETH apalancado con colateral stETH
def z(x, w=90): return (x - x.rolling(w).mean()) / x.rolling(w).std()
common = dict(close=px, horizons=["1D", "3D", "5D"], expected_sign=-1, funding=fr, n_perm=2000, vol_window=24 * 30, controls={"fund_ann": fund_ann}, max_age="30min")
rule = lambda s: np.where(s > 1.5, -1, 0)
variants = [
    {"name": "costo-carry-z30", "description": "z30d de funding ETH anualizado + borrow WETH Aave - APY stETH; short si z>1.5; control: funding solo", "primary": True,
     "result": battery.continuous(z(cost).dropna(), primary="3D", rule=rule, hold="3D", **common)},
    {"name": "funding-solo", "description": "solo funding ETH (z30d), referencia", "result": battery.continuous(z(fund_ann[start:]).dropna(), primary="3D", **common)},
    {"name": "borrow-menos-steth", "description": "solo el componente de colateral (borrow WETH - stETH), z30d, signo -1", "result": battery.continuous(z((bw - st)[start:]).dropna(), primary="3D", **common)},
]
doc = verdict.write_result(ID, TITLE, variants=variants, tester="T1", data_sources=[
    {"name": "Aave v3 WETH variable borrow (eth_call historico 4h, cache T4) + DefiLlama yields stETH (Lido) + Binance ETHUSDT funding", "url": "https://yields.llama.fi/chart/747c1d2a-c668-4682-b9f9-296708a3dd90", "range": f"{cost.index[0]:%Y-%m-%d}..{cost.index[-1]:%Y-%m-%d}"}],
    notes="Primaria declarada: costo de carry z30d, 3D, short si z>1.5. Muestra 2023-02+ por Aave v3 mainnet. stETH APY de DefiLlama (diario, publicado con +1h de rezago). 3 variantes. El aporte del colateral se juzga por 'borrow-menos-steth' y por partial_all_controls (control: funding).")
print(doc["verdict"], doc["verdict_reasons"])
