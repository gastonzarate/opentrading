import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import numpy as np, pandas as pd
import t1lib
from harness import battery, verdict
from harness.data import binance

ID, TITLE = "K1-03", "Aceleración (2ª diferencia) del funding agregado ponderado por OI"
syms = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT", "DOGEUSDT"]
fr = {s: binance.funding_rate(s) for s in syms}
fr = {s: f[f.index.minute == 0] for s, f in fr.items()}
F = pd.concat(fr, axis=1, sort=True)
F = F[F.index >= "2021-12-02"].dropna()          # metrics (pesos OI) empiezan 2021-12
oi = pd.concat({s: t1lib.metrics_1h(s)["sum_open_interest_value"] for s in syms}, axis=1, sort=True)
W = oi.reindex(F.index, method="ffill")          # OI conocido en el settlement (ultimo snapshot <= t)
W = W.div(W.sum(axis=1), axis=0)
agg = (F * W).sum(axis=1)
sm = agg.rolling(3).mean()                       # suavizado 1 dia
vel = sm.diff()                                  # 1a derivada (v8)
acc = vel.diff()                                 # 2a diferencia (aceleracion)
level_z = (sm - sm.rolling(270).mean()) / sm.rolling(270).std()
z_acc = (acc - acc.rolling(270).mean()) / acc.rolling(270).std()
z_vel = (vel - vel.rolling(270).mean()) / vel.rolling(270).std()
sig = z_acc.where(level_z > 1, 0.0)              # solo cuando el nivel es alto; desaceleracion negativa desde nivel alto => short
px = binance.klines("BTCUSDT", "1h", "um")["close"]
common = dict(close=px, horizons=["12h", "1D", "2D"], expected_sign=1, funding=fr["BTCUSDT"], n_perm=2000, vol_window=24 * 30, controls={"vel": z_vel, "level": level_z}, max_age="30min")
rule = lambda s: np.where(s < -1, -1, 0)
variants = [
    {"name": "acc-z|nivel-alto", "description": "z de la 2a diferencia del funding agregado (OI-weighted, 6 perps) cuando z(nivel)>1; short si z_acc<-1", "primary": True,
     "result": battery.continuous(sig.dropna(), primary="1D", rule=rule, hold="1D", **common)},
    {"name": "acc-z-sin-filtro", "description": "z de la aceleracion sin condicion de nivel", "result": battery.continuous(z_acc.dropna(), primary="1D", **common)},
    {"name": "vel-v8", "description": "1a derivada (v8) como referencia", "result": battery.continuous(z_vel.dropna(), primary="1D", **common)},
]
doc = verdict.write_result(ID, TITLE, variants=variants, tester="T1", data_sources=[
    {"name": "Binance UM fundingRate (6 perps) + daily metrics OI value", "url": "https://data.binance.vision/?prefix=data/futures/um/daily/metrics/", "range": f"{F.index[0]:%Y-%m-%d}..{F.index[-1]:%Y-%m-%d}"}],
    notes="Agregado OI-ponderado de 6 perps de Binance (no multi-venue: Bybit/OKX no aportan OI historico comparable). Primaria declarada: acc-z condicionada a nivel alto, horizonte 1D, short si z_acc<-1. 3 variantes. Aporte incremental sobre v8 medido con partial_all_controls (controles: velocidad y nivel).")
print(doc["verdict"], doc["verdict_reasons"])
