import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import numpy as np, pandas as pd
import t1lib
from harness import battery, verdict
from harness.data import binance

ID, TITLE = "K1-12", "Spread top-traders vs cuentas globales (Binance long/short) como señal de posicionamiento"
W = 24 * 30


def z(s, w=W):
    return (s - s.rolling(w, min_periods=w // 2).mean()) / s.rolling(w, min_periods=w // 2).std()


sym = "BTCUSDT"
px = binance.klines(sym, "1h", "um")["close"]
fr = binance.funding_rate(sym)
m = t1lib.metrics_1h(sym)
top_pos = np.log(m["sum_toptrader_long_short_ratio"])    # ratio de posiciones top-traders
top_acc = np.log(m["count_toptrader_long_short_ratio"])  # ratio de cuentas top-traders
glob = np.log(m["count_long_short_ratio"])               # ratio de cuentas globales (retail)
lvl = fr.rolling(9).mean().reindex(px.index, method="ffill")
common = dict(close=px, horizons=["1D", "3D"], expected_sign=1, funding=fr, n_perm=2000, vol_window=24 * 30, controls={"fr": fr.rolling(9).mean()})
rule = lambda s: np.where(s > 1.5, 1, np.where(s < -1.5, -1, 0))  # con los top-traders
variants = [
    {"name": "toppos-minus-global-z30", "description": "z30d de log(top pos ratio) - log(global acct ratio); con top-traders", "primary": True,
     "result": battery.continuous(z(top_pos - glob), primary="1D", rule=rule, hold="1D", **common)},
    {"name": "topacct-minus-global-z30", "description": "idem con ratio de cuentas top",
     "result": battery.continuous(z(top_acc - glob), primary="1D", rule=rule, hold="1D", **common)},
    {"name": "global-contrarian", "description": "solo retail (z30d log global): contrarian",
     "result": battery.continuous(-z(glob), primary="1D", rule=rule, hold="1D", **common)},
]
doc = verdict.write_result(ID, TITLE, variants=variants, tester="T1", data_sources=[
    {"name": "Binance UM daily metrics (OI, long/short ratios, 5min) + klines 1h", "url": "https://data.binance.vision/?prefix=data/futures/um/daily/metrics/BTCUSDT/",
     "range": f"{m.index[0]:%Y-%m-%d}..{m.index[-1]:%Y-%m-%d}"}],
    notes="Primaria declarada a priori: BTCUSDT 1h, spread z30d (pos top - cuentas globales), 1D, regla |z|>1.5 con top-traders. 3 variantes. Control extra: funding medio 3 dias.")
print(doc["verdict"], doc["verdict_reasons"])
