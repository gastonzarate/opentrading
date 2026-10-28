import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import numpy as np, pandas as pd
import t1lib
from harness import battery, verdict
from harness.data import binance

ID, TITLE = "K1-22", "Lead-lag de OI: el OI de BTC lidera la rotación a alts"
alts = t1lib.ALTS
start = "2021-12-02"
btc_px = binance.klines("BTCUSDT", "1h", "um")["close"]
lr = pd.concat({a: np.log(binance.klines(a, "1h", "um")["close"]).diff() for a in alts}, axis=1, sort=True)
lr = lr[lr.index >= start]
basket = np.exp(lr.mean(axis=1).fillna(0).cumsum())                       # canasta equiponderada de 8 alts
rel = np.exp((lr.mean(axis=1).fillna(0) - np.log(btc_px).diff().reindex(lr.index).fillna(0)).cumsum())   # alts / BTC
oi_btc = t1lib.metrics_1h("BTCUSDT")["sum_open_interest_value"]
oi_alt = pd.concat({a: t1lib.metrics_1h(a)["sum_open_interest_value"] for a in alts}, axis=1, sort=True)
oi_alt_idx = np.exp(np.log(oi_alt).diff().mean(axis=1).fillna(0).cumsum())    # indice de OI de alts (crecimiento medio)
d = np.log(oi_btc).diff(24)
z = (d - d.rolling(720).mean()) / d.rolling(720).std()
ret_btc24 = np.log(btc_px).diff(24)
fr = binance.funding_rate("BTCUSDT")
common = dict(horizons=["1D", "2D"], expected_sign=1, funding=None, n_perm=2000, vol_window=24 * 30)
rule = lambda s: np.where(s > 1, 1, 0)
variants = [
    {"name": "dOI_BTC->alts/BTC", "description": "z30d de dlog OI BTC 24h -> retorno relativo canasta alts / BTC (rotacion), 1D; control: ret BTC 24h", "primary": True,
     "result": battery.continuous(z.dropna(), close=rel, primary="1D", rule=rule, hold="1D", controls={"ret_btc": ret_btc24}, cost_rt=0.0072, **common)},
    {"name": "dOI_BTC->alts raw", "description": "mismo z -> canasta alts (con beta), control ret BTC", "result": battery.continuous(z.dropna(), close=basket, primary="1D", controls={"ret_btc": ret_btc24}, **common)},
    {"name": "dOI_BTC->dOI_alts", "description": "lead-lag puro: z dOI BTC -> crecimiento futuro del OI de las alts (indice)", "result": battery.continuous(z.dropna(), close=oi_alt_idx, primary="1D", controls={"ret_btc": ret_btc24}, **common)},
]
doc = verdict.write_result(ID, TITLE, variants=variants, tester="T1", data_sources=[
    {"name": "Binance UM daily metrics (OI value) BTC + 8 alts + klines 1h", "url": "https://data.binance.vision/?prefix=data/futures/um/daily/metrics/", "range": f"{start}..{btc_px.index[-1]:%Y-%m-%d}"}],
    notes="Costo de la primaria (alts/BTC): 9 patas x 0.08% = 0.72% RT (regla del TL). Sesgo de supervivencia: la canasta de 8 alts se eligio con informacion de hoy. Alts: ETH, SOL, BNB, XRP, DOGE, ADA, LINK, AVAX (equiponderadas). Primaria declarada: z30d del cambio 24h de OI de BTC vs retorno relativo alts/BTC a 1D (aisla rotacion del beta). La variante 3 testea el lead-lag de posicionamiento en si (OI->OI). 3 variantes.")
print(doc["verdict"], doc["verdict_reasons"])
