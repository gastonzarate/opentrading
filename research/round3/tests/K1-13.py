import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import numpy as np, pandas as pd
from harness import battery, verdict
from harness.data import binance

ID, TITLE = "K1-13", "Desbalance taker buy/sell en perps (presión de agresor) y divergencia perp-spot"
W = 24 * 30


def z(s, w=W):
    return (s - s.rolling(w, min_periods=w // 2).mean()) / s.rolling(w, min_periods=w // 2).std()


def imb(k, win):
    b = k["taker_buy_base"].rolling(win).sum(); v = k["volume"].rolling(win).sum()
    return 2 * b / v - 1


sym = "BTCUSDT"
kp = binance.klines(sym, "1h", "um")
ks = binance.klines(sym, "1h", "spot")
px = kp["close"]
fr = binance.funding_rate(sym)
ip, is_ = imb(kp, 24), imb(ks, 24)
ret_conc = np.log(px).diff(24)  # retorno concurrente 24h (control anti-momentum)
common = dict(close=px, horizons=["4h", "12h", "1D"], expected_sign=-1, funding=fr, n_perm=2000, vol_window=24 * 30,
              controls={"ret24": ret_conc})
rule = lambda s: np.where(s > 2, -1, np.where(s < -2, 1, 0))
variants = [
    {"name": "perp-imb24h-z30", "description": "imbalance taker perp 24h, z30d, contrarian", "primary": True,
     "result": battery.continuous(z(ip), primary="12h", rule=rule, hold="12h", **common)},
    {"name": "perp-minus-spot", "description": "imbalance perp - imbalance spot (24h), z30d, contrarian",
     "result": battery.continuous(z(ip - is_.reindex(ip.index)), primary="12h", rule=rule, hold="12h", **common)},
    {"name": "perp-imb72h-z30", "description": "imbalance perp 72h",
     "result": battery.continuous(z(imb(kp, 72)), primary="12h", rule=rule, hold="12h", **common)},
    {"name": "perp-imb24h-momentum", "description": "mismo signal con signo de mecanismo opuesto (continuacion)",
     "result": battery.continuous(z(ip), primary="12h", **{**common, "expected_sign": 1})},
]
doc = verdict.write_result(ID, TITLE, variants=variants, tester="T1", data_sources=[
    {"name": "Binance UM y spot klines 1h (taker_buy_base)", "url": "https://data.binance.vision/?prefix=data/futures/um/monthly/klines/BTCUSDT/1h/",
     "range": f"{px.index[0]:%Y-%m-%d}..{px.index[-1]:%Y-%m-%d}"}],
    notes="Se usa taker_buy_base de las klines (equivale al taker buy/sell volume, historia completa) en vez de takerlongshortRatio (30 dias). Primaria declarada: perp 24h z30d, horizonte 12h, contrarian. 4 variantes (la 4a es el signo opuesto, reportada por transparencia).")
print(doc["verdict"], doc["verdict_reasons"])
