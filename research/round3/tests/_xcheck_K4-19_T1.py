import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import numpy as np, pandas as pd
from harness import battery, verdict
from harness.data import binance, chain

ID, TITLE = "K4-19"  # verificacion cruzada de T1 (la hipotesis la cerro T4; no escribir en results/)
_UNUSED = None
ID, TITLE = "K4-19", "Desbalance de reservas en pool Uniswap v3 USDC/WETH 0.05% como flujo direccional previo al CEX"
POOL = "0x88e6A0c2dDD26FEEb64F039a2c41296FcB3f5640"
pad = POOL[2:].lower().rjust(64, "0")
USDC, WETH = "0xA0b86991c6218b36c1d19d4a2e9eb0ce3606eb48", "0xC02aaA39b223FE8D0A0e5C4F27eAD9083C756Cc2"
bu = chain.call_series("t1_univ3_usdc_bal", USDC, "0x70a08231" + pad, freq="1h", start="2022-01-01")
bw = chain.call_series("t1_univ3_weth_bal", WETH, "0x70a08231" + pad, freq="1h", start="2022-01-01")
usdc = bu["raw"].map(lambda r: chain.word(r, 0) / 1e6).astype(float)
weth = bw["raw"].map(lambda r: chain.word(r, 0) / 1e18).astype(float)
k = binance.klines("ETHUSDT", "1h", "um")
px = k["close"]
p = px.reindex(usdc.index, method="ffill")
d_usdc = usdc.diff()                             # USDC neto que entro al pool en la hora (compras de ETH con USDC => +)
d_weth_usd = -weth.diff() * p                    # ETH que salio del pool, en USD (compras de ETH => +)
flow = (d_usdc + d_weth_usd) / 2                 # promedio de los dos lados (reduce el ruido de LP asimetrico)
flow = flow.where(flow.abs() < 5e8)              # descarta saltos de LP gigantes/errores
def z(x, w=24 * 30):
    return (x - x.rolling(w, min_periods=w // 2).mean()) / x.rolling(w, min_periods=w // 2).std()
f3 = flow.rolling(3).sum()
volz = z(np.log(k["quote_volume"]))
ret3 = np.log(px).diff(3)
fr = binance.funding_rate("ETHUSDT")
common = dict(close=px, horizons=["1h", "4h", "6h"], expected_sign=1, funding=fr, n_perm=2000, vol_window=24 * 30, controls={"cexvol": volz, "ret3": ret3})
rule = lambda s: np.where(s > 1.5, 1, np.where(s < -1.5, -1, 0))
variants = [
    {"name": "flujo-neto-3h-z30", "description": "flujo neto USD hacia compra de ETH en el pool (3h), z30d; continuacion; controles: volumen CEX y ret 3h", "primary": True,
     "result": battery.continuous(z(f3).dropna(), primary="4h", rule=rule, hold="4h", **common)},
    {"name": "flujo-1h", "description": "flujo de 1 hora", "result": battery.continuous(z(flow).dropna(), primary="4h", rule=rule, hold="4h", **common)},
    {"name": "solo-USDC", "description": "solo el balance de USDC del pool (3h)", "result": battery.continuous(z(d_usdc.rolling(3).sum()).dropna(), primary="4h", rule=rule, hold="4h", **common)},
    {"name": "contrario", "description": "signo opuesto (reversion), por transparencia", "result": battery.continuous(z(f3).dropna(), primary="4h", **{**common, "expected_sign": -1})},
]
doc = verdict.write_result(ID, TITLE, variants=variants, tester="T1 (apoyo a T4)", data_sources=[
    {"name": "Uniswap v3 USDC/WETH 0.05% balanceOf(pool) por eth_call historico (grilla 1h) + Binance ETHUSDT klines", "url": "https://docs.uniswap.org/api/subgraph/overview",
     "range": f"{flow.dropna().index[0]:%Y-%m-%d}..{flow.dropna().index[-1]:%Y-%m-%d}", "notes": "Sin swaps puros: el cambio de balance incluye LP mint/burn/collect; swaps por BigQuery costarian ~32 GB/mes."}],
    notes="Primaria declarada: flujo neto 3h (promedio de USDC entrante y ETH saliente en USD), z30d, horizonte 4h, continuacion, regla |z|>1.5. 4 variantes. Limitacion: balance != swaps (LP) y solo el pool 0.05% (otros fee tiers/pools omitidos).")
print(doc["verdict"], doc["verdict_reasons"])
