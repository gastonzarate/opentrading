import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import numpy as np, pandas as pd
import t1lib
from harness import battery, verdict
from harness.data import binance

ID, TITLE = "K1-14", "OI fantasma: crecimiento de OI sin volumen (acumulación silenciosa)"
W = 24 * 30


def z(s, w=W):
    return (s - s.rolling(w, min_periods=w // 2).mean()) / s.rolling(w, min_periods=w // 2).std()


sym = "BTCUSDT"
k = binance.klines(sym, "1h", "um")
px = k["close"]
fr = binance.funding_rate(sym)
m = t1lib.metrics_1h(sym)
oi = m["sum_open_interest"].reindex(px.index)  # OI en BTC, conocido al fin de la hora (+5min de snapshot, ya en indice)
vol24 = k["volume"].rolling(24).sum()
d_oi = oi.diff(24)
ratio = d_oi / vol24                      # OI nuevo por unidad de volumen
ret24 = np.log(px).diff(24)
flat = ret24.abs() < ret24.abs().rolling(W, min_periods=W // 2).median()   # precio "plano" (causal)
side = np.sign(np.log(m["sum_toptrader_long_short_ratio"]).reindex(px.index))   # lado neto de top-traders
sig_primary = z(ratio) * side * flat.astype(float)
common = dict(close=px, horizons=["1D", "3D", "7D"], expected_sign=1, funding=fr, n_perm=2000, vol_window=24 * 30,
              controls={"dOI": z(d_oi), "ret24": ret24})
rule = lambda s: np.where(s > 1.5, 1, np.where(s < -1.5, -1, 0))
variants = [
    {"name": "dOI/vol x lado top-traders x precio plano", "description": "z30d(dOI24h/vol24h) * signo(log ratio posiciones top) * 1[|ret24h|<mediana]", "primary": True,
     "result": battery.continuous(sig_primary, primary="3D", rule=rule, hold="3D", **common)},
    {"name": "dOI/vol crudo (sin lado)", "description": "z30d(dOI/vol) sin lado, expected_sign +1",
     "result": battery.continuous(z(ratio), primary="3D", **common)},
    {"name": "dOI/vol x lado, sin filtro de precio plano", "description": "sin condicion de precio plano",
     "result": battery.continuous(z(ratio) * side, primary="3D", rule=rule, hold="3D", **common)},
]
doc = verdict.write_result(ID, TITLE, variants=variants, tester="T1", data_sources=[
    {"name": "Binance UM daily metrics (OI, top-trader ratio) + klines 1h", "url": "https://data.binance.vision/?prefix=data/futures/um/daily/metrics/BTCUSDT/",
     "range": f"{m.index[0]:%Y-%m-%d}..{m.index[-1]:%Y-%m-%d}"}],
    notes="Primaria declarada a priori: BTCUSDT 1h, horizonte 3D, regla |z|>1.5 a favor del lado neto (top-traders). 'Lado neto' no es observable directo: se aproxima con el ratio de posiciones top-traders (supuesto). 3 variantes; control parcial por dOI y retorno 24h.")
print(doc["verdict"], doc["verdict_reasons"])
